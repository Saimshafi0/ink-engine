"""Any object the library doesn't have: ask Gemini to draw it as SVG in the engine's style (cached forever in
assets/genart/<name>.svg). No key / bad answer -> emoji / old drawn prop as a picture."""
import os, re, json, threading
from . import svg as V
from . import props as P

ROOT = V.ROOT
DIR = os.path.join(ROOT, "assets", "genart")
KEY = os.environ.get("GEMINI_API_KEY")
_LOCK = threading.Lock()

STYLE = """Draw ONE object as a clean flat cartoon icon in SVG, in this exact style:
- viewBox="0 0 200 200", object centred, filling ~80% of the box, no background, no text unless the object really has text.
- Every shape: fill with a flat colour + stroke="#2b2522" stroke-width="6" stroke-linejoin="round" stroke-linecap="round".
- Warm, slightly muted palette (reds #c4453a, yellows #f2c33a, greens #5aa36b, blues #3f6fa0, browns #8a5a36, cream #f4efe2).
- One simple darker shade shape for depth, one small white highlight. 8-30 shapes. Only path, rect, circle, ellipse, polygon, line, g.
- No gradients, no filters, no images, no scripts, no external references.
Return ONLY the SVG code, starting with <svg and ending with </svg>."""


def _name(n):
    return re.sub(r"[^a-z0-9_]+", "_", str(n).lower()).strip("_")[:50] or "thing"


def path_for(name):
    return os.path.join(DIR, _name(name) + ".svg")


def get(name, key=None, describe=""):
    """SVG document for `name` (library -> cache -> Gemini). None if nothing could be made."""
    d = P.prop_doc(name)
    if d:
        return d
    p = path_for(name)
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                return f.read()
        except Exception:
            pass
    key = key or KEY
    if not key:
        return None
    from .. import gemini as G
    prompt = STYLE + f"\n\nOBJECT: {name.replace('_', ' ')}" + (f" ({describe})" if describe else "")
    for _ in range(2):
        try:
            txt = G.generate(key, prompt, temperature=0.5, json_mode=False)
        except Exception:
            return None
        m = re.search(r"<svg[\s\S]*?</svg>", txt or "")
        if not m:
            continue
        s = m.group(0)
        if re.search(r"<script|xlink:href=\"http|href=\"http|<image", s, re.I):
            continue
        if "viewBox" not in s:
            s = s.replace("<svg", '<svg viewBox="0 0 200 200"', 1)
        if "xmlns" not in s:
            s = s.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
        try:
            V.render(s, 64, cache=False)
        except Exception:
            continue
        with _LOCK:
            os.makedirs(DIR, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
        return s
    return None


def picture(name, px, key=None):
    """RGBA PIL image (px wide) of the object, from SVG if possible, else emoji / drawn fallback."""
    s = get(name, key)
    if s:
        try:
            return V.render(s, int(px))
        except Exception:
            pass
    try:
        from ..anyprop import picture as emoji_pic
        im = emoji_pic(name, px)
        if im is not None:
            return im.convert("RGBA")
    except Exception:
        pass
    try:
        from PIL import Image
        from .. import draw as D
        k = 2
        im = Image.new("RGBA", (int(px * k), int(px * k)), (0, 0, 0, 0))
        pen = D.Pen(im, k, seed=3)
        D.draw_prop(pen, name, px / 2, px / 2, px * .8)
        return im.resize((int(px), int(px)))
    except Exception:
        return None


def prefetch(names, key, log=print):
    """Make sure every object in the script has a picture before rendering (one Gemini call per new object)."""
    made = 0
    for n in sorted(set(_name(x) for x in names if x)):
        if P.prop_key(n) or os.path.exists(path_for(n)):
            continue
        if get(n, key):
            made += 1
            log(f"Drew new object: {n}")
    return made
