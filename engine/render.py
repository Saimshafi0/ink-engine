"""Video renderer: shots -> frames -> mp4 segments (in parallel) -> final video."""
import os, math, json, subprocess, shutil, time, random, hashlib
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw
from . import shots as S
from . import draw as D

FPS = 30
OVERSCAN = 1.08


def ffmpeg_bin():
    from .ff import ffmpeg
    return ffmpeg()


def _clamp_box(cx, cy, cw, ch, W, H):
    cw = min(cw, W)
    ch = min(ch, H)
    x0 = min(max(0.0, cx - cw / 2), W - cw)
    y0 = min(max(0.0, cy - ch / 2), H - ch)
    return (max(0, x0), max(0, y0), min(W, x0 + cw), min(H, y0 + ch))


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def animate_flags(shot):
    t = S.norm_type(shot.get("type"))
    if shot.get("_ai") and not shot.get("_aibg"):
        return False, False
    if t == "me":
        return True, True
    if t == "draw" and shot.get("people"):
        return True, False
    if t == "compare" and any(isinstance(shot.get(k), dict) and (shot[k].get("pose") or shot[k].get("face")) for k in ("left", "right")):
        return True, False
    return False, False


OUTDOOR = ("jungle", "desert", "grass", "village", "sea", "river", "mountains", "snow", "ancient")


def _sprite_image(spec, H, scale):
    """Render one floating element to an RGBA image. Returns (img, cx, cy) in output pixels."""
    size = spec["size"]
    B = size * 1.7
    k = 2
    im = Image.new("RGBA", (max(4, int(B * k)), max(4, int(B * k))), (0, 0, 0, 0))
    pen = D.Pen(im, k, seed=7)
    c = B / 2
    name = spec["name"]
    if name.startswith("__think__:"):
        D.draw_prop(pen, "thought", c, c, size)
        D.draw_prop(pen, name.split(":", 1)[1], c + size * .06, c - size * .16, size * .44)
    else:
        D.draw_prop(pen, name, c, c, size, lw=H * .0055)
        if spec.get("mark"):
            D.draw_prop(pen, spec["mark"], c, c, size * 1.05)
    out = max(2, int(B * scale))
    im = im.resize((out, out), Image.LANCZOS)
    return im


def _bird_imgs(px):
    imgs = []
    for up in (True, False):
        k = 3
        im = Image.new("RGBA", (int(px * 2.4 * k), int(px * 1.2 * k)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        w, h = im.size
        cx, cy = w / 2, h / 2
        s = px * k
        pts = ([(cx - s, cy), (cx - s * .5, cy - s * .45), (cx, cy), (cx + s * .5, cy - s * .45), (cx + s, cy)] if up else
               [(cx - s, cy - s * .12), (cx - s * .5, cy + s * .06), (cx, cy), (cx + s * .5, cy + s * .06), (cx + s, cy - s * .12)])
        d.line(pts, fill=D.INK, width=max(2, int(s * .14)), joint="curve")
        imgs.append(im.resize((int(px * 2.4), int(px * 1.2)), Image.LANCZOS))
    return imgs


POP = (0.35, 0.62, 0.88, 1.06, 1.12, 1.07, 1.02, 1.0)
POP_P = (0.7, 0.86, 0.98, 1.04, 1.02, 1.0)
STAMP = (1.9, 1.55, 1.25, 1.02, .94, .98, 1.0, 1.0)


def _norm_word(w):
    return "".join(ch for ch in str(w).lower() if ch.isalnum())


def _tokens(text):
    out = []
    for raw in str(text or "").replace("_", " ").replace("-", " ").split():
        w = _norm_word(raw)
        if len(w) >= 3 and w not in ("the", "and", "with", "for", "from", "that", "this", "was", "were", "are", "you", "his", "her"):
            out.append(w)
    return out


def _sing(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxzh":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def match_time(kw, words, default=None):
    """First time (s, relative to shot start) a keyword of kw is spoken."""
    toks = list({_sing(k) for k in _tokens(kw)} | set(_tokens(kw)))
    if not toks or not words:
        return default
    for w, t in words:
        if len(w) < 3:
            continue
        w = _sing(w)
        for k in toks:
            if w == k or (len(k) >= 4 and len(w) >= 4 and (w.startswith(k[:5]) or k.startswith(w[:5]))):
                return t
            if k.isdigit() and k in w:
                return t
    return default


_ALIAS = None


def prop_words(name):
    """The prop's name plus every other name that draws the same picture (so 'stick' finds pregnancy_test)."""
    global _ALIAS
    if _ALIAS is None:
        _ALIAS = {}
        for k, fn in D.PROPS.items():
            _ALIAS.setdefault(fn, []).append(k)
        try:
            from .anyprop import SYN
            for k, v in SYN.items():
                if v in D.PROPS:
                    _ALIAS.setdefault(D.PROPS[v], []).append(k)
        except Exception:
            pass
    n = D.prop_name(name)
    words = [str(name)]
    if n:
        words += _ALIAS.get(D.PROPS[n], [])
    return " ".join(words)


class ShotSource:
    """Renders one shot: a still base picture (background, narrator) plus animated layers
    (people, props, labels, marks) that appear exactly when their word is spoken."""

    def __init__(self, shot, W, H, ai_path=None, native=False, seed=1, timing=None):
        self.shot, self.W, self.H = shot, W, H
        self.cache = {}
        self.ai = None
        if ai_path and os.path.exists(ai_path):
            try:
                self.ai = Image.open(ai_path).convert("RGB")
                self.ai.load()
            except Exception:
                self.ai = None
        self.focus, self.zoom_hint = (.5, .5), 1.0
        self.native = native
        self.specs = None
        self.reveals = None
        self.sprites = []
        self.people = []
        self.rev = []
        self.birds = []
        self.snow = None
        self.events = []
        self.rnd = random.Random(seed)
        tm = timing or {}
        self.words = tm.get("words") or []          # [(word, t_rel_to_shot_start)]
        self.offset = tm.get("offset", 0.0)         # this segment starts this many seconds into the shot
        self.dur = tm.get("dur", 4.0)               # whole shot length (s)
        self.live = timing is not None
        self.frame = tm.get("frame", "wide")       # wide / medium / close (camera distance)
        self.sc = OVERSCAN * {"wide": 1.0, "medium": 1.2, "close": 1.45}.get(self.frame, 1.0)
        self.enter = tm.get("enter", True)          # False: same people as the shot before -> no pop-in
        self.emph = []                              # (t, x, y) camera punch-ins when a key word is spoken

    # ---------- base picture ----------
    def get(self, blink=False, mouth=0, bob=0, sway=0):
        key = (blink, mouth, bob, sway)
        if key not in self.cache:
            if len(self.cache) > 40:
                self.cache.pop(next(iter(self.cache)))
            first = self.specs is None
            specs, revs = [], []
            img, f, z = S.render(self.shot, self.W, self.H, K=2, blink=blink, mouth=0.8 if mouth else 0.0,
                                 bob=bob * self.H * .004, out_scale=self.sc, ai_image=self.ai, sprites=specs,
                                 reveals=revs if self.live else None, sway=sway * 6.0)
            self.focus, self.zoom_hint = f, z
            self.cache[key] = img
            if first:
                self.specs, self.reveals = specs, revs
                self._prepare()
        return self.cache[key]

    def _appear(self, kw, order, default_gap=.45, first=.2):
        if not self.live:
            return -1.0 + 0.1 * order          # old behaviour: already there / quick pops
        lim = max(.2, self.dur * .6)
        t = match_time(kw, self.words)
        if t is None:
            t = min(lim, first + default_gap * order)
        return max(0.0, min(t - 0.12, self.dur - .4))

    def _prepare(self):
        sc = self.sc
        W, H = self.W, self.H
        props_unmatched = 0
        for i, sp in enumerate(self.specs):
            kind = sp.get("kind", "prop")
            try:
                if kind == "person":
                    enter = self.live and self.enter
                    t0 = (min(.25 * sp.get("order", 0), self.dur * .3) if enter else -1.0)
                    self.people.append(dict(sp=sp, cache={}, t0=t0, ph=self.rnd.uniform(0, 6.28),
                                            walk=D.norm_pose(sp["kw"].get("pose")) in ("walk", "run")))
                    if self.live and sp.get("name"):
                        mt = match_time(prop_words(sp["name"]), self.words)
                        if mt is not None and mt > .3:     # the thing in his hand is mentioned: zoom to it
                            self.emph.append((mt - .1, sp["x"] / W, (sp["feet"] - sp["H"] * .75) / H))
                    continue
                if kind == "overlay":
                    im, x, y = self._overlay_image(sp, sc)
                    if im is None:
                        continue
                    what = sp["what"]
                    if what == "mark":
                        t0 = (self.dur * .5 if self.live else -1)
                        t0 = self._appear(sp.get("kw"), 0) if match_time(sp.get("kw"), self.words) is not None else t0
                        anim = "stamp"
                    elif what == "caption":
                        t0, anim = (0.05 if self.live else -1), "wipe"
                    elif what == "label":
                        t0, anim = self._appear(sp.get("kw"), 1, first=.6), "wipe"
                    else:
                        t0, anim = self._appear(sp.get("kw"), 0, first=.25), "pop"
                    self.sprites.append(dict(img=im, alt=None, x=x, y=y, anim=anim, ph=0, t0=t0, kind=what))
                    continue
                im = _sprite_image(sp, H, sc)
            except Exception:
                continue
            alt = None
            if sp["anim"] == "flicker":
                w, h = im.size
                alt = Image.new("RGBA", im.size, (0, 0, 0, 0))
                tall = im.resize((w, int(h * 1.07)), Image.BILINEAR)
                alt.paste(tall, (0, h - tall.size[1]), tall)
            name = sp.get("name", "")
            if self.live:
                mt = match_time(prop_words(name), self.words)
                if mt is None:
                    t0 = min(max(.2, self.dur * .6), .35 + .4 * props_unmatched)
                    props_unmatched += 1
                else:
                    t0 = min(max(0.0, mt - .12), max(.3, self.dur * .55))
                    if sp["anim"] not in ("drift",) and t0 > .3:
                        self.emph.append((t0, sp["x"] / W, sp["y"] / H))
            else:
                t0 = (3 + 5 * i) / FPS
            self.sprites.append(dict(img=im, alt=alt, x=sp["x"] * sc, y=sp["y"] * sc, anim=sp["anim"],
                                     ph=self.rnd.uniform(0, 6.28), t0=t0, kind="prop"))
        # items that appear one by one (lists, timelines, diagrams, compare, big text)
        if self.live and self.reveals:
            n = len(self.reveals)
            for r in sorted(self.reveals, key=lambda r: r["order"]):
                k = r["order"]
                if k == 0:
                    t0 = 0.0
                else:
                    t0 = match_time(r["kw"], self.words)
                    if t0 is None:
                        t0 = (self.dur * .75) * k / max(1, n)
                    t0 = max(0.0, t0 - .15)
                x0, y0, x1, y1 = (v * sc for v in r["box"])
                self.rev.append(dict(box=(int(x0), int(y0), int(x1), int(y1)), t0=t0))
            # keep them in time order
            last = 0.0
            for r in self.rev:
                r["t0"] = max(r["t0"], last)
                last = r["t0"]
        t = S.norm_type(self.shot.get("type"))
        bg = D.norm_bg(self.shot.get("bg"))
        if t in ("draw", "crowd") and bg in OUTDOOR and self.shot.get("birds", True) and (self.ai is None or self.shot.get("_aibg")):
            n = self.rnd.choice((1, 2, 2, 3))
            imgs = _bird_imgs(H * .026 * sc)
            for k in range(n):
                self.birds.append(dict(imgs=imgs, x0=self.rnd.uniform(-.05, .55) * W * sc,
                                       y0=self.rnd.uniform(.08, .26) * H * sc,
                                       v=self.rnd.uniform(.05, .09) * W * sc, ph=self.rnd.uniform(0, 6.28),
                                       flap=self.rnd.randint(3, 5)))
        if bg == "snow" and self.ai is None and t in ("draw", "crowd"):
            self.snow = [(self.rnd.uniform(0, 1), self.rnd.uniform(0, 1), self.rnd.uniform(2, 5), self.rnd.uniform(.04, .09))
                         for _ in range(70)]
        # sound pops for things that arrive with a word
        for sp in self.sprites:
            if sp["kind"] in ("prop", "mark", "stamp") and sp["t0"] >= self.offset and sp["t0"] > .25:
                self.events.append((sp["t0"] - self.offset, "pop"))

    def _overlay_image(self, sp, sc):
        W, H, K = self.W, self.H, 2
        im = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
        pen = D.Pen(im, K, seed=11)
        S.draw_overlay(pen, sp["what"], sp["args"], W, H)
        bb = im.getbbox()
        if not bb:
            return None, 0, 0
        pad = 6
        bb = (max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.size[0], bb[2] + pad), min(im.size[1], bb[3] + pad))
        crop = im.crop(bb)
        f = sc / K
        crop = crop.resize((max(2, int(crop.size[0] * f)), max(2, int(crop.size[1] * f))), Image.LANCZOS)
        return crop, (bb[0] + bb[2]) / 2 * f, (bb[1] + bb[3]) / 2 * f

    def _person_img(self, P, blink, sway_q, step_q):
        key = (blink, sway_q, step_q)
        if key not in P["cache"]:
            if len(P["cache"]) > 30:
                P["cache"].pop(next(iter(P["cache"])))
            sp = P["sp"]
            K, sc = 2, self.sc
            ph = sp["H"]
            bw, bh = ph * 2.4, ph * 1.55
            im = Image.new("RGBA", (int(bw * K), int(bh * K)), (0, 0, 0, 0))
            pen = D.Pen(im, K, seed=5 + sp.get("order", 0))
            D.draw_person(pen, bw / 2, bh * .9, ph, blink=blink, sway=sway_q * 3.0,
                          step=(None if step_q is None else step_q / 2.0), shadow=False, **sp["kw"])
            f = sc / K
            im = im.resize((max(2, int(im.size[0] * f)), max(2, int(im.size[1] * f))), Image.LANCZOS)
            P["cache"][key] = (im, bw / 2 * sc, bh * .9 * sc)
        return P["cache"][key]

    def animated(self):
        return bool(self.sprites or self.birds or self.snow or self.people or self.rev)

    def compose(self, base, i):
        if not self.animated():
            return base
        t = self.offset + i / FPS
        img = base.copy()
        W, H = img.size
        # items still hidden (lists, timelines...) are covered with the page colour
        if self.rev:
            d = ImageDraw.Draw(img)
            for r in self.rev:
                k = (t - r["t0"]) * FPS
                if k >= 7:
                    continue
                x0, y0, x1, y1 = r["box"]
                if k <= 0:
                    d.rectangle([x0, y0, x1, y1], fill=(255, 255, 255))
                else:   # quick wipe from left to right
                    xs = x0 + (x1 - x0) * ease(k / 7)
                    d.rectangle([int(xs), y0, x1, y1], fill=(255, 255, 255))
        for b in self.birds:
            im = b["imgs"][(i // b["flap"]) % 2]
            x = int(b["x0"] + b["v"] * t)
            if x > W + 50:
                continue
            y = int(b["y0"] + math.sin(t * 1.7 + b["ph"]) * H * .012)
            img.paste(im, (x, y), im)
        # people
        for P in self.people:
            k = (t - P["t0"]) * FPS
            if k < 0:
                continue
            sp = P["sp"]
            blink = (int((t + P["ph"]) * 10) % 37) in (0, 1)
            sway_q = int(round(math.sin(t * 2.6 + P["ph"]) * 2))
            step_q = None
            x = sp["x"] * self.sc
            if P["walk"]:
                step_q = int(round(math.sin(t * 9.0 + P["ph"]) * 2))
                prog = ease(min(1.0, t / max(.6, self.dur * .7)))
                dirn = -1 if sp["kw"].get("flip") else 1
                x = x - dirn * (1 - prog) * W * .28
            pim, ax, ay = self._person_img(P, blink, sway_q, step_q)
            bob = -abs(math.sin(t * 9.0)) * H * .006 if P["walk"] else 0
            if k < len(POP_P):
                z = POP_P[int(k)]
                pim = pim.resize((max(2, int(pim.size[0] * z)), max(2, int(pim.size[1] * z))), Image.BILINEAR)
                ax, ay = ax * z, ay * z
            img.paste(pim, (int(x - ax), int(sp["feet"] * self.sc - ay + bob)), pim)
        # props, labels, marks
        for sp in self.sprites:
            im = sp["img"]
            dx = dy = 0.0
            a = sp["anim"]
            k = (t - sp["t0"]) * FPS
            if a in ("pop", "float", "idle", "drift", "stamp", "wipe", "grow") and k < 0:
                continue
            if a == "float":
                dy = math.sin(t * 2.1 + sp["ph"]) * H * .009
            elif a == "drift":
                dx = math.sin(t * .5 + sp["ph"]) * W * .012
                dy = math.sin(t * 1.1 + sp["ph"]) * H * .004
            elif a == "idle":
                dy = -abs(math.sin(t * 2.6 + sp["ph"])) * H * .006
            elif a == "pop" and sp["kind"] == "prop":
                dy = math.sin(t * 1.8 + sp["ph"]) * H * .005
            elif a == "flicker" and sp["alt"] is not None and (i // 3) % 2:
                im = sp["alt"]
            if a == "grow":
                if k < 0:
                    continue
                g = ease(min(1.0, k / 14))
                if g < 1:
                    h2 = max(2, int(im.size[1] * g))
                    w2 = max(2, int(im.size[0] * (.6 + .4 * g)))
                    gi = im.resize((w2, h2), Image.BILINEAR)
                    x = int(sp["x"] - w2 / 2)
                    y = int(sp["y"] + im.size[1] / 2 - h2)
                    img.paste(gi, (x, y), gi)
                    continue
                dx = math.sin(t * 1.6 + sp["ph"]) * W * .002
            if a in ("pop", "float", "idle", "drift") and k < len(POP):
                z = POP[int(k)]
                im = im.resize((max(2, int(im.size[0] * z)), max(2, int(im.size[1] * z))), Image.BILINEAR)
            elif a == "stamp" and k < len(STAMP):
                z = STAMP[int(k)]
                im = im.resize((max(2, int(im.size[0] * z)), max(2, int(im.size[1] * z))), Image.BILINEAR)
            elif a == "wipe" and k < 9:
                w = max(1, int(im.size[0] * ease(k / 9)))
                im = im.crop((0, 0, w, im.size[1]))
                x = int(sp["x"] - sp["img"].size[0] / 2)
                y = int(sp["y"] - im.size[1] / 2)
                img.paste(im, (x, y), im)
                continue
            x = int(sp["x"] + dx - im.size[0] / 2)
            y = int(sp["y"] + dy - im.size[1] / 2)
            img.paste(im, (x, y), im)
        if self.snow:
            d = ImageDraw.Draw(img)
            for (fx, fy, r, sp_) in self.snow:
                x = (fx * W + math.sin(t * 1.3 + fy * 9) * 12) % W
                y = ((fy + sp_ * t) % 1.0) * H
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255))
        return img


def frame_states(shot, n, mouth_env, seed, t0=0.0):
    """Per-frame (blink, mouth, bob, sway). sway = -2..2 arm swing steps for the talking narrator."""
    anim, talk = animate_flags(shot)
    rnd = random.Random(seed)
    out = []
    next_blink = rnd.randint(int(FPS * .8), int(FPS * 2.5))
    talk_phase = 0
    for i in range(n):
        if not anim:
            out.append((False, 0, 0, 0))
            continue
        blink = next_blink <= i < next_blink + 3
        if i >= next_blink + 3:
            next_blink = i + rnd.randint(int(FPS * 2.2), int(FPS * 4.5))
        bob = 1 if math.sin(i / FPS * math.pi * 0.9 + seed) > 0.2 else 0
        m = 0
        if talk and mouth_env is not None and i < len(mouth_env) and mouth_env[i] > 0.25:
            talk_phase += 1
            m = 1 if (talk_phase // 3) % 2 == 0 else 0
        else:
            talk_phase = 0
        sw = 0
        if talk:
            tt = t0 + i / FPS
            sw = int(round(math.sin(tt * 3.1 + seed) * 1.6 + math.sin(tt * 1.3) * .6))
            sw = max(-2, min(2, sw))
        out.append((blink, m, bob, sw))
    return out


def camera(i, n, style, focus, zh, pop, frame="wide"):
    """Return view scale v (>=1) and center (fx, fy) in 0..1 for frame i."""
    t = i / max(1, n - 1)
    if frame in ("medium", "close"):
        base = 1.2 if frame == "medium" else 1.45
        v = base + .035 * ease(t) * (1 if i % 2 == 0 or True else -1)
        fx, fy = focus
        fy = fy - (.1 if frame == "close" else .04)
        return v, 0.5 + (fx - 0.5) * .9, 0.5 + (fy - 0.5) * .9
    if style == "in":
        v = 1.0 + 0.055 * ease(t) * zh
    elif style == "out":
        v = 1.06 * zh - 0.055 * ease(t)
    elif style == "pan":
        v = 1.07
    else:
        v = 1.0 + 0.03 * t
    if zh > 1.05 and style != "out":
        v = 1.0 + (min(zh, 2.6) - 1.0) * 0.18 * ease(t * 1.3) + 0.02
    if pop and i < 6:
        v *= (1.07, 1.045, 1.025, 1.012, 1.005, 1.0)[i]
    fx, fy = focus
    if style == "pan":
        fx = 0.47 + 0.06 * t
    # blend centre: start at image centre, drift towards focus
    cx = 0.5 + (fx - 0.5) * min(1.0, (v - 1.0) * 6)
    cy = 0.5 + (fy - 0.5) * min(1.0, (v - 1.0) * 6)
    return max(1.0, v), cx, cy


def render_segment(task):
    """Worker: render one shot to an mp4 segment. task is a dict."""
    out = task["out"]
    if os.path.exists(out) and os.path.getsize(out) > 1000 and task.get("reuse"):
        return task["idx"], out
    stopf = task.get("stopfile")
    W, H = task["W"], task["H"]
    n = task["frames"]
    tm = task.get("timing")
    src = ShotSource(task["shot"], W, H, task.get("ai_path"), seed=task["seed"], timing=tm)
    states = frame_states(task["shot"], n, task.get("env"), task["seed"], t0=(tm or {}).get("offset", 0.0))
    if tm is not None and S.norm_type(task["shot"].get("type")) in ("draw",):
        states = [(False, 0, 0, 0)] * n      # people are animated layers; the background stays still
    first = src.get(False, 0, 0, 0)
    trans = task.get("transition")
    style = task.get("cam", "in")
    pop = task.get("pop", False)
    ow, oh = W, H
    cmd = [ffmpeg_bin(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", task.get("preset", "veryfast"), "-crf", str(task.get("crf", 20)),
           "-pix_fmt", "yuv420p", "-threads", "2", "-g", "60", out + ".tmp.mp4"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(n):
            if stopf and i % 30 == 0 and os.path.exists(stopf):
                raise KeyboardInterrupt("stopped")
            img = src.compose(src.get(*states[i]), i)
            IW, IH = img.size
            v, cx, cy = camera(i, n, style, src.focus, src.zoom_hint, pop, src.frame)
            if src.emph and src.frame == "wide":
                tt = src.offset + i / FPS
                for (te, ex, ey) in src.emph:
                    d = tt - te
                    if 0 <= d < 1.6:
                        b = ease(d / .22) if d < .22 else max(0.0, 1 - (d - .22) / 1.38) ** 2
                        v *= 1 + .085 * b
                        cx += (ex - cx) * .35 * b
                        cy += (ey - cy) * .25 * b
            cw, ch = IW / v, IH / v
            box = _clamp_box(cx * IW, cy * IH, cw, ch, IW, IH)
            fr = img.crop(tuple(int(round(c)) for c in box)).resize((ow, oh), Image.BILINEAR)
            if trans and i < 8:      # new chapter: the page slides in from the right
                k = ease((i + 1) / 8)
                sh_ = int(ow * (1 - k))
                if sh_ > 0:
                    can = Image.new("RGB", (ow, oh), (255, 255, 255))
                    can.paste(fr, (sh_, 0))
                    fr = can
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        err = p.stderr.read()
        p.wait()
        if p.returncode != 0:
            raise RuntimeError("ffmpeg segment error: " + err.decode(errors="ignore")[-400:])
        os.replace(out + ".tmp.mp4", out)
        try:
            with open(out + ".ev.json", "w") as fh:
                json.dump(src.events, fh)
        except Exception:
            pass
    except BaseException:
        try:
            p.stdin.close()
        except Exception:
            pass
        p.kill()
        p.wait()
        raise
    return task["idx"], out


def segment_events(out):
    try:
        with open(out + ".ev.json") as fh:
            return [tuple(e) for e in json.load(fh)]
    except Exception:
        return []


def run_pool(tasks, progress=None, procs=None):
    procs = procs or max(1, min(os.cpu_count() or 2, 8))
    done = 0
    results = {}
    if procs == 1:
        for t in tasks:
            i, o = render_segment(t)
            results[i] = o
            done += 1
            if progress:
                progress(done / len(tasks))
        return results
    with Pool(procs) as pool:
        for i, o in pool.imap_unordered(render_segment, tasks, chunksize=1):
            results[i] = o
            done += 1
            if progress:
                progress(done / len(tasks))
    return results


def concat(segments, audio_wav, out_mp4, workdir):
    lst = os.path.join(workdir, "segments.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for s in segments:
            f.write("file '" + os.path.abspath(s).replace("\\", "/").replace("'", "'\\''") + "'\n")
    tmp = out_mp4 + ".tmp.mp4"
    cmd = [ffmpeg_bin(), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio_wav,
           "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
           "-shortest", "-movflags", "+faststart", tmp]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("Video jodne mein masla: " + r.stderr.decode(errors="ignore")[-500:])
    os.replace(tmp, out_mp4)


def mouth_envelope(audio24, start, frames):
    sr = 24000
    env = np.zeros(frames, np.float32)
    hop = sr // FPS
    for i in range(frames):
        a = int((start + i / FPS) * sr)
        seg = audio24[a:a + hop]
        if len(seg):
            env[i] = float(np.sqrt(np.mean(seg ** 2)))
    mx = np.percentile(env, 95) if frames else 1
    return (env / (mx + 1e-6)).clip(0, 1)


# =====================================================================
#  VERTICAL (Shorts) frames
# =====================================================================
VW, VH = 1080, 1920
PANEL_Y, PANEL_H = 215, 960
CAP_Y = 1290


def _cap_font(size):
    return D.font("bangers", size)


def caption_groups(words, max_words=4, max_chars=22):
    """words: list of dict(w,s,e). Groups of 3-4 words."""
    groups, cur = [], []
    for w in words:
        cur.append(w)
        txt = " ".join(x["w"] for x in cur)
        if len(cur) >= max_words or len(txt) >= max_chars or w["w"][-1:] in ".!?,;:":
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def caption_image(words, active, width=VW - 120):
    txts = [w["w"].upper().strip("\"") for w in words]
    size = 108
    f = _cap_font(size)
    while size > 50:
        f = _cap_font(size)
        tw = sum(f.getlength(t + " ") for t in txts)
        if tw <= width:
            break
        size -= 6
    sp = f.getlength(" ")
    lines, line, lw = [], [], 0
    for i, t in enumerate(txts):
        l = f.getlength(t)
        if line and lw + l > width:
            lines.append(line)
            line, lw = [], 0
        line.append((i, t, l))
        lw += l + sp
    if line:
        lines.append(line)
    hgt = int(len(lines) * size * 1.05 + 40)
    img = Image.new("RGBA", (VW, hgt), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = 20
    for line in lines:
        tot = sum(l for _, _, l in line) + sp * (len(line) - 1)
        x = (VW - tot) / 2
        for i, t, l in line:
            col = D.YELLOW if i == active else (255, 255, 255)
            d.text((x, y), t, font=f, fill=col, stroke_width=9, stroke_fill=D.INK)
            x += l + sp
        y += size * 1.05
    return img


class VerticalSource:
    def __init__(self, shot, ai_path=None):
        self.shot = shot
        t = S.norm_type(shot.get("type"))
        self.native = t != "map"
        if self.native:
            self.src = ShotSource(shot, VW, PANEL_H, ai_path, seed=len(str(shot)))
        else:
            self.src = ShotSource(shot, 1920, 1080, ai_path, seed=len(str(shot)))

    def frame(self, state, i, n, pop):
        img = self.src.compose(self.src.get(*state), i)
        IW, IH = img.size
        if self.native:
            v, cx, cy = camera(i, n, "in", (.5, .5), 1.0, pop)
            cw, ch = IW / v, IH / v
        else:
            v, cx, cy = camera(i, n, "in", self.src.focus, self.src.zoom_hint, pop)
            ch = IH / v
            cw = ch * VW / PANEL_H
            cx = self.src.focus[0] if S.norm_type(self.shot.get("type")) != "map" else cx
        box = _clamp_box(cx * IW, cy * IH, cw, ch, IW, IH)
        return img.crop(tuple(int(round(c)) for c in box)).resize((VW, PANEL_H), Image.BILINEAR)


def render_vertical_task(task):
    """Worker: one vertical shot segment with captions."""
    out = task["out"]
    stopf = task.get("stopfile")
    n = task["frames"]
    vs = VerticalSource(task["shot"], task.get("ai_path"))
    states = frame_states(task["shot"], n, task.get("env"), task["seed"])
    base = Image.new("RGB", (VW, VH), (255, 255, 255))
    bd = ImageDraw.Draw(base)
    if task.get("brand"):
        bd.text((VW / 2, 120), task["brand"], font=D.font("oswald", 44, "Medium"), fill=(150, 150, 150), anchor="mm")
    groups = task.get("groups") or []
    t0 = task["t0"]
    capcache = {}
    footer = task.get("footer")
    footer_from = task.get("footer_from", 1e9)
    ff = D.font("hand", 54)
    cmd = [ffmpeg_bin(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{VW}x{VH}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "2", "-g", "60",
           out + ".tmp.mp4"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(n):
            if stopf and i % 30 == 0 and os.path.exists(stopf):
                raise KeyboardInterrupt("stopped")
            t = t0 + i / FPS
            fr = base.copy()
            fr.paste(vs.frame(states[i], i, n, task.get("pop")), (0, PANEL_Y))
            # caption
            gi, wi = None, None
            for k, g in enumerate(groups):
                if g[0]["s"] - 0.05 <= t <= g[-1]["e"] + 0.25:
                    gi = k
                    for j, w in enumerate(g):
                        if w["s"] - 0.05 <= t:
                            wi = j
            if gi is not None and not task.get("no_caps"):
                key = (gi, wi)
                if key not in capcache:
                    capcache[key] = caption_image(groups[gi], wi)
                ci = capcache[key]
                fr.paste(ci, (0, CAP_Y - ci.size[1] // 2), ci)
            if footer and t >= footer_from:
                d = ImageDraw.Draw(fr)
                d.rounded_rectangle([VW / 2 - 330, 1420, VW / 2 + 330, 1505], 40, fill=D.YELLOW, outline=D.INK, width=5)
                d.text((VW / 2, 1462), footer, font=ff, fill=D.INK, anchor="mm")
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        err = p.stderr.read()
        p.wait()
        if p.returncode != 0:
            raise RuntimeError("ffmpeg error: " + err.decode(errors="ignore")[-400:])
        os.replace(out + ".tmp.mp4", out)
    except BaseException:
        try:
            p.stdin.close()
        except Exception:
            pass
        p.kill()
        p.wait()
        raise
    return task["idx"], out


def run_vertical_pool(tasks, progress=None):
    procs = max(1, min(os.cpu_count() or 2, 8))
    res, done = {}, 0
    with Pool(procs) as pool:
        for i, o in pool.imap_unordered(render_vertical_task, tasks, chunksize=1):
            res[i] = o
            done += 1
            if progress:
                progress(done / len(tasks))
    return res
