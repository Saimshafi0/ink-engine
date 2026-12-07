"""Film look on top of every frame: mood colour grade, weather/particle effects, light,
an always-on clock + survival-odds HUD, and shot transitions.

All effects are drawn in screen space AFTER the camera, so they never get cropped, and they use the
absolute video time, so rain/snow/ash continue smoothly from one shot to the next.

Shot fields used (all optional):
  "mood":    night | fire | cold | smoke | dark | danger | flashback | underwater | dawn | normal
  "fx":      list of: rain, snow, ash, embers, smoke, dust, flicker, shake, water_rise, flashlight,
             lightning, heat, bubbles, sparks
  "clock":   "11:40 PM"  (shown top-left; carried forward to later shots)
  "odds":    41          (survival odds %, top-right; carried forward; animates when it changes)
  "transition": cut | fade | flash | whip
"""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

MOODS = ("normal", "night", "fire", "cold", "smoke", "dark", "danger", "flashback", "underwater", "dawn")
EFFECTS = ("rain", "snow", "ash", "embers", "smoke", "dust", "flicker", "shake", "water_rise", "flashlight",
           "lightning", "heat", "bubbles", "sparks", "fire_glow", "fog", "blackout", "heavy_rain", "alarm_light")
MOOD_ALIAS = {"panic": "danger", "panic_night": "night", "tension": "night", "rising_tension": "night", "blue": "night",
              "orange": "fire", "burning": "fire", "ice": "cold", "freezing": "cold", "winter": "cold", "sepia": "flashback",
              "past": "flashback", "memory": "flashback", "black": "dark", "water": "underwater", "morning": "dawn",
              "sunrise": "dawn", "calm": "normal", "day": "normal", "": "normal", None: "normal"}
FX_ALIAS = {"ship_shake": "shake", "camera_shake": "shake", "quake": "shake", "earthquake": "shake", "explosion": "shake",
            "darkness": "blackout", "lights_out": "blackout", "power_cut": "blackout", "lights_flicker": "flicker",
            "fire": "fire_glow", "flames": "fire_glow", "burning": "fire_glow", "mist": "fog", "haze": "fog",
            "downpour": "heavy_rain", "monsoon": "heavy_rain", "siren": "alarm_light", "emergency": "alarm_light", "snowfall": "snow",
            "storm": "heavy_rain", "ashfall": "ash", "rising_water": "water_rise", "flood": "water_rise", "torch": "flashlight",
            "spark": "sparks", "thunder": "lightning", "underwater": "bubbles", "heatwave": "heat"}

_FONT_CACHE = {}


def norm_mood(m):
    m = MOOD_ALIAS.get(m, m)
    m = str(m or "normal").lower().strip()
    m = MOOD_ALIAS.get(m, m)
    return m if m in MOODS else "normal"


def norm_fx(lst):
    if isinstance(lst, str):
        lst = [lst]
    out = []
    for e in lst or []:
        e = str(e).lower().strip().replace(" ", "_")
        e = FX_ALIAS.get(e, e)
        if e in EFFECTS and e not in out:
            out.append(e)
    return out


def _font(path_name, size):
    import os
    key = (path_name, size)
    if key not in _FONT_CACHE:
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
        try:
            _FONT_CACHE[key] = ImageFont.truetype(os.path.join(root, path_name), size)
        except Exception:
            _FONT_CACHE[key] = ImageFont.load_default()
    return _FONT_CACHE[key]


def _oswald(size):
    f = _font("Oswald.ttf", size)
    try:
        f.set_variation_by_name("Bold")
    except Exception:
        pass
    return f


# ------------------------------------------------------------------ colour grade
_GRADES = {
    # (multiply rgb, add rgb, saturation, vignette strength)
    "normal": ((1, 1, 1), (0, 0, 0), 1.0, 0.0),
    "night": ((.84, .89, 1.0), (0, 2, 10), .9, .38),
    "fire": ((1.06, .9, .78), (14, 4, -4), 1.05, .32),
    "cold": ((.92, .97, 1.03), (0, 4, 10), .78, .28),
    "smoke": ((.86, .84, .8), (22, 20, 18), .55, .3),
    "dark": ((.62, .64, .72), (0, 0, 6), .85, .6),
    "danger": ((1.0, .97, .97), (4, 0, 0), 1.0, .5),
    "flashback": ((1.0, .93, .78), (20, 12, 0), .25, .4),
    "underwater": ((.7, .92, .98), (0, 14, 22), .75, .4),
    "dawn": ((1.04, .96, .92), (10, 4, 8), 1.0, .2),
}
_VIG = {}


def _vignette(W, H, strength, color=(0, 0, 0)):
    key = (W, H, round(strength, 2), color)
    if key not in _VIG:
        y, x = np.ogrid[0:H, 0:W]
        d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
        a = np.clip((d - .55) / .75, 0, 1) ** 1.6 * strength
        _VIG[key] = (a[..., None]).astype(np.float32)
    return _VIG[key]


def grade(fr, mood, t=0.0):
    mood = norm_mood(mood)
    if mood == "normal":
        return fr
    mul, add, sat, vig = _GRADES[mood]
    a = np.asarray(fr, dtype=np.float32)
    if sat != 1.0:
        g = a.mean(axis=2, keepdims=True)
        a = g + (a - g) * sat
    a = a * np.array(mul, np.float32) + np.array(add, np.float32)
    H, W = a.shape[:2]
    if vig > 0:
        col = np.array((70, 0, 0) if mood == "danger" else (0, 0, 0), np.float32)
        s = vig
        if mood == "danger":
            s = vig * (.75 + .25 * math.sin(t * 5.5))        # slow red pulse
        v = _vignette(W, H, s)
        a = a * (1 - v) + col * v
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------ particles
def _rng(seed):
    return np.random.default_rng(seed)


def _particles(n, seed):
    r = _rng(seed)
    return r.random(n), r.random(n), r.random(n)


def effects(fr, fx, t, seed=1):
    """Draw weather/light effects on frame fr (PIL RGB) at absolute time t (seconds)."""
    if not fx:
        return fr
    W, H = fr.size
    base = fr.convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for e in fx:
        if e in ("rain", "heavy_rain"):
            heavy = e == "heavy_rain"
            wind = .16 if heavy else .08
            for layer, (n, spd, ln, al, wd) in enumerate(((140, 1.2, .025, 70, 1), (110, 1.9, .045, 120, 2), (50, 2.8, .075, 170, 3))):
                xs, ys, zs = _particles(int(n * (1.7 if heavy else 1)), 11 + layer)
                for x0, y0, z in zip(xs, ys, zs):
                    sp = spd * (1 + .3 * z)
                    y = ((y0 + t * sp) % 1.1 - .05) * H
                    x = (x0 * W * 1.3 - (y / H) * W * wind) % W
                    L = H * ln * (1 + .3 * z)
                    d.line([(x, y), (x - L * wind * 1.6, y + L)], fill=(205, 218, 236, al), width=max(1, int(wd * H / 1080)))
            xs, ys, zs = _particles(40 if heavy else 22, 19)
            for x0, y0, z in zip(xs, ys, zs):          # splashes on the ground
                ph = (t * 3.0 + y0 * 7) % 1.0
                if ph < .25:
                    x, y = x0 * W, H * (.86 + .12 * z)
                    r = H * .012 * (ph / .25) * (1 + z)
                    d.arc([x - r * 1.8, y - r * .6, x + r * 1.8, y + r * .6], 180, 360, fill=(220, 230, 245, int(150 * (1 - ph / .25))),
                          width=max(1, int(2 * H / 1080)))
            mist = Image.new("RGBA", (W, H), (190, 200, 215, 34 if heavy else 18))
            lay = Image.alpha_composite(lay, mist)
            d = ImageDraw.Draw(lay)
        elif e in ("snow", "ash"):
            xs, ys, zs = _particles(160, 12 if e == "snow" else 13)
            col = (255, 255, 255) if e == "snow" else (90, 86, 82)
            for x0, y0, z in zip(xs, ys, zs):
                sp = .05 + z * .08
                y = ((y0 + t * sp) % 1.08 - .04) * H
                x = (x0 * W + math.sin(t * .9 + x0 * 20) * W * .015) % W
                r = (2 + z * 5) * H / 1080
                d.ellipse([x - r, y - r, x + r, y + r], fill=col + (int(150 + 90 * z),))
        elif e in ("embers", "sparks"):
            xs, ys, zs = _particles(70 if e == "embers" else 40, 14 if e == "embers" else 15)
            for x0, y0, z in zip(xs, ys, zs):
                sp = .08 + z * .12 if e == "embers" else .3 + z * .4
                y = (1.05 - ((y0 + t * sp) % 1.1)) * H
                x = (x0 * W + math.sin(t * 2 + x0 * 30) * W * .02) % W
                r = (2 + z * 4) * H / 1080
                fl = .6 + .4 * math.sin(t * 9 + x0 * 50)
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, int(150 + 80 * z), 60, int(200 * fl)))
        elif e == "dust":
            xs, ys, zs = _particles(90, 16)
            for x0, y0, z in zip(xs, ys, zs):
                x = (x0 + t * (.01 + .02 * z)) % 1 * W
                y = (y0 + math.sin(t * .7 + x0 * 9) * .02) * H
                r = (1.5 + z * 3) * H / 1080
                d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 225, 200, int(60 + 80 * z)))
        elif e == "bubbles":
            xs, ys, zs = _particles(50, 17)
            for x0, y0, z in zip(xs, ys, zs):
                y = (1.05 - ((y0 + t * (.06 + z * .1)) % 1.1)) * H
                x = (x0 * W + math.sin(t * 2 + x0 * 30) * W * .01) % W
                r = (4 + z * 10) * H / 1080
                d.ellipse([x - r, y - r, x + r, y + r], outline=(220, 245, 255, 170), width=max(1, int(2 * H / 1080)))
        elif e == "smoke":
            sm = Image.new("RGBA", (W // 8, H // 8), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sm)
            xs, ys, zs = _particles(14, 18)
            w8, h8 = sm.size
            for x0, y0, z in zip(xs, ys, zs):
                x = (x0 + t * (.012 + .01 * z)) % 1.2 * w8 - w8 * .1
                y = h8 * (.15 + y0 * .7) + math.sin(t * .5 + z * 6) * h8 * .03
                r = h8 * (.18 + .2 * z)
                sd.ellipse([x - r * 1.4, y - r, x + r * 1.4, y + r], fill=(90, 86, 82, int(45 + 35 * z)))
            sm = sm.filter(ImageFilter.GaussianBlur(h8 * .06)).resize((W, H), Image.BILINEAR)
            lay = Image.alpha_composite(lay, sm)
            d = ImageDraw.Draw(lay)
        elif e == "lightning":
            ph = (t * .37 + .13) % 1          # one storm rhythm for the whole video (thunder sounds use the same times)
            if ph < .03:
                q = ph / .03
                a = int(190 * (1 - q)) if q < .45 or q > .6 else int(120 * (1 - q))
                lay = Image.alpha_composite(lay, Image.new("RGBA", (W, H), (235, 240, 255, a)))
                d = ImageDraw.Draw(lay)
                rr = random.Random(int(t * .37 + .13) * 7 + 1)
                x = W * rr.uniform(.15, .85)
                y = 0.0
                pts = [(x, y)]
                while y < H * .55:
                    y += H * rr.uniform(.03, .07)
                    x += W * rr.uniform(-.05, .05)
                    pts.append((x, y))
                d.line(pts, fill=(200, 210, 255, 90), width=max(4, int(H * .02)))
                d.line(pts, fill=(255, 255, 255, 250), width=max(2, int(H * .006)))
        elif e == "fog":
            lay = Image.alpha_composite(lay, _fog(W, H, t, seed))
            d = ImageDraw.Draw(lay)
    out = Image.alpha_composite(base, lay)
    return out.convert("RGB")


def water(fr, level, t=0.0):
    """Water up to `level` (0..1 of frame height from the bottom): see-through, darker when deeper,
    the picture under it wobbles (refraction), foam on the surface, light lines (caustics), bubbles."""
    if level <= 0:
        return fr
    W, H = fr.size
    y0 = int(H * (1 - level))
    if y0 >= H:
        return fr
    a = np.asarray(fr).copy()
    sub = a[y0:].astype(np.float32)
    rows = np.arange(sub.shape[0])
    shift = (np.sin(rows / 9.0 + t * 5) * 3 * H / 1080).astype(int)
    for sft in np.unique(shift):
        m = shift == sft
        sub[m] = np.roll(sub[m], int(sft), axis=1)
    depth = np.linspace(0, 1, sub.shape[0], dtype=np.float32)[:, None, None]
    tint = np.array((30, 80, 120), np.float32)
    k = .45 + .4 * depth
    sub = sub * (1 - k) + tint * k
    xx = np.arange(W, dtype=np.float32)[None, :]
    yy = rows.astype(np.float32)[:, None]
    ca = (np.sin(xx / (W * .02) + t * 2.2 + np.sin(yy / (H * .03) + t)) * np.sin(yy / (H * .025) - t * 1.6))
    sub += (np.clip(ca - .55, 0, 1) * 70 * (1 - depth[..., 0]))[..., None]
    a[y0:] = np.clip(sub, 0, 255).astype(np.uint8)
    out = Image.fromarray(a).convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    pts = [(x, y0 + math.sin(x / W * 14 + t * 3.1) * H * .007 + math.sin(x / W * 31 - t * 4.3) * H * .003) for x in range(0, W + 30, 30)]
    d.line(pts, fill=(225, 242, 255, 235), width=max(3, int(H * .006)))
    for i in range(0, len(pts) - 1, 3):
        x, y = pts[i]
        d.ellipse([x - H * .008, y - H * .004, x + H * .008, y + H * .004], fill=(250, 255, 255, 160))
    xs, ys, zs = _particles(26, 23)
    for x0, yy0, z in zip(xs, ys, zs):
        by = H - ((yy0 + t * (.05 + z * .08)) % 1.0) * (H - y0)
        if by > y0 + 4:
            r = (3 + z * 6) * H / 1080
            bx = (x0 * W + math.sin(t * 2 + x0 * 20) * 8) % W
            d.ellipse([bx - r, by - r, bx + r, by + r], outline=(220, 245, 255, 170), width=max(1, int(2 * H / 1080)))
    return Image.alpha_composite(out, lay).convert("RGB")


def flashlight(fr, t, seed=1):
    W, H = fr.size
    cx = W * (.5 + .22 * math.sin(t * .6 + seed))
    cy = H * (.5 + .12 * math.sin(t * .9 + seed * 2))
    y, x = np.ogrid[0:H, 0:W]
    dd = np.sqrt(((x - cx) / (W * .28)) ** 2 + ((y - cy) / (H * .38)) ** 2)
    light = np.clip(1.15 - dd, 0.12, 1.0)[..., None]
    a = np.asarray(fr, np.float32) * light
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def flicker(fr, t, seed=1):
    r = random.Random(int(t * 12) + seed * 1000)
    if r.random() < .14:
        k = .45 + .3 * r.random()
        a = np.asarray(fr, np.float32) * k
        return Image.fromarray(a.astype(np.uint8))
    return fr


def heat(fr, t):
    a = np.asarray(fr)
    H = a.shape[0]
    rows = np.arange(H)
    shift = (np.sin(rows / 22.0 + t * 7) * 2.2).astype(int)
    out = a.copy()
    for s in (-2, -1, 1, 2):
        m = shift == s
        if m.any():
            out[m] = np.roll(a[m], s, axis=1)
    return Image.fromarray(out)


def shake_offset(t, strength=1.0, seed=1):
    """Pixel offset (as fraction of frame) for a handheld/quake shake."""
    a = math.sin(t * 31 + seed) * .55 + math.sin(t * 17.3 + seed * 3) * .45
    b = math.sin(t * 27.7 + seed * 5) * .55 + math.sin(t * 13.1 + seed * 7) * .45
    return a * .008 * strength, b * .006 * strength


def lightning_times(t0, t1, seed=1):
    """Absolute times of lightning flashes between t0 and t1 (for thunder sounds)."""
    out = []
    k = math.floor(t0 * .37 + seed * .13)
    while True:
        tt = (k - seed * .13) / .37
        if tt > t1:
            break
        if tt >= t0:
            out.append(tt)
        k += 1
    return out


_FOG = {}


def _fog(W, H, t, seed=1):
    """Soft rolling fog: two big blurred noise layers drifting at different speeds."""
    key = (W // 8, H // 8, seed)
    if key not in _FOG:
        r = np.random.default_rng(seed + 77)
        w8, h8 = key[0], key[1]
        n = r.random((h8 // 6 + 2, w8 // 6 + 2)).astype(np.float32)
        im = Image.fromarray((n * 255).astype(np.uint8)).resize((w8 * 2, h8), Image.BICUBIC).filter(ImageFilter.GaussianBlur(h8 * .05))
        _FOG[key] = np.asarray(im, np.float32) / 255.0
    tex = _FOG[key]
    w8, h8 = key[0], key[1]
    off = int((t * .03 * w8) % w8)
    a1 = tex[:, off:off + w8]
    off2 = int((t * .055 * w8 + w8 * .4) % w8)
    a2 = tex[:, off2:off2 + w8]
    a = (a1 * .6 + a2 * .4)
    grad = np.linspace(.35, 1.0, h8, dtype=np.float32)[:, None]
    al = np.clip((a - .35) * 1.6, 0, 1) * grad * 150
    rgba = np.zeros((h8, w8, 4), np.uint8)
    rgba[..., 0:3] = (205, 208, 212)
    rgba[..., 3] = al.astype(np.uint8)
    return Image.fromarray(rgba, "RGBA").resize((W, H), Image.BILINEAR)


# ------------------------------------------------------------------ lighting
LIGHTS = {
    # name: (x, y, radius, colour, flicker, pulse)
    "fire_left": (.0, .8, .75, (255, 136, 50), True, 0), "fire_right": (1.0, .8, .75, (255, 136, 50), True, 0),
    "fire_below": (.5, 1.1, .8, (255, 130, 45), True, 0), "fire": (.5, .95, .7, (255, 136, 50), True, 0),
    "window": (.55, .2, .95, (205, 225, 255), False, 0), "moon": (.82, .08, 1.0, (165, 185, 255), False, 0),
    "lamp": (.3, .1, .55, (255, 214, 150), False, 0), "lamp_right": (.72, .1, .55, (255, 214, 150), False, 0),
    "candle": (.5, .7, .4, (255, 190, 110), True, 0), "spot": (.5, .38, .48, (255, 250, 240), False, 0),
    "emergency": (.5, -.05, .8, (255, 60, 50), False, 1.6), "alarm": (.5, -.05, .8, (255, 60, 50), False, 1.6),
    "screen": (.5, .5, .55, (150, 190, 255), True, 0), "dawn": (.15, .55, 1.1, (255, 200, 150), False, 0),
    "torch": (.65, .45, .45, (255, 170, 80), True, 0), "headlights": (.5, .7, .65, (255, 245, 220), False, 0),
}
_LMAP = {}


def _radial(w, h, cx, cy, r):
    key = (w, h, round(cx, 3), round(cy, 3), round(r, 3))
    if key not in _LMAP:
        if len(_LMAP) > 64:
            _LMAP.pop(next(iter(_LMAP)))
        y, x = np.ogrid[0:h, 0:w]
        d = np.sqrt(((x / w - cx) * (w / h)) ** 2 + (y / h - cy) ** 2) / r
        _LMAP[key] = (np.clip(1 - d, 0, 1) ** 1.7).astype(np.float32)
    return _LMAP[key]


def norm_lights(v):
    if not v:
        return []
    if isinstance(v, (str, dict)):
        v = [v]
    out = []
    for L in v:
        if isinstance(L, dict):
            base = LIGHTS.get(str(L.get("type") or L.get("name") or "spot").lower(), LIGHTS["spot"])
            x, y = (L.get("at") or base[:2])[:2] if isinstance(L.get("at"), (list, tuple)) else base[:2]
            out.append((float(x), float(y), float(L.get("r", base[2])), tuple(L.get("color", base[3])),
                        bool(L.get("flicker", base[4])), float(L.get("pulse", base[5]))))
        else:
            k = str(L).lower().strip().replace(" ", "_")
            if k in LIGHTS:
                out.append(LIGHTS[k])
    return out


def light(fr, lights, t, ambient=.42, seed=1):
    """Real-looking light: the frame goes darker, and each light source brightens and tints its area (with bloom)."""
    if not lights:
        return fr
    W, H = fr.size
    w, h = max(8, W // 6), max(8, H // 6)
    acc = np.zeros((h, w, 3), np.float32)
    for (x, y, r, col, flick, pulse) in lights:
        k = 1.0
        if flick:
            k = .82 + .1 * math.sin(t * 13 + x * 9) + .08 * math.sin(t * 29 + y * 5)
        if pulse:
            k = .25 + .75 * (.5 + .5 * math.sin(t * math.pi * pulse))
        m = _radial(w, h, x, y, r * (1 + (.03 * math.sin(t * 7) if flick else 0)))
        acc += m[..., None] * (np.array(col, np.float32) / 255.0) * k
    lm = Image.fromarray(np.clip(acc * 255 / 2.0, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    L = np.asarray(lm, np.float32) * (2.0 / 255.0)
    a = np.asarray(fr, np.float32)
    out = a * (ambient + L * 1.15) + L * 38.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def fire_glow(fr, t, seed=1):
    """Fire nearby: warm flickering light from below + heat shimmer + embers."""
    fr = light(fr, [LIGHTS["fire_below"], (.12, .9, .5, (255, 120, 40), True, 0), (.88, .9, .5, (255, 150, 60), True, 0)],
               t, ambient=.62, seed=seed)
    fr = heat(fr, t)
    return effects(fr, ["embers"], t, seed)


# ------------------------------------------------------------------ HUD
def hud(fr, clock=None, odds=None, prev_odds=None, k=1.0, t_in=9.0):
    """Clock box (top-left) and survival odds (top-right). k = 0..1 entrance, t_in = seconds since the value changed."""
    if not clock and odds is None:
        return fr
    W, H = fr.size
    U = min(W, H) * (1.35 if H > W else 1.0)
    top = U * .024 + (H * .06 if H > W else 0)
    base = fr.convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    m = U * .024
    if clock:
        f = _oswald(int(U * .042))
        txt = str(clock).upper()
        tw = d.textlength(txt, font=f)
        x0, y0 = m, top
        pop = 1.0 + .25 * max(0.0, 1 - t_in / .35) if t_in < .35 else 1.0
        bw, bh = tw + U * .055, U * .066
        d.rounded_rectangle([x0, y0, x0 + bw * pop, y0 + bh], radius=U * .012, fill=(18, 18, 22, 215))
        d.ellipse([x0 + U * .016, y0 + bh / 2 - U * .009, x0 + U * .034, y0 + bh / 2 + U * .009],
                  fill=(230, 50, 45, 255 if int(t_in * 2) % 2 == 0 else 120))
        d.text((x0 + U * .045, y0 + bh / 2), txt, font=f, fill=(255, 255, 255, 255), anchor="lm")
    if odds is not None:
        try:
            v = float(odds)
        except Exception:
            v = None
        if v is not None:
            pv = float(prev_odds) if prev_odds is not None else v
            a = min(1.0, max(0.0, t_in / .9))
            a = 1 - (1 - a) ** 3
            cur = pv + (v - pv) * a
            f1 = _oswald(int(U * .022))
            f2 = _oswald(int(U * .042))
            bw, bh = U * .36, U * .066
            x1, y0 = W - m, top
            x0 = x1 - bw
            down = v < pv - .5
            flash = (1 - a) if down else 0
            bg = (int(18 + 140 * flash), 18, 22, 215)
            d.rounded_rectangle([x0, y0, x1, y0 + bh], radius=U * .012, fill=bg)
            d.text((x0 + U * .02, y0 + bh * .32), "SURVIVAL ODDS", font=f1, fill=(200, 200, 200, 255), anchor="lm")
            col = (90, 210, 110) if cur >= 50 else ((240, 190, 60) if cur >= 25 else (240, 70, 60))
            bx0, bx1 = x0 + U * .02, x1 - U * .12
            by = y0 + bh * .7
            d.rounded_rectangle([bx0, by - U * .007, bx1, by + U * .007], radius=U * .007, fill=(70, 70, 76, 255))
            d.rounded_rectangle([bx0, by - U * .007, bx0 + (bx1 - bx0) * max(.02, min(1, cur / 100)), by + U * .007],
                                radius=U * .007, fill=col + (255,))
            d.text((x1 - U * .02, y0 + bh / 2), f"{int(round(cur))}%", font=f2, fill=col + (255,), anchor="rm")
    if k < 1:
        lay.putalpha(lay.getchannel("A").point(lambda p: int(p * k)))
    return Image.alpha_composite(base, lay).convert("RGB")


# ------------------------------------------------------------------ transitions
def transition(fr, kind, i, prev_last=None):
    """Apply an entrance transition to frame i of a shot."""
    if kind == "fade" and i < 10:
        k = (i + 1) / 10
        return Image.blend(Image.new("RGB", fr.size, (0, 0, 0)), fr, k)
    if kind == "flash" and i < 6:
        k = (i + 1) / 6
        return Image.blend(Image.new("RGB", fr.size, (255, 255, 255)), fr, k)
    if kind == "whip" and i < 6:
        k = 1 - (i + 1) / 6
        W, H = fr.size
        sh = int(W * .35 * k)
        b = fr.filter(ImageFilter.BoxBlur(int(4 + 30 * k))) if k > .05 else fr
        can = Image.new("RGB", fr.size)
        can.paste(b, (sh, 0))
        can.paste(b.crop((W - sh, 0, W, H)), (0, 0)) if sh > 0 else None
        return can
    return fr


def finish_frame(fr, shot, t_abs, i, n, hud_state=None, seed=1):
    """Everything screen-space, in the right order: heat -> grade -> light -> water -> flashlight -> weather -> flicker -> HUD."""
    mood = shot.get("mood")
    fx = norm_fx(shot.get("fx") or shot.get("effects"))
    if "heat" in fx and "fire_glow" not in fx:
        fr = heat(fr, t_abs)
    fr = grade(fr, mood, t_abs)
    lights = norm_lights(shot.get("light") or shot.get("lights"))
    if "alarm_light" in fx:
        lights = lights + [LIGHTS["emergency"]]
    if lights or "blackout" in fx:
        try:
            amb = float(shot.get("darkness")) if shot.get("darkness") is not None else None
        except Exception:
            amb = None
        if amb is not None:
            amb = 1.0 - max(0.0, min(.95, amb))
        else:
            amb = .24 if "blackout" in fx else {"dark": .62, "night": .68, "smoke": .74}.get(norm_mood(mood), .76)
        if lights:
            fr = light(fr, lights, t_abs, ambient=amb, seed=seed)
        else:
            fr = Image.fromarray((np.asarray(fr, np.float32) * amb).astype(np.uint8))
    if "fire_glow" in fx:
        fr = fire_glow(fr, t_abs, seed)
    if "water_rise" in fx:
        w0 = float(shot.get("water_from", .04))
        w1 = float(shot.get("water_to", .3))
        q = i / max(1, n - 1)
        fr = water(fr, w0 + (w1 - w0) * (q * q * (3 - 2 * q)), t_abs)
    if "flashlight" in fx:
        fr = flashlight(fr, t_abs, seed)
    fr = effects(fr, [e for e in fx if e in ("rain", "heavy_rain", "snow", "ash", "embers", "sparks", "dust", "bubbles",
                                             "smoke", "lightning", "fog")], t_abs, seed)
    if "flicker" in fx:
        fr = flicker(fr, t_abs, seed)
    if hud_state:
        fr = hud(fr, hud_state.get("clock"), hud_state.get("odds"), hud_state.get("prev_odds"),
                 k=1.0, t_in=hud_state.get("t_in0", 9.0) + i / 30.0)
    return fr
