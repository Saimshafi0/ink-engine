"""Renders one Studio shot to an mp4 segment.

Stage = 1920 x 1080 logical units. Layers: back (set far + mid), actors + items, near (foreground, parallax).
The camera is computed from the boxes of everything important (characters, text, props) so nothing is ever cut:
it may push / pull / pan / close in, but the protected box always stays inside the frame.
"""
import os, math, json, random, subprocess
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
from . import svg as V
from . import chars as CH
from . import sets as ST
from . import props as P
from . import genart as GA
from . import props_more as PM
from .. import render as R
from .. import fx as FX
from .. import draw as D

FPS = 30
SW, SH = 1920.0, 1080.0
VB = ST.VB                       # layer view box (with margins)
CHAR_H = 520.0                   # adult height on stage (feet to top of head), stage units
VWF = 1.0                        # view width factor: 1 for 16:9, ~0.316 for a 9:16 short (set per shot)
LOCAL_H = 365.0                  # adult height in chars.py local units


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _word_t(kw, words, default=None):
    if not kw:
        return default
    t = R.match_time(R.prop_words(str(kw)), words)
    return default if t is None else t


# ------------------------------------------------------------------ helpers
class Actor:
    def __init__(self, spec, look, scale, x, gy, speaker, words, dur, idx):
        self.spec, self.look, self.idx = spec, look, idx
        self.s = scale                               # stage units per local unit
        self.x, self.gy = x, gy
        self.speaker = speaker
        self.pose = D.norm_pose(spec.get("pose", "stand"))
        self.face = D.norm_face(spec.get("face", "neutral"))
        self.flip = bool(spec.get("flip", False))
        self.hold = spec.get("hold")
        act = str(spec.get("do") or spec.get("move") or spec.get("action") or "").lower()
        self.act = act
        self.t_act = _word_t(spec.get("at"), words, None)
        if self.t_act is None:
            self.t_act = .1 if act.startswith(("enter", "walk_to", "walk")) else dur * .45
        self.t_react = _word_t(spec.get("at"), words, dur * .45) if (spec.get("react") or spec.get("react_pose")) else None
        self.react = spec.get("react")
        self.react_pose = spec.get("react_pose")
        self.ph = random.Random(idx * 13 + 5).uniform(0, 6.28)
        self.gest = random.Random(idx * 7 + len(str(spec.get("who")))).choice([
            ["explain", "stand", "explain", "present"], ["explain", "shrug", "explain", "stand"],
            ["present", "explain", "point", "explain"], ["explain", "stand", "think", "explain"],
            ["explain", "present", "stand", "explain", "shrug"]])
        if self.hold:
            self.gest = ["explain", "stand"]
        self.target_x = None
        if act.startswith("walk_to"):
            try:
                self.target_x = float(act.split(":", 1)[1]) * SW
            except Exception:
                self.target_x = SW * .5
        self.cache = {}
        a = CH.anchors(look, self.pose, self.flip)
        self.top_local, self.head_local, self.r_local = a["top"], a["head"], a["r"]

    def box(self):
        """Stage box (x0, y0, x1, y1) of the whole character (where it ends up)."""
        x = self.target_x if self.target_x is not None else self.x
        if getattr(self, "car_w", None):
            cw = self.car_w
            return (x - cw / 2, self.gy - cw * 420 / 800 + 30 * self.s, x + cw / 2, self.gy + 30 * self.s)
        h = (420 - self.top_local) * self.s
        w = 260 * self.s
        y1 = self.gy + 15
        if getattr(self, "cut_y", None):                 # behind a desk: the hidden legs are not framed
            y1 = min(y1, self.cut_y + 60)
        return (x - w / 2, self.gy - h - 10, x + w / 2, y1)

    def head_box(self, tight=False):
        x = self.target_x if self.target_x is not None else self.x
        hx = x + (self.head_local[0] - 150) * self.s
        hy = self.gy - (420 - self.head_local[1]) * self.s
        r = self.r_local * self.s
        b = [hx - r * 1.5, hy - r * 1.6, hx + r * 1.5, hy + r * 3.3]
        if tight:                                   # phone close-up: the face rules, a waving hand may leave the frame
            return (hx - r * 1.9, hy - r * 1.7, hx + r * 1.9, hy + r * 3.0)
        poses = [self.pose] + ([D.norm_pose(self.react_pose)] if self.react_pose else [])
        for pz in poses:
            for k_, (lx_, ly_) in CH.anchors(self.look, pz, self.flip)["hands"].items():
                sx_, sy_ = x + (lx_ - 150) * self.s, self.gy - (420 - ly_) * self.s
                if sy_ < hy + r * 2.5:                       # a raised / gesturing hand: keep it in the frame
                    b = [min(b[0], sx_ - r * .5), min(b[1], sy_ - r * .5), max(b[2], sx_ + r * .5), max(b[3], b[3])]
        return tuple(b)

    def state(self, t, mouth):
        pose, face = self.pose, self.face
        if self.t_react is not None and t >= self.t_react:
            pose = D.norm_pose(self.react_pose) if self.react_pose else pose
            face = D.norm_face(self.react) if self.react else face
        if self.act == "sit" and t >= self.t_act:
            pose = "sit"
        x = self.x
        step = 0
        walking = False
        a = self.act
        if a in ("enter_left", "enter_right"):
            k = ease(t / .7)
            x = self.x + (1 - k) * SW * .65 * (-1 if a == "enter_left" else 1)
            walking = k < 1
        elif a in ("exit_left", "exit_right") and t >= self.t_act:
            k = min(1.0, (t - self.t_act) / .9)
            x = self.x + k * k * SW * .75 * (-1 if a == "exit_left" else 1)
            walking = True
        elif self.target_x is not None:
            k = ease((t - self.t_act) / 1.2) if t >= self.t_act else 0
            x = self.x + (self.target_x - self.x) * k
            walking = 0 < k < 1
        flip = self.flip
        if walking:
            pose = "walk" if pose not in ("run",) else pose
            step = (0, .5, 1, .5)[int(t * 9) % 4]          # 4-phase stride: legs swing through
            going_left = (a in ("enter_right", "exit_left")) or (self.target_x is not None and self.target_x < self.x)
            flip = going_left
        if a == "turn" and t >= self.t_act:
            flip = not self.flip
        sway = 0
        blend = None
        if self.t_react is not None and self.react_pose and 0 <= t - self.t_react < .3:     # react: ease into the new pose
            k = round(min(1.0, (t - self.t_react) / .3) * 4) / 4
            blend = (self.pose, round(1 - k, 2)) if k < 1 else None
        elif not walking and mouth > .05 and pose in ("stand", "explain", "present", "point", "hold", "shrug", "think"):
            # talking hands: a natural gesture cycle with smooth moves between gestures (not snapping)
            seq = self.gest
            T = 1.5
            u = (t + self.ph) / T
            i = int(u) % len(seq)
            a_, b_ = seq[i], seq[(i + 1) % len(seq)]
            f = u - int(u)
            if pose in ("stand", "explain"):
                pose = a_
                if f > .72 and a_ != b_:
                    k = (f - .72) / .28
                    k = k * k * (3 - 2 * k)
                    blend = (b_, round(k * 4) / 4)
            sway = round(math.sin(t * 4.2 + self.ph) * 2) * 3
        elif not walking and pose in ("stand", "hips", "crossed", "think"):
            sway = round(math.sin(t * 1.3 + self.ph) * 1) * 2                      # idle: tiny breathing movement
        blink = (int((t + self.ph) * 10) % 41) in (0, 1)
        return dict(pose=pose, face=face, flip=flip, step=step, sway=sway, blink=blink, blend=blend), x, walking

    def sprite(self, st, mouth, look_dir, px_per_unit):
        px_per_unit = self.peak
        mq = 0 if mouth < .12 else (1 if mouth < .45 else 2)
        key = (st["pose"], st["face"], st["flip"], st["step"], st["sway"], st["blink"], mq, look_dir, st.get("blend"))
        im = self.cache.get(key)
        if im is None:
            if len(self.cache) > 220:
                self.cache.pop(next(iter(self.cache)))
            state = dict(st, mouth=(0, .35, .85)[mq], look=look_dir)
            svg = CH.character_svg(self.look, state, uid=f"a{self.idx}", pad=40)
            w = int(380 * self.s * px_per_unit)
            im = V.render(svg, max(8, w))
            self.cache[key] = im
        return im


class Item:
    def __init__(self, spec, words, dur, order, actors, idx):
        self.spec = spec
        self.kind = str(spec.get("kind") or ("prop" if spec.get("name") else "label")).lower()
        self.order = order
        if self.kind == "big" and not spec.get("at"):
            t = .2                                   # a headline is there from the start
        else:
            t = _word_t(spec.get("at") or (spec.get("name") if self.kind == "prop" else None) or spec.get("text"), words, None)
        if t is None:
            t = min(.35 + .45 * order, max(.3, dur * .55))
        self.t0 = max(0.0, t - .1)
        self.anim = str(spec.get("anim") or ("pop" if self.kind not in ("chart", "document", "doc", "list") else "draw")).lower()
        if self.kind == "prop" and not spec.get("anim") and PM.walks(spec.get("name")):
            self.anim = "walk_right"                 # animals walk in by default
        if self.anim in ("walk", "gallop", "run", "enter_left", "enter"):
            self.anim = "walk_right"
        elif self.anim in ("enter_right",):
            self.anim = "walk_left"
        self.idx = idx
        # placement (stage units, centre)
        self.w = self.h = 0.0
        def num(v, d):
            try:
                return float(v)
            except Exception:
                return d
        self.cx, self.cy = SW * num(spec.get("x"), .7), SH * num(spec.get("y"), .45)
        on = spec.get("on")
        self.on = on
        self.size = float(spec.get("size", 0) or 0)
        self.reveal = self.kind in ("chart", "document", "doc", "list", "letter")
        self.cache = {}

    def place(self, actors, sizes):
        """Decide size/position; tags & labels sit next to the character they belong to."""
        k = self.kind
        if k == "prop":
            s = (self.size or .16) * SH
            self.w = self.h = s
        else:
            bw, bh = sizes
            target_w = {"tag": .2, "label": .16, "note": .24, "stamp": .22, "speech": .28, "thought": .28, "newspaper": .42,
                        "document": .42, "doc": .42, "check": .42, "chart": .6, "list": .46, "calendar": .13, "ticker": .5,
                        "price": .17, "number": .17, "big": .36}.get(k, .22) * SW
            if self.size:
                target_w = self.size * SW
            if self.spec.get("_vert"):
                small = k in ("tag", "label", "price", "number", "stamp", "calendar", "ticker", "note", "speech", "thought", "big")
                target_w = min(target_w * .75, SW * VWF * .55) if small else min(target_w * 1.25, SW * VWF * .9)
            sc = target_w / max(1.0, bw)
            self.w, self.h = bw * sc, bh * sc
        a = actors.get(self.on) if isinstance(self.on, str) else None
        if a is not None:
            hb = a.head_box()
            hx = (hb[0] + hb[2]) / 2
            if k in ("speech", "thought"):
                self.cx = (hb[2] + self.w * .45) if a.x < SW * .6 else (hb[0] - self.w * .45)
                self.cy = hb[1] - self.h * .1
            elif k in ("tag", "label", "price", "number", "big", "stamp"):
                self.cx, self.cy = hx, hb[1] - self.h * .55          # right above the head: never covers anyone
                if self.cy - self.h / 2 < 20:
                    self.cx = (hb[2] + self.w * .55) if a.x < SW * .55 else (hb[0] - self.w * .55)
                    self.cy = (hb[1] + hb[3]) / 2
            else:
                self.cx = (hb[2] + self.w * .55) if a.x < SW * .55 else (hb[0] - self.w * .55)
                self.cy = (hb[1] + hb[3]) / 2
        elif isinstance(self.on, dict):
            self.cx, self.cy = SW * float(self.on.get("x", .5)), SH * float(self.on.get("y", .4))
        # keep inside the stage (for a 9:16 short: inside the tall centre window, stacked above the people)
        if self.spec.get("_vert") and a is None and k not in ("speech", "thought"):
            self.cx = SW / 2 + (self.cx - SW / 2) * .25
            if k == "prop" and PM.walks(self.spec.get("name")):   # animals walk on the ground, never fly over heads
                self.cy = ST.GY - self.h / 2 + self.h * .04
            elif actors and k not in ("calendar",):       # free text sits ABOVE the heads on a phone, never on a face
                top = min(b.head_box(tight=True)[1] for b in actors.values())
                if self.cy + self.h / 2 > top - 8:
                    self.cy = top - 8 - self.h / 2
        if self.spec.get("_vert"):
            half = SW * VWF / 2
            lo, hi = SW / 2 - half + self.w / 2 + 12, SW / 2 + half - self.w / 2 - 12
            self.cx = min(max(lo, self.cx), hi) if lo <= hi else SW / 2
        self.cx = min(SW - self.w / 2 - 30, max(self.w / 2 + 30, self.cx))
        self.cy = min(SH - self.h / 2 - 20, max(self.h / 2 + 20, self.cy))

    def box(self):
        return (self.cx - self.w / 2, self.cy - self.h / 2, self.cx + self.w / 2, self.cy + self.h / 2)

    def image(self, px_per_unit, p=1.0, key=None, frame=0):
        px_per_unit = self.peak
        q = 1.0 if not self.reveal else round(min(1.0, p) * 16) / 16
        ck = (q, frame)
        im = self.cache.get(ck)
        if im is None:
            W = max(8, int(self.w * px_per_unit))
            if self.kind == "prop":
                nm = self.spec.get("name", "box")
                if frame:
                    k_ = P.prop_key(nm)
                    if k_ and (k_ + "_b") in P.PROPS:
                        nm = k_ + "_b"
                im = GA.picture(nm, W, key)
                if im is None:
                    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
            else:
                sv, bw, bh = P.element_svg(self.kind, self.spec, q)
                im = V.render(sv, W)
            if len(self.cache) > 20:
                self.cache.pop(next(iter(self.cache)))
            self.cache[ck] = im
        return im


# ------------------------------------------------------------------ camera
def union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return (0, 0, SW, SH)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def fit_zoom(box, margin=.1, zmax=2.2):
    """Largest zoom (>=1) at which `box` (+margin) fits in a 16:9 frame."""
    bw = (box[2] - box[0]) * (1 + 2 * margin)
    bh = (box[3] - box[1]) * (1 + 2 * margin)
    z = min(SW * VWF / max(1.0, bw), SH / max(1.0, bh))
    return max(1.0, min(zmax, z))


def clamp_center(cx, cy, z, protect):
    """Keep the view inside the stage (+ layer margins) AND keep the protected box inside the view."""
    vw, vh = SW * VWF / z, SH / z
    mx, my = 120.0, 70.0
    cx = min(SW + mx - vw / 2, max(-mx + vw / 2, cx))
    cy = min(SH + my - vh / 2, max(-my + vh / 2, cy))
    if protect:
        x0, y0, x1, y1 = protect
        if x1 - x0 <= vw:
            cx = min(x0 + vw / 2, max(x1 - vw / 2, cx))
        else:
            cx = (x0 + x1) / 2
        if y1 - y0 <= vh:
            cy = min(y0 + vh / 2, max(y1 - vh / 2, cy))
        else:
            cy = (y0 + y1) / 2
    return cx, cy


def camera_path(cam, actors, items, dur, speaker, extra=()):
    """Returns f(t) -> (cx, cy, zoom) in stage units, never cutting the protected box."""
    cam = str(cam or "auto").lower()
    who = None
    if ":" in cam:
        cam, who = cam.split(":", 1)
    boxes_all = [a.box() for a in actors.values()] + [it.box() for it in items] + list(extra)
    base = union(boxes_all) if boxes_all else (0, 0, SW, SH)
    if cam in ("close", "closeup", "close_up", "face"):
        a = actors.get(who) or actors.get(speaker) or (next(iter(actors.values())) if actors else None)
        if a:
            hb = a.head_box(tight=VWF < .7)
            mine = [it.box() for it in items]          # nothing on screen is ever cut, even in a close-up
            base = union([hb] + mine)
    elif cam in ("two_shot", "medium", "auto", "follow", "push", "pull", "pan_left", "pan_right", "static", "whip", "crash", "tilt_up", "tilt_down"):
        pass
    elif cam in ("wide", "establishing", "full"):
        base = (0, 0, SW, SH)
    protect = base
    z_fit = fit_zoom(base, (.08 if cam in ("close", "closeup", "close_up", "face") else .1) * (.45 if VWF < .7 else 1), 3.6)
    if cam in ("wide", "establishing", "full"):
        z_fit = 1.0
    if VWF < .7:      # tall frame: fill it with the people, not the empty floor and ceiling
        z_fit = min(z_fit, (3.3 if VWF > .5 else 2.7) if cam in ("close", "closeup", "close_up", "face") else 2.0)
    else:
        z_fit = min(z_fit, 2.0 if cam in ("close", "closeup", "close_up", "face") else (1.8 if VWF < .9 else 1.45))
    cx0, cy0 = (base[0] + base[2]) / 2, (base[1] + base[3]) / 2
    if VWF < .7 and actors:
        # tall frame: keep the face in the upper part, so the captions (lower third) never sit on a face
        a = (actors.get(who) or actors.get(speaker)) if cam in ("close", "closeup", "close_up", "face") else None
        al = [a] if a else list(actors.values())
        hy = sum(b.gy - (420 - b.head_local[1]) * b.s for b in al) / len(al)      # real head centre
        want = hy + SH / z_fit * .1                                               # head at ~40% of the height
        if want > cy0:
            cy0 = want

    def at(t):
        k = ease(t / max(.5, dur))
        z = z_fit
        cx, cy = cx0, cy0
        if cam in ("push", "auto", "follow", "two_shot", "medium", "close", "closeup", "close_up", "face"):
            z = max(1.0, z_fit * (.94 + .08 * k))
        elif cam == "pull":
            z = max(1.0, z_fit * (1.06 - .1 * k))
        elif cam in ("pan_left", "pan_right"):
            z = max(1.08, z_fit)
            d = 1 if cam == "pan_right" else -1
            cx = cx0 + d * (k - .5) * (SW * VWF / z) * .12
        elif cam == "crash":
            z = max(1.0, z_fit * (.85 + .2 * ease(t / .2)))
        elif cam in ("tilt_up", "tilt_down"):
            z = max(1.1, z_fit)
            d = -1 if cam == "tilt_up" else 1
            cy = cy0 + d * (k - .5) * (SH / z) * .14
        elif cam == "static":
            z = z_fit
        # zoom never so far that the protected box would not fit
        z = min(z, fit_zoom(protect, .02, 3.6))
        cx, cy = clamp_center(cx, cy, z, protect)
        return cx, cy, z
    return at


# ------------------------------------------------------------------ 9:16 director (shorts / TikTok)
# Layouts made FOR a phone screen, never a 16:9 picture squeezed into it:
#   single : the person who talks fills the frame (podcast close-up, story close-up)
#   split  : two people stacked (top / bottom) like a real podcast clip; the one talking is lit, the other dimmed
#   panel  : a scene / chart / document as a clean 3:2 picture in the middle, a big headline above, captions below
HEAD_BG = "#15161d"


def _bg_canvas(OW, OH, head, brand, accent):
    """Dark phone background with a soft glow, a small brand pill and the headline (for the panel layout)."""
    from . import props as P_
    k = OW / 1080.0
    body = [f'<defs><radialGradient id="g" cx="50%" cy="38%" r="70%"><stop offset="0" stop-color="#2a2d3d"/>'
            f'<stop offset="1" stop-color="{HEAD_BG}"/></radialGradient></defs>',
            f'<rect width="1080" height="1920" fill="url(#g)"/>']
    for q in range(0, 1920, 60):
        body.append(f'<line x1="0" y1="{q}" x2="1080" y2="{q}" stroke="#ffffff" stroke-opacity=".025" stroke-width="2"/>')
    if brand:
        bw = 60 + 22 * len(brand)
        bw = 80 + 26 * len(brand)
        body.append(f'<rect x="{540 - bw / 2}" y="86" width="{bw}" height="64" rx="32" fill="{accent}"/>'
                    + P_._t(540, 119, brand.upper(), 36, "#ffffff", "Oswald", "700"))
    if head and any("\u0600" <= ch <= "\u06ff" for ch in head):      # Urdu: one line, sized to fit
        fs = max(70, min(130, int(1500 / max(6, len(head)))))
        body.append(P_._t(540, 255, head, fs / .78, "#ffe135", "Bangers", "400",
                          extra='stroke="#1c1a18" stroke-width="12" paint-order="stroke"'))
        head = ""
    if head:
        lines = P_._wrap(head.upper(), 16)[:2]
        fs = 124 if max(len(l) for l in lines) <= 11 else 100
        y = 270 if len(lines) == 1 else 218
        for l in lines:
            body.append(P_._t(540, y, l, fs, "#ffe135", "Bangers", "400",
                              extra='stroke="#1c1a18" stroke-width="12" paint-order="stroke"'))
            y += fs * 1.02
    im = V.render(V.doc(1080, 1920, "".join(body)), OW, OH, cache=True).convert("RGB")
    return im


def _round_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    return m


def _name_tag(name, OW, accent):
    from . import props as P_
    k = OW / 1080.0
    w = 70 + 30 * len(name)
    sv = V.doc(w, 80, f'<rect x="4" y="4" width="{w - 8}" height="72" rx="14" fill="#15161d" stroke="{accent}" stroke-width="6"/>'
               + P_._t(w / 2, 42, name.upper(), 44, "#ffffff", "Oswald", "700"))
    return V.render(sv, int(w * k)).convert("RGBA")


class _Composer:
    """Looks like proc.stdin to the scene renderer: each inner frame is put on the phone canvas, then captions."""
    def __init__(self, real, task, OW, OH, place, bg=None, other=None, dim=None, tag=None):
        self.real, self.task, self.OW, self.OH = real, task, OW, OH
        self.place = place               # (x, y, w, h) where the inner frame goes
        self.bg, self.other, self.dim, self.tag = bg, other, dim, tag
        self.i = 0
        self.cache = {}
        self.mask = _round_mask(place[2], place[3], int(34 * OW / 1080)) if bg is not None else None

    def write(self, b):
        x, y, w, h = self.place
        inner = Image.frombytes("RGB", (w, h), b)
        if self.bg is not None:
            fr = self.bg.copy()
            sh = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
            fr.paste(Image.new("RGB", (w + 16, h + 16), (255, 255, 255)), (x - 8, y - 8),
                     _round_mask(w + 16, h + 16, int(40 * self.OW / 1080)))
            fr.paste(inner, (x, y), self.mask)
        elif self.other is not None:                 # split: the top half comes from the other stream
            fr = Image.new("RGB", (self.OW, self.OH))
            top = self.other.read(w * h * 3)
            top = Image.frombytes("RGB", (w, h), top) if len(top) == w * h * 3 else Image.new("RGB", (w, h))
            if self.dim == "top":
                top = Image.blend(top, Image.new("RGB", top.size), .35)
            if self.dim == "bottom":
                inner = Image.blend(inner, Image.new("RGB", inner.size), .35)
            fr.paste(top, (0, 0))
            fr.paste(inner, (0, self.OH - h))
            bar = int(10 * self.OW / 1080)
            ImageDraw.Draw(fr).rectangle([0, h - bar // 2, self.OW, h + bar // 2], fill=(21, 22, 29))
        else:
            fr = inner if (w, h) == (self.OW, self.OH) else inner.resize((self.OW, self.OH))
        if self.tag is not None and self.i < 75:
            a = min(1.0, self.i / 6.0)
            t = self.tag if a >= 1 else self.tag.copy()
            if a < 1:
                t.putalpha(t.getchannel("A").point(lambda v: int(v * a)))
            fr.paste(t, (int(48 * self.OW / 1080), int(self.OH * .555)), t)
        g = self.task.get("groups") or []
        if g:
            fr = R._caption_on(fr, g, self.task.get("t0", 0) + self.i / FPS, self.cache, self.task.get("cap_y", .7),
                               .5, self.task.get("cap_w", 940))
        self.real.stdin.write(fr.tobytes())
        self.i += 1


class _ProcLike:
    def __init__(self, stdin):
        self.stdin = stdin


def _render_layout(task):
    global VWF
    out = task["out"]
    OW, OH = task["W"], task["H"]
    n = task["frames"]
    shot = task["shot"]
    lay = task["layout"]
    k = OW / 1080.0
    accent = task.get("accent") or "#ff4f6d"
    cmd = [R.ffmpeg_bin(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", task.get("preset", "veryfast"), "-crf", str(task.get("crf", 19)),
           "-pix_fmt", "yuv420p", "-threads", "2", "-g", "60", out + ".tmp.mp4"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    words = task.get("words") or []
    dur = n / FPS
    tmp_top = out + ".top.mp4"
    dec = None
    try:
        inner_task = dict(task, groups=[], layout=None)
        if lay == "panel":
            iw, ih = int(1048 * k) // 2 * 2, int(786 * k) // 2 * 2          # 4:3 picture
            place = (int((OW - iw) / 2), int(OH * .2), iw, ih)
            bg = _bg_canvas(OW, OH, task.get("head") or "", task.get("brand") or "", accent)
            comp = _Composer(proc, task, OW, OH, place, bg=bg)
            VWF = (iw / ih) / (SW / SH)
            kind = "full" if shot.get("full") else "scene"
            events = _render_scene(_ProcLike(comp), shot, inner_task, n, iw, ih, words, dur, task.get("gemini_key"), ih / SH, 2.1, kind)
        elif lay == "split":
            hw, hh = OW, (OH // 2) // 2 * 2
            a, b = task["pair"]
            sp = shot.get("speaker")
            top_shot = dict(shot, cast=[c for c in shot.get("cast") or [] if c.get("who") == a][:1] or [{"who": a}], items=[],
                            camera="close:" + a)
            top_shot["cast"] = [dict(top_shot["cast"][0], x=.5)]
            bot_shot = dict(shot, cast=[c for c in shot.get("cast") or [] if c.get("who") == b][:1] or [{"who": b}],
                            camera="close:" + b)
            bot_shot["cast"] = [dict(bot_shot["cast"][0], x=.5)]
            render_shot(dict(inner_task, shot=top_shot, W=hw, H=hh, out=tmp_top, reuse=False, layout=None, groups=[]))
            dec = subprocess.Popen([R.ffmpeg_bin(), "-v", "error", "-i", tmp_top, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                   stdout=subprocess.PIPE)
            dim = "top" if sp == b else ("bottom" if sp == a else None)
            comp = _Composer(proc, task, OW, OH, (0, OH - hh, hw, hh), other=dec.stdout, dim=dim)
            VWF = (hw / hh) / (SW / SH)
            events = _render_scene(_ProcLike(comp), bot_shot, inner_task, n, hw, hh, words, dur, task.get("gemini_key"), hh / SH, 3.4, "scene")
        else:   # single
            VWF = (OW / OH) / (SW / SH)
            tag = _name_tag(task["tag"], OW, accent) if task.get("tag") else None
            comp = _Composer(proc, task, OW, OH, (0, 0, OW, OH), tag=tag)
            events = _render_scene(_ProcLike(comp), shot, inner_task, n, OW, OH, words, dur, task.get("gemini_key"), OH / SH, 2.8, "scene")
        proc.stdin.close()
        err = proc.stderr.read()
        proc.wait()
        if proc.returncode != 0:
            raise RuntimeError("ffmpeg: " + err.decode(errors="ignore")[-300:])
        os.replace(out + ".tmp.mp4", out)
        with open(out + ".ev.json", "w") as f:
            json.dump(events or [], f)
    except BaseException:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.kill()
        proc.wait()
        raise
    finally:
        if dec is not None:
            try:
                dec.stdout.close()
                dec.kill()
                dec.wait()
            except Exception:
                pass
        for f_ in (tmp_top, tmp_top + ".ev.json"):
            try:
                os.remove(f_)
            except Exception:
                pass
    return task["idx"], out


# ------------------------------------------------------------------ the shot
def render_shot(task):
    out = task["out"]
    if os.path.exists(out) and os.path.getsize(out) > 1000 and task.get("reuse"):
        return task["idx"], out
    if task.get("layout") in ("panel", "split", "single"):
        return _render_layout(task)
    OW, OH = task["W"], task["H"]
    n = task["frames"]
    shot = task["shot"]
    words = task.get("words") or []          # [(norm_word, t_rel)]
    dur = n / FPS
    key = task.get("gemini_key")
    global VWF
    VWF = (OW / OH) / (SW / SH)
    pxu = OH / SH                            # output px per stage unit at zoom 1
    zmax = 3.4 if .5 < VWF < .7 else 2.1
    kind = str(shot.get("type") or ("card" if shot.get("card") else ("full" if shot.get("full") else "scene"))).lower()
    cmd = [R.ffmpeg_bin(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", task.get("preset", "veryfast"), "-crf", str(task.get("crf", 19)),
           "-pix_fmt", "yuv420p", "-threads", "2", "-g", "60", out + ".tmp.mp4"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    events = []
    try:
        if kind in ("card", "cta"):
            _render_card(proc, shot, task, n, OW, OH)
        else:
            events = _render_scene(proc, shot, task, n, OW, OH, words, dur, key, pxu, zmax, kind)
        proc.stdin.close()
        err = proc.stderr.read()
        proc.wait()
        if proc.returncode != 0:
            raise RuntimeError("ffmpeg: " + err.decode(errors="ignore")[-300:])
        os.replace(out + ".tmp.mp4", out)
        with open(out + ".ev.json", "w") as f:
            json.dump(events, f)
    except BaseException:
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.kill()
        proc.wait()
        raise
    return task["idx"], out


def _render_card(proc, shot, task, n, OW, OH):
    text = shot.get("card") or shot.get("text") or ""
    sub = shot.get("sub", "")
    words = task.get("words") or []
    dur = n / FPS
    t_end = (words[-1][1] + .25) if words else dur * .45
    t_end = min(max(.6, t_end), dur)
    cache = {}
    for i in range(n):
        t = i / FPS
        p = 1.0 if shot.get("instant") else min(1.0, t / t_end)
        q = round(p * 40) / 40
        im = cache.get(q)
        if im is None:
            if str(shot.get("type")) == "cta":
                im = V.render(P.cta_svg(shot, OW / OH, q), OW, OH, cache=True).convert("RGB")
            else:
                cw, ch = (1920, 1080) if OW >= OH else (1080, 1920)
                im = V.render(P.card_svg(text, sub, q, cw, ch), OW, OH, cache=True).convert("RGB")
            cache[q] = im
        fr = im
        if i < 6:
            fr = Image.blend(Image.new("RGB", fr.size, (0, 0, 0)), fr, (i + 1) / 6)
        proc.stdin.write(fr.tobytes())


def _render_scene(proc, shot, task, n, OW, OH, words, dur, key, pxu, zmax, kind):
    rnd = random.Random(task.get("seed", 1))
    cast = task.get("cast") or {}
    speaker = shot.get("speaker") or "narrator"
    env = task.get("env")                       # mouth envelope per frame (for the speaker)
    full = shot.get("full")
    set_spec = shot.get("set") or ("table_top" if full else "white")
    layers = ST.build(set_spec, sign=shot.get("sign"), time=shot.get("time"), seed=task.get("set_seed", 1))
    gy = layers["ground"]
    # actors
    actors = {}
    specs = [c for c in (shot.get("cast") or []) if isinstance(c, dict)][:5]
    nact = len(specs)
    slots = {1: [.5], 2: [.33, .67], 3: [.24, .5, .76], 4: [.18, .4, .62, .84], 5: [.14, .32, .5, .68, .86]}.get(nact, [.5])
    vert = VWF < .7

    def vx(v):                               # 9:16: everything moves towards the centre so it fits the tall frame
        return .5 + (float(v) - .5) * .38 if vert else float(v)
    for i, c in enumerate(specs):
        who = c.get("who") or f"extra{i}"
        info = cast.get(who) or {}
        look = dict(info.get("look") or {})
        age = c.get("age") or info.get("age")
        if age:
            look["age"] = age
            ages = info.get("ages") or {}
            look.update(ages.get(age, {}) if isinstance(ages, dict) else {})
        for k_ in ("outfit", "color", "color2", "hat", "glasses", "hair", "hair_color"):
            if c.get(k_):
                look[k_] = c[k_]
        if not info and not c.get("look"):
            look.update({"color": rnd.choice(["blue", "red", "green", "grey", "brown", "teal"]),
                         "hair": rnd.choice(["short", "side_part", "curly", "bob"]), "female": rnd.random() < .4})
        look.update(c.get("look") or {})
        depth = str(c.get("depth", "front")).lower()
        sc = CHAR_H / LOCAL_H * (.78 if depth in ("back", "far") else 1.0) * (.86 if vert else 1.0)
        x = SW * vx(c.get("x", slots[i % len(slots)]))
        g = gy - (60 if depth in ("back", "far") else 0) + (40 if depth == "close" else 0)
        if depth == "close":
            sc *= 1.25
        podcast = ST.norm(set_spec).get("furniture") == "podcast_desk"
        behind = ((bool(c.get("behind", podcast)) or depth == "behind") and ST.norm(set_spec).get("kind") == "interior"
                  and not c.get("in"))
        if behind and not podcast:
            g -= 30
        a = Actor(dict(c, who=who), look, sc, x, g, who == speaker, words, dur, i)
        a.behind = behind
        a.mic = bool(c.get("mic", podcast and behind))
        if podcast and behind:
            a.cut_y = gy - ST.PODCAST_TOP
        a.vehicle = str(c.get("in") or "").lower() or None
        actors[who] = a
    # look direction: listeners look at the speaker
    looks = {}
    for w_, a in actors.items():
        if speaker in actors and speaker != w_:
            looks[w_] = 1 if actors[speaker].x > a.x else -1
        else:
            others = [b.x for k, b in actors.items() if k != w_]
            looks[w_] = (1 if others and sum(others) / len(others) > a.x else (-1 if others else 0))
    # items
    items = []
    for j, it in enumerate([x for x in (shot.get("items") or []) if isinstance(x, dict)][:6]):
        if vert:
            it = dict(it)
            if isinstance(it.get("x"), (int, float)):
                it["x"] = vx(it["x"])
            if isinstance(it.get("on"), dict):
                it["on"] = dict(it["on"], x=vx(it["on"].get("x", .5)))
            it["_vert"] = True
        obj = Item(it, words, dur, j, actors, j)
        if obj.kind == "prop":
            obj.place(actors, (1, 1))
        else:
            sv, bw, bh = P.element_svg(obj.kind, it, 1.0)
            obj.place(actors, (bw, bh))
        items.append(obj)
    if full:
        f = dict(full)
        f.setdefault("x", .5)
        f.setdefault("y", .5)
        f.setdefault("size", .62 if f.get("kind") not in ("chart",) else .78)
        if vert:
            f["_vert"] = True
        obj = Item(f, words, dur, 0, actors, 99)
        sv, bw, bh = P.element_svg(obj.kind, f, 1.0)
        obj.place(actors, (bw, bh))
        obj.t0 = 0.0
        obj.anim = "draw" if obj.reveal else "none"
        items.append(obj)
    # people in a car: the car is drawn over them (see-through windows), sized to the person
    for a in actors.values():
        if a.vehicle in ("car", "taxi", "truck", "bus"):
            col = {"taxi": "#e8c33c", "truck": "#c4453a", "bus": "#e8c33c"}.get(a.vehicle, "#9fb7c9")
            a.car_svg = ST.car(0, 0, col, 1.0, flip=bool(a.spec.get("flip")), see_through=True)
            a.car_w = 800 * a.s * 1.3
    extra = []
    sp_ = ST.norm(set_spec)
    if sp_.get("kind") == "interior" and not vert:
        dec = [str(d).split(":")[0].strip().lower() for d in (sp_.get("decor") or [])]
        if shot.get("sign") or sp_.get("sign") or "sign" in dec:
            extra.append((SW * .3, 60, SW * .7, 190))
        if "ticker" in dec:
            extra.append((140, 85, 1780, 205))
        if "board" in dec:
            extra.append((360, 230, 1560, 560))
        if "chalkboard" in dec:
            extra.append((440, 130, 1360, 510))
        if "menu" in dec:
            extra.append((140, 110, 660, 470))
    cam = camera_path(shot.get("camera"), actors, items, dur, speaker, extra)
    # back / near layers rendered once at the max needed resolution
    zpeak = max(cam(t)[2] for t in (0, dur * .25, dur * .5, dur * .75, dur))
    lay_px = min(4.0, pxu * min(zmax, zpeak) * 1.02)
    peak = OH / SH * zpeak
    for a in actors.values():
        a.peak = peak
    for it in items:
        it.peak = peak
    vbx, vby, vbw, vbh = VB
    back_svg = V.doc(int(vbw), int(vbh), layers["far"], vb=f"{vbx} {vby} {vbw} {vbh}")
    back = V.render(back_svg, int(vbw * lay_px)).convert("RGB")
    midl = None
    if layers.get("mid"):
        midl = V.render(V.doc(int(vbw), int(vbh), layers["mid"], vb=f"{vbx} {vby} {vbw} {vbh}"), int(vbw * lay_px))
    near = None
    if layers.get("near"):
        near = V.render(V.doc(int(vbw), int(vbh), layers["near"], vb=f"{vbx} {vby} {vbw} {vbh}"), int(vbw * lay_px))
    close = str(shot.get("camera") or "").lower().startswith(("close", "face"))
    back_blur = back.filter(ImageFilter.GaussianBlur(max(1, int(4 * lay_px)))) if close else None
    film = bool(shot.get("mood") or shot.get("fx") or shot.get("light"))
    events = []
    for it in items:
        if it.t0 > .25:
            events.append((it.t0, "pop" if it.kind in ("prop", "tag", "label", "price", "big") else "soft"))
    for a in actors.values():
        if a.t_react is not None and a.t_react > .2 and a.react in ("shocked", "scared", "angry"):
            events.append((a.t_react, "hit"))
    tkind = str(shot.get("transition") or "").lower()
    seed = task.get("seed", 1)
    capg = task.get("groups") or []
    capcache = {}
    for i in range(n):
        if i % 30 == 0 and task.get("stopfile") and os.path.exists(task["stopfile"]):
            raise KeyboardInterrupt("stopped")
        t = i / FPS
        cx, cy, z = cam(t)
        if "shake" in FX.norm_fx(shot.get("fx")):
            dx, dy = FX.shake_offset(task.get("t0", 0) + t, 1.0, seed)
            cx, cy = cx + dx * SW, cy + dy * SH
        fr = _view(back_blur if (back_blur is not None) else back, cx, cy, z, OW, OH, lay_px, factor=.9)
        ppu = OH / SH * z                    # output px per stage unit now
        # actors (sorted: back first); "behind" actors stand behind the furniture (mid layer)
        order = sorted(actors.values(), key=lambda a: (0 if a.behind else 1, a.gy))
        frame_rgba = fr.convert("RGBA")
        mid_done = midl is None
        for a in order:
            if not mid_done and not a.behind:
                frame_rgba.alpha_composite(_view(midl, cx, cy, z, OW, OH, lay_px, factor=1.0, rgba=True))
                mid_done = True
            mouth = 0.0
            if a.speaker and env is not None and i < len(env):
                mouth = float(env[i])
            st, x, walking = a.state(t, mouth)
            ld = looks.get(a.spec.get("who"), 0)
            im = a.sprite(st, mouth, ld, ppu)
            f_ = ppu / a.peak
            if abs(f_ - 1) > .004:
                im = im.resize((max(2, int(im.size[0] * f_)), max(2, int(im.size[1] * f_))), Image.BILINEAR)
            bob = 0.0
            if walking:
                bob = -abs(math.sin(t * 12)) * 8
            elif a.act == "jump" and 0 <= t - a.t_act < .5:
                bob = -math.sin((t - a.t_act) / .5 * math.pi) * 90
            jx = 0.0
            if a.act in ("tremble", "shake") or (st["face"] in ("scared",) and not walking):
                jx = math.sin(t * 55 + a.ph) * 2.5
            # sprite local box is (-40..340) x (-40..480) of a 300x440 char box; feet at local y=420
            lx = (x - 150 * a.s - 40 * a.s + jx)
            ly = (a.gy - 420 * a.s - 40 * a.s + bob)
            if a.act == "duck" and t >= a.t_act:
                ly += ease((t - a.t_act) / .35) * 150 * a.s
            if a.act == "fall" and t >= a.t_act:
                ang = -80 * ease((t - a.t_act) / .4) * (-1 if st["flip"] else 1)
                im = im.rotate(ang, resample=Image.BILINEAR, expand=False, center=(im.size[0] / 2, im.size[1] * .95))
            ox, oy = _to_out(lx, ly, cx, cy, z, OW, OH)
            if getattr(a, "car_svg", None):
                k_ = a.car_w / 800.0
                fl = -1 if a.spec.get("flip") else 1
                cxs = x - a.car_w / 2                      # car centred on the person's x
                cys = a.gy - 420 * k_ + 30 * a.s
                head_x = x + fl * 105 * k_               # driver's window
                head_y = cys + 142 * k_
                hl = CH.anchors(a.look, st["pose"], st["flip"])["head"]
                lx = head_x - (hl[0] + 40) * a.s
                ly = head_y - (hl[1] + 40) * a.s
                ox, oy = _to_out(lx, ly, cx, cy, z, OW, OH)
                cut = int((cys + 330 * k_ - ly) * ppu)           # nothing of the person below the car body
                if 0 < cut < im.size[1]:
                    im = im.crop((0, 0, im.size[0], cut))
                _paste(frame_rgba, im, ox, oy)
                if not hasattr(a, "car_im"):
                    a.car_im = V.render(V.doc(800, 420, a.car_svg, vb="-400 -380 800 420"), max(8, int(a.car_w * a.peak)))
                ci = a.car_im
                f_ = ppu / a.peak
                if abs(f_ - 1) > .004:
                    ci = ci.resize((max(2, int(ci.size[0] * f_)), max(2, int(ci.size[1] * f_))), Image.BILINEAR)
                ox2, oy2 = _to_out(cxs, cys, cx, cy, z, OW, OH)
                _paste(frame_rgba, ci, ox2, oy2)
            else:
                _paste(frame_rgba, im, ox, oy)
            # prop in hand
            if a.hold:
                hands = CH.anchors(a.look, st["pose"], st["flip"])["hands"]
                hx, hy = hands.get(D.POSES[D.norm_pose(st["pose"])].get("holds", "R"), hands["R"])
                sx_, sy_ = x + (hx - 150) * a.s, a.gy - (420 - hy) * a.s
                if not hasattr(a, "hold_im"):
                    a.hold_im = GA.picture(a.hold, max(8, int(110 * a.s * a.peak)), task.get("gemini_key"))
                hp = a.hold_im
                if hp is not None and abs(ppu / a.peak - 1) > .004:
                    hp = hp.resize((max(2, int(hp.size[0] * ppu / a.peak)), max(2, int(hp.size[1] * ppu / a.peak))), Image.BILINEAR)
                if hp is not None:
                    hox, hoy = _to_out(sx_ - 55 * a.s, sy_ - 75 * a.s, cx, cy, z, OW, OH)
                    _paste(frame_rgba, hp, hox, hoy)
        if not mid_done:
            frame_rgba.alpha_composite(_view(midl, cx, cy, z, OW, OH, lay_px, factor=1.0, rgba=True))
        # desk mics (podcast) in front of the desk and the people
        mics = [a for a in actors.values() if getattr(a, "mic", False)]
        if mics:
            mid_x = sum(a.x for a in actors.values()) / len(actors)
            for a in mics:
                anc = CH.anchors(a.look, "stand", False)
                hx_, hy_ = anc["head"]
                hr_ = anc["r"]
                head_x = a.x + (hx_ - 150) * a.s
                mouth_y = a.gy - (420 - hy_) * a.s + hr_ * a.s * .55
                desk_top = gy - ST.PODCAST_TOP
                k_ = max(.2, (desk_top - mouth_y) / 222.0)
                inward = 1 if (a.x < mid_x - 5 or len(actors) == 1) else -1
                if len(actors) == 1:
                    inward = -1
                bx_ = head_x - inward * (hr_ * a.s * 1.05) - 100 * k_
                by_ = desk_top - 292 * k_
                if not hasattr(a, "mic_im"):
                    a.mic_im = V.render(V.doc(200, 300, ST.mic_svg(inward), vb="0 0 200 300"), max(8, int(200 * k_ * a.peak)))
                mi = a.mic_im
                if abs(ppu / a.peak - 1) > .004:
                    mi = mi.resize((max(2, int(mi.size[0] * ppu / a.peak)), max(2, int(mi.size[1] * ppu / a.peak))), Image.BILINEAR)
                mox, moy = _to_out(bx_, by_, cx, cy, z, OW, OH)
                _paste(frame_rgba, mi, mox, moy)
        # items
        for it in items:
            k = (t - it.t0) * FPS
            if k < 0 and it.anim != "none":
                continue
            p = 1.0
            if it.reveal:
                p = min(1.0, max(.05, (t - it.t0) / max(.8, (dur - it.t0) * .8)))
            frame, flip_, dx, dy = 0, False, 0.0, 0.0
            walking = it.kind == "prop" and it.anim in ("walk_right", "walk_left", "cross_right", "cross_left")
            if walking:
                ksec = max(0.0, t - it.t0)
                left = it.anim.endswith("left")
                if it.anim.startswith("cross"):          # crosses the whole frame during the shot
                    span = SW * 1.3
                    prog = ksec / max(1.0, dur - it.t0)
                    dx = (-span / 2 + span * prog) * (-1 if left else 1) + (SW / 2 - it.cx)
                    moving = True
                else:                                    # walks in from the side, then stands
                    T = 1.6
                    moving = ksec < T
                    dx = (1 - ease(min(1.0, ksec / T))) * SW * .55 * (1 if left else -1)
                step = int(ksec * FPS / 5)
                frame = step % 2 if moving else 0
                dy = -abs(math.sin(ksec * math.pi * 2.4)) * it.h * .04 if moving else 0.0
                flip_ = left
            im = it.image(ppu, p, task.get("gemini_key"), frame)
            if flip_:
                im = im.transpose(Image.FLIP_LEFT_RIGHT)
            sc = ppu / it.peak
            if it.anim == "pop" and k < len(R.POP):
                sc *= R.POP[int(k)]
            elif it.anim == "fall" and k < 10:
                dy = -(1 - k / 10) ** 2 * 500
            elif it.anim in ("slide_left", "slide_right") and k < 12:
                dx = (1 - ease(k / 12)) * 900 * (1 if it.anim == "slide_left" else -1)
            elif it.anim == "stamp" and k < len(R.STAMP):
                sc *= R.STAMP[int(k)]
            elif it.anim == "grow" and k < 14:
                sc *= .2 + .8 * ease(k / 14)
            if it.kind == "prop" and it.anim in ("pop", "float"):
                dy += math.sin(t * 2 + it.idx) * 4
            if abs(sc - 1.0) > .004:
                im = im.resize((max(2, int(im.size[0] * sc)), max(2, int(im.size[1] * sc))), Image.BILINEAR)
            lx = it.cx - im.size[0] / ppu / 2 + dx
            ly = it.cy - im.size[1] / ppu / 2 + dy
            ox, oy = _to_out(lx, ly, cx, cy, z, OW, OH)
            _paste(frame_rgba, im, ox, oy)
        if near is not None:
            nv = _view(near, cx, cy, z, OW, OH, lay_px, factor=1.12, rgba=True)
            frame_rgba.alpha_composite(nv)
        fr = frame_rgba.convert("RGB")
        if film:
            fr = FX.finish_frame(fr, shot, task.get("t0", 0) + t, i, n, None, seed)
        if tkind in ("fade", "flash", "whip") and i < 10:
            fr = FX.transition(fr, tkind, i)
        if capg:
            fr = R._caption_on(fr, capg, task.get("t0", 0) + t, capcache, task.get("cap_y", .74),
                               task.get("cap_x", .5), task.get("cap_w", 960))
        proc.stdin.write(fr.tobytes())
    return events


def _to_out(lx, ly, cx, cy, z, OW, OH):
    """Stage point -> output pixel (top-left of a sprite)."""
    ppu = OH / SH * z
    return (lx - (cx - SW * VWF / z / 2)) * ppu, (ly - (cy - SH / z / 2)) * ppu


def _paste(base, im, ox, oy):
    x, y = int(round(ox)), int(round(oy))
    W, H = base.size
    if x >= W or y >= H or x + im.size[0] <= 0 or y + im.size[1] <= 0:
        return
    base.alpha_composite(im, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))


def _view(img, cx, cy, z, OW, OH, lay_px, factor=1.0, rgba=False):
    """Crop a layer image for camera (cx, cy, z) with parallax factor, resized to the output."""
    vbx, vby = VB[0], VB[1]
    zz = 1 + (z - 1) * factor
    ccx = SW / 2 + (cx - SW / 2) * factor
    ccy = SH / 2 + (cy - SH / 2) * factor
    vw, vh = SW * VWF / zz, SH / zz
    bw, bh = vw * lay_px, vh * lay_px
    x0 = (ccx - vw / 2 - vbx) * lay_px
    y0 = (ccy - vh / 2 - vby) * lay_px
    # never read outside the layer (parallax / shake can push the window past the margin)
    W_, H_ = img.size
    bw, bh = min(bw, W_), min(bh, H_)
    x0 = min(max(0.0, x0), W_ - bw)
    y0 = min(max(0.0, y0), H_ - bh)
    box = (x0, y0, x0 + bw, y0 + bh)
    return img.resize((OW, OH), Image.BILINEAR, box=box)
