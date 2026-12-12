"""Extra scenery for sets.py: empires & history (palace, mosque, bazaar, castle, caravan, harbor, battlefield, village),
and modern business (tech office, trading floor, website wall). Every function returns an SVG body in stage units."""
import math
from .svg import INK, esc, shade


def _r(seed):
    import random
    return random.Random(seed)


def _t(x, y, t, size, fill=INK, font="Oswald", weight="700"):
    return f'<text x="{x}" y="{y}" font-family="{font}" font-weight="{weight}" font-size="{size}" fill="{fill}" text-anchor="middle">{esc(str(t))}</text>'


# ------------------------------------------------------------------ far backgrounds (exterior)
def far(kind, gy, x0, w, sky, seed):
    r = _r(seed)
    o = []
    night = sky == "night"
    if kind == "istanbul":                      # domes + minarets on the skyline, a strip of sea
        o.append(f'<rect x="{x0}" y="{gy - 150}" width="{w}" height="150" fill="#5f9fcc"/>')
        c = "#6c7f98" if not night else "#232c48"
        for cx, rw in ((260, 170), (900, 260), (1560, 200)):
            base = gy - 150
            o.append(f'<rect x="{cx - rw}" y="{base - 120}" width="{rw * 2}" height="120" fill="{c}"/>'
                     f'<path d="M{cx - rw * .8},{base - 120} Q{cx},{base - 120 - rw * 1.05} {cx + rw * .8},{base - 120} Z" fill="{c}"/>'
                     f'<path d="M{cx - rw * 1.1},{base - 60} Q{cx - rw * .8},{base - 150} {cx - rw * .5},{base - 60} Z M{cx + rw * .5},{base - 60} Q{cx + rw * .8},{base - 150} {cx + rw * 1.1},{base - 60} Z" fill="{c}"/>')
            for k in (-1.25, 1.25, -1.6, 1.6):
                mx = cx + rw * k
                o.append(f'<rect x="{mx - 9}" y="{base - 330}" width="18" height="330" fill="{c}"/><path d="M{mx - 12},{base - 330} L{mx},{base - 400} L{mx + 12},{base - 330} Z" fill="{c}"/>'
                         f'<rect x="{mx - 14}" y="{base - 250}" width="28" height="10" fill="{c}"/>')
        for q in range(10):
            o.append(f'<path d="M{r.uniform(x0, x0 + w):.1f},{gy - r.uniform(20, 130):.1f} q30,-10 60,0" stroke="#d8eef8" stroke-width="5" fill="none"/>')
    elif kind == "mountains":
        pts = []
        for q in range(14):
            pts.append(f"{x0 + q * w / 13:.1f},{gy - 160 - (330 if q % 2 else 120) - r.uniform(0, 90):.1f}")
        o.append(f'<polygon points="{x0},{gy} {" ".join(pts)} {x0 + w},{gy}" fill="#8f9fb0" stroke="{INK}" stroke-width="5"/>')
        for p in pts[1::2]:
            x, y = map(float, p.split(","))
            o.append(f'<path d="M{x - 40},{y + 60} L{x},{y} L{x + 40},{y + 60} Q{x},{y + 40} {x - 40},{y + 60} Z" fill="#f4f6f8"/>')
    elif kind == "medieval":                    # far town walls + towers
        c = "#a9a294" if not night else "#2e3450"
        o.append(f'<rect x="{x0}" y="{gy - 260}" width="{w}" height="260" fill="{c}"/>')
        for q in range(int(w / 70)):
            o.append(f'<rect x="{x0 + q * 70}" y="{gy - 290}" width="40" height="34" fill="{c}"/>')
        for q in range(5):
            tx = x0 + 200 + q * w / 5
            o.append(f'<rect x="{tx}" y="{gy - 460}" width="120" height="460" fill="{shade(c, .9)}"/><path d="M{tx - 14},{gy - 460} L{tx + 60},{gy - 560} L{tx + 134},{gy - 460} Z" fill="#7a3a32"/>')
    elif kind == "palms":
        o.append(f'<polygon points="{x0},{gy} {x0},{gy - 180} {x0 + w * .3},{gy - 230} {x0 + w * .7},{gy - 170} {x0 + w},{gy - 220} {x0 + w},{gy}" fill="#e8c98a" stroke="{INK}" stroke-width="5"/>')
        for q in range(6):
            o.append(palm(x0 + 180 + q * w / 6 + r.uniform(-60, 60), gy - 160, .6))
    return "".join(o)


def palm(x, gy, s=1.0):
    o = [f'<path d="M{x},{gy} Q{x + 30 * s},{gy - 200 * s} {x + 10 * s},{gy - 380 * s}" fill="none" stroke="{INK}" stroke-width="{34 * s:.1f}" stroke-linecap="round"/>'
         f'<path d="M{x},{gy} Q{x + 30 * s},{gy - 200 * s} {x + 10 * s},{gy - 380 * s}" fill="none" stroke="#9a6a40" stroke-width="{24 * s:.1f}" stroke-linecap="round"/>']
    tx, ty = x + 10 * s, gy - 380 * s
    for a in (-160, -120, -60, -20, 20, 200):
        ex, ey = tx + math.cos(math.radians(a)) * 190 * s, ty + math.sin(math.radians(a)) * 110 * s + 50 * s
        o.append(f'<path d="M{tx},{ty} Q{(tx + ex) / 2},{ty - 60 * s} {ex:.1f},{ey:.1f} Q{(tx + ex) / 2},{ty - 10 * s} {tx},{ty} Z" fill="#4f9a5e" stroke="{INK}" stroke-width="{5 * s:.1f}"/>')
    return "".join(o)


# ------------------------------------------------------------------ buildings (exterior, mid layer)
def building(name, cx, gy, text, seed, n):
    r = _r(seed)
    span = 1920 / max(1, n)
    if name == "palace":
        w = min(1500, span * 1.1)
        o = [f'<rect x="{cx - w / 2}" y="{gy - 360}" width="{w}" height="360" fill="#f1e8d6" stroke="{INK}" stroke-width="6"/>',
             f'<rect x="{cx - w / 2 - 14}" y="{gy - 380}" width="{w + 28}" height="26" fill="#c9b89a" stroke="{INK}" stroke-width="5"/>']
        dw = w * .28
        o.append(f'<rect x="{cx - dw * .7}" y="{gy - 470}" width="{dw * 1.4}" height="100" fill="#f1e8d6" stroke="{INK}" stroke-width="6"/>'
                 f'<path d="M{cx - dw * .7},{gy - 470} Q{cx},{gy - 470 - dw * 1.05} {cx + dw * .7},{gy - 470} Z" fill="#7fa6a8" stroke="{INK}" stroke-width="6"/>'
                 f'<path d="M{cx},{gy - 470 - dw * .53} L{cx},{gy - 470 - dw * .53 - 60}" stroke="{INK}" stroke-width="6"/>'
                 f'<path d="M{cx - 12},{gy - 470 - dw * .53 - 74} A14,14 0 1 0 {cx + 10},{gy - 470 - dw * .53 - 64}" fill="none" stroke="#d9a740" stroke-width="6"/>')
        for k in (-1, 1):                        # side domes + minarets
            sx = cx + k * w * .3
            o.append(f'<path d="M{sx - 110},{gy - 380} Q{sx},{gy - 540} {sx + 110},{gy - 380} Z" fill="#7fa6a8" stroke="{INK}" stroke-width="6"/>')
            mx = cx + k * (w / 2 + 40)
            o.append(f'<rect x="{mx - 22}" y="{gy - 720}" width="44" height="720" fill="#f1e8d6" stroke="{INK}" stroke-width="5"/>'
                     f'<rect x="{mx - 34}" y="{gy - 560}" width="68" height="18" fill="#c9b89a" stroke="{INK}" stroke-width="4"/>'
                     f'<path d="M{mx - 26},{gy - 720} L{mx},{gy - 850} L{mx + 26},{gy - 720} Z" fill="#7fa6a8" stroke="{INK}" stroke-width="5"/>')
        na = 7
        for q in range(na):
            ax = cx - w / 2 + (q + .5) * w / na
            o.append(f'<path d="M{ax - 50},{gy} L{ax - 50},{gy - 170} Q{ax},{gy - 250} {ax + 50},{gy - 170} L{ax + 50},{gy} Z" fill="{"#3a4a6a" if q == na // 2 else "#d9c9aa"}" stroke="{INK}" stroke-width="5"/>')
            o.append(f'<path d="M{ax - 28},{gy - 300} L{ax - 28},{gy - 270} L{ax + 28},{gy - 270} L{ax + 28},{gy - 300} Q{ax},{gy - 330} {ax - 28},{gy - 300} Z" fill="#5f8fa8" stroke="{INK}" stroke-width="4"/>')
        if text:
            o.append(f'<rect x="{cx - 220}" y="{gy - 366}" width="440" height="0" />')
        return "".join(o)
    if name == "mosque":
        w = min(900, span * .95)
        o = [f'<rect x="{cx - w / 2}" y="{gy - 280}" width="{w}" height="280" fill="#efe6d4" stroke="{INK}" stroke-width="6"/>',
             f'<path d="M{cx - w * .34},{gy - 280} Q{cx},{gy - 280 - w * .5} {cx + w * .34},{gy - 280} Z" fill="#6f9aa8" stroke="{INK}" stroke-width="6"/>',
             f'<path d="M{cx},{gy - 280 - w * .25} L{cx},{gy - 280 - w * .25 - 50}" stroke="{INK}" stroke-width="5"/>',
             f'<path d="M{cx - 60},{gy} L{cx - 60},{gy - 150} Q{cx},{gy - 230} {cx + 60},{gy - 150} L{cx + 60},{gy} Z" fill="#3a4a6a" stroke="{INK}" stroke-width="5"/>']
        for k in (-1, 1):
            mx = cx + k * (w / 2 + 30)
            o.append(f'<rect x="{mx - 18}" y="{gy - 640}" width="36" height="640" fill="#efe6d4" stroke="{INK}" stroke-width="5"/>'
                     f'<path d="M{mx - 22},{gy - 640} L{mx},{gy - 750} L{mx + 22},{gy - 640} Z" fill="#6f9aa8" stroke="{INK}" stroke-width="5"/>')
        return "".join(o)
    if name in ("bazaar", "stall", "market"):
        w = min(600, span * .9)
        aw = r.choice(["#c4453a", "#3f6fa0", "#3f8a5a", "#d9a740", "#8a3a6a"])
        o = [f'<rect x="{cx - w / 2}" y="{gy - 300}" width="{w}" height="300" fill="#d9c39a" stroke="{INK}" stroke-width="6"/>',
             f'<path d="M{cx - w / 2 - 40},{gy - 300} L{cx + w / 2 + 40},{gy - 300} L{cx + w / 2},{gy - 400} L{cx - w / 2},{gy - 400} Z" fill="{aw}" stroke="{INK}" stroke-width="6"/>']
        for q in range(6):
            o.append(f'<path d="M{cx - w / 2 - 40 + q * (w + 80) / 6},{gy - 300} q{(w + 80) / 12},40 {(w + 80) / 6},0" fill="{shade(aw, .8)}" stroke="{INK}" stroke-width="4"/>')
        o.append(f'<rect x="{cx - w / 2 + 10}" y="{gy - 130}" width="{w - 20}" height="40" fill="#8a5a36" stroke="{INK}" stroke-width="5"/>')
        for q in range(int(w / 70)):                      # goods: spice mounds, pots, rugs
            gx = cx - w / 2 + 50 + q * 70
            col = r.choice(["#c4453a", "#e8a33a", "#f2c33a", "#7a4a2e", "#5aa36b", "#b04a8a"])
            o.append(f'<path d="M{gx - 26},{gy - 130} Q{gx},{gy - 190} {gx + 26},{gy - 130} Z" fill="{col}" stroke="{INK}" stroke-width="4"/>')
        for q in range(3):
            rx = cx - w / 2 + 40 + q * (w - 80) / 3
            col = r.choice(["#a8323a", "#2f4f8a", "#3f8a5a"])
            o.append(f'<rect x="{rx}" y="{gy - 290}" width="{(w - 80) / 3 - 20}" height="130" fill="{col}" stroke="{INK}" stroke-width="4"/>'
                     f'<rect x="{rx + 14}" y="{gy - 276}" width="{(w - 80) / 3 - 48}" height="102" fill="none" stroke="#f2c33a" stroke-width="4"/>')
        if text:
            o.append(f'<rect x="{cx - 150}" y="{gy - 462}" width="300" height="58" rx="8" fill="#f4efe2" stroke="{INK}" stroke-width="5"/>' + _t(cx, gy - 420, text.upper()[:14], 36, "#8a3a2a"))
        return "".join(o)
    if name == "castle":
        w = min(1300, span * 1.1)
        c = "#c9c3b4"
        o = [f'<rect x="{cx - w / 2}" y="{gy - 420}" width="{w}" height="420" fill="{c}" stroke="{INK}" stroke-width="6"/>']
        for q in range(int(w / 70)):
            o.append(f'<rect x="{cx - w / 2 + q * 70}" y="{gy - 456}" width="40" height="40" fill="{c}" stroke="{INK}" stroke-width="5"/>')
        for k in (-1, 1):
            tx = cx + k * w / 2
            o.append(f'<rect x="{tx - 110}" y="{gy - 640}" width="220" height="640" fill="{shade(c, .92)}" stroke="{INK}" stroke-width="6"/>'
                     f'<path d="M{tx - 130},{gy - 640} L{tx},{gy - 820} L{tx + 130},{gy - 640} Z" fill="#7a3a32" stroke="{INK}" stroke-width="6"/>'
                     f'<rect x="{tx - 20}" y="{gy - 540}" width="40" height="80" rx="20" fill="#3a3a40"/>')
        o.append(f'<path d="M{cx - 130},{gy} L{cx - 130},{gy - 220} Q{cx},{gy - 340} {cx + 130},{gy - 220} L{cx + 130},{gy} Z" fill="#5a4030" stroke="{INK}" stroke-width="6"/>')
        for q in range(5):
            o.append(f'<line x1="{cx - 130 + q * 65}" y1="{gy - 270}" x2="{cx - 130 + q * 65}" y2="{gy}" stroke="{INK}" stroke-width="4"/>')
        for q in range(12):
            o.append(f'<rect x="{cx - w / 2 + r.uniform(20, w - 80):.1f}" y="{gy - r.uniform(60, 400):.1f}" width="60" height="26" fill="none" stroke="{shade(c, .8)}" stroke-width="3"/>')
        return "".join(o)
    if name == "tent":
        w = min(520, span * .8)
        col = r.choice(["#e8d7b8", "#c4453a", "#f1e3bf", "#3f6fa0"])
        return (f'<path d="M{cx},{gy - 380} L{cx + w / 2},{gy} L{cx - w / 2},{gy} Z" fill="{col}" stroke="{INK}" stroke-width="6"/>'
                f'<path d="M{cx},{gy - 200} L{cx - 70},{gy} L{cx + 70},{gy} Z" fill="#4a3428" stroke="{INK}" stroke-width="5"/>'
                f'<path d="M{cx},{gy - 380} L{cx},{gy - 460} L{cx + 70},{gy - 440} L{cx},{gy - 420}" fill="#c4453a" stroke="{INK}" stroke-width="5"/>'
                + "".join(f'<path d="M{cx - w / 2 + q * w / 6},{gy - q * 0} L{cx},{gy - 380}" stroke="{shade(col, .8)}" stroke-width="4"/>' for q in range(1, 6)))
    if name in ("temple", "columns", "senate"):
        w = min(1100, span * 1.0)
        o = [f'<rect x="{cx - w / 2}" y="{gy - 60}" width="{w}" height="60" fill="#e8e1d0" stroke="{INK}" stroke-width="6"/>',
             f'<path d="M{cx - w / 2 - 30},{gy - 430} L{cx},{gy - 600} L{cx + w / 2 + 30},{gy - 430} Z" fill="#efe6d4" stroke="{INK}" stroke-width="6"/>',
             f'<rect x="{cx - w / 2 - 30}" y="{gy - 430}" width="{w + 60}" height="50" fill="#e0d6c0" stroke="{INK}" stroke-width="6"/>']
        nc = 6
        for q in range(nc):
            colx = cx - w / 2 + 50 + q * (w - 100) / (nc - 1)
            o.append(f'<rect x="{colx - 32}" y="{gy - 380}" width="64" height="320" fill="#f4efe2" stroke="{INK}" stroke-width="5"/>'
                     + "".join(f'<line x1="{colx + d}" y1="{gy - 370}" x2="{colx + d}" y2="{gy - 70}" stroke="#d6ccb6" stroke-width="4"/>' for d in (-14, 0, 14)))
        if text:
            o.append(_t(cx, gy - 395, text.upper()[:18], 34, "#6b5a40"))
        return "".join(o)
    if name in ("hut", "village_house", "mud_house"):
        w = min(420, span * .8)
        col = r.choice(["#c9a27a", "#d9b98a", "#b88a5e"])
        return (f'<rect x="{cx - w / 2}" y="{gy - 230}" width="{w}" height="230" fill="{col}" stroke="{INK}" stroke-width="6"/>'
                f'<path d="M{cx - w / 2 - 40},{gy - 220} L{cx},{gy - 400} L{cx + w / 2 + 40},{gy - 220} Z" fill="#c9a85a" stroke="{INK}" stroke-width="6"/>'
                + "".join(f'<line x1="{cx - w / 2 - 40 + q * 30}" y1="{gy - 220}" x2="{cx}" y2="{gy - 400}" stroke="#a8884a" stroke-width="3"/>' for q in range(int((w + 80) / 30)))
                + f'<rect x="{cx - 45}" y="{gy - 150}" width="90" height="150" fill="#5a4030" stroke="{INK}" stroke-width="5"/>'
                f'<rect x="{cx + w / 4 - 30}" y="{gy - 170}" width="60" height="50" fill="#3a2a22" stroke="{INK}" stroke-width="4"/>')
    if name in ("bank_old", "treasury", "mint"):
        w = min(900, span * .95)
        o = [f'<rect x="{cx - w / 2}" y="{gy - 380}" width="{w}" height="380" fill="#e8e1d0" stroke="{INK}" stroke-width="6"/>',
             f'<path d="M{cx - w / 2 - 30},{gy - 380} L{cx},{gy - 500} L{cx + w / 2 + 30},{gy - 380} Z" fill="#d9cfb6" stroke="{INK}" stroke-width="6"/>']
        for q in range(5):
            colx = cx - w / 2 + 70 + q * (w - 140) / 4
            o.append(f'<rect x="{colx - 26}" y="{gy - 340}" width="52" height="300" fill="#f4efe2" stroke="{INK}" stroke-width="5"/>')
        o.append(_t(cx, gy - 400, (text or "TREASURY").upper()[:16], 40, "#6b5a40"))
        return "".join(o)
    if name in ("office_tower", "glass_tower", "hq"):
        w = 420
        o = [f'<rect x="{cx - w / 2}" y="{gy - 820}" width="{w}" height="820" fill="#7fa6c8" stroke="{INK}" stroke-width="6"/>']
        for q in range(14):
            o.append(f'<line x1="{cx - w / 2}" y1="{gy - 800 + q * 56}" x2="{cx + w / 2}" y2="{gy - 800 + q * 56}" stroke="#c9e0f0" stroke-width="5"/>')
        for q in range(1, 6):
            o.append(f'<line x1="{cx - w / 2 + q * w / 6}" y1="{gy - 820}" x2="{cx - w / 2 + q * w / 6}" y2="{gy}" stroke="#5f86a8" stroke-width="4"/>')
        o.append(f'<path d="M{cx - w / 2 + 30},{gy - 760} L{cx - w / 2 + 160},{gy - 520}" stroke="#ffffff" stroke-opacity=".35" stroke-width="26"/>')
        if text:
            o.append(f'<rect x="{cx - 170}" y="{gy - 880}" width="340" height="60" rx="8" fill="#2f3d5c" stroke="{INK}" stroke-width="5"/>' + _t(cx, gy - 836, text.upper()[:14], 36, "#ffffff"))
        return "".join(o)
    return None


def near(name, x, gy, side, seed):
    r = _r(seed)
    if name == "palm":
        return palm(x, gy + 160, 1.2)
    if name in ("crates", "boxes"):
        return "".join(f'<rect x="{x - 90 + q * 70}" y="{gy + 60 - (q % 2) * 70}" width="100" height="100" fill="#b88a50" stroke="{INK}" stroke-width="5"/>'
                       f'<path d="M{x - 90 + q * 70},{gy + 60 - (q % 2) * 70} l100,100 M{x + 10 + q * 70},{gy + 60 - (q % 2) * 70} l-100,100" stroke="#8a5a36" stroke-width="4"/>' for q in range(2))
    if name in ("barrels", "barrel"):
        return "".join(f'<rect x="{x - 80 + q * 90}" y="{gy + 40}" width="80" height="120" rx="20" fill="#9a6a40" stroke="{INK}" stroke-width="5"/>'
                       f'<line x1="{x - 80 + q * 90}" y1="{gy + 75}" x2="{x + q * 90}" y2="{gy + 75}" stroke="{INK}" stroke-width="5"/><line x1="{x - 80 + q * 90}" y1="{gy + 125}" x2="{x + q * 90}" y2="{gy + 125}" stroke="{INK}" stroke-width="5"/>' for q in range(2))
    if name in ("banner", "flags"):
        col = r.choice(["#c4453a", "#2f4f8a", "#3f8a5a"])
        return (f'<rect x="{x - 8}" y="{gy - 420}" width="16" height="580" fill="#8a7a5a" stroke="{INK}" stroke-width="4"/>'
                f'<path d="M{x + 8},{gy - 410} L{x + 8 + 150 * (-side)},{gy - 380} L{x + 8 + 150 * (-side)},{gy - 220} L{x + 8},{gy - 250} Z" fill="{col}" stroke="{INK}" stroke-width="5"/>')
    if name == "cart":
        return (f'<rect x="{x - 130}" y="{gy - 10}" width="260" height="90" fill="#9a6a40" stroke="{INK}" stroke-width="6"/>'
                f'<circle cx="{x - 70}" cy="{gy + 100}" r="55" fill="none" stroke="{INK}" stroke-width="12"/><circle cx="{x + 70}" cy="{gy + 100}" r="55" fill="none" stroke="{INK}" stroke-width="12"/>'
                + "".join(f'<path d="M{x - 110 + q * 55},{gy - 10} Q{x - 82 + q * 55},{gy - 70} {x - 55 + q * 55},{gy - 10} Z" fill="{r.choice(["#e8a33a", "#c4453a", "#f2c33a"])}" stroke="{INK}" stroke-width="4"/>' for q in range(4)))
    if name in ("rocks", "rock"):
        return f'<path d="M{x - 150},{gy + 170} Q{x - 120},{gy + 40} {x - 20},{gy + 60} Q{x + 80},{gy + 20} {x + 150},{gy + 170} Z" fill="#9a958c" stroke="{INK}" stroke-width="6"/>'
    if name == "campfire":
        return (f'<path d="M{x - 70},{gy + 150} L{x + 70},{gy + 110} M{x - 70},{gy + 110} L{x + 70},{gy + 150}" stroke="#6b4226" stroke-width="20" stroke-linecap="round"/>'
                f'<path d="M{x},{gy - 20} Q{x + 60},{gy + 60} {x + 40},{gy + 120} Q{x},{gy + 140} {x - 40},{gy + 120} Q{x - 60},{gy + 60} {x},{gy - 20} Z" fill="#e8603a" stroke="{INK}" stroke-width="5"/>'
                f'<path d="M{x},{gy + 40} Q{x + 26},{gy + 90} {x},{gy + 124} Q{x - 26},{gy + 90} {x},{gy + 40} Z" fill="#f2c33a"/>')
    if name in ("plant_pot", "plant"):
        return (f'<rect x="{x - 60}" y="{gy + 20}" width="120" height="140" rx="12" fill="#c96f4a" stroke="{INK}" stroke-width="5"/>'
                + "".join(f'<path d="M{x},{gy + 20} Q{x + a * 1.6},{gy - 160} {x + a * 2.4},{gy - 250 + abs(a) * 1.5} Q{x + a * .6},{gy - 130} {x},{gy + 20} Z" fill="#4f9a5e" stroke="{INK}" stroke-width="4"/>' for a in (-70, -30, 10, 50, 85)))
    return None


# ------------------------------------------------------------------ interiors
def wall(kind, x0, y0, w, gy, wc):
    o = []
    if kind == "palace":                        # tile band + pointed arches (Ottoman / Islamic hall)
        o.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="{gy - y0}" fill="{wc}"/>')
        o.append(f'<rect x="{x0}" y="{gy - 260}" width="{w}" height="260" fill="#2f6a8a"/>')
        for c in range(int(w / 60) + 1):
            for q in range(4):
                cx_, cy_ = x0 + c * 60 + (30 if q % 2 else 0), gy - 230 + q * 60
                o.append(f'<path d="M{cx_},{cy_ - 22} L{cx_ + 22},{cy_} L{cx_},{cy_ + 22} L{cx_ - 22},{cy_} Z" fill="#f4efe2" opacity=".85"/><circle cx="{cx_}" cy="{cy_}" r="7" fill="#c4453a"/>')
        o.append(f'<rect x="{x0}" y="{gy - 276}" width="{w}" height="18" fill="#d9a740" stroke="{INK}" stroke-width="4"/>')
        for q in range(5):
            ax = x0 + 220 + q * 460
            o.append(f'<path d="M{ax - 150},{gy - 276} L{ax - 150},{gy - 600} Q{ax - 150},{gy - 760} {ax},{gy - 820} Q{ax + 150},{gy - 760} {ax + 150},{gy - 600} L{ax + 150},{gy - 276} Z" fill="{shade(wc, .82)}" stroke="{INK}" stroke-width="6"/>'
                     f'<path d="M{ax - 110},{gy - 276} L{ax - 110},{gy - 590} Q{ax - 110},{gy - 710} {ax},{gy - 760} Q{ax + 110},{gy - 710} {ax + 110},{gy - 590} L{ax + 110},{gy - 276} Z" fill="none" stroke="#d9a740" stroke-width="5"/>')
        return "".join(o)
    if kind == "stone":
        o.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="{gy - y0}" fill="{wc}"/>')
        for q in range(int((gy - y0) / 70) + 1):
            off = 0 if q % 2 else 70
            for c in range(int(w / 140) + 2):
                o.append(f'<rect x="{x0 + off + c * 140 - 140}" y="{y0 + q * 70}" width="136" height="66" rx="10" fill="{shade(wc, .92 + (c * 7 + q * 3) % 5 * .03)}" stroke="{shade(wc, .7)}" stroke-width="3"/>')
        return "".join(o)
    if kind == "glass":                         # modern office glass wall with city behind
        o.append(f'<rect x="{x0}" y="{y0}" width="{w}" height="{gy - y0}" fill="#cfe3f0"/>')
        r = _r(4)
        x = x0
        while x < x0 + w:
            bw, bh = r.uniform(80, 180), r.uniform(200, 560)
            o.append(f'<rect x="{x:.1f}" y="{gy - 260 - bh:.1f}" width="{bw:.1f}" height="{bh + 260:.1f}" fill="#a9c1d4"/>')
            x += bw + r.uniform(4, 30)
        for q in range(int(w / 320) + 1):
            o.append(f'<rect x="{x0 + q * 320 - 8}" y="{y0}" width="16" height="{gy - y0}" fill="#e9eef2" stroke="{INK}" stroke-width="3"/>')
        o.append(f'<rect x="{x0}" y="{gy - 120}" width="{w}" height="120" fill="#e9eef2"/>')
        return "".join(o)
    return None


def decor(name, arg, gy, seed):
    if name == "lanterns":
        return "".join(f'<path d="M{x},-90 L{x},{120 + (q % 2) * 50}" stroke="{INK}" stroke-width="4"/>'
                       f'<path d="M{x - 28},{140 + (q % 2) * 50} L{x + 28},{140 + (q % 2) * 50} Q{x + 40},{190 + (q % 2) * 50} {x + 26},{240 + (q % 2) * 50} L{x - 26},{240 + (q % 2) * 50} Q{x - 40},{190 + (q % 2) * 50} {x - 28},{140 + (q % 2) * 50} Z" fill="#f2c33a" stroke="{INK}" stroke-width="4"/>'
                       f'<circle cx="{x}" cy="{190 + (q % 2) * 50}" r="40" fill="#fff4c0" opacity=".35"/>' for q, x in enumerate((240, 700, 1220, 1680)))
    if name == "tapestry":
        return (f'<rect x="1380" y="140" width="320" height="440" fill="#a8323a" stroke="{INK}" stroke-width="6"/><rect x="1404" y="164" width="272" height="392" fill="none" stroke="#f2c33a" stroke-width="6"/>'
                f'<path d="M1540,250 A50,50 0 1 0 1580,330 A38,38 0 1 1 1540,250 Z" fill="#f4efe2"/>')
    if name == "screens":                       # wall of monitors with charts and a website
        o = []
        for q in range(3):
            for k in range(2):
                x, y = 520 + q * 300, 120 + k * 190
                o.append(f'<rect x="{x}" y="{y}" width="280" height="170" rx="8" fill="#1d2633" stroke="{INK}" stroke-width="5"/>')
                if (q + k) % 3 == 0:
                    o.append(f'<polyline points="{x + 20},{y + 140} {x + 80},{y + 100} {x + 140},{y + 115} {x + 200},{y + 60} {x + 260},{y + 40}" fill="none" stroke="#5fd08a" stroke-width="6"/>')
                elif (q + k) % 3 == 1:
                    o.append(f'<rect x="{x + 16}" y="{y + 16}" width="248" height="24" fill="#3f6fa0"/><rect x="{x + 16}" y="{y + 52}" width="110" height="96" fill="#2c3a4c"/>'
                             f'<rect x="{x + 140}" y="{y + 56}" width="120" height="12" fill="#59606e"/><rect x="{x + 140}" y="{y + 80}" width="90" height="12" fill="#59606e"/>')
                else:
                    o.append("".join(f'<rect x="{x + 30 + b * 46}" y="{y + 150 - (b * 23 % 90) - 20}" width="30" height="{(b * 23 % 90) + 20}" fill="#3fd0ff"/>' for b in range(5)))
        return "".join(o)
    if name == "whiteboard":
        lines = (arg or "").split("|")
        return (f'<rect x="460" y="130" width="1000" height="420" fill="#fbfbf8" stroke="{INK}" stroke-width="7"/><rect x="460" y="550" width="1000" height="16" fill="#b8bec6" stroke="{INK}" stroke-width="4"/>'
                + "".join(_t(960, 230 + i * 80, l[:40], 54, "#2f4f8a", "Caveat", "700") for i, l in enumerate(lines[:4]) if l)
                + ('' if any(lines) else f'<polyline points="520,500 700,420 860,450 1050,330 1380,200" fill="none" stroke="#3f8a5a" stroke-width="10"/>'))
    if name in ("logo", "brand"):
        t = (arg or "STARTUP").upper()[:14]
        return f'<rect x="1360" y="140" width="420" height="120" rx="60" fill="#2f3d5c" stroke="{INK}" stroke-width="5"/>' + _t(1570, 222, t, 54, "#ffffff")
    if name == "weapons":
        return ("".join(f'<path d="M{x},180 L{x + 14},200 L{x + 14},440 L{x - 14},440 L{x - 14},200 Z" fill="#d8dde3" stroke="{INK}" stroke-width="5" transform="rotate({a} {x} 450)"/>'
                        for x, a in ((1480, -20), (1560, 20)))
                + f'<circle cx="1520" cy="330" r="90" fill="#c4453a" stroke="{INK}" stroke-width="6"/><circle cx="1520" cy="330" r="30" fill="#d9a740" stroke="{INK}" stroke-width="5"/>')
    if name == "map_wall":
        return (f'<path d="M300,150 L560,120 L820,150 L1080,120 L1080,520 L820,550 L560,520 L300,550 Z" fill="#f1e3bf" stroke="{INK}" stroke-width="6"/>'
                f'<path d="M360,420 Q500,260 640,330 Q800,400 1000,220" fill="none" stroke="#c4453a" stroke-width="8" stroke-dasharray="16 12"/>'
                f'<path d="M420,250 Q480,210 520,260 Q480,300 420,250 Z M760,440 Q860,400 900,470 Q820,500 760,440 Z" fill="#9fc48a" stroke="{INK}" stroke-width="4"/>')
    return None


def furniture(name, W, gy, sign=""):
    if name == "throne":
        cx = W * .5
        return (f'<rect x="{cx - 420}" y="{gy - 60}" width="840" height="80" fill="#a8323a" stroke="{INK}" stroke-width="6"/>'
                f'<rect x="{cx - 160}" y="{gy - 560}" width="320" height="520" rx="30" fill="#d9a740" stroke="{INK}" stroke-width="7"/>'
                f'<rect x="{cx - 120}" y="{gy - 520}" width="240" height="420" rx="20" fill="#a8323a" stroke="{INK}" stroke-width="5"/>'
                f'<path d="M{cx - 160},{gy - 560} Q{cx},{gy - 700} {cx + 160},{gy - 560} Z" fill="#d9a740" stroke="{INK}" stroke-width="7"/>'
                f'<circle cx="{cx}" cy="{gy - 610}" r="22" fill="#3f8a5a" stroke="{INK}" stroke-width="5"/>'
                + "".join(f'<rect x="{cx + k * 210 - 50}" y="{gy - 260}" width="100" height="220" rx="16" fill="#3f6fa0" stroke="{INK}" stroke-width="5"/>' for k in (-1, 1)))
    if name == "cushions":
        return "".join(f'<rect x="{x - 170}" y="{gy - 130}" width="340" height="110" rx="40" fill="{c}" stroke="{INK}" stroke-width="6"/>'
                       f'<rect x="{x - 150}" y="{gy - 230}" width="300" height="110" rx="40" fill="{shade(c, 1.1)}" stroke="{INK}" stroke-width="6"/>'
                       for x, c in ((W * .2, "#a8323a"), (W * .8, "#2f4f8a")))
    if name == "stall":
        cx = W * .5
        return (f'<rect x="{cx - 700}" y="{gy - 230}" width="1400" height="260" fill="#8a5a36" stroke="{INK}" stroke-width="6"/>'
                f'<rect x="{cx - 720}" y="{gy - 250}" width="1440" height="30" fill="#a8784e" stroke="{INK}" stroke-width="6"/>'
                + "".join(f'<path d="M{cx - 640 + q * 140},{gy - 250} Q{cx - 590 + q * 140},{gy - 330} {cx - 540 + q * 140},{gy - 250} Z" fill="{("#c4453a", "#e8a33a", "#f2c33a", "#7a4a2e", "#5aa36b")[q % 5]}" stroke="{INK}" stroke-width="4"/>' for q in range(10)))
    if name in ("desk_laptop", "tech_desk"):
        cx = W * .5
        return (f'<rect x="{cx - 520}" y="{gy - 270}" width="1040" height="26" rx="8" fill="#e9eef2" stroke="{INK}" stroke-width="6"/>'
                + "".join(f'<rect x="{cx + k * 470 - 12}" y="{gy - 244}" width="24" height="270" fill="#9aa4ae" stroke="{INK}" stroke-width="5"/>' for k in (-1, 1))
                + f'<path d="M{cx - 330},{gy - 272} L{cx - 110},{gy - 272} L{cx - 130},{gy - 410} L{cx - 310},{gy - 410} Z" fill="#c9d3dc" stroke="{INK}" stroke-width="5"/>'
                f'<path d="M{cx - 300},{gy - 400} L{cx - 140},{gy - 400} L{cx - 124},{gy - 284} L{cx - 316},{gy - 284} Z" fill="#3f6fa0"/>'
                f'<rect x="{cx + 120}" y="{gy - 470}" width="300" height="190" rx="8" fill="#2d2d31" stroke="{INK}" stroke-width="5"/>'
                f'<polyline points="{cx + 140},{gy - 310} {cx + 200},{gy - 360} {cx + 260},{gy - 340} {cx + 330},{gy - 420} {cx + 400},{gy - 440}" fill="none" stroke="#5fd08a" stroke-width="6"/>'
                f'<rect x="{cx + 255}" y="{gy - 280}" width="30" height="10" fill="#5a5a60"/>'
                f'<rect x="{cx - 40}" y="{gy - 316}" width="56" height="44" rx="6" fill="#f4efe2" stroke="{INK}" stroke-width="4"/>')
    if name == "trading_desks":
        o = []
        for k in (-1, 1):
            cx = W * (.5 + k * .27)
            o.append(f'<rect x="{cx - 330}" y="{gy - 250}" width="660" height="280" fill="#3a4458" stroke="{INK}" stroke-width="6"/>')
            for q in range(3):
                x = cx - 300 + q * 205
                o.append(f'<rect x="{x}" y="{gy - 400}" width="190" height="140" rx="6" fill="#1d2633" stroke="{INK}" stroke-width="5"/>'
                         f'<polyline points="{x + 14},{gy - 290} {x + 60},{gy - 330} {x + 110},{gy - 310} {x + 176},{gy - 380}" fill="none" stroke="{"#5fd08a" if (q + k) % 2 else "#e8603a"}" stroke-width="5"/>')
        return "".join(o)
    if name == "war_table":
        cx = W * .5
        return (f'<path d="M{cx - 600},{gy - 230} L{cx + 600},{gy - 230} L{cx + 680},{gy - 150} L{cx - 680},{gy - 150} Z" fill="#a8784e" stroke="{INK}" stroke-width="6"/>'
                f'<path d="M{cx - 420},{gy - 222} L{cx + 420},{gy - 222} L{cx + 470},{gy - 160} L{cx - 470},{gy - 160} Z" fill="#f1e3bf" stroke="{INK}" stroke-width="4"/>'
                f'<path d="M{cx - 300},{gy - 180} Q{cx - 100},{gy - 215} {cx + 200},{gy - 185}" fill="none" stroke="#c4453a" stroke-width="6" stroke-dasharray="12 9"/>'
                f'<rect x="{cx - 640}" y="{gy - 150}" width="1280" height="180" fill="#8a5a36" stroke="{INK}" stroke-width="6"/>')
    return None


PRESETS = {
    "ottoman_palace": {"kind": "interior", "wall": "palace", "wall_color": "#efe2c8", "floor": "carpet", "window": "none", "decor": ["lanterns", "tapestry"], "furniture": "throne"},
    "throne_room": {"kind": "interior", "wall": "palace", "wall_color": "#efe2c8", "floor": "carpet", "window": "none", "decor": ["lanterns"], "furniture": "throne"},
    "divan": {"kind": "interior", "wall": "palace", "wall_color": "#e8dcc0", "floor": "carpet", "window": "none", "decor": ["lanterns", "map_wall"], "furniture": "cushions"},
    "royal_council": {"kind": "interior", "wall": "palace", "wall_color": "#e8dcc0", "floor": "carpet", "window": "none", "decor": ["lanterns", "map_wall"], "furniture": "war_table"},
    "castle_hall": {"kind": "interior", "wall": "stone", "wall_color": "#a9a294", "floor": "wood", "window": "none", "decor": ["weapons", "lanterns"], "furniture": "war_table"},
    "war_room": {"kind": "interior", "wall": "stone", "wall_color": "#9a9384", "floor": "wood", "window": "none", "decor": ["map_wall", "weapons"], "furniture": "war_table"},
    "market_hall": {"kind": "interior", "wall": "palace", "wall_color": "#e6d6b4", "floor": "tile", "window": "none", "decor": ["lanterns"], "furniture": "stall"},
    "tech_office": {"kind": "interior", "wall": "glass", "wall_color": "#e9eef2", "floor": "concrete", "window": "none", "decor": ["logo:", "plant"], "furniture": "desk_laptop"},
    "startup_office": {"kind": "interior", "wall": "plain", "wall_color": "#f2f4f6", "floor": "wood", "window": "day", "decor": ["whiteboard:", "plant", "logo:"], "furniture": "desk_laptop"},
    "control_room": {"kind": "interior", "wall": "plain", "wall_color": "#2b3140", "floor": "concrete", "window": "none", "decor": ["screens"], "furniture": "desk_laptop"},
    "trading_floor": {"kind": "interior", "wall": "panel", "wall_color": "#3a4458", "floor": "carpet", "window": "none", "decor": ["screens", "clock"], "furniture": "trading_desks"},
    "grand_bazaar": {"kind": "exterior", "sky": "day", "far": "istanbul", "buildings": ["bazaar:SPICES", "bazaar:SILK", "bazaar:GOLD"], "ground": "plaza", "near": ["crates", "barrels"]},
    "bazaar": {"kind": "exterior", "sky": "day", "far": "palms", "buildings": ["bazaar:", "bazaar:", "bazaar:"], "ground": "dirt", "near": ["cart", "crates"]},
    "istanbul": {"kind": "exterior", "sky": "dusk", "far": "istanbul", "buildings": ["mosque"], "ground": "plaza", "near": ["banner"]},
    "ottoman_city": {"kind": "exterior", "sky": "day", "far": "istanbul", "buildings": ["palace"], "ground": "plaza", "near": ["banner", "banner"]},
    "palace_exterior": {"kind": "exterior", "sky": "day", "far": "trees", "buildings": ["palace"], "ground": "plaza", "near": ["palm", "palm"]},
    "desert_caravan": {"kind": "exterior", "sky": "day", "far": "dunes", "buildings": ["tent", "tent"], "ground": "sand", "near": ["camel", "palm"]},
    "army_camp": {"kind": "exterior", "sky": "dusk", "far": "hills", "buildings": ["tent", "tent", "tent"], "ground": "dirt", "near": ["campfire", "banner"]},
    "battlefield": {"kind": "exterior", "sky": "overcast", "far": "medieval", "buildings": ["tent"], "ground": "dirt", "near": ["banner", "horse"]},
    "castle": {"kind": "exterior", "sky": "day", "far": "hills", "buildings": ["castle"], "ground": "grass", "near": ["banner", "rocks"]},
    "medieval_town": {"kind": "exterior", "sky": "day", "far": "medieval", "buildings": ["hut", "bazaar:", "hut"], "ground": "dirt", "near": ["cart", "barrels"]},
    "village": {"kind": "exterior", "sky": "day", "far": "hills", "buildings": ["hut", "hut", "hut"], "ground": "dirt", "near": ["cart", "tree"]},
    "ancient_harbor": {"kind": "exterior", "sky": "dusk", "far": "sea", "buildings": ["bazaar:PORT", "bank_old:CUSTOMS"], "ground": "plaza", "near": ["crates", "barrels"]},
    "ancient_rome": {"kind": "exterior", "sky": "day", "far": "hills", "buildings": ["temple:SENATUS"], "ground": "plaza", "near": ["banner", "banner"]},
    "temple": {"kind": "exterior", "sky": "day", "far": "hills", "buildings": ["temple"], "ground": "plaza", "near": []},
    "egypt": {"kind": "exterior", "sky": "day", "far": "dunes", "buildings": ["tent"], "ground": "sand", "near": ["palm", "rocks"]},
    "mountain_pass": {"kind": "exterior", "sky": "day", "far": "mountains", "buildings": [], "ground": "dirt", "near": ["rocks", "rocks"]},
    "treasury": {"kind": "exterior", "sky": "day", "far": "istanbul", "buildings": ["bank_old:TREASURY"], "ground": "plaza", "near": ["banner"]},
    "tech_campus": {"kind": "exterior", "sky": "day", "far": "trees", "buildings": ["office_tower:", "glass_tower"], "ground": "plaza", "near": ["tree", "plant_pot"]},
    "silicon_valley": {"kind": "exterior", "sky": "day", "far": "hills", "buildings": ["office_tower:", "office_tower"], "ground": "plaza", "near": ["palm", "car"]},
    "wall_street_old": {"kind": "exterior", "sky": "overcast", "far": "city", "buildings": ["bank_old:STOCK EXCHANGE"], "ground": "plaza", "near": ["lamp"]},
}

ALIASES = {"ottoman": "ottoman_city", "ottoman_empire": "ottoman_city", "topkapi": "ottoman_palace", "sultan": "ottoman_palace",
           "palace": "ottoman_palace", "royal_court": "ottoman_palace", "court_of_sultan": "ottoman_palace", "council": "royal_council",
           "market": "grand_bazaar", "marketplace": "grand_bazaar", "souk": "bazaar", "spice_market": "grand_bazaar",
           "constantinople": "istanbul", "caravan": "desert_caravan", "silk_road": "desert_caravan", "trade_route": "desert_caravan",
           "camp": "army_camp", "war": "battlefield", "battle": "battlefield", "siege": "castle", "fortress": "castle", "fort": "castle",
           "kingdom": "medieval_town", "medieval": "medieval_town", "port": "ancient_harbor", "old_harbor": "ancient_harbor",
           "rome": "ancient_rome", "greece": "temple", "senate": "ancient_rome", "pyramids": "egypt", "mountains": "mountain_pass",
           "startup": "startup_office", "tech": "tech_office", "silicon": "silicon_valley", "google": "tech_campus", "data_center": "control_room",
           "website": "control_room", "trading": "trading_floor", "crypto": "trading_floor", "hedge_fund": "trading_floor",
           "coworking": "startup_office", "agency": "startup_office", "royal_treasury": "treasury", "mint": "treasury"}
