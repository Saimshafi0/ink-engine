"""Sets (backgrounds) as layered SVG: far (walls / sky), mid (furniture / buildings), near (foreground things at the edges).

Logical stage = 1920 x 1080, every layer is drawn with a margin (view box -160..2080 x -90..1170) so the 2.5D camera
can move and zoom without ever showing an edge.

A set is either a preset name ("office", "drive_thru", "candy_shop" ...) or a spec:
  {"kind": "interior", "wall": "wood|plain|stripes|panel|brick|tiles|wallpaper", "wall_color": "#hex", "floor": "wood|checker|tile|carpet|concrete",
   "window": "day|night|dusk|none", "door": true, "decor": ["clock", "frame", "sign:TEXT", "chalkboard:TEXT", "shelves:candy", "poster:TEXT",
   "bookshelf", "calendar:1956", "ticker:TEXT", "menu", "flag"], "furniture": "desk|counter|table|couch|bench|podium|chairs|bed|bar|register|none",
   "sign": "BIG SIGN TEXT"}
  {"kind": "exterior", "sky": "day|dusk|night|overcast|snow", "far": "city|hills|trees|none", "buildings": ["house", "shop:TEXT", "tower",
   "factory:TEXT", "bank:TEXT", "school:TEXT", "fastfood:TEXT", "diner:TEXT", "warehouse", "church", "store:TEXT"], "ground": "road|grass|snow|sand|plaza|dirt",
   "near": ["lamp", "tree", "bush", "fence", "car", "hydrant"]}
"""
import math, random, re
from .svg import INK, esc, shade
from . import sets_more as SM

VB = (-160, -90, 2240, 1260)
GY = 880          # ground line (feet) in stage units for most sets
W, H = 1920, 1080


def _rnd(seed):
    return random.Random(seed)


# ------------------------------------------------------------------ small parts
def _txt(x, y, t, size, fill=INK, font="Oswald", weight="700", anchor="middle", extra=""):
    if any("\u0600" <= ch <= "\u06ff" for ch in str(t)):      # Urdu: Nastaliq, right to left, a bit smaller
        font, weight, size = "Noto Nastaliq Urdu", "700", size * (.78 if size > 60 else .95)
        extra = (extra + ' direction="rtl"').strip()
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-weight="{weight}" font-size="{size:.1f}" fill="{fill}" '
            f'text-anchor="{anchor}" dominant-baseline="middle" {extra}>{esc(t)}</text>')


def _fit(t, w, base, k=.58):
    """Font size so text t fits width w (rough, uppercase Oswald)."""
    n = max(1, len(str(t)))
    return max(14.0, min(base, w / (n * k)))


def _window(x, y, w, h, time="day", city=True, curtains=False, seed=1):
    r = _rnd(seed)
    sky = {"day": ("#9fd0f2", "#dff1fb"), "dusk": ("#f2a77a", "#ffd9a8"), "night": ("#1b2445", "#3a4a78"),
           "overcast": ("#b9c3cc", "#e1e6ea"), "snow": ("#c9d6e2", "#eef3f7")}.get(time, ("#9fd0f2", "#dff1fb"))
    gid = f"wg{seed}"
    o = [f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{sky[0]}"/><stop offset="1" stop-color="{sky[1]}"/></linearGradient></defs>',
         f'<rect x="{x - 14}" y="{y - 14}" width="{w + 28}" height="{h + 28}" rx="6" fill="#e9e1cf" stroke="{INK}" stroke-width="5"/>',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{gid})" stroke="{INK}" stroke-width="4"/>']
    if city:
        xx = x
        while xx < x + w:
            bw = r.uniform(w * .1, w * .2)
            bh = r.uniform(h * .2, h * .55)
            c = "#7f93a8" if time != "night" else "#2a3352"
            o.append(f'<rect x="{xx:.1f}" y="{y + h - bh:.1f}" width="{min(bw, x + w - xx):.1f}" height="{bh:.1f}" fill="{c}" opacity=".75"/>')
            if time == "night":
                for q in range(int(bh / 30)):
                    if r.random() < .5:
                        o.append(f'<rect x="{xx + bw * .3:.1f}" y="{y + h - bh + 12 + q * 30:.1f}" width="{bw * .2:.1f}" height="10" fill="#f6d27a"/>')
            xx += bw + 4
    if time == "night":
        for q in range(6):
            o.append(f'<circle cx="{x + r.uniform(.05, .95) * w:.1f}" cy="{y + r.uniform(.05, .4) * h:.1f}" r="2.5" fill="#fff6d8"/>')
    elif time in ("day",):
        o.append(f'<ellipse cx="{x + w * .3:.1f}" cy="{y + h * .25:.1f}" rx="{w * .12:.1f}" ry="{h * .06:.1f}" fill="#fff" opacity=".85"/>')
    o.append(f'<line x1="{x + w / 2}" y1="{y}" x2="{x + w / 2}" y2="{y + h}" stroke="#e9e1cf" stroke-width="10"/>')
    o.append(f'<line x1="{x}" y1="{y + h / 2}" x2="{x + w}" y2="{y + h / 2}" stroke="#e9e1cf" stroke-width="10"/>')
    o.append(f'<path d="M{x + 12},{y + h - 12} L{x + w * .35},{y + 12}" stroke="#fff" stroke-opacity=".35" stroke-width="10"/>')
    if curtains:
        for k, xx in ((1, x - 30), (-1, x + w + 30)):
            o.append(f'<path d="M{xx},{y - 30} Q{xx + k * 60},{y + h * .5} {xx + k * 20},{y + h + 30} L{xx - k * 30},{y + h + 30} L{xx - k * 30},{y - 30} Z" fill="#b5463a" stroke="{INK}" stroke-width="4"/>')
    return "".join(o)


def _clock(x, y, r=46, t="3:10"):
    try:
        hh, mm = [int(v) for v in str(t).split(":")[:2]]
    except Exception:
        hh, mm = 3, 10
    a1 = math.radians((hh % 12 + mm / 60) * 30 - 90)
    a2 = math.radians(mm * 6 - 90)
    return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fbf8f0" stroke="{INK}" stroke-width="6"/>'
            + "".join(f'<line x1="{x + math.cos(math.radians(k * 30)) * r * .78:.1f}" y1="{y + math.sin(math.radians(k * 30)) * r * .78:.1f}" '
                      f'x2="{x + math.cos(math.radians(k * 30)) * r * .9:.1f}" y2="{y + math.sin(math.radians(k * 30)) * r * .9:.1f}" stroke="{INK}" stroke-width="3"/>' for k in range(12))
            + f'<line x1="{x}" y1="{y}" x2="{x + math.cos(a1) * r * .5:.1f}" y2="{y + math.sin(a1) * r * .5:.1f}" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
            + f'<line x1="{x}" y1="{y}" x2="{x + math.cos(a2) * r * .75:.1f}" y2="{y + math.sin(a2) * r * .75:.1f}" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>'
            + f'<circle cx="{x}" cy="{y}" r="5" fill="{INK}"/>')


def _frame(x, y, w, h, kind=0):
    inner = ["#9cc7a2", "#e3a48f", "#a8b8e0", "#e7d08a"][kind % 4]
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#8a5a36" stroke="{INK}" stroke-width="5"/>'
            f'<rect x="{x + 14}" y="{y + 14}" width="{w - 28}" height="{h - 28}" fill="{inner}" stroke="{INK}" stroke-width="3"/>'
            f'<circle cx="{x + w * .5}" cy="{y + h * .45}" r="{min(w, h) * .14}" fill="#fff" opacity=".6"/>')


def _sign(x, y, w, h, text, bg="#2f3d5c", fg="#ffffff", font="Oswald", style="board"):
    size = _fit(text, w * .9, h * .62)
    if style == "banner":
        return (f'<path d="M{x},{y} L{x + w},{y} L{x + w - 16},{y + h / 2} L{x + w},{y + h} L{x},{y + h} L{x + 16},{y + h / 2} Z" fill="{bg}" stroke="{INK}" stroke-width="5"/>'
                + _txt(x + w / 2, y + h / 2 + 2, text.upper(), size, fg, font))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{bg}" stroke="{INK}" stroke-width="5"/>'
            f'<rect x="{x + 8}" y="{y + 8}" width="{w - 16}" height="{h - 16}" rx="5" fill="none" stroke="{fg}" stroke-opacity=".25" stroke-width="3"/>'
            + _txt(x + w / 2, y + h / 2 + 2, text.upper(), size, fg, font))


def _chalkboard(x, y, w, h, text):
    lines = [l for l in str(text or "").split("|") if l][:4] or [""]
    o = [f'<rect x="{x - 14}" y="{y - 14}" width="{w + 28}" height="{h + 28}" fill="#8a5a36" stroke="{INK}" stroke-width="5"/>',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#2f4a3c" stroke="{INK}" stroke-width="3"/>']
    for i, l in enumerate(lines):
        o.append(_txt(x + w / 2, y + h * (i + 1) / (len(lines) + 1), l.upper(), _fit(l, w * .85, h * .28), "#f4f1e8", "Patrick Hand", "400"))
    return "".join(o)


def _shelves(x, y, w, h, items="jars", seed=3):
    r = _rnd(seed)
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#a67a52" stroke="{INK}" stroke-width="5"/>']
    rows = 4
    for q in range(rows):
        yy = y + (q + 1) * h / rows
        o.append(f'<rect x="{x}" y="{yy - 10}" width="{w}" height="12" fill="#7d5636" stroke="{INK}" stroke-width="3"/>')
        xx = x + 14
        while xx < x + w - 40:
            if items == "candy":
                c = r.choice(["#f4f1ea", "#e8d7c4", "#f6efe2"])
                o.append(f'<rect x="{xx}" y="{yy - 52}" width="54" height="42" fill="{c}" stroke="{INK}" stroke-width="3"/>'
                         f'<rect x="{xx}" y="{yy - 40}" width="54" height="10" fill="#c4453a"/>')
                xx += 62
            elif items == "books":
                bw = r.uniform(16, 28)
                bh = r.uniform(.55, .85) * h / rows
                o.append(f'<rect x="{xx:.1f}" y="{yy - 10 - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{r.choice(["#b5463a", "#3f6fa0", "#3f8a5a", "#d9a740", "#7a5a9e"])}" stroke="{INK}" stroke-width="2.5"/>')
                xx += bw + 3
            else:
                c = r.choice(["#e05a4a", "#e8c33c", "#5aa36b", "#5a8fd0", "#e08a3a"])
                o.append(f'<rect x="{xx}" y="{yy - 58}" width="34" height="48" rx="6" fill="{c}" stroke="{INK}" stroke-width="3"/>'
                         f'<rect x="{xx + 5}" y="{yy - 44}" width="24" height="16" fill="#fff" opacity=".8"/>')
                xx += 44
    return "".join(o)


def _ticker(x, y, w, h, text):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#14171a" stroke="{INK}" stroke-width="5"/>'
            + _txt(x + 24, y + h / 2 + 2, str(text).upper(), _fit(text, w * .9, h * .55, .62), "#56e07a", "Oswald", "500", "start"))


def _quote_board(x, y, w, h, seed=1):
    """Big stock quote board: rows of names with green / red prices."""
    r = _rnd(seed + 9)
    names = ["U.S. STEEL", "GEN. MOTORS", "CITIES SVC", "AT&T", "GEN. ELECTRIC", "STANDARD OIL", "CHRYSLER", "SEARS", "RCA", "KODAK"]
    o = [f'<rect x="{x - 16}" y="{y - 16}" width="{w + 32}" height="{h + 32}" rx="10" fill="#6b4a32" stroke="{INK}" stroke-width="6"/>',
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#1b2a22" stroke="{INK}" stroke-width="4"/>']
    cols, rows = 2, 5
    for c in range(cols):
        for q in range(rows):
            nm = names[(c * rows + q) % len(names)]
            up = r.random() < .55
            v = f"{r.randint(12, 90)}{r.choice(['', ' 1/2', ' 1/4', ' 3/8'])}"
            yy = y + 36 + q * (h - 40) / rows
            xx = x + 30 + c * w / cols
            o.append(_txt(xx, yy, nm, 28, "#f2efe2", "Oswald", "500", "start"))
            o.append(_txt(xx + w / cols - 70, yy, v + (" ▲" if up else " ▼"), 28, "#56e07a" if up else "#ff6a5a", "Oswald", "500", "end"))
    return "".join(o)


def _menu(x, y, w, h, items):
    items = items or [("BURGER", "$3.17"), ("FRIES", "$1.50"), ("COFFEE", "$1.00"), ("MUFFIN", "$2.95")]
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#23262b" stroke="{INK}" stroke-width="5"/>',
         _txt(x + w / 2, y + 36, "MENU", 34, "#f2c33a")]
    for i, (a, b) in enumerate(items[:6]):
        yy = y + 80 + i * (h - 100) / max(1, len(items[:6]))
        o.append(_txt(x + 30, yy, a, 26, "#f4f1ea", "Oswald", "500", "start"))
        o.append(_txt(x + w - 30, yy, b, 26, "#f2c33a", "Oswald", "500", "end"))
    return "".join(o)


def _calendar(x, y, text):
    return (f'<rect x="{x}" y="{y}" width="120" height="130" rx="6" fill="#fbf8f0" stroke="{INK}" stroke-width="5"/>'
            f'<rect x="{x}" y="{y}" width="120" height="36" rx="6" fill="#c4453a" stroke="{INK}" stroke-width="5"/>'
            + _txt(x + 60, y + 86, str(text), _fit(text, 100, 46), INK, "Patrick Hand", "400"))


# ------------------------------------------------------------------ furniture (mid layer)
def _desk(cx, gy, w=760, color="#8a5a36"):
    x = cx - w / 2
    top = gy - 250
    return (f'<rect x="{x - 20}" y="{top}" width="{w + 40}" height="30" rx="6" fill="{shade(color, 1.15)}" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{x}" y="{top + 30}" width="{w}" height="{gy - top - 30 + 40}" fill="{color}" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{x + 30}" y="{top + 60}" width="{w * .35}" height="{(gy - top) * .35}" fill="none" stroke="{shade(color, .7)}" stroke-width="4"/>'
            f'<rect x="{x + w * .55}" y="{top + 60}" width="{w * .35}" height="{(gy - top) * .35}" fill="none" stroke="{shade(color, .7)}" stroke-width="4"/>')


def _counter(cx, gy, w=1500, color="#c4453a", top_color="#f4f1ea", glass=False):
    x = cx - w / 2
    top = gy - 250
    o = [f'<rect x="{x}" y="{top + 40}" width="{w}" height="{gy - top}" fill="{color}" stroke="{INK}" stroke-width="6"/>']
    if glass:
        o.append(f'<rect x="{x + 30}" y="{top + 60}" width="{w - 60}" height="{(gy - top) * .45}" fill="#dff1fb" fill-opacity=".6" stroke="{INK}" stroke-width="4"/>')
        r = _rnd(5)
        for q in range(int((w - 80) / 60)):
            o.append(f'<circle cx="{x + 60 + q * 60}" cy="{top + 60 + (gy - top) * .32}" r="18" fill="{r.choice(["#5a3a26", "#7a4a2e", "#3e2a1e"])}" stroke="{INK}" stroke-width="3"/>')
    o.append(f'<rect x="{x - 20}" y="{top + 10}" width="{w + 40}" height="34" rx="6" fill="{top_color}" stroke="{INK}" stroke-width="6"/>')
    o.append(f'<rect x="{x}" y="{gy - 20}" width="{w}" height="60" fill="{shade(color, .7)}"/>')
    return "".join(o)


def _table(cx, gy, w=600):
    top = gy - 190
    return (f'<rect x="{cx - w / 2}" y="{top}" width="{w}" height="28" rx="6" fill="#a67a52" stroke="{INK}" stroke-width="6"/>'
            + "".join(f'<rect x="{cx + k * (w / 2 - 40) - 12}" y="{top + 28}" width="24" height="{gy - top - 28 + 30}" fill="#7d5636" stroke="{INK}" stroke-width="5"/>' for k in (-1, 1)))


def _couch(cx, gy, color="#3f8a5a"):
    return (f'<rect x="{cx - 420}" y="{gy - 330}" width="840" height="190" rx="40" fill="{shade(color, .9)}" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx - 470}" y="{gy - 200}" width="940" height="200" rx="30" fill="{color}" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx - 480}" y="{gy - 260}" width="110" height="260" rx="40" fill="{shade(color, 1.1)}" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx + 370}" y="{gy - 260}" width="110" height="260" rx="40" fill="{shade(color, 1.1)}" stroke="{INK}" stroke-width="6"/>')


def _podium(cx, gy):
    return (f'<path d="M{cx - 150},{gy - 330} L{cx + 150},{gy - 330} L{cx + 115},{gy + 30} L{cx - 115},{gy + 30} Z" fill="#8a5a36" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx - 175}" y="{gy - 360}" width="350" height="40" rx="6" fill="#a67a52" stroke="{INK}" stroke-width="6"/>')


def _chairs(gy, n=6, color="#c4453a"):
    o = []
    for q in range(n):
        x = 200 + q * (1520 / max(1, n - 1))
        o.append(f'<rect x="{x - 60}" y="{gy - 260}" width="120" height="150" rx="16" fill="{color}" stroke="{INK}" stroke-width="5"/>'
                 f'<rect x="{x - 70}" y="{gy - 120}" width="140" height="40" rx="10" fill="{shade(color, .85)}" stroke="{INK}" stroke-width="5"/>')
    return "".join(o)


PODCAST_TOP = 175


def _podcast_desk(cx, gy, w=1500, show=""):
    top = gy - PODCAST_TOP
    x = cx - w / 2
    logo = ""
    if show:
        fs = _fit(show.upper(), 440, 60)
        logo = (f'<rect x="{cx - 250}" y="{top + 122}" width="500" height="86" rx="16" fill="#1d1e27" stroke="{INK}" stroke-width="5"/>'
                + _txt(cx, top + 178, show.upper(), fs, "#ff8fbf", "Bangers", "400"))
    return (f'<path d="M{x},{top + 30} L{x + w},{top + 30} L{x + w - 40},{gy + 330} L{x + 40},{gy + 330} Z" fill="#3a2f2a" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{x + 60}" y="{top + 90}" width="{w - 120}" height="14" fill="#ff4fa0" opacity=".8"/>'
            f'<rect x="{x + 60}" y="{top + 300}" width="{w - 120}" height="8" fill="#3fd0ff" opacity=".5"/>'
            f'<rect x="{x - 20}" y="{top}" width="{w + 40}" height="34" rx="8" fill="#5c4a3e" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx + 330}" y="{top - 40}" width="140" height="44" rx="6" fill="#2b2b30" stroke="{INK}" stroke-width="5"/>'
            + "".join(f'<circle cx="{cx + 355 + q * 30}" cy="{top - 18}" r="7" fill="{c_}"/>' for q, c_ in enumerate(["#5ad16a", "#ffd23a", "#ff4f4f", "#4ac0ff"])))


def mic_svg(face=1):
    """Desk mic on a boom arm, drawn in a 200x300 box; the mic head points to +x*face."""
    g = (f'<rect x="70" y="270" width="60" height="22" rx="6" fill="#2b2b30" stroke="{INK}" stroke-width="5"/>'
         f'<path d="M100,272 L100,170 L150,95" fill="none" stroke="#3a3a40" stroke-width="12" stroke-linecap="round"/>'
         f'<path d="M100,272 L100,170 L150,95" fill="none" stroke="{INK}" stroke-width="3"/>'
         f'<circle cx="100" cy="170" r="9" fill="#55555c" stroke="{INK}" stroke-width="4"/>'
         f'<g transform="rotate(-35 155 70)"><rect x="128" y="22" width="56" height="100" rx="28" fill="#2d2d33" stroke="{INK}" stroke-width="6"/>'
         + "".join(f'<line x1="136" y1="{40 + q * 14}" x2="176" y2="{40 + q * 14}" stroke="#6a6a72" stroke-width="4"/>' for q in range(5))
         + f'<rect x="124" y="98" width="64" height="12" rx="4" fill="#888890" stroke="{INK}" stroke-width="3"/></g>')
    if face < 0:
        g = f'<g transform="translate(200 0) scale(-1 1)">{g}</g>'
    return g


def _register(x, gy):
    return (f'<rect x="{x - 90}" y="{gy - 420}" width="180" height="120" rx="10" fill="#7d8088" stroke="{INK}" stroke-width="5"/>'
            f'<rect x="{x - 70}" y="{gy - 460}" width="140" height="50" rx="6" fill="#14171a" stroke="{INK}" stroke-width="4"/>'
            + _txt(x, gy - 434, "$0.00", 28, "#56e07a", "Oswald", "500"))


def _bed(cx, gy):
    return (f'<rect x="{cx - 420}" y="{gy - 340}" width="60" height="370" fill="#8a5a36" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx - 380}" y="{gy - 160}" width="800" height="120" rx="20" fill="#f4f1ea" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx - 100}" y="{gy - 175}" width="520" height="140" rx="20" fill="#5a8fd0" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="{cx - 360}" y="{gy - 220}" width="200" height="70" rx="30" fill="#fff" stroke="{INK}" stroke-width="5"/>')


# ------------------------------------------------------------------ buildings (exterior mid)
def _house(x, gy, w=420, h=300, color="#e8d7b8", roof="#9a4a3a", seed=1):
    r = _rnd(seed)
    o = [f'<rect x="{x}" y="{gy - h}" width="{w}" height="{h}" fill="{color}" stroke="{INK}" stroke-width="6"/>',
         f'<path d="M{x - 30},{gy - h} L{x + w / 2},{gy - h - h * .55} L{x + w + 30},{gy - h} Z" fill="{roof}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>',
         f'<rect x="{x + w * .42}" y="{gy - h * .5}" width="{w * .18}" height="{h * .5}" fill="#7d5636" stroke="{INK}" stroke-width="5"/>']
    for k in (.12, .68):
        o.append(f'<rect x="{x + w * k}" y="{gy - h * .78}" width="{w * .2}" height="{h * .26}" fill="#bfe0f4" stroke="{INK}" stroke-width="5"/>'
                 f'<line x1="{x + w * (k + .1)}" y1="{gy - h * .78}" x2="{x + w * (k + .1)}" y2="{gy - h * .52}" stroke="{INK}" stroke-width="3"/>')
    if r.random() < .6:
        o.append(f'<rect x="{x + w * .72}" y="{gy - h - h * .45}" width="40" height="{h * .3}" fill="#9a4a3a" stroke="{INK}" stroke-width="5"/>')
    return "".join(o)


def _storefront(x, gy, w, h, text, color="#e8d7b8", awning="#c4453a", kind="shop"):
    o = [f'<rect x="{x}" y="{gy - h}" width="{w}" height="{h}" fill="{color}" stroke="{INK}" stroke-width="6"/>',
         f'<rect x="{x - 10}" y="{gy - h - 20}" width="{w + 20}" height="26" fill="{shade(color, .8)}" stroke="{INK}" stroke-width="5"/>']
    sh = h * .2
    o.append(_sign(x + w * .08, gy - h + 20, w * .84, sh, text or "SHOP", "#f4f1ea" if kind != "fastfood" else "#c4453a",
                   "#c4453a" if kind != "fastfood" else "#ffd23a"))
    ay = gy - h + 30 + sh
    n = 8
    for q in range(n):
        c = awning if q % 2 == 0 else "#f4f1ea"
        o.append(f'<path d="M{x + q * w / n},{ay} L{x + (q + 1) * w / n},{ay} L{x + (q + 1) * w / n},{ay + 50} Q{x + (q + .5) * w / n},{ay + 70} {x + q * w / n},{ay + 50} Z" fill="{c}" stroke="{INK}" stroke-width="4"/>')
    wy = ay + 80
    o.append(f'<rect x="{x + w * .08}" y="{wy}" width="{w * .5}" height="{gy - wy - 20}" fill="#bfe0f4" fill-opacity=".85" stroke="{INK}" stroke-width="5"/>')
    o.append(f'<path d="M{x + w * .12},{gy - 40} L{x + w * .3},{wy + 10}" stroke="#fff" stroke-opacity=".5" stroke-width="12"/>')
    o.append(f'<rect x="{x + w * .66}" y="{wy}" width="{w * .24}" height="{gy - wy}" fill="#5a3a26" stroke="{INK}" stroke-width="5"/>')
    if kind == "fastfood":
        o.append(f'<rect x="{x + w * .14}" y="{wy + 30}" width="{w * .38}" height="{(gy - wy) * .45}" fill="#f6d27a" stroke="{INK}" stroke-width="4"/>')
    return "".join(o)


def _tower(x, gy, w=380, h=760, color="#c9d3dc", seed=2):
    r = _rnd(seed)
    o = [f'<rect x="{x}" y="{gy - h}" width="{w}" height="{h}" fill="{color}" stroke="{INK}" stroke-width="6"/>']
    cols, rows = 4, int(h / 70)
    for q in range(rows):
        for c in range(cols):
            lit = r.random() < .25
            o.append(f'<rect x="{x + 24 + c * (w - 48) / cols:.1f}" y="{gy - h + 24 + q * 70:.1f}" width="{(w - 48) / cols - 16:.1f}" height="44" '
                     f'fill="{"#f6e4a8" if lit else "#9fc3dc"}" stroke="{INK}" stroke-width="3"/>')
    return "".join(o)


def _factory(x, gy, w=900, h=360, text="MILL"):
    o = [f'<rect x="{x}" y="{gy - h}" width="{w}" height="{h}" fill="#a8473a" stroke="{INK}" stroke-width="6"/>']
    for q in range(int(h / 26)):
        y = gy - h + q * 26
        o.append(f'<line x1="{x}" y1="{y}" x2="{x + w}" y2="{y}" stroke="#8a3a2f" stroke-width="2"/>')
    for c in range(7):
        o.append(f'<path d="M{x + 40 + c * (w - 80) / 7:.1f},{gy - h * .35} L{x + 40 + c * (w - 80) / 7:.1f},{gy - h * .75} Q{x + 40 + (c + .38) * (w - 80) / 7:.1f},{gy - h * .86} '
                 f'{x + 40 + (c + .76) * (w - 80) / 7:.1f},{gy - h * .75} L{x + 40 + (c + .76) * (w - 80) / 7:.1f},{gy - h * .35} Z" fill="#3a3f48" stroke="{INK}" stroke-width="4"/>')
    o.append(f'<rect x="{x + w * .8}" y="{gy - h - 330}" width="70" height="330" fill="#a8473a" stroke="{INK}" stroke-width="6"/>')
    o.append(f'<g transform="rotate(90 {x + w * .8 + 35} {gy - h - 180})">' + _txt(x + w * .8 + 35, gy - h - 180, text.upper(), 40, "#f4f1ea") + "</g>")
    o.append(f'<rect x="{x + w * .4}" y="{gy - h * .3}" width="{w * .2}" height="{h * .3}" fill="#3a3f48" stroke="{INK}" stroke-width="5"/>')
    return "".join(o)


def _bank(x, gy, w=760, h=420, text="BANK"):
    o = [f'<rect x="{x}" y="{gy - 40}" width="{w}" height="40" fill="#d9d2c2" stroke="{INK}" stroke-width="5"/>',
         f'<rect x="{x + 20}" y="{gy - h}" width="{w - 40}" height="{h - 40}" fill="#ece6d6" stroke="{INK}" stroke-width="6"/>',
         f'<path d="M{x - 10},{gy - h} L{x + w / 2},{gy - h - 140} L{x + w + 10},{gy - h} Z" fill="#e2dbc8" stroke="{INK}" stroke-width="6"/>']
    for c in range(6):
        cx = x + 70 + c * (w - 140) / 5
        o.append(f'<rect x="{cx - 22}" y="{gy - h + 70}" width="44" height="{h - 110}" fill="#f7f3e8" stroke="{INK}" stroke-width="5"/>')
    o.append(_txt(x + w / 2, gy - h + 34, text.upper(), _fit(text, w * .8, 44), INK))
    return "".join(o)


def _school(x, gy, w=900, h=420, text="SCHOOL"):
    o = [f'<rect x="{x}" y="{gy - h}" width="{w}" height="{h}" fill="#b5584a" stroke="{INK}" stroke-width="6"/>']
    for c in range(6):
        for q in range(2):
            o.append(f'<rect x="{x + 50 + c * (w - 100) / 6:.1f}" y="{gy - h + 50 + q * 140}" width="{(w - 100) / 6 - 30:.1f}" height="90" fill="#bfe0f4" stroke="{INK}" stroke-width="4"/>')
    o.append(f'<rect x="{x + w * .42}" y="{gy - 160}" width="{w * .16}" height="160" fill="#5a3a26" stroke="{INK}" stroke-width="5"/>')
    o.append(_sign(x + w * .3, gy - h - 60, w * .4, 70, text or "SCHOOL", "#f4f1ea", INK))
    return "".join(o)


def _lamp(x, gy):
    return (f'<rect x="{x - 9}" y="{gy - 420}" width="18" height="420" fill="#2d2d31" stroke="{INK}" stroke-width="3"/>'
            f'<path d="M{x - 40},{gy - 420} L{x + 40},{gy - 420} L{x + 26},{gy - 470} L{x - 26},{gy - 470} Z" fill="#f6e4a8" stroke="{INK}" stroke-width="5"/>')


def _tree(x, gy, s=1.0, color="#5aa36b"):
    return (f'<rect x="{x - 18 * s}" y="{gy - 230 * s}" width="{36 * s}" height="{230 * s}" fill="#7d5636" stroke="{INK}" stroke-width="5"/>'
            f'<circle cx="{x}" cy="{gy - 300 * s}" r="{120 * s}" fill="{color}" stroke="{INK}" stroke-width="6"/>'
            f'<circle cx="{x - 70 * s}" cy="{gy - 250 * s}" r="{80 * s}" fill="{color}" stroke="{INK}" stroke-width="6"/>'
            f'<circle cx="{x + 75 * s}" cy="{gy - 255 * s}" r="{78 * s}" fill="{shade(color, .9)}" stroke="{INK}" stroke-width="6"/>'
            f'<circle cx="{x - 30 * s}" cy="{gy - 340 * s}" r="{40 * s}" fill="#fff" opacity=".15"/>')


def _bush(x, gy, s=1.0):
    return "".join(f'<circle cx="{x + k * 55 * s}" cy="{gy - 50 * s}" r="{65 * s}" fill="{c}" stroke="{INK}" stroke-width="5"/>'
                   for k, c in ((-1, "#4f9a60"), (1, "#4f9a60"), (0, "#5aa36b")))


def _fence(x0, x1, gy):
    o = [f'<rect x="{x0}" y="{gy - 120}" width="{x1 - x0}" height="16" fill="#f4f1ea" stroke="{INK}" stroke-width="4"/>',
         f'<rect x="{x0}" y="{gy - 60}" width="{x1 - x0}" height="16" fill="#f4f1ea" stroke="{INK}" stroke-width="4"/>']
    x = x0
    while x < x1:
        o.append(f'<path d="M{x},{gy} L{x},{gy - 150} L{x + 16},{gy - 170} L{x + 32},{gy - 150} L{x + 32},{gy} Z" fill="#f8f6f0" stroke="{INK}" stroke-width="4"/>')
        x += 56
    return "".join(o)


def car(x, gy, color="#9fb7c9", s=1.0, flip=False, see_through=False):
    """A 1950s-ish sedan, x = centre, wheels on gy."""
    k = -1 if flip else 1
    w = 640 * s
    body = (f'M{x - w / 2},{gy - 70 * s} Q{x - w / 2},{gy - 170 * s} {x - w * .32},{gy - 175 * s} L{x - w * .2},{gy - 300 * s} '
            f'Q{x},{gy - 330 * s} {x + w * .22},{gy - 300 * s} L{x + w * .36},{gy - 175 * s} Q{x + w / 2},{gy - 165 * s} {x + w / 2},{gy - 80 * s} '
            f'L{x + w / 2},{gy - 40 * s} L{x - w / 2},{gy - 40 * s} Z')
    holes = (f' M{x - w * .17},{gy - 285 * s} L{x - w * .27},{gy - 180 * s} L{x - w * .02},{gy - 180 * s} L{x - w * .02},{gy - 295 * s} Z'
             f' M{x + w * .02},{gy - 295 * s} L{x + w * .02},{gy - 180 * s} L{x + w * .31},{gy - 180 * s} L{x + w * .2},{gy - 285 * s} Z')
    o = [f'<g transform="translate({x} 0) scale({k} 1) translate({-x} 0)">',
         f'<path d="{body}{holes if see_through else ""}" fill="{color}" fill-rule="evenodd" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>',
         f'<path d="M{x - w * .17},{gy - 285 * s} L{x - w * .27},{gy - 180 * s} L{x - w * .02},{gy - 180 * s} L{x - w * .02},{gy - 295 * s} Z" fill="#cfe6f4" fill-opacity="{.25 if see_through else 1}" stroke="{INK}" stroke-width="4"/>',
         f'<path d="M{x + w * .02},{gy - 295 * s} L{x + w * .02},{gy - 180 * s} L{x + w * .31},{gy - 180 * s} L{x + w * .2},{gy - 285 * s} Z" fill="#cfe6f4" fill-opacity="{.25 if see_through else 1}" stroke="{INK}" stroke-width="4"/>',
         f'<line x1="{x - w * .45}" y1="{gy - 120 * s}" x2="{x + w * .45}" y2="{gy - 120 * s}" stroke="{shade(color, .7)}" stroke-width="4"/>',
         f'<rect x="{x + w * .44}" y="{gy - 110 * s}" width="{w * .07}" height="{30 * s}" rx="8" fill="#f6e4a8" stroke="{INK}" stroke-width="4"/>',
         f'<rect x="{x - w * .52}" y="{gy - 70 * s}" width="{w * 1.04}" height="{26 * s}" rx="10" fill="#d0d4d8" stroke="{INK}" stroke-width="5"/>']
    for wx in (x - w * .3, x + w * .3):
        o.append(f'<circle cx="{wx}" cy="{gy - 40 * s}" r="{62 * s}" fill="#2a2523" stroke="{INK}" stroke-width="5"/>'
                 f'<circle cx="{wx}" cy="{gy - 40 * s}" r="{26 * s}" fill="#d0d4d8" stroke="{INK}" stroke-width="4"/>')
    o.append("</g>")
    return "".join(o)


# ------------------------------------------------------------------ presets
PRESETS = {
    "office": {"kind": "interior", "wall": "panel", "wall_color": "#e8dcc4", "floor": "carpet", "window": "day", "decor": ["frame", "clock", "bookshelf"], "furniture": "desk"},
    "boss_office": {"kind": "interior", "wall": "wood", "wall_color": "#a9744a", "floor": "carpet", "window": "day", "decor": ["frame", "bookshelf", "flag"], "furniture": "desk"},
    "home_office": {"kind": "interior", "wall": "wallpaper", "wall_color": "#efe2c6", "floor": "wood", "window": "day", "decor": ["frame", "clock"], "furniture": "desk"},
    "classroom": {"kind": "interior", "wall": "panel", "wall_color": "#efe4c8", "floor": "wood", "window": "day", "decor": ["chalkboard:", "clock"], "furniture": "chairs"},
    "lecture_hall": {"kind": "interior", "wall": "wood", "wall_color": "#c99a6a", "floor": "wood", "window": "none", "decor": ["chalkboard:"], "furniture": "podium"},
    "bank_lobby": {"kind": "interior", "wall": "tiles", "wall_color": "#e6e0cf", "floor": "checker", "window": "none", "decor": ["sign:BANK", "clock"], "furniture": "counter"},
    "shop": {"kind": "interior", "wall": "plain", "wall_color": "#efe7d4", "floor": "checker", "window": "none", "decor": ["shelves:jars", "sign:GROCERY"], "furniture": "counter"},
    "candy_shop": {"kind": "interior", "wall": "plain", "wall_color": "#f6efe2", "floor": "checker", "window": "none", "decor": ["shelves:candy", "sign:CANDIES"], "furniture": "glass_counter"},
    "grocery": {"kind": "interior", "wall": "wood", "wall_color": "#c9a27a", "floor": "wood", "window": "none", "decor": ["shelves:jars", "sign:GROCERY"], "furniture": "counter"},
    "diner": {"kind": "interior", "wall": "tiles", "wall_color": "#f2ece0", "floor": "checker", "window": "day", "decor": ["menu", "clock"], "furniture": "counter"},
    "fast_food": {"kind": "interior", "wall": "tiles", "wall_color": "#f6f1e6", "floor": "checker", "window": "none", "decor": ["menu", "sign:"], "furniture": "counter_red"},
    "living_room": {"kind": "interior", "wall": "wallpaper", "wall_color": "#efdcb8", "floor": "wood", "window": "day", "decor": ["frame", "frame2", "clock"], "furniture": "couch"},
    "kitchen": {"kind": "interior", "wall": "tiles", "wall_color": "#f2ece0", "floor": "checker", "window": "day", "decor": ["shelves:jars", "clock"], "furniture": "table"},
    "bedroom": {"kind": "interior", "wall": "wallpaper", "wall_color": "#dfe6ef", "floor": "wood", "window": "night", "decor": ["frame"], "furniture": "bed"},
    "boardroom": {"kind": "interior", "wall": "wood", "wall_color": "#8a5a36", "floor": "carpet", "window": "day", "decor": ["frame", "chart"], "furniture": "table"},
    "newsroom": {"kind": "interior", "wall": "plain", "wall_color": "#e9c95a", "floor": "wood", "window": "day", "decor": ["sign:CITY DESK", "clock"], "furniture": "desk"},
    "courtroom": {"kind": "interior", "wall": "wood", "wall_color": "#8a5a36", "floor": "wood", "window": "none", "decor": ["flag", "clock"], "furniture": "podium"},
    "podcast_studio": {"kind": "interior", "wall": "foam", "wall_color": "#2b2f3d", "floor": "carpet", "window": "none", "decor": ["tubes", "neon:", "plant", "shelf_glow"], "furniture": "podcast_desk"},
    "podcast_warm": {"kind": "interior", "wall": "brick", "wall_color": "#8a4a3a", "floor": "wood", "window": "none", "decor": ["bookshelf", "neon:", "plant"], "furniture": "podcast_desk"},
    "explainer": {"kind": "interior", "wall": "plain", "wall_color": "#f3e6c9", "floor": "wood", "window": "none", "decor": ["chart", "plant"], "furniture": "none"},
    "garage": {"kind": "interior", "wall": "brick", "wall_color": "#b49a7c", "floor": "concrete", "window": "day", "decor": ["shelves:jars", "poster:APPLE I"], "furniture": "table"},
    "stage": {"kind": "interior", "wall": "curtain", "wall_color": "#7a2626", "floor": "wood", "window": "none", "decor": [], "furniture": "table_red"},
    "hearing": {"kind": "interior", "wall": "wood", "wall_color": "#6e4a32", "floor": "carpet", "window": "none", "decor": ["sign:"], "furniture": "desk"},
    "hospital": {"kind": "interior", "wall": "plain", "wall_color": "#e3efe9", "floor": "tile", "window": "day", "decor": ["clock"], "furniture": "bed"},
    "factory_floor": {"kind": "interior", "wall": "brick", "wall_color": "#a8473a", "floor": "concrete", "window": "day", "decor": ["clock"], "furniture": "none"},
    "stock_exchange": {"kind": "interior", "wall": "panel", "wall_color": "#3a4458", "floor": "wood", "window": "none", "decor": ["ticker:DOW ▲ 312.40   GE ▲ 45.10   AT&T ▼ 22.30", "board", "clock"], "furniture": "desk"},
    "waiting_room": {"kind": "interior", "wall": "plain", "wall_color": "#e8e1d0", "floor": "tile", "window": "day", "decor": ["clock", "frame"], "furniture": "chairs"},
    "prison": {"kind": "interior", "wall": "brick", "wall_color": "#8d8d86", "floor": "concrete", "window": "none", "decor": [], "furniture": "bed"},
    "street": {"kind": "exterior", "sky": "day", "far": "city", "buildings": ["shop:", "house", "store:"], "ground": "road", "near": ["lamp"]},
    "suburb": {"kind": "exterior", "sky": "day", "far": "trees", "buildings": ["house", "house", "house"], "ground": "road", "near": ["fence", "tree"]},
    "main_street": {"kind": "exterior", "sky": "day", "far": "city", "buildings": ["store:", "shop:", "store:"], "ground": "road", "near": ["lamp"]},
    "downtown": {"kind": "exterior", "sky": "day", "far": "city", "buildings": ["tower", "tower", "tower"], "ground": "plaza", "near": ["lamp"]},
    "drive_thru": {"kind": "exterior", "sky": "day", "far": "hills", "buildings": ["fastfood:"], "ground": "road", "near": ["bush"]},
    "factory_exterior": {"kind": "exterior", "sky": "overcast", "far": "city", "buildings": ["factory:"], "ground": "road", "near": []},
    "bank_exterior": {"kind": "exterior", "sky": "day", "far": "city", "buildings": ["bank:"], "ground": "plaza", "near": ["lamp"]},
    "school_exterior": {"kind": "exterior", "sky": "day", "far": "trees", "buildings": ["school:"], "ground": "plaza", "near": ["tree"]},
    "campus": {"kind": "exterior", "sky": "day", "far": "trees", "buildings": ["bank:"], "ground": "grass", "near": ["tree"]},
    "farm": {"kind": "exterior", "sky": "day", "far": "hills", "buildings": ["barn"], "ground": "grass", "near": ["fence"]},
    "park": {"kind": "exterior", "sky": "day", "far": "trees", "buildings": [], "ground": "grass", "near": ["tree", "bush"]},
    "backyard": {"kind": "exterior", "sky": "day", "far": "trees", "buildings": ["house"], "ground": "grass", "near": ["fence"]},
    "city_night": {"kind": "exterior", "sky": "night", "far": "city", "buildings": ["tower", "store:", "tower"], "ground": "road", "near": ["lamp"]},
    "snowy_street": {"kind": "exterior", "sky": "snow", "far": "city", "buildings": ["tower", "store:"], "ground": "snow", "near": ["lamp"]},
    "railway": {"kind": "exterior", "sky": "dusk", "far": "hills", "buildings": [], "ground": "rails", "near": []},
    "beach": {"kind": "exterior", "sky": "day", "far": "sea", "buildings": [], "ground": "sand", "near": []},
    "desert": {"kind": "exterior", "sky": "day", "far": "dunes", "buildings": [], "ground": "sand", "near": []},
    "harbor": {"kind": "exterior", "sky": "dusk", "far": "sea", "buildings": ["warehouse"], "ground": "plaza", "near": []},
    "white": {"kind": "plain", "color": "#f6f3ec"},
    "paper": {"kind": "plain", "color": "#efe6cf", "texture": "paper"},
    "table_top": {"kind": "plain", "color": "#b98a5e", "texture": "wood"},
    "black": {"kind": "plain", "color": "#0d0d0f"},
}
ALIASES = {"podcast": "podcast_studio", "studio_podcast": "podcast_studio", "podcast_room": "podcast_studio", "talk_show": "podcast_studio",
           "explainer_studio": "explainer", "whiteboard": "explainer",
           "bank": "bank_lobby", "store": "shop", "office_room": "office", "school": "classroom", "class": "classroom",
           "home": "living_room", "house": "living_room", "mcdonalds": "drive_thru", "restaurant": "diner", "cafe": "diner",
           "city": "downtown", "town": "main_street", "neighborhood": "suburb", "neighbourhood": "suburb", "road": "street",
           "office_building": "downtown", "meeting": "boardroom", "conference": "boardroom", "court": "courtroom",
           "tv_studio": "stage", "theater": "stage", "theatre": "stage", "arena": "stage", "convention": "stage",
           "garden": "backyard", "yard": "backyard", "train": "railway", "station": "railway", "night": "city_night",
           "snow": "snowy_street", "winter": "snowy_street", "mill": "factory_exterior", "factory": "factory_exterior",
           "warehouse": "factory_floor", "newspaper": "newsroom", "trading_floor": "stock_exchange", "wall_street": "downtown",
           "desk": "table_top", "documents": "paper"}


PRESETS.update(SM.PRESETS)
ALIASES.update(SM.ALIASES)
for _k in SM.PRESETS:
    ALIASES.pop(_k, None)


def norm(spec):
    """Turn a set name / spec into a full spec dict."""
    if isinstance(spec, dict):
        base = PRESETS.get(str(spec.get("preset") or spec.get("name") or "").lower(), {})
        out = dict(base)
        out.update({k: v for k, v in spec.items() if v not in (None, "")})
        out.setdefault("kind", "interior")
        return out
    raw = str(spec or "white")
    gen = raw.lower().startswith("gen:")
    name = (raw.split(":", 1)[1] if gen else raw).lower().strip().replace(" ", "_").replace("-", "_")
    name = ALIASES.get(name, name)
    if name in PRESETS:
        return dict(PRESETS[name])
    for k in PRESETS:          # "candy shop interior" -> candy_shop
        if k in name:
            return dict(PRESETS[k])
    for w in sorted(re.split(r"[_,./]+", name), key=len, reverse=True):     # "old_chicago_bar" -> diner ...
        if len(w) > 3 and (w in ALIASES or w in PRESETS):
            return dict(PRESETS[ALIASES.get(w, w)])
    if "office" in name:
        return dict(PRESETS["office"])
    return dict(PRESETS["explainer"] if gen else PRESETS["white"])


def ground_y(spec):
    s = norm(spec)
    if s.get("kind") == "plain":
        return 900
    return GY


def build(spec, sign=None, time=None, seed=1):
    """Return dict(far, mid, near) SVG bodies (stage units) for a set."""
    from . import genart as GA
    d = GA.scene_desc(spec)
    if d:
        body = GA.scene_body(d)
        if body:                     # a place Gemini drew once for this topic (cached in assets/genart/scenes)
            return dict(far=body, mid="", near="", ground=GY)
    s = norm(spec)
    if sign:
        s["sign"] = sign
    s["_show"] = s.get("sign") or ""
    if time:
        s["window"] = time if s.get("kind") == "interior" and s.get("window", "day") != "none" else s.get("window")
        s["sky"] = time if s.get("kind") == "exterior" else s.get("sky")
    k = s.get("kind")
    if k == "exterior":
        return _exterior(s, seed)
    if k == "plain":
        return _plain(s, seed)
    return _interior(s, seed)


def _plain(s, seed):
    c = s.get("color", "#f6f3ec")
    x0, y0, w, h = VB
    far = [f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="{c}"/>']
    tex = s.get("texture")
    r = _rnd(seed)
    if tex == "wood":
        for q in range(14):
            y = y0 + q * h / 14
            far.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x0 + w}" y2="{y:.1f}" stroke="{shade(c, .8)}" stroke-width="5"/>')
            for _ in range(3):
                xx = x0 + r.uniform(0, w)
                far.append(f'<path d="M{xx:.1f},{y + 20:.1f} q60,-10 120,0" stroke="{shade(c, .88)}" stroke-width="3" fill="none"/>')
    elif tex == "paper":
        for q in range(30):
            far.append(f'<line x1="{x0}" y1="{y0 + q * 42}" x2="{x0 + w}" y2="{y0 + q * 42}" stroke="#d9cfb6" stroke-width="2"/>')
    return dict(far="".join(far), mid="", near="", ground=900)


def _interior(s, seed):
    r = _rnd(seed)
    x0, y0, w, h = VB
    wc = s.get("wall_color", "#e8dcc4")
    gy = GY
    far = [f'<rect x="{x0}" y="{y0}" width="{w}" height="{gy - y0 + 20}" fill="{wc}"/>']
    wall = s.get("wall", "plain")
    if wall == "wood":
        for q in range(int(w / 70) + 1):
            far.append(f'<line x1="{x0 + q * 70}" y1="{y0}" x2="{x0 + q * 70}" y2="{gy}" stroke="{shade(wc, .85)}" stroke-width="4"/>')
    elif wall == "stripes":
        for q in range(int(w / 90) + 1):
            far.append(f'<rect x="{x0 + q * 90}" y="{y0}" width="36" height="{gy - y0}" fill="{shade(wc, .93)}"/>')
    elif wall == "panel":
        far.append(f'<rect x="{x0}" y="{gy - 330}" width="{w}" height="330" fill="{shade(wc, .82)}"/>')
        far.append(f'<rect x="{x0}" y="{gy - 345}" width="{w}" height="20" fill="{shade(wc, .7)}" stroke="{INK}" stroke-width="4"/>')
        for q in range(int(w / 240) + 1):
            far.append(f'<rect x="{x0 + 30 + q * 240}" y="{gy - 300}" width="190" height="240" fill="none" stroke="{shade(wc, .7)}" stroke-width="4"/>')
    elif wall == "brick":
        for q in range(int((gy - y0) / 44) + 1):
            y = y0 + q * 44
            far.append(f'<line x1="{x0}" y1="{y}" x2="{x0 + w}" y2="{y}" stroke="{shade(wc, .8)}" stroke-width="3"/>')
            off = 0 if q % 2 else 60
            for c in range(int(w / 120) + 1):
                far.append(f'<line x1="{x0 + off + c * 120}" y1="{y}" x2="{x0 + off + c * 120}" y2="{y + 44}" stroke="{shade(wc, .8)}" stroke-width="3"/>')
    elif wall == "tiles":
        for q in range(int((gy - y0) / 70) + 1):
            far.append(f'<line x1="{x0}" y1="{y0 + q * 70}" x2="{x0 + w}" y2="{y0 + q * 70}" stroke="{shade(wc, .9)}" stroke-width="3"/>')
        for c in range(int(w / 70) + 1):
            far.append(f'<line x1="{x0 + c * 70}" y1="{y0}" x2="{x0 + c * 70}" y2="{gy}" stroke="{shade(wc, .9)}" stroke-width="3"/>')
    elif wall == "wallpaper":
        for q in range(int((gy - y0) / 80) + 1):
            for c in range(int(w / 80) + 1):
                far.append(f'<circle cx="{x0 + c * 80 + (40 if q % 2 else 0)}" cy="{y0 + q * 80}" r="6" fill="{shade(wc, .9)}"/>')
    elif wall == "foam":
        for q in range(int((gy - y0) / 120) + 1):
            for c in range(int(w / 120) + 1):
                xx, yy = x0 + c * 120, y0 + 80 + q * 120
                k_ = .9 if (q + c) % 2 else 1.08
                far.append(f'<rect x="{xx + 6}" y="{yy + 6}" width="108" height="108" rx="10" fill="{shade(wc, k_)}"/>')
                for l in range(1, 4):
                    if (q + c) % 2:
                        far.append(f'<line x1="{xx + 6 + l * 27}" y1="{yy + 12}" x2="{xx + 6 + l * 27}" y2="{yy + 108}" stroke="{shade(wc, .75)}" stroke-width="3"/>')
                    else:
                        far.append(f'<line x1="{xx + 12}" y1="{yy + 6 + l * 27}" x2="{xx + 108}" y2="{yy + 6 + l * 27}" stroke="{shade(wc, .8)}" stroke-width="3"/>')
    elif wall in ("palace", "stone", "glass"):
        far.append(SM.wall(wall, x0, y0, w, gy, wc) or "")
    elif wall == "curtain":
        for q in range(int(w / 110) + 1):
            far.append(f'<rect x="{x0 + q * 110}" y="{y0}" width="55" height="{gy - y0}" fill="{shade(wc, .85)}"/>')
        far.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="150" fill="{shade(wc, .7)}"/>')
        for q in range(5):
            far.append(f'<path d="M{200 + q * 380},{y0} L{120 + q * 380},{gy} L{280 + q * 380},{gy} Z" fill="#fff8d8" opacity=".07"/>')
    far.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="70" fill="{shade(wc, .85)}"/>')
    # decor on the wall
    decor = list(s.get("decor") or [])
    slots = [(-0.0, 0), (1, 0)]
    win = s.get("window", "day")
    if win not in ("none", None, False):
        far.append(_window(1180, 150, 470, 330, win, True, False, seed))
    if s.get("door"):
        far.append(f'<rect x="80" y="{gy - 520}" width="250" height="520" fill="#8a5a36" stroke="{INK}" stroke-width="6"/>'
                   f'<circle cx="290" cy="{gy - 260}" r="12" fill="#e8c33c" stroke="{INK}" stroke-width="3"/>')
    big_sign = s.get("sign")
    xl = 140
    for d in decor:
        name, _, arg = str(d).partition(":")
        name = name.strip().lower()
        if name == "clock":
            tick = any(str(x).startswith("ticker") for x in decor)
            far.append(_clock(1000 if win not in ("none", None) else (1700 if tick else 1650), 330 if tick else 160))
        elif name in ("frame", "frame2"):
            far.append(_frame(xl, 170, 170, 210, r.randint(0, 3)))
            xl += 230
        elif name == "sign":
            t = big_sign or arg or ""
            if t:
                far.append(_sign(560, 70, 800, 110, t, "#2f3d5c" if "bank" not in t.lower() else "#2f3d5c", "#ffffff"))
                big_sign = None
        elif name == "chalkboard":
            far.append(_chalkboard(450, 140, 900, 360, arg or s.get("board", "")))
        elif name == "shelves":
            far.append(_shelves(-60, 120, 900, 560, arg or "jars", seed))
            far.append(_shelves(1060, 120, 900, 560, arg or "jars", seed + 1))
        elif name == "bookshelf":
            far.append(_shelves(xl, 120, 380, 600, "books", seed))
            xl += 420
        elif name == "poster":
            far.append(f'<rect x="{xl}" y="170" width="220" height="300" fill="#f4f1ea" stroke="{INK}" stroke-width="5"/>'
                       + _txt(xl + 110, 320, (arg or "WANTED").upper(), _fit(arg or "WANTED", 190, 46)))
            xl += 260
        elif name == "calendar":
            far.append(_calendar(1700, 200, arg or "1956"))
        elif name == "ticker":
            far.append(_ticker(140, 90, 1640, 110, arg or "DOW ▲ 312.40"))
        elif name == "board":
            far.append(_quote_board(360, 240, 1200, 310, seed))
        elif name == "menu":
            far.append(_menu(140, 110, 520, 360, None))
        elif name == "neon":
            t = (big_sign or arg or "ON AIR").upper()
            big_sign = None
            fs = _fit(t, 760, 110)
            nx = 470                      # left of centre: never behind a close-up head
            far.append(f'<rect x="{nx - 400}" y="120" width="800" height="170" rx="30" fill="#1a1c26" stroke="{INK}" stroke-width="6"/>'
                       + _txt(nx, 238, t, fs, "#ff4fa0", "Bangers", "400", extra='stroke="#ff4fa0" stroke-width="10" stroke-opacity=".35"')
                       + _txt(nx, 238, t, fs, "#ffd6ec", "Bangers", "400"))
        elif name == "tubes":             # neon light tubes + soft glows: colour behind the hosts' heads
            for tx, col in ((760, "#ff4fa0"), (1160, "#3fd0ff"), (1560, "#ffb84a")):
                far.append(f'<ellipse cx="{tx}" cy="420" rx="150" ry="300" fill="{col}" opacity=".10"/>'
                           f'<rect x="{tx - 9}" y="170" width="18" height="460" rx="9" fill="{col}"/>'
                           f'<rect x="{tx - 4}" y="180" width="8" height="440" rx="4" fill="#ffffff" opacity=".6"/>')
            for q in range(9):
                bx, by = 620 + q * 90, 470 + (q % 3) * 60
                far.append(f'<circle cx="{bx}" cy="{by}" r="{14 + (q % 4) * 5}" fill="{("#ff4fa0", "#3fd0ff", "#ffe135")[q % 3]}" opacity=".18"/>')
        elif name == "plant":
            px_ = 1760 if win in ("none", None) else 120
            far.append(f'<rect x="{px_ - 50}" y="{gy - 150}" width="100" height="130" rx="10" fill="#c96f4a" stroke="{INK}" stroke-width="5"/>'
                       + "".join(f'<path d="M{px_},{gy - 150} Q{px_ + a_ * 1.6},{gy - 330} {px_ + a_ * 2.4},{gy - 420 + abs(a_) * 1.5} Q{px_ + a_ * .6},{gy - 300} {px_},{gy - 150} Z" fill="#4f9a5e" stroke="{INK}" stroke-width="4"/>'
                                 for a_ in (-70, -30, 10, 50, 85)))
        elif name == "shelf_glow":
            far.append(f'<rect x="100" y="380" width="340" height="22" fill="#6b4a32" stroke="{INK}" stroke-width="4"/>'
                       f'<rect x="100" y="400" width="340" height="8" fill="#ffb84a" opacity=".55"/>'
                       f'<rect x="130" y="300" width="60" height="80" fill="#e0ad3a" stroke="{INK}" stroke-width="4"/>'
                       f'<circle cx="260" cy="345" r="34" fill="#4aa3c9" stroke="{INK}" stroke-width="4"/>'
                       f'<rect x="330" y="320" width="80" height="60" fill="#c4453a" stroke="{INK}" stroke-width="4"/>')
        elif name == "flag":
            far.append(f'<rect x="1790" y="160" width="10" height="560" fill="#8a7a5a"/><path d="M1800,170 L1980,180 L1980,300 L1800,290 Z" fill="#3f5f9a" stroke="{INK}" stroke-width="4"/>'
                       f'<path d="M1800,230 L1980,240" stroke="#c4453a" stroke-width="14"/>')
        elif name == "chart":
            far.append(f'<rect x="{xl}" y="150" width="380" height="270" fill="#fbf8f0" stroke="{INK}" stroke-width="5"/>'
                       f'<polyline points="{xl + 30},390 {xl + 120},340 {xl + 200},360 {xl + 270},260 {xl + 350},190" fill="none" stroke="#3f8a5a" stroke-width="8"/>')
            xl += 420
        else:
            v = SM.decor(name, arg if name != "logo" else (arg or s.get("_show") or ""), gy, seed)
            if v:
                far.append(v)
    if big_sign:
        far.append(_sign(560, 70, 800, 110, big_sign, "#c4453a", "#ffffff"))
    # floor
    fl = s.get("floor", "wood")
    fc = {"wood": "#a8784e", "checker": "#f2efe6", "tile": "#d9dcd6", "carpet": "#8c6a5a", "concrete": "#9a9a94"}.get(fl, "#a8784e")
    far.append(f'<rect x="{x0}" y="{gy - 20}" width="{w}" height="{y0 + h - gy + 20}" fill="{fc}"/>')
    far.append(f'<rect x="{x0}" y="{gy - 26}" width="{w}" height="22" fill="{shade(wc, .6)}" stroke="{INK}" stroke-width="5"/>')
    if fl == "wood":
        for q in range(1, 6):
            yy = gy + q * 42
            far.append(f'<line x1="{x0}" y1="{yy}" x2="{x0 + w}" y2="{yy}" stroke="{shade(fc, .82)}" stroke-width="4"/>')
            for c in range(10):
                xx = x0 + (c + .5 * (q % 2)) * 240
                far.append(f'<line x1="{xx}" y1="{yy - 42}" x2="{xx}" y2="{yy}" stroke="{shade(fc, .82)}" stroke-width="3"/>')
    elif fl == "checker":
        n = 16
        for q in range(5):
            y1, y2 = gy - 4 + q * 56, gy - 4 + (q + 1) * 56
            for c in range(-6, n + 6):
                if (c + q) % 2 == 0:
                    def px(c_, y_):
                        return W / 2 + (c_ * (W / n) - W / 2) * (1 + (y_ - gy) / 380)
                    far.append(f'<path d="M{px(c, y1):.1f},{y1} L{px(c + 1, y1):.1f},{y1} L{px(c + 1, y2):.1f},{y2} L{px(c, y2):.1f},{y2} Z" fill="#2d2d31" opacity=".85"/>')
    elif fl == "tile":
        for q in range(5):
            far.append(f'<line x1="{x0}" y1="{gy + q * 56}" x2="{x0 + w}" y2="{gy + q * 56}" stroke="{shade(fc, .85)}" stroke-width="3"/>')
    # mid: furniture (in front of the wall, behind people)
    mid = []
    fur = str(s.get("furniture", "none")).lower()
    if fur == "desk":
        mid.append(_desk(W * .5, gy - 10, 820))
    elif fur in ("counter", "counter_red", "glass_counter"):
        mid.append(_counter(W * .5, gy - 10, 1700, "#c4453a" if fur == "counter_red" else ("#e8e1d0" if fur == "glass_counter" else "#8a5a36"),
                            "#f4f1ea", glass=(fur == "glass_counter")))
    elif fur in ("table", "table_red"):
        if fur == "table_red":
            mid.append(f'<rect x="{W * .2}" y="{gy - 230}" width="{W * .6}" height="300" fill="#a8323a" stroke="{INK}" stroke-width="6"/>'
                       f'<rect x="{W * .2 - 20}" y="{gy - 250}" width="{W * .6 + 40}" height="30" fill="#c4453a" stroke="{INK}" stroke-width="6"/>')
        else:
            mid.append(_table(W * .5, gy - 20, 900))
    elif fur == "couch":
        mid.append(_couch(W * .5, gy - 10))
    elif fur == "podium":
        mid.append(_podium(W * .5, gy - 20))
    elif fur == "chairs":
        mid.append(_chairs(gy - 10, 7))
    elif fur == "bed":
        mid.append(_bed(W * .62, gy + 10))
    elif fur == "podcast_desk":
        mid.append(_podcast_desk(W * .5, gy, show=s.get("_show") or ""))
    elif fur == "register":
        mid.append(_register(W * .7, gy))
    else:
        v = SM.furniture(fur, W, gy, s.get("_show") or "")
        if v:
            mid.append(v)
    near = []
    if wall == "curtain":
        for k, xx in ((1, x0), (-1, x0 + w)):
            near.append(f'<path d="M{xx},{y0} L{xx + k * 330},{y0} Q{xx + k * 200},{gy * .6} {xx + k * 120},{y0 + h} L{xx},{y0 + h} Z" fill="#8a2a2a" stroke="{INK}" stroke-width="6"/>')
    return dict(far="".join(far), mid="".join(mid), near="".join(near), ground=gy)


def _exterior(s, seed):
    r = _rnd(seed)
    x0, y0, w, h = VB
    gy = GY
    sky = s.get("sky", "day")
    top, bot = {"day": ("#8cc8f0", "#e3f3fb"), "dusk": ("#6a6aa8", "#ffc38a"), "night": ("#101730", "#2e3b66"),
                "overcast": ("#9ea8b2", "#dfe3e6"), "snow": ("#b7c4d0", "#edf1f4")}.get(sky, ("#8cc8f0", "#e3f3fb"))
    gid = f"sky{seed}"
    far = [f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bot}"/></linearGradient></defs>',
           f'<rect x="{x0}" y="{y0}" width="{w}" height="{gy - y0}" fill="url(#{gid})"/>']
    if sky == "day":
        far.append(f'<circle cx="1640" cy="170" r="70" fill="#ffe27a" stroke="#f3c94a" stroke-width="6"/>')
        for q in range(3):
            cx, cy = r.uniform(100, 1500), r.uniform(80, 260)
            far.append("".join(f'<ellipse cx="{cx + k * 60}" cy="{cy + (0 if k else -20)}" rx="{90 - abs(k) * 20}" ry="{40}" fill="#fff" opacity=".9"/>' for k in (-1, 0, 1)))
    elif sky == "dusk":
        far.append(f'<circle cx="1500" cy="{gy - 220}" r="110" fill="#ffd27a" opacity=".95"/>')
    elif sky == "night":
        far.append(f'<circle cx="1640" cy="170" r="60" fill="#f4efd8"/>')
        for q in range(70):
            far.append(f'<circle cx="{r.uniform(x0, x0 + w):.1f}" cy="{r.uniform(y0, gy - 300):.1f}" r="{r.uniform(1.5, 3.5):.1f}" fill="#fff6d8"/>')
    fs = s.get("far", "city")
    if fs == "city":
        x = x0
        while x < x0 + w:
            bw, bh = r.uniform(80, 180), r.uniform(150, 420)
            c = "#9fb2c4" if sky not in ("night",) else "#273050"
            far.append(f'<rect x="{x:.1f}" y="{gy - 120 - bh:.1f}" width="{bw:.1f}" height="{bh + 120:.1f}" fill="{c}" opacity=".9"/>')
            x += bw + r.uniform(0, 20)
    elif fs in ("hills", "dunes"):
        c = "#9bc48a" if fs == "hills" else "#e8c98a"
        pts = " ".join(f"{x0 + q * w / 12:.1f},{gy - 160 - 90 * math.sin(q * .9 + seed):.1f}" for q in range(13))
        far.append(f'<polygon points="{x0},{gy} {pts} {x0 + w},{gy}" fill="{c}" stroke="{INK}" stroke-width="5"/>')
    elif fs == "trees":
        for q in range(16):
            xx = x0 + q * w / 15
            far.append(f'<circle cx="{xx:.1f}" cy="{gy - 210:.1f}" r="{r.uniform(80, 120):.1f}" fill="#7fb582" opacity=".9"/>')
    elif fs in ("istanbul", "mountains", "medieval", "palms"):
        far.append(SM.far(fs, gy, x0, w, sky, seed))
    elif fs == "sea":
        far.append(f'<rect x="{x0}" y="{gy - 260}" width="{w}" height="260" fill="#5f9fcc"/>')
        for q in range(12):
            far.append(f'<path d="M{r.uniform(x0, x0 + w):.1f},{gy - r.uniform(30, 240):.1f} q30,-12 60,0" stroke="#d8eef8" stroke-width="5" fill="none"/>')
    # ground
    gr = s.get("ground", "road")
    gc = {"road": "#8d8f93", "grass": "#86b96a", "snow": "#f4f6f8", "sand": "#ecd29a", "plaza": "#c9c3b4", "dirt": "#b8936a", "rails": "#9a8a74"}.get(gr, "#8d8f93")
    ground = [f'<rect x="{x0}" y="{gy - 20}" width="{w}" height="{y0 + h - gy + 20}" fill="{gc}" stroke="{INK}" stroke-width="5"/>']
    if gr == "road":
        ground.append(f'<rect x="{x0}" y="{gy - 20}" width="{w}" height="70" fill="#cfc9bb" stroke="{INK}" stroke-width="5"/>')
        for q in range(10):
            ground.append(f'<rect x="{x0 + 60 + q * 240}" y="{gy + 150}" width="130" height="16" fill="#f2efe6"/>')
    elif gr == "rails":
        for q in range(30):
            ground.append(f'<rect x="{x0 + q * 80}" y="{gy + 40}" width="34" height="60" fill="#6b5040"/>')
        ground.append(f'<rect x="{x0}" y="{gy + 50}" width="{w}" height="12" fill="#55575c"/><rect x="{x0}" y="{gy + 82}" width="{w}" height="12" fill="#55575c"/>')
    elif gr == "grass":
        for q in range(60):
            xx, yy = r.uniform(x0, x0 + w), r.uniform(gy + 10, y0 + h)
            ground.append(f'<path d="M{xx:.1f},{yy:.1f} l6,-16 l6,16" stroke="#6a9e55" stroke-width="3" fill="none"/>')
    far.extend(ground)
    # buildings
    mid = []
    bl = list(s.get("buildings") or [])
    n = len(bl)
    sign = s.get("sign")
    for i, b in enumerate(bl):
        name, _, arg = str(b).partition(":")
        name = name.lower()
        text = arg or (sign if i == (n // 2 if n else 0) else "") or ""
        cx = W * (i + .5) / max(1, n) if n > 1 else W * .5
        if name == "house":
            mid.append(_house(cx - 230, gy, 460, 320, r.choice(["#e8d7b8", "#d9c3a2", "#f0e2c8", "#c9d7e2"]), r.choice(["#9a4a3a", "#5a4a42", "#3f5f6a"]), seed + i))
        elif name in ("shop", "store", "diner", "fastfood"):
            ww = min(900, W / max(1, n) - 40) if n > 1 else 1100
            mid.append(_storefront(cx - ww / 2, gy, ww, 520 if name != "fastfood" else 560, text or ("SHOP" if name != "fastfood" else "BURGERS"),
                                   r.choice(["#e8d7b8", "#f0e2c8", "#d6c8b0"]) if name != "fastfood" else "#f4efe2",
                                   r.choice(["#c4453a", "#3f6fa0", "#3f8a5a"]), "fastfood" if name == "fastfood" else "shop"))
        elif name == "tower":
            mid.append(_tower(cx - 200, gy, 400, r.uniform(620, 820), r.choice(["#c9d3dc", "#d9d2c2", "#b8c4cf"]), seed + i))
        elif name == "factory":
            mid.append(_factory(cx - 560, gy, 1120, 400, text or "MILL"))
        elif name == "bank":
            mid.append(_bank(cx - 420, gy, 840, 460, text or "BANK"))
        elif name == "school":
            mid.append(_school(cx - 480, gy, 960, 430, text or "SCHOOL"))
        elif name == "warehouse":
            mid.append(f'<rect x="{cx - 450}" y="{gy - 330}" width="900" height="330" fill="#9a8a74" stroke="{INK}" stroke-width="6"/>'
                       f'<path d="M{cx - 470},{gy - 330} L{cx},{gy - 430} L{cx + 470},{gy - 330} Z" fill="#7a6a58" stroke="{INK}" stroke-width="6"/>'
                       f'<rect x="{cx - 150}" y="{gy - 220}" width="300" height="220" fill="#5a5048" stroke="{INK}" stroke-width="5"/>')
        elif name == "barn":
            mid.append(f'<rect x="{cx - 260}" y="{gy - 340}" width="520" height="340" fill="#b5463a" stroke="{INK}" stroke-width="6"/>'
                       f'<path d="M{cx - 290},{gy - 340} L{cx},{gy - 520} L{cx + 290},{gy - 340} Z" fill="#8a3a2f" stroke="{INK}" stroke-width="6"/>'
                       f'<rect x="{cx - 110}" y="{gy - 230}" width="220" height="230" fill="#f4f1ea" stroke="{INK}" stroke-width="5"/>'
                       f'<path d="M{cx - 110},{gy - 230} L{cx + 110},{gy} M{cx + 110},{gy - 230} L{cx - 110},{gy}" stroke="#b5463a" stroke-width="10"/>')
        elif name == "church":
            mid.append(f'<rect x="{cx - 200}" y="{gy - 380}" width="400" height="380" fill="#efe6d4" stroke="{INK}" stroke-width="6"/>'
                       f'<rect x="{cx - 60}" y="{gy - 640}" width="120" height="260" fill="#efe6d4" stroke="{INK}" stroke-width="6"/>'
                       f'<path d="M{cx - 80},{gy - 640} L{cx},{gy - 780} L{cx + 80},{gy - 640} Z" fill="#5a4a42" stroke="{INK}" stroke-width="6"/>')
        else:
            v = SM.building(name, cx, gy, text, seed + i, n)
            if v:
                mid.append(v)
    near = []
    for i, nm in enumerate(s.get("near") or []):
        nm = str(nm).lower()
        side = -1 if i % 2 == 0 else 1
        x = (-40 if side < 0 else W + 40)
        if nm == "lamp":
            near.append(_lamp(x + (120 if side < 0 else -120), gy + 160))
        elif nm == "tree":
            near.append(_tree(x + (60 if side < 0 else -60), gy + 170, 1.2))
        elif nm == "bush":
            near.append(_bush(x + (80 if side < 0 else -80), gy + 150, 1.3))
        elif nm == "fence":
            near.append(_fence(x0, x0 + w, gy + 170))
        elif nm == "car":
            near.append(car(x + (200 if side < 0 else -200), gy + 200, r.choice(["#9fb7c9", "#c4453a", "#e8c33c"]), 1.1, side > 0))
        elif nm == "hydrant":
            near.append(f'<rect x="{x - 30}" y="{gy + 60}" width="60" height="110" rx="14" fill="#c4453a" stroke="{INK}" stroke-width="5"/>')
        elif nm in ("camel", "horse", "elephant", "ox", "dog"):
            from . import props_more as PM
            sc = 2.6
            ax = x + (260 if side < 0 else -260)
            flip = -1 if side > 0 else 1
            near.append(f'<g transform="translate({ax:.1f},{gy + 190}) scale({sc * flip},{sc}) translate(-100,-182)">{PM.ANIMALS[nm](0)}</g>')
        else:
            v = SM.near(nm, x + (150 if side < 0 else -150), gy, side, seed + i)
            if v:
                near.append(v)
    return dict(far="".join(far), mid="".join(mid), near="".join(near), ground=gy)
