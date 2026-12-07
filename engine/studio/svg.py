"""SVG -> PIL image (resvg, no system libraries needed), with the engine's fonts and a disk + memory cache."""
import os, io, hashlib, threading
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONTS = os.path.join(ROOT, "assets", "fonts")
CACHE = os.path.join(ROOT, "cache", "svg")
_MEM = {}
_LOCK = threading.Lock()
INK = "#2b2522"

try:
    import resvg_py as _R
except Exception:            # pragma: no cover
    _R = None


def available():
    return _R is not None


def doc(w, h, body, defs="", vb=None):
    vb = vb or f"0 0 {w} {h}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" '
            f'viewBox="{vb}"><defs>{defs}</defs>{body}</svg>')


def render(svg, width, height=None, cache=True):
    """Render an SVG string to an RGBA PIL image of `width` px (height follows the viewBox unless given)."""
    if _R is None:
        raise RuntimeError("resvg-py missing: run  pip install resvg-py")
    key = hashlib.sha1((svg + f"|{width}|{height}").encode()).hexdigest()[:24]
    with _LOCK:
        im = _MEM.get(key)
    if im is not None:
        return im.copy()
    path = os.path.join(CACHE, key[:2], key + ".png")
    if cache and os.path.exists(path):
        try:
            im = Image.open(path).convert("RGBA")
            im.load()
            _remember(key, im)
            return im.copy()
        except Exception:
            pass
    kw = dict(svg_string=svg, width=int(width), font_dirs=[FONTS], skip_system_fonts=False,
              shape_rendering="geometric_precision")
    if height:
        kw["height"] = int(height)
    data = _R.svg_to_bytes(**kw)
    im = Image.open(io.BytesIO(bytes(data))).convert("RGBA")
    im.load()
    if cache:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + f".{os.getpid()}.tmp"
            im.save(tmp, "PNG", compress_level=1)
            os.replace(tmp, path)
        except Exception:
            pass
    _remember(key, im)
    return im.copy()


def _remember(key, im):
    with _LOCK:
        if len(_MEM) > 160:
            for k in list(_MEM)[:60]:
                _MEM.pop(k, None)
        _MEM[key] = im


def esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def shade(hexcol, k):
    """Darken (k<1) or lighten (k>1) a #rrggbb colour."""
    c = hexcol.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    if k <= 1:
        r, g, b = int(r * k), int(g * k), int(b * k)
    else:
        f = k - 1
        r, g, b = int(r + (255 - r) * f), int(g + (255 - g) * f), int(b + (255 - b) * f)
    return "#%02x%02x%02x" % (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
