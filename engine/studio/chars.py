"""Characters as SVG: a 'look' (who they are) + a 'state' (what they do this frame).

look = {"skin": "light|tan|brown|dark|#hex", "hair": "short|side_part|thin_combed|bald|balding|buzz|curly|afro|long|bob|
         ponytail|bun|spiky|slick", "hair_color": "brown|black|blonde|red|grey|white|#hex", "glasses": "none|round|square|thick",
        "facial": "none|mustache|beard|goatee|stubble", "age": "kid|teen|adult|old", "build": "slim|normal|heavy",
        "outfit": "suit|shirt|polo|uniform|sweater|tshirt|dress|coat|apron|overalls|robe|hoodie|vest",
        "color": "navy|grey|...|#hex" (main clothes colour), "color2": second colour (tie, trousers...), "hat": "none|cap|fedora|
        hardhat|police|chef|crown|beanie|cowboy|top_hat|turban|helmet|headscarf|beret", "badge": true, "female": false}
state = {"pose": one of draw.POSES, "face": one of draw.FACES, "mouth": 0..1 (talking), "blink": bool, "look": -1..1 (eyes left/right)}

Coordinates: local box 300 x 440 units, feet on y=420, centre x=150. head() / hands() give anchor points for the stage.
"""
import math
from .. import draw as D
from .svg import INK, esc, shade

SKIN = {"light": "#f6dcc0", "fair": "#fbe6d0", "tan": "#e4b98f", "olive": "#d3a77a", "brown": "#b07a4f", "dark": "#7a5236",
        "pale": "#fdeedd"}
HAIRC = {"brown": "#5b3b26", "dark_brown": "#3f2a1c", "black": "#24201e", "blonde": "#e5c46a", "red": "#b5502b",
         "grey": "#a9a6a1", "gray": "#a9a6a1", "white": "#eceae4", "silver": "#cfcdc8", "auburn": "#8a3d22"}
CLOTH = {"navy": "#2f3d5c", "blue": "#4f79b8", "light_blue": "#9cc0e4", "grey": "#7d8088", "gray": "#7d8088", "charcoal": "#454850",
         "black": "#2d2d31", "brown": "#7b5236", "tan": "#c9a77a", "beige": "#ddc9a3", "cream": "#efe5cc", "white": "#f4f2ec",
         "red": "#c4453a", "maroon": "#7d2b2b", "green": "#3f8a5a", "dark_green": "#2f6b49", "olive": "#77804a",
         "yellow": "#e9c13c", "mustard": "#c9a032", "orange": "#e08a3a", "pink": "#e58fa6", "purple": "#7a5a9e",
         "teal": "#2f8c8c", "khaki": "#b8a77a", "denim": "#4a6890"}
DEFAULT = {"skin": "light", "hair": "short", "hair_color": "brown", "glasses": "none", "facial": "none", "age": "adult",
           "build": "normal", "outfit": "shirt", "color": "blue", "color2": "", "hat": "none", "female": False}


def col(v, table, fallback):
    v = str(v or "").strip().lower()
    if v.startswith("#") and len(v) in (4, 7):
        return v
    return table.get(v.replace(" ", "_"), fallback)


def norm_look(look):
    L = dict(DEFAULT)
    for k, v in (look or {}).items():
        if v not in (None, ""):
            L[k] = v
    if str(L.get("gender", "")).lower().startswith("f"):
        L["female"] = True
    if L["female"] and L.get("hair") == "short" and "hair" not in (look or {}):
        L["hair"] = "long"
    if str(L["age"]).lower() == "old" and "hair_color" not in (look or {}):
        L["hair_color"] = "grey"
    return L


def _dims(L):
    age = str(L.get("age", "adult")).lower()
    r = 66.0
    leg, body, neck = 1.55, 1.3, 1.08
    if age == "kid":
        r, leg, body, neck = 64.0, .95, 1.0, 1.02
    elif age == "teen":
        r, leg, body = 62.0, 1.35, 1.2
    bw = {"slim": .82, "normal": 1.0, "heavy": 1.32}.get(str(L.get("build", "normal")).lower(), 1.0)
    if L.get("female"):
        bw *= .9
    return r, leg, body, neck, bw


def anchors(look, pose="stand", flip=False):
    """Head centre, head radius, hands (L/R) in local units, for props / labels / camera framing."""
    L = norm_look(look)
    r, leg, body, neck, bw = _dims(L)
    P = D.POSES[D.norm_pose(pose)]
    s = -1 if flip else 1
    lean = P.get("lean", 0) * s + (.06 * s if str(L["age"]) == "old" else 0)
    feet = 420.0
    hip_y = feet - leg * r * (.55 if P.get("sit") else 1)
    sh_y = hip_y - body * r
    hip_x = 150.0
    sh_x = hip_x + lean * r * 1.2
    hx, hy = sh_x + lean * r * .5, sh_y - neck * r
    sho = (sh_x, sh_y + r * .2)
    hands = {}
    for k in ("L", "R"):
        e, f = P[k]
        side = -1 if k == "L" else 1
        sp = (sho[0] + side * r * .42 * bw * s, sho[1])
        hands[k] = (sp[0] + f[0] * r * s, sp[1] + f[1] * r)
    return dict(head=(hx, hy), r=r, hands=hands, top=hy - r * 1.15, feet=feet, hip=(hip_x, hip_y))


def svg(look, state=None, uid="c"):
    """Return the SVG body (no <svg> wrapper) for one character, plus its <defs>."""
    L = norm_look(look)
    st = state or {}
    pose = D.norm_pose(st.get("pose", "stand"))
    face = D.norm_face(st.get("face", "neutral"))
    P = dict(D.POSES[pose])

    def _lerp(A, B, k):
        return [(ax + (bx - ax) * k, ay + (by - ay) * k) for (ax, ay), (bx, by) in zip(A, B)]
    bl = st.get("blend")                    # smooth gesture: arms move from this pose towards another one
    if bl and bl[1] and not P.get("sit") and not P.get("lie"):
        Q = D.POSES[D.norm_pose(bl[0])]
        k = float(bl[1])
        if not Q.get("sit") and not Q.get("lie"):
            for part in ("L", "R"):
                P[part] = _lerp(P[part], Q[part], k)
            if k > .5:
                for fl in ("open_hands", "finger", "holds", "chin"):
                    P.pop(fl, None)
                    if fl in Q:
                        P[fl] = Q[fl]
    stp = float(st.get("step") or 0)        # walk cycle 0..1: legs (and arms) swing through, not just swap
    if stp:
        SL, SR = [(-x, y) for x, y in P["RL"]], [(-x, y) for x, y in P["LL"]]
        P["LL"], P["RL"] = _lerp(P["LL"], SL, stp), _lerp(P["RL"], SR, stp)
        if pose in ("walk", "run"):
            AL, AR = [(-x, y) for x, y in P["R"]], [(-x, y) for x, y in P["L"]]
            P["L"], P["R"] = _lerp(P["L"], AL, stp), _lerp(P["R"], AR, stp)
    if st.get("sway"):                      # talking: the gesturing hand moves a little
        a = math.radians(float(st["sway"]))
        P["R"] = [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in P["R"]]
    flip = bool(st.get("flip"))
    s = -1 if flip else 1
    r, leg, body, neck, bw = _dims(L)
    skin = col(L["skin"], SKIN, SKIN["light"])
    hairc = col(L["hair_color"], HAIRC, HAIRC["brown"])
    main = col(L["color"], CLOTH, CLOTH["blue"])
    outfit = str(L["outfit"]).lower()
    second = col(L.get("color2"), CLOTH, "")
    age = str(L["age"]).lower()
    lean = P.get("lean", 0) * s + (.06 * s if age == "old" else 0)
    feet = 420.0
    sit = P.get("sit")
    hip_y = feet - leg * r * (.55 if sit else 1)
    sh_y = hip_y - body * r
    hip_x = 150.0
    sh_x = hip_x + lean * r * 1.2
    hx, hy = sh_x + lean * r * .5, sh_y - neck * r
    ow = 5.0                        # outline width
    defs, out = [], []

    def pt(base, rel):
        return (base[0] + rel[0] * r * s, base[1] + rel[1] * r)

    def tube(pts, w, fill, cap="round"):
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        out.append(f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{w + 2 * ow:.1f}" stroke-linecap="{cap}" stroke-linejoin="round"/>')
        out.append(f'<path d="{d}" fill="none" stroke="{fill}" stroke-width="{w:.1f}" stroke-linecap="{cap}" stroke-linejoin="round"/>')

    # --- trousers / skirt colours
    if outfit in ("suit",):
        pants = second or shade(main, .92)
    elif outfit in ("dress", "robe"):
        pants = skin
    elif outfit in ("kaftan", "sultan", "toga"):
        pants = shade(main, .75)
    elif outfit in ("armor", "knight"):
        pants = "#7c8592"
    elif outfit in ("tribal", "wild", "fur"):
        pants = shade(main, .8)
    elif outfit in ("overalls",):
        pants = main
    elif outfit in ("kurta", "shalwar_kameez", "kameez"):
        pants = second or ("#efe9dc" if main not in ("#f7f5ef", "#f4f1ea") else main)
    else:
        pants = second or ("#3b4256" if outfit not in ("uniform",) else shade(main, .85))
    shoe = "#2a2523" if age != "kid" else "#8a4b2f"

    # --- legs
    hip = (hip_x, hip_y)
    legw = r * (.4 if outfit not in ("dress", "robe") else .26) * (1.1 if L["build"] == "heavy" else 1)
    for key, side in (("LL", -1), ("RL", 1)):
        e, f = P[key]
        h0 = (hip[0] + side * r * .2 * bw * s, hip[1] + r * .08)
        knee, foot = pt(hip, (e[0] * 1.0, e[1] * leg / 1.6)), pt(hip, (f[0], f[1] * leg / 1.6))
        tube([h0, knee, foot], legw, pants)
        dd = 1 if (f[0] * s) >= 0 else -1
        out.append(f'<ellipse cx="{foot[0] + dd * r * .13:.1f}" cy="{foot[1] + r * .04:.1f}" rx="{r * .27:.1f}" ry="{r * .15:.1f}" '
                   f'fill="{shoe}" stroke="{INK}" stroke-width="{ow}"/>')
    if sit:
        out.append(f'<rect x="{hip_x - r * .95:.1f}" y="{hip_y + r * .05:.1f}" width="{r * 1.95:.1f}" height="{feet - hip_y:.1f}" rx="8" '
                   f'fill="#9a7b5c" stroke="{INK}" stroke-width="{ow}"/>')

    hr = r
    hst = str(L["hair"]).lower()
    if hst in ("long", "bob", "ponytail") and L.get("hat") in (None, "none", "", "headphones", "headset"):
        ln_ = {"long": 1.55, "bob": .85, "ponytail": .6}[hst]
        out.append(f'<path d="M{hx - hr * 1.08:.1f},{hy - hr * .1:.1f} Q{hx - hr * 1.15:.1f},{hy + hr * ln_:.1f} {hx - hr * .75:.1f},{hy + hr * ln_:.1f} '
                   f'L{hx + hr * .75:.1f},{hy + hr * ln_:.1f} Q{hx + hr * 1.15:.1f},{hy + hr * ln_:.1f} {hx + hr * 1.08:.1f},{hy - hr * .1:.1f} Z" '
                   f'fill="{hairc}" stroke="{INK}" stroke-width="{ow}"/>')
    if hst == "afro":
        out.append(f'<circle cx="{hx:.1f}" cy="{hy - hr * .25:.1f}" r="{hr * 1.38:.1f}" fill="{hairc}" stroke="{INK}" stroke-width="{ow}"/>')
    # --- torso
    tw = r * .98 * bw           # shoulder half-width
    hw = r * .82 * bw           # hip half-width
    if L.get("female"):
        tw *= .92
    long_body = outfit in ("coat", "dress", "robe", "lab_coat", "cloak", "villain", "kurta", "shalwar_kameez", "kameez")
    bottom = hip_y + r * (1.15 if long_body else .3)
    if outfit in ("kaftan", "sultan", "toga") and not sit:      # robes down to the ankles
        bottom = hip_y + (feet - hip_y) * .82
    if outfit == "dress":
        hw2 = hw * 1.45
    elif outfit in ("coat", "robe", "kaftan", "sultan", "toga", "cloak", "villain", "lab_coat", "tribal", "wild", "kurta", "shalwar_kameez", "kameez"):
        hw2 = hw * 1.15
    else:
        hw2 = hw
    tp = (f"M{sh_x - tw:.1f},{sh_y + r * .35:.1f} Q{sh_x - tw:.1f},{sh_y:.1f} {sh_x - tw + r * .35:.1f},{sh_y:.1f} "
          f"L{sh_x + tw - r * .35:.1f},{sh_y:.1f} Q{sh_x + tw:.1f},{sh_y:.1f} {sh_x + tw:.1f},{sh_y + r * .35:.1f} "
          f"L{hip_x + hw2:.1f},{bottom - r * .12:.1f} Q{hip_x + hw2:.1f},{bottom:.1f} {hip_x + hw2 - r * .15:.1f},{bottom:.1f} "
          f"L{hip_x - hw2 + r * .15:.1f},{bottom:.1f} Q{hip_x - hw2:.1f},{bottom:.1f} {hip_x - hw2:.1f},{bottom - r * .12:.1f} Z")
    cid = f"tc_{uid}"
    defs.append(f'<clipPath id="{cid}"><path d="{tp}"/></clipPath>')
    # neck first (behind collar)
    out.append(f'<rect x="{hx - r * .2:.1f}" y="{hy + r * .7:.1f}" width="{r * .4:.1f}" height="{sh_y - hy - r * .55:.1f}" rx="{r * .1:.1f}" '
               f'fill="{shade(skin, .9)}" stroke="{INK}" stroke-width="{ow}"/>')
    out.append(f'<path d="{tp}" fill="{main}"/>')
    g = [f'<g clip-path="url(#{cid})">']
    # one shaded side (light from top-left)
    g.append(f'<rect x="{sh_x + tw * .35:.1f}" y="{sh_y - 10:.1f}" width="{tw * 2:.1f}" height="{bottom - sh_y + 20:.1f}" fill="#000" opacity=".13"/>')
    if outfit == "suit":
        shirt = "#f7f5ef"
        tie = second if (second and L.get("color2")) else col(L.get("tie", "red"), CLOTH, "#b23b32")
        g.append(f'<path d="M{sh_x - r * .34:.1f},{sh_y - 2:.1f} L{sh_x:.1f},{sh_y + r * .85:.1f} L{sh_x + r * .34:.1f},{sh_y - 2:.1f} Z" fill="{shirt}" stroke="{INK}" stroke-width="{ow * .7}"/>')
        g.append(f'<path d="M{sh_x - r * .09:.1f},{sh_y + r * .1:.1f} L{sh_x + r * .09:.1f},{sh_y + r * .1:.1f} L{sh_x + r * .12:.1f},{sh_y + r * .62:.1f} '
                 f'L{sh_x:.1f},{sh_y + r * .8:.1f} L{sh_x - r * .12:.1f},{sh_y + r * .62:.1f} Z" fill="{tie}" stroke="{INK}" stroke-width="{ow * .6}"/>')
        for k in (-1, 1):
            g.append(f'<path d="M{sh_x + k * r * .34:.1f},{sh_y:.1f} L{sh_x + k * r * .12:.1f},{sh_y + r * .95:.1f}" stroke="{shade(main, .7)}" stroke-width="{ow * .8}" fill="none"/>')
        for q in range(2):
            g.append(f'<circle cx="{sh_x + r * .06:.1f}" cy="{sh_y + r * (1.0 + q * .22):.1f}" r="{r * .045:.1f}" fill="{shade(main, .6)}"/>')
        g.append(f'<rect x="{sh_x - tw * .82:.1f}" y="{sh_y + r * .75:.1f}" width="{r * .32:.1f}" height="{r * .05:.1f}" fill="{shade(main, .7)}"/>')
    elif outfit in ("shirt",):
        for k in (-1, 1):
            g.append(f'<path d="M{sh_x:.1f},{sh_y + r * .18:.1f} L{sh_x + k * r * .32:.1f},{sh_y - 2:.1f} L{sh_x + k * r * .3:.1f},{sh_y + r * .26:.1f} Z" '
                     f'fill="{shade(main, 1.15)}" stroke="{INK}" stroke-width="{ow * .6}"/>')
        for q in range(4):
            g.append(f'<circle cx="{sh_x:.1f}" cy="{sh_y + r * (.4 + q * .3):.1f}" r="{r * .035:.1f}" fill="{shade(main, .6)}"/>')
        g.append(f'<rect x="{sh_x - tw * .7:.1f}" y="{sh_y + r * .45:.1f}" width="{r * .3:.1f}" height="{r * .28:.1f}" fill="none" stroke="{shade(main, .7)}" stroke-width="{ow * .6}"/>')
    elif outfit in ("polo", "uniform"):
        g.append(f'<path d="M{sh_x - r * .3:.1f},{sh_y - 2:.1f} L{sh_x:.1f},{sh_y + r * .4:.1f} L{sh_x + r * .3:.1f},{sh_y - 2:.1f}" fill="none" stroke="{INK}" stroke-width="{ow * .7}"/>')
        for k in (-1, 1):
            g.append(f'<path d="M{sh_x:.1f},{sh_y + r * .05:.1f} L{sh_x + k * r * .36:.1f},{sh_y - 2:.1f} L{sh_x + k * r * .3:.1f},{sh_y + r * .24:.1f} Z" '
                     f'fill="{shade(main, .85)}" stroke="{INK}" stroke-width="{ow * .6}"/>')
        if outfit == "uniform" or L.get("badge"):
            bx, by = sh_x - s * tw * .5, sh_y + r * .55
            g.append(f'<path d="M{bx:.1f},{by - r * .14:.1f} L{bx + r * .12:.1f},{by - r * .08:.1f} L{bx + r * .1:.1f},{by + r * .1:.1f} '
                     f'L{bx:.1f},{by + r * .17:.1f} L{bx - r * .1:.1f},{by + r * .1:.1f} L{bx - r * .12:.1f},{by - r * .08:.1f} Z" fill="#e8c33c" stroke="{INK}" stroke-width="{ow * .5}"/>')
    elif outfit in ("sweater", "hoodie"):
        g.append(f'<path d="M{sh_x - r * .3:.1f},{sh_y - 2:.1f} Q{sh_x:.1f},{sh_y + r * .3:.1f} {sh_x + r * .3:.1f},{sh_y - 2:.1f}" fill="#f4f1ea" stroke="{INK}" stroke-width="{ow * .7}"/>')
        g.append(f'<rect x="{hip_x - hw - 5:.1f}" y="{bottom - r * .24:.1f}" width="{hw * 2 + 10:.1f}" height="{r * .3:.1f}" fill="{shade(main, .8)}"/>')
        for q in range(9):
            xx = hip_x - hw + q * hw * 2 / 8
            g.append(f'<line x1="{xx:.1f}" y1="{bottom - r * .22:.1f}" x2="{xx:.1f}" y2="{bottom:.1f}" stroke="{shade(main, .65)}" stroke-width="2"/>')
        if outfit == "hoodie":
            g.append(f'<path d="M{sh_x - r * .45:.1f},{sh_y + 2:.1f} Q{sh_x:.1f},{sh_y + r * .55:.1f} {sh_x + r * .45:.1f},{sh_y + 2:.1f}" fill="{shade(main, .85)}" stroke="{INK}" stroke-width="{ow * .6}"/>')
    elif outfit == "tshirt":
        g.append(f'<path d="M{sh_x - r * .28:.1f},{sh_y - 2:.1f} Q{sh_x:.1f},{sh_y + r * .25:.1f} {sh_x + r * .28:.1f},{sh_y - 2:.1f}" fill="{skin}" stroke="{INK}" stroke-width="{ow * .7}"/>')
    elif outfit == "dress":
        g.append(f'<path d="M{sh_x - r * .3:.1f},{sh_y - 2:.1f} Q{sh_x:.1f},{sh_y + r * .32:.1f} {sh_x + r * .3:.1f},{sh_y - 2:.1f}" fill="{skin}" stroke="{INK}" stroke-width="{ow * .7}"/>')
        g.append(f'<rect x="{hip_x - hw * 1.2:.1f}" y="{hip_y - r * .2:.1f}" width="{hw * 2.4:.1f}" height="{r * .14:.1f}" fill="{shade(main, .75)}"/>')
    elif outfit in ("kurta", "shalwar_kameez", "kameez"):
        g.append(f'<path d="M{sh_x - r * .26:.1f},{sh_y - 2:.1f} Q{sh_x:.1f},{sh_y + r * .16:.1f} {sh_x + r * .26:.1f},{sh_y - 2:.1f}" fill="{shade(main, .8)}" stroke="{INK}" stroke-width="{ow * .6}"/>')
        g.append(f'<rect x="{sh_x - r * .07:.1f}" y="{sh_y:.1f}" width="{r * .14:.1f}" height="{r * .75:.1f}" fill="{shade(main, .88)}" stroke="{INK}" stroke-width="{ow * .5}"/>')
        for q in range(3):
            g.append(f'<circle cx="{sh_x:.1f}" cy="{sh_y + r * (.18 + q * .2):.1f}" r="{r * .035:.1f}" fill="{second or "#e0b43a"}"/>')
        for k in (-1, 1):
            g.append(f'<line x1="{hip_x + k * hw2 * .98:.1f}" y1="{hip_y:.1f}" x2="{hip_x + k * hw2 * .98:.1f}" y2="{bottom:.1f}" stroke="{shade(main, .7)}" stroke-width="{ow * .6}"/>')
    elif outfit in ("coat", "robe"):
        g.append(f'<path d="M{sh_x - r * .32:.1f},{sh_y - 2:.1f} L{sh_x - r * .02:.1f},{sh_y + r * .7:.1f} L{sh_x + r * .32:.1f},{sh_y - 2:.1f} Z" fill="{shade(main, .7)}" stroke="{INK}" stroke-width="{ow * .6}"/>')
        g.append(f'<line x1="{sh_x:.1f}" y1="{sh_y + r * .7:.1f}" x2="{hip_x:.1f}" y2="{bottom:.1f}" stroke="{shade(main, .6)}" stroke-width="{ow * .8}"/>')
        g.append(f'<rect x="{hip_x - hw2 - 5:.1f}" y="{hip_y - r * .15:.1f}" width="{hw2 * 2 + 10:.1f}" height="{r * .14:.1f}" fill="{shade(main, .6)}"/>')
        for q in range(3):
            g.append(f'<circle cx="{sh_x + r * .12:.1f}" cy="{sh_y + r * (.85 + q * .3):.1f}" r="{r * .045:.1f}" fill="{shade(main, .5)}"/>')
    elif outfit in ("kaftan", "sultan"):
        gold = "#e0b43a"
        # long open robe with a gold border, a wide sash, and (sultan) a fur collar and a jewel
        g.append(f'<rect x="{sh_x - r * .16:.1f}" y="{sh_y:.1f}" width="{r * .32:.1f}" height="{bottom - sh_y:.1f}" fill="{second or shade(main, 1.35)}"/>')
        for k in (-1, 1):
            g.append(f'<line x1="{sh_x + k * r * .16:.1f}" y1="{sh_y:.1f}" x2="{sh_x + k * r * .16:.1f}" y2="{bottom:.1f}" stroke="{gold}" stroke-width="{r * .08:.1f}"/>')
        g.append(f'<rect x="{hip_x - hw2 - 5:.1f}" y="{hip_y - r * .3:.1f}" width="{hw2 * 2 + 10:.1f}" height="{r * .28:.1f}" fill="{gold if outfit == "sultan" else "#c4453a"}" stroke="{INK}" stroke-width="{ow * .5}"/>')
        for q in range(4):
            g.append(f'<path d="M{sh_x - tw:.1f},{sh_y + r * (.6 + q * .45):.1f} q{r * .3:.1f},{r * .12:.1f} {r * .6:.1f},0" fill="none" stroke="{shade(main, .7)}" stroke-width="{ow * .5}"/>')
        if outfit == "sultan":
            g.append(f'<path d="M{sh_x - tw:.1f},{sh_y + r * .3:.1f} Q{sh_x:.1f},{sh_y + r * .75:.1f} {sh_x + tw:.1f},{sh_y + r * .3:.1f} L{sh_x + tw:.1f},{sh_y - 4:.1f} L{sh_x - tw:.1f},{sh_y - 4:.1f} Z" fill="#f3ead6" stroke="{INK}" stroke-width="{ow * .6}"/>')
            g.append(f'<circle cx="{sh_x:.1f}" cy="{hip_y - r * .16:.1f}" r="{r * .12:.1f}" fill="#2f8f5a" stroke="{INK}" stroke-width="{ow * .5}"/>')
    elif outfit in ("armor", "knight"):
        steel = "#aeb6c2"
        g.append(f'<rect x="{sh_x - tw - 6:.1f}" y="{sh_y - 6:.1f}" width="{tw * 2 + 12:.1f}" height="{bottom - sh_y + 12:.1f}" fill="{steel}"/>')
        for q in range(5):
            yy = sh_y + r * (.35 + q * .38)
            g.append(f'<path d="M{sh_x - tw - 6:.1f},{yy:.1f} Q{sh_x:.1f},{yy + r * .16:.1f} {sh_x + tw + 6:.1f},{yy:.1f}" fill="none" stroke="#6c7480" stroke-width="{ow * .7}"/>')
        g.append(f'<path d="M{sh_x:.1f},{sh_y + r * .2:.1f} L{sh_x:.1f},{bottom:.1f}" stroke="#ffffff" stroke-opacity=".5" stroke-width="{r * .08:.1f}"/>')
        g.append(f'<rect x="{hip_x - hw2 - 5:.1f}" y="{hip_y - r * .2:.1f}" width="{hw2 * 2 + 10:.1f}" height="{r * .2:.1f}" fill="#6b4a2e"/>')
    elif outfit in ("soldier", "tunic", "janissary"):
        g.append(f'<path d="M{sh_x - tw:.1f},{sh_y:.1f} L{hip_x + hw2:.1f},{hip_y:.1f}" stroke="#6b4a2e" stroke-width="{r * .22:.1f}"/>')
        g.append(f'<rect x="{hip_x - hw2 - 5:.1f}" y="{hip_y - r * .2:.1f}" width="{hw2 * 2 + 10:.1f}" height="{r * .22:.1f}" fill="#6b4a2e"/>')
        g.append(f'<circle cx="{hip_x:.1f}" cy="{hip_y - r * .09:.1f}" r="{r * .1:.1f}" fill="#e0b43a" stroke="{INK}" stroke-width="{ow * .5}"/>')
        for q in range(3):
            g.append(f'<circle cx="{sh_x + r * .05:.1f}" cy="{sh_y + r * (.4 + q * .3):.1f}" r="{r * .05:.1f}" fill="#e0b43a"/>')
    elif outfit in ("tribal", "wild", "fur"):
        g.append(f'<path d="M{sh_x - tw - 6:.1f},{sh_y + r * .5:.1f} L{sh_x + tw + 6:.1f},{sh_y - 6:.1f} L{sh_x + tw + 6:.1f},{bottom:.1f} '
                 + "".join(f"L{sh_x + tw + 6 - (q + .5) * (tw * 2 + 12) / 6:.1f},{bottom + (r * .25 if q % 2 == 0 else 0):.1f} " for q in range(6))
                 + f'L{sh_x - tw - 6:.1f},{bottom:.1f} Z" fill="{shade(main, .85)}" stroke="{INK}" stroke-width="{ow * .6}"/>')
        for q in range(6):
            g.append(f'<path d="M{sh_x - tw + q * tw * .35:.1f},{sh_y + r * (.6 + (q % 3) * .4):.1f} l{r * .12:.1f},{r * .2:.1f}" stroke="{shade(main, .55)}" stroke-width="{ow * .6}"/>')
        g.append(f'<path d="M{sh_x - tw:.1f},{sh_y + r * .1:.1f} L{sh_x + tw:.1f},{hip_y:.1f}" stroke="#7a5230" stroke-width="{r * .1:.1f}"/>')
        for q in range(3):
            g.append(f'<path d="M{sh_x - tw * .3 + q * r * .22:.1f},{sh_y + r * .2:.1f} l{r * .05:.1f},{r * .22:.1f} l{r * .05:.1f},-{r * .22:.1f}" fill="#f3ead6" stroke="{INK}" stroke-width="{ow * .4}"/>')
    elif outfit == "toga":
        g.append(f'<path d="M{sh_x - tw - 6:.1f},{sh_y - 6:.1f} L{sh_x + tw * .2:.1f},{sh_y - 6:.1f} L{hip_x + hw2 + 6:.1f},{bottom:.1f} L{hip_x - hw2 - 6:.1f},{bottom:.1f} Z" fill="{second or "#c4453a"}" opacity=".9"/>')
        for q in range(3):
            g.append(f'<path d="M{sh_x - tw + q * r * .25:.1f},{sh_y + r * .1:.1f} L{hip_x + hw2 - r * .2 + q * r * .1:.1f},{bottom:.1f}" stroke="{shade(second or "#c4453a", .7)}" stroke-width="{ow * .5}"/>')
    elif outfit in ("cloak", "villain"):
        dark = main if outfit == "cloak" else "#2a2333"
        g.append(f'<rect x="{sh_x - tw - 6:.1f}" y="{sh_y - 6:.1f}" width="{tw * 2 + 12:.1f}" height="{bottom - sh_y + 12:.1f}" fill="{dark}"/>')
        g.append(f'<rect x="{sh_x - r * .14:.1f}" y="{sh_y:.1f}" width="{r * .28:.1f}" height="{bottom - sh_y:.1f}" fill="{shade(dark, 1.5)}"/>')
        if outfit == "villain":
            g.append(f'<path d="M{sh_x - tw:.1f},{sh_y + r * .1:.1f} L{sh_x - tw * .4:.1f},{sh_y - r * .5:.1f} L{sh_x:.1f},{sh_y + r * .2:.1f} L{sh_x + tw * .4:.1f},{sh_y - r * .5:.1f} L{sh_x + tw:.1f},{sh_y + r * .1:.1f}" fill="#8a1f2b" stroke="{INK}" stroke-width="{ow * .6}"/>')
    elif outfit in ("lab_coat", "doctor"):
        g.append(f'<rect x="{sh_x - tw - 6:.1f}" y="{sh_y - 6:.1f}" width="{tw * 2 + 12:.1f}" height="{bottom - sh_y + 12:.1f}" fill="#f6f6f2"/>')
        g.append(f'<path d="M{sh_x - r * .3:.1f},{sh_y - 2:.1f} L{sh_x:.1f},{sh_y + r * .8:.1f} L{sh_x + r * .3:.1f},{sh_y - 2:.1f} Z" fill="{second or "#4a78b5"}"/>')
        g.append(f'<rect x="{sh_x + tw * .35:.1f}" y="{sh_y + r * .55:.1f}" width="{r * .3:.1f}" height="{r * .25:.1f}" fill="none" stroke="{INK}" stroke-width="{ow * .5}"/>')
    elif outfit == "apron":
        g.append(f'<path d="M{sh_x - r * .3:.1f},{sh_y + r * .2:.1f} L{sh_x + r * .3:.1f},{sh_y + r * .2:.1f} L{hip_x + hw * .75:.1f},{bottom + 2:.1f} '
                 f'L{hip_x - hw * .75:.1f},{bottom + 2:.1f} Z" fill="#f6f4ee" stroke="{INK}" stroke-width="{ow * .6}"/>')
    elif outfit == "overalls":
        g.append(f'<rect x="{sh_x - tw - 5:.1f}" y="{sh_y - 5:.1f}" width="{tw * 2 + 10:.1f}" height="{r * .55:.1f}" fill="{col(L.get("shirt", "red"), CLOTH, "#c4453a")}"/>')
        for k in (-1, 1):
            g.append(f'<rect x="{sh_x + k * r * .32 - r * .07:.1f}" y="{sh_y - 3:.1f}" width="{r * .14:.1f}" height="{r * .6:.1f}" fill="{shade(main, .85)}" stroke="{INK}" stroke-width="{ow * .5}"/>')
    elif outfit == "vest":
        g.append(f'<rect x="{sh_x - tw - 5:.1f}" y="{sh_y - 5:.1f}" width="{tw * 2 + 10:.1f}" height="{bottom - sh_y + 10:.1f}" fill="#f4f2ec"/>')
        g.append(f'<path d="M{sh_x - tw:.1f},{sh_y:.1f} L{sh_x - r * .1:.1f},{sh_y + r * .9:.1f} L{hip_x - r * .1:.1f},{bottom:.1f} L{hip_x - hw - 5:.1f},{bottom:.1f} Z" fill="{main}"/>')
        g.append(f'<path d="M{sh_x + tw:.1f},{sh_y:.1f} L{sh_x + r * .1:.1f},{sh_y + r * .9:.1f} L{hip_x + r * .1:.1f},{bottom:.1f} L{hip_x + hw + 5:.1f},{bottom:.1f} Z" fill="{main}"/>')
    if outfit not in ("dress", "coat", "robe", "apron") and not long_body:
        g.append(f'<rect x="{hip_x - hw - 5:.1f}" y="{bottom - r * .1:.1f}" width="{hw * 2 + 10:.1f}" height="{r * .1:.1f}" fill="#000" opacity=".18"/>')
    g.append("</g>")
    out.extend(g)
    out.append(f'<path d="{tp}" fill="none" stroke="{INK}" stroke-width="{ow}" stroke-linejoin="round"/>')

    # --- arms
    sho = (sh_x, sh_y + r * .2)
    sleeve = main if outfit not in ("vest", "overalls", "apron") else (
        "#f4f2ec" if outfit == "vest" else col(L.get("shirt", "red"), CLOTH, "#c4453a"))
    if outfit == "apron":
        sleeve = col(L.get("shirt", "white"), CLOTH, "#f4f2ec")
    short = outfit in ("tshirt", "polo", "dress")

    def arm(k):
        e, f = P[k]
        side = -1 if k == "L" else 1
        sp = (sho[0] + side * (tw - r * .14) * s, sho[1])
        el = (sp[0] + e[0] * r * s, sp[1] + e[1] * r)
        hd = (sp[0] + f[0] * r * s, sp[1] + f[1] * r)
        aw = r * .3 * (1.1 if L["build"] == "heavy" else 1)
        if short:
            mid = (sp[0] + (el[0] - sp[0]) * .7, sp[1] + (el[1] - sp[1]) * .7)
            tube([sp, el, hd], aw * .82, skin)
            tube([sp, mid], aw * 1.05, sleeve, cap="butt")
        else:
            tube([sp, el, hd], aw, sleeve)
            # cuff
            dx, dy = hd[0] - el[0], hd[1] - el[1]
            ln = math.hypot(dx, dy) or 1
            cx_, cy_ = hd[0] - dx / ln * r * .16, hd[1] - dy / ln * r * .16
            if outfit == "suit":
                out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{aw * .5:.1f}" fill="#f7f5ef" stroke="{INK}" stroke-width="{ow * .6}"/>')
        fing = P.get("finger", "")
        out.append(f'<circle cx="{hd[0]:.1f}" cy="{hd[1]:.1f}" r="{r * .19:.1f}" fill="{skin}" stroke="{INK}" stroke-width="{ow}"/>')
        if fing.startswith(k + "_"):
            if fing.endswith("up"):
                tube([(hd[0], hd[1] - r * .1), (hd[0] + s * r * .03, hd[1] - r * .45)], r * .1, skin)
            else:
                dd = 1 if k == "R" else -1
                tube([(hd[0] + s * dd * r * .12, hd[1]), (hd[0] + s * dd * r * .46, hd[1] - r * .02)], r * .1, skin)
        return hd

    front = P.get("front")
    if not front:
        arm("L")
        arm("R")

    # --- head
    for k in (-1, 1):
        out.append(f'<ellipse cx="{hx + k * hr * .98:.1f}" cy="{hy + hr * .08:.1f}" rx="{hr * .17:.1f}" ry="{hr * .24:.1f}" fill="{skin}" stroke="{INK}" stroke-width="{ow}"/>')
    gid = f"sk_{uid}"
    defs.append(f'<radialGradient id="{gid}" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="{shade(skin, 1.12)}"/>'
                f'<stop offset=".75" stop-color="{skin}"/><stop offset="1" stop-color="{shade(skin, .9)}"/></radialGradient>')
    hry = hr * (1.0 if age != "kid" else .98)
    out.append(f'<ellipse cx="{hx:.1f}" cy="{hy:.1f}" rx="{hr:.1f}" ry="{hry:.1f}" fill="url(#{gid})" stroke="{INK}" stroke-width="{ow}"/>')
    out.extend(_face(hx, hy, hr, face, st, L, skin, ow, s))
    out.extend(_hair(hx, hy, hr, hst, hairc, ow, L))
    out.extend(_facial(hx, hy, hr, str(L.get("facial", "none")).lower(), hairc, ow, face, st))
    out.extend(_glasses(hx, hy, hr, str(L.get("glasses", "none")).lower(), ow))
    out.extend(_hat(hx, hy, hr, str(L.get("hat", "none")).lower(), ow, col(L.get("hat_color"), CLOTH, "")))
    if front:
        arm("L")
        arm("R")
    return "".join(out), "".join(defs)


def _face(hx, hy, r, face, st, L, skin, ow, s):
    o = []
    look = float(st.get("look", 0) or 0) * r * .07
    blink = st.get("blink")
    mouth = float(st.get("mouth", 0) or 0)
    ex, ey = r * .34, hy - r * .02
    W = ow * .9
    age = str(L.get("age", "adult")).lower()

    def dot_eye(x, y, rx=.095, ry=.12):
        o.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r * rx:.1f}" ry="{r * ry:.1f}" fill="{INK}"/>')
        o.append(f'<circle cx="{x - r * .03:.1f}" cy="{y - r * .04:.1f}" r="{r * .03:.1f}" fill="#fff"/>')

    def brow(side, y_in, y_out, lift=0):
        x = hx + side * ex
        o.append(f'<path d="M{x - side * r * .14:.1f},{ey - y_in * r - lift:.1f} L{x + side * r * .17:.1f},{ey - y_out * r - lift:.1f}" '
                 f'stroke="{INK}" stroke-width="{W:.1f}" stroke-linecap="round" fill="none"/>')

    # eyes
    if blink or face == "sleepy":
        for k in (-1, 1):
            o.append(f'<path d="M{hx + k * ex - r * .11:.1f},{ey:.1f} Q{hx + k * ex:.1f},{ey + r * .05:.1f} {hx + k * ex + r * .11:.1f},{ey:.1f}" stroke="{INK}" stroke-width="{W:.1f}" fill="none" stroke-linecap="round"/>')
    elif face == "laugh":
        for k in (-1, 1):
            o.append(f'<path d="M{hx + k * ex - r * .12:.1f},{ey + r * .03:.1f} Q{hx + k * ex:.1f},{ey - r * .12:.1f} {hx + k * ex + r * .12:.1f},{ey + r * .03:.1f}" stroke="{INK}" stroke-width="{W:.1f}" fill="none" stroke-linecap="round"/>')
    elif face in ("shocked", "scared"):
        for k in (-1, 1):
            o.append(f'<circle cx="{hx + k * ex:.1f}" cy="{ey:.1f}" r="{r * .17:.1f}" fill="#fff" stroke="{INK}" stroke-width="{W * .8:.1f}"/>')
            o.append(f'<circle cx="{hx + k * ex + look:.1f}" cy="{ey:.1f}" r="{r * .075:.1f}" fill="{INK}"/>')
    else:
        for k in (-1, 1):
            dot_eye(hx + k * ex + look, ey + (r * .02 if face in ("smug", "unimpressed") else 0))
        if face in ("smug", "unimpressed", "sad"):
            for k in (-1, 1):
                o.append(f'<path d="M{hx + k * ex - r * .14:.1f},{ey - r * .05:.1f} L{hx + k * ex + r * .14:.1f},{ey - r * .05:.1f}" stroke="{skin}" stroke-width="{r * .1:.1f}"/>')
                o.append(f'<path d="M{hx + k * ex - r * .13:.1f},{ey - r * .01:.1f} L{hx + k * ex + r * .13:.1f},{ey - r * .01:.1f}" stroke="{INK}" stroke-width="{W * .8:.1f}" stroke-linecap="round"/>')
    # brows
    if face == "angry":
        brow(1, .14, .32), brow(-1, .14, .32)
    elif face in ("sad", "worried", "scared", "sweating"):
        brow(1, .34, .2), brow(-1, .34, .2)
    elif face in ("shocked",):
        brow(1, .4, .44), brow(-1, .4, .44)
    elif face in ("thinking", "confused", "smug"):
        brow(s, .22, .4), brow(-s, .24, .22)
    elif face in ("happy", "excited", "laugh"):
        brow(1, .3, .27), brow(-1, .3, .27)
    else:
        brow(1, .26, .26), brow(-1, .26, .26)
    # nose
    o.append(f'<path d="M{hx + s * r * .02:.1f},{hy + r * .1:.1f} Q{hx + s * r * .14:.1f},{hy + r * .26:.1f} {hx - s * r * .03:.1f},{hy + r * .3:.1f}" '
             f'stroke="{shade(skin, .62)}" stroke-width="{W * .75:.1f}" fill="none" stroke-linecap="round"/>')
    # cheeks
    if face in ("happy", "laugh", "excited") or age == "kid":
        for k in (-1, 1):
            o.append(f'<ellipse cx="{hx + k * r * .58:.1f}" cy="{hy + r * .32:.1f}" rx="{r * .12:.1f}" ry="{r * .06:.1f}" fill="#f2a09a" opacity=".55"/>')
    # wrinkles
    if age == "old":
        for k in (-1, 1):
            o.append(f'<path d="M{hx + k * r * .2:.1f},{ey + r * .17:.1f} Q{hx + k * ex:.1f},{ey + r * .24:.1f} {hx + k * r * .5:.1f},{ey + r * .15:.1f}" stroke="{shade(skin, .78)}" stroke-width="{W * .45:.1f}" fill="none"/>')
            o.append(f'<path d="M{hx + k * r * .5:.1f},{hy + r * .38:.1f} Q{hx + k * r * .55:.1f},{hy + r * .5:.1f} {hx + k * r * .46:.1f},{hy + r * .6:.1f}" stroke="{shade(skin, .72)}" stroke-width="{W * .5:.1f}" fill="none"/>')
    # mouth
    my = hy + r * .48
    mw = r * .26
    if mouth > .15:
        h = r * (.07 + .17 * min(1.0, mouth))
        wdt = mw * (.85 if face not in ("happy", "laugh", "excited") else 1.05)
        o.append(f'<ellipse cx="{hx:.1f}" cy="{my + h * .3:.1f}" rx="{wdt:.1f}" ry="{h:.1f}" fill="#5a2a26" stroke="{INK}" stroke-width="{W * .8:.1f}"/>')
        if h > r * .12:
            o.append(f'<ellipse cx="{hx:.1f}" cy="{my + h * .85:.1f}" rx="{wdt * .5:.1f}" ry="{h * .35:.1f}" fill="#d9706a"/>')
            o.append(f'<rect x="{hx - wdt * .6:.1f}" y="{my + h * .3 - h + 1:.1f}" width="{wdt * 1.2:.1f}" height="{h * .28:.1f}" fill="#fff" opacity=".9"/>')
    elif face in ("shocked", "scared"):
        o.append(f'<ellipse cx="{hx:.1f}" cy="{my + r * .04:.1f}" rx="{r * (.11 if face == "shocked" else .17):.1f}" ry="{r * .14:.1f}" fill="#5a2a26" stroke="{INK}" stroke-width="{W * .8:.1f}"/>')
    elif face in ("laugh", "excited"):
        o.append(f'<path d="M{hx - mw:.1f},{my - r * .04:.1f} Q{hx:.1f},{my + r * .34:.1f} {hx + mw:.1f},{my - r * .04:.1f} Z" fill="#5a2a26" stroke="{INK}" stroke-width="{W * .8:.1f}"/>')
    elif face == "happy":
        o.append(f'<path d="M{hx - mw:.1f},{my - r * .04:.1f} Q{hx:.1f},{my + r * .2:.1f} {hx + mw:.1f},{my - r * .04:.1f}" stroke="{INK}" stroke-width="{W:.1f}" fill="none" stroke-linecap="round"/>')
    elif face == "smug":
        o.append(f'<path d="M{hx - s * mw:.1f},{my + r * .02:.1f} Q{hx:.1f},{my + r * .08:.1f} {hx + s * mw:.1f},{my - r * .1:.1f}" stroke="{INK}" stroke-width="{W:.1f}" fill="none" stroke-linecap="round"/>')
    elif face in ("sad", "angry"):
        o.append(f'<path d="M{hx - mw * .8:.1f},{my + r * .08:.1f} Q{hx:.1f},{my - r * .08:.1f} {hx + mw * .8:.1f},{my + r * .08:.1f}" stroke="{INK}" stroke-width="{W:.1f}" fill="none" stroke-linecap="round"/>')
    elif face in ("worried", "sweating", "confused", "disgusted"):
        pts = " ".join(f"{hx - mw * .8 + i * mw * 1.6 / 6:.1f},{my + (r * .03 if i % 2 else -r * .03):.1f}" for i in range(7))
        o.append(f'<polyline points="{pts}" stroke="{INK}" stroke-width="{W:.1f}" fill="none" stroke-linecap="round"/>')
    elif face == "thinking":
        o.append(f'<path d="M{hx - s * r * .02:.1f},{my:.1f} L{hx + s * mw * .7:.1f},{my - r * .04:.1f}" stroke="{INK}" stroke-width="{W:.1f}" stroke-linecap="round"/>')
    else:
        o.append(f'<path d="M{hx - mw * .6:.1f},{my:.1f} Q{hx:.1f},{my + r * .05:.1f} {hx + mw * .6:.1f},{my:.1f}" stroke="{INK}" stroke-width="{W:.1f}" fill="none" stroke-linecap="round"/>')
    if face in ("sweating", "scared", "worried"):
        sx, sy = hx + s * r * .92, hy - r * .38
        o.append(f'<path d="M{sx:.1f},{sy - r * .22:.1f} Q{sx + r * .12:.1f},{sy + r * .02:.1f} {sx:.1f},{sy + r * .1:.1f} Q{sx - r * .12:.1f},{sy + r * .02:.1f} {sx:.1f},{sy - r * .22:.1f} Z" fill="#9fd0f0" stroke="{INK}" stroke-width="{W * .6:.1f}"/>')
    return o


def _hair(hx, hy, r, st, c, ow, L):
    o = []
    hat = str(L.get("hat", "none")).lower()
    if hat in ("headphones", "headset", "headband", "bandana_head", "tribal"):
        hat = "none"
    if st in ("bald", "none") or (hat not in ("none", "") and st not in ("long", "bob", "ponytail")):
        if st == "bald":
            o.append(f'<ellipse cx="{hx - r * .35:.1f}" cy="{hy - r * .6:.1f}" rx="{r * .2:.1f}" ry="{r * .1:.1f}" fill="#fff" opacity=".35"/>')
        if hat not in ("none", "") and st not in ("bald",):
            for k in (-1, 1):
                o.append(f'<path d="M{hx + k * r * .98:.1f},{hy - r * .35:.1f} Q{hx + k * r * 1.02:.1f},{hy - r * .05:.1f} {hx + k * r * .9:.1f},{hy + r * .1:.1f}" stroke="{c}" stroke-width="{r * .16:.1f}" fill="none"/>')
        return o
    st_ = f'stroke="{INK}" stroke-width="{ow}" stroke-linejoin="round"'
    if st in ("short", "side_part", "slick", "spiky", "buzz", "long", "bob", "ponytail", "bun", "curly"):
        fr = .2 if st != "buzz" else .32
        base = (f"M{hx - r * 1.0:.1f},{hy - r * .08:.1f} Q{hx - r * 1.08:.1f},{hy - r * 1.18:.1f} {hx:.1f},{hy - r * 1.12:.1f} "
                f"Q{hx + r * 1.08:.1f},{hy - r * 1.18:.1f} {hx + r * 1.0:.1f},{hy - r * .08:.1f} ")
        if st in ("long", "bob", "ponytail", "bun"):
            d = base + (f"Q{hx + r * .85:.1f},{hy - r * .7:.1f} {hx + r * .1:.1f},{hy - r * .62:.1f} "
                        f"Q{hx - r * .25:.1f},{hy - r * .5:.1f} {hx - r * .55:.1f},{hy - r * .42:.1f} Q{hx - r * .85:.1f},{hy - r * .3:.1f} {hx - r * 1.0:.1f},{hy - r * .08:.1f} Z")
        elif st == "side_part" or st == "slick":
            d = base + (f"Q{hx + r * .8:.1f},{hy - r * .55:.1f} {hx + r * .2:.1f},{hy - r * .62:.1f} "
                        f"Q{hx - r * .45:.1f},{hy - r * .72:.1f} {hx - r * .75:.1f},{hy - r * .4:.1f} Q{hx - r * .95:.1f},{hy - r * .25:.1f} {hx - r * 1.0:.1f},{hy - r * .08:.1f} Z")
        else:
            d = base + (f"L{hx + r * .92:.1f},{hy - r * .4:.1f} Q{hx + r * .55:.1f},{hy - r * (1 - fr) * .7:.1f} {hx + r * .3:.1f},{hy - r * .55:.1f} "
                        f"Q{hx:.1f},{hy - r * .72:.1f} {hx - r * .3:.1f},{hy - r * .55:.1f} Q{hx - r * .6:.1f},{hy - r * .7:.1f} {hx - r * .92:.1f},{hy - r * .4:.1f} Z")
        o.append(f'<path d="{d}" fill="{c}" {st_}/>')
        if st == "side_part":
            o.append(f'<path d="M{hx - r * .35:.1f},{hy - r * 1.08:.1f} Q{hx - r * .3:.1f},{hy - r * .8:.1f} {hx - r * .45:.1f},{hy - r * .55:.1f}" stroke="{shade(c, .65)}" stroke-width="3" fill="none"/>')
        if st == "spiky":
            for k in range(5):
                x0 = hx - r * .8 + k * r * .4
                o.append(f'<path d="M{x0:.1f},{hy - r * .95:.1f} L{x0 + r * .2:.1f},{hy - r * 1.35:.1f} L{x0 + r * .4:.1f},{hy - r * .98:.1f}" fill="{c}" {st_}/>')
        if st == "curly":
            for k in range(7):
                a = math.pi * (1.05 + k * .15)
                o.append(f'<circle cx="{hx + math.cos(a) * r * .95:.1f}" cy="{hy - r * .15 + math.sin(a) * r * .95:.1f}" r="{r * .2:.1f}" fill="{c}" {st_}/>')
        if st == "bun":
            o.append(f'<circle cx="{hx:.1f}" cy="{hy - r * 1.25:.1f}" r="{r * .3:.1f}" fill="{c}" {st_}/>')
        if st == "ponytail":
            o.append(f'<path d="M{hx + r * .85:.1f},{hy - r * .6:.1f} Q{hx + r * 1.5:.1f},{hy - r * .2:.1f} {hx + r * 1.2:.1f},{hy + r * .7:.1f} Q{hx + r * 1.05:.1f},{hy:.1f} {hx + r * .9:.1f},{hy - r * .3:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<path d="M{hx - r * .5:.1f},{hy - r * .95:.1f} Q{hx - r * .2:.1f},{hy - r * 1.05:.1f} {hx + r * .1:.1f},{hy - r * 1.0:.1f}" stroke="#fff" stroke-opacity=".28" stroke-width="{r * .06:.1f}" fill="none" stroke-linecap="round"/>')
    elif st in ("thin_combed", "balding"):
        # thin hair combed back (older men): low cap + fuller sides
        d = (f"M{hx - r * 1.0:.1f},{hy + r * .05:.1f} Q{hx - r * 1.1:.1f},{hy - r * 1.12:.1f} {hx - r * .05:.1f},{hy - r * 1.1:.1f} "
             f"Q{hx + r * 1.1:.1f},{hy - r * 1.12:.1f} {hx + r * 1.0:.1f},{hy + r * .05:.1f} L{hx + r * .86:.1f},{hy - r * .02:.1f} "
             f"Q{hx + r * .84:.1f},{hy - r * .55:.1f} {hx + r * .5:.1f},{hy - r * .72:.1f} Q{hx:.1f},{hy - r * .86:.1f} {hx - r * .5:.1f},{hy - r * .72:.1f} "
             f"Q{hx - r * .84:.1f},{hy - r * .55:.1f} {hx - r * .86:.1f},{hy - r * .02:.1f} Z")
        if shade(c, 1.0) in ("#eceae4", "#cfcdc8", "#a9a6a1") or c.lower() in ("#eceae4",):
            c = shade(c, .93)
        if st == "balding":
            for k in (-1, 1):
                o.append(f'<path d="M{hx + k * r * .99:.1f},{hy - r * .45:.1f} Q{hx + k * r * 1.08:.1f},{hy - r * .05:.1f} {hx + k * r * .92:.1f},{hy + r * .2:.1f} '
                         f'L{hx + k * r * .78:.1f},{hy + r * .1:.1f} Q{hx + k * r * .86:.1f},{hy - r * .2:.1f} {hx + k * r * .8:.1f},{hy - r * .5:.1f} Z" fill="{c}" {st_}/>')
        else:
            o.append(f'<path d="{d}" fill="{c}" {st_}/>')
            for k in range(4):
                o.append(f'<path d="M{hx - r * .62 + k * r * .36:.1f},{hy - r * .76:.1f} Q{hx - r * .42 + k * r * .36:.1f},{hy - r * .92:.1f} {hx - r * .14 + k * r * .36:.1f},{hy - r * .9:.1f}" stroke="{shade(c, .72)}" stroke-width="3" fill="none" stroke-linecap="round"/>')
    elif st == "afro":
        pass
    return o


def _facial(hx, hy, r, kind, c, ow, face, st):
    o = []
    if kind in ("mustache", "moustache", "beard", "full_beard"):
        o.append(f'<path d="M{hx - r * .35:.1f},{hy + r * .4:.1f} Q{hx - r * .15:.1f},{hy + r * .26:.1f} {hx:.1f},{hy + r * .34:.1f} Q{hx + r * .15:.1f},{hy + r * .26:.1f} '
                 f'{hx + r * .35:.1f},{hy + r * .4:.1f} Q{hx + r * .18:.1f},{hy + r * .44:.1f} {hx:.1f},{hy + r * .4:.1f} Q{hx - r * .18:.1f},{hy + r * .44:.1f} {hx - r * .35:.1f},{hy + r * .4:.1f} Z" '
                 f'fill="{c}" stroke="{INK}" stroke-width="{ow * .6}"/>')
    if kind in ("beard", "full_beard"):
        o.append(f'<path d="M{hx - r * .95:.1f},{hy + r * .05:.1f} Q{hx - r * .9:.1f},{hy + r * .95:.1f} {hx:.1f},{hy + r * 1.08:.1f} Q{hx + r * .9:.1f},{hy + r * .95:.1f} '
                 f'{hx + r * .95:.1f},{hy + r * .05:.1f} Q{hx + r * .7:.1f},{hy + r * .55:.1f} {hx + r * .3:.1f},{hy + r * .62:.1f} Q{hx:.1f},{hy + r * .72:.1f} '
                 f'{hx - r * .3:.1f},{hy + r * .62:.1f} Q{hx - r * .7:.1f},{hy + r * .55:.1f} {hx - r * .95:.1f},{hy + r * .05:.1f} Z" fill="{c}" stroke="{INK}" stroke-width="{ow * .7}"/>')
    elif kind == "goatee":
        o.append(f'<path d="M{hx - r * .2:.1f},{hy + r * .62:.1f} Q{hx:.1f},{hy + r * .95:.1f} {hx + r * .2:.1f},{hy + r * .62:.1f} Z" fill="{c}" stroke="{INK}" stroke-width="{ow * .6}"/>')
    elif kind == "stubble":
        o.append(f'<path d="M{hx - r * .8:.1f},{hy + r * .3:.1f} Q{hx:.1f},{hy + r * 1.15:.1f} {hx + r * .8:.1f},{hy + r * .3:.1f} Q{hx:.1f},{hy + r * .85:.1f} {hx - r * .8:.1f},{hy + r * .3:.1f} Z" fill="{c}" opacity=".28"/>')
    return o


def _glasses(hx, hy, r, kind, ow):
    if kind in ("none", "", "false", "no"):
        return []
    ex, ey = r * .34, hy - r * .02
    if kind in ("square", "thick", "big"):
        w = r * .26 if kind != "thick" else r * .28
        h = r * .2
        sw = ow * (1.35 if kind in ("thick", "big") else 1.0)
        o = []
        for k in (-1, 1):
            o.append(f'<rect x="{hx + k * ex - w:.1f}" y="{ey - h:.1f}" width="{w * 2:.1f}" height="{h * 2:.1f}" rx="{r * .07:.1f}" fill="#ffffff" fill-opacity=".18" stroke="{INK}" stroke-width="{sw:.1f}"/>')
        o.append(f'<path d="M{hx - ex + w:.1f},{ey - h * .3:.1f} Q{hx:.1f},{ey - h * .7:.1f} {hx + ex - w:.1f},{ey - h * .3:.1f}" stroke="{INK}" stroke-width="{sw:.1f}" fill="none"/>')
        return o
    o = []
    for k in (-1, 1):
        o.append(f'<circle cx="{hx + k * ex:.1f}" cy="{ey:.1f}" r="{r * .2:.1f}" fill="#fff" fill-opacity=".15" stroke="{INK}" stroke-width="{ow * .8:.1f}"/>')
    o.append(f'<path d="M{hx - ex + r * .2:.1f},{ey:.1f} Q{hx:.1f},{ey - r * .08:.1f} {hx + ex - r * .2:.1f},{ey:.1f}" stroke="{INK}" stroke-width="{ow * .8:.1f}" fill="none"/>')
    return o


def _hat(hx, hy, r, kind, ow, hc):
    if kind in ("none", "", "false"):
        return []
    st_ = f'stroke="{INK}" stroke-width="{ow}" stroke-linejoin="round"'
    top = hy - r * .55
    o = []
    if kind in ("cap", "baseball"):
        c = hc or "#c4453a"
        o.append(f'<path d="M{hx - r * 1.0:.1f},{top + r * .1:.1f} Q{hx - r * .95:.1f},{hy - r * 1.2:.1f} {hx:.1f},{hy - r * 1.15:.1f} Q{hx + r * .95:.1f},{hy - r * 1.2:.1f} {hx + r * 1.0:.1f},{top + r * .1:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<path d="M{hx + r * .2:.1f},{top + r * .1:.1f} L{hx + r * 1.45:.1f},{top + r * .14:.1f} Q{hx + r * 1.4:.1f},{top + r * .3:.1f} {hx + r * .3:.1f},{top + r * .28:.1f} Z" fill="{shade(c, .8)}" {st_}/>')
    elif kind in ("fedora", "trilby"):
        c = hc or "#5a4a3c"
        o.append(f'<ellipse cx="{hx:.1f}" cy="{top + r * .05:.1f}" rx="{r * 1.4:.1f}" ry="{r * .2:.1f}" fill="{c}" {st_}/>')
        o.append(f'<path d="M{hx - r * .8:.1f},{top + r * .05:.1f} L{hx - r * .7:.1f},{hy - r * 1.3:.1f} Q{hx:.1f},{hy - r * 1.1:.1f} {hx + r * .7:.1f},{hy - r * 1.3:.1f} L{hx + r * .8:.1f},{top + r * .05:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<rect x="{hx - r * .78:.1f}" y="{top - r * .2:.1f}" width="{r * 1.56:.1f}" height="{r * .18:.1f}" fill="{shade(c, .55)}"/>')
    elif kind in ("hardhat", "hard_hat", "helmet_construction"):
        c = hc or "#efc43a"
        o.append(f'<path d="M{hx - r * 1.05:.1f},{top + r * .1:.1f} Q{hx - r:.1f},{hy - r * 1.3:.1f} {hx:.1f},{hy - r * 1.25:.1f} Q{hx + r:.1f},{hy - r * 1.3:.1f} {hx + r * 1.05:.1f},{top + r * .1:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<rect x="{hx - r * 1.25:.1f}" y="{top:.1f}" width="{r * 2.5:.1f}" height="{r * .16:.1f}" rx="6" fill="{c}" {st_}/>')
    elif kind in ("police", "officer", "officer_cap", "pilot"):
        c = hc or "#2f3d5c"
        o.append(f'<path d="M{hx - r * 1.1:.1f},{top - r * .4:.1f} L{hx + r * 1.1:.1f},{top - r * .4:.1f} L{hx + r * .9:.1f},{top + r * .1:.1f} L{hx - r * .9:.1f},{top + r * .1:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<path d="M{hx - r * .9:.1f},{top + r * .1:.1f} L{hx + r * .95:.1f},{top + r * .1:.1f} L{hx + r * 1.1:.1f},{top + r * .3:.1f} L{hx - r * .2:.1f},{top + r * .25:.1f} Z" fill="{INK}"/>')
        o.append(f'<circle cx="{hx:.1f}" cy="{top - r * .15:.1f}" r="{r * .12:.1f}" fill="#e8c33c" stroke="{INK}" stroke-width="2"/>')
    elif kind == "chef":
        o.append(f'<path d="M{hx - r * .8:.1f},{top + r * .1:.1f} L{hx - r * .8:.1f},{top - r * .5:.1f} Q{hx - r * 1.2:.1f},{top - r * 1.3:.1f} {hx - r * .3:.1f},{top - r * 1.1:.1f} '
                 f'Q{hx:.1f},{top - r * 1.6:.1f} {hx + r * .3:.1f},{top - r * 1.1:.1f} Q{hx + r * 1.2:.1f},{top - r * 1.3:.1f} {hx + r * .8:.1f},{top - r * .5:.1f} L{hx + r * .8:.1f},{top + r * .1:.1f} Z" fill="#fbfbf8" {st_}/>')
    elif kind == "crown":
        o.append(f'<path d="M{hx - r * .7:.1f},{top:.1f} L{hx - r * .8:.1f},{top - r * .7:.1f} L{hx - r * .35:.1f},{top - r * .35:.1f} L{hx:.1f},{top - r * .85:.1f} L{hx + r * .35:.1f},{top - r * .35:.1f} '
                 f'L{hx + r * .8:.1f},{top - r * .7:.1f} L{hx + r * .7:.1f},{top:.1f} Z" fill="#f2c33a" {st_}/>')
    elif kind == "beanie":
        c = hc or "#c4453a"
        o.append(f'<path d="M{hx - r * 1.02:.1f},{top + r * .15:.1f} Q{hx - r:.1f},{hy - r * 1.3:.1f} {hx:.1f},{hy - r * 1.22:.1f} Q{hx + r:.1f},{hy - r * 1.3:.1f} {hx + r * 1.02:.1f},{top + r * .15:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<rect x="{hx - r * 1.05:.1f}" y="{top - r * .05:.1f}" width="{r * 2.1:.1f}" height="{r * .25:.1f}" rx="6" fill="{shade(c, .8)}" {st_}/>')
    elif kind == "cowboy":
        c = hc or "#9a6a3c"
        o.append(f'<path d="M{hx - r * 1.6:.1f},{top - r * .1:.1f} Q{hx:.1f},{top + r * .3:.1f} {hx + r * 1.6:.1f},{top - r * .1:.1f} Q{hx:.1f},{top + r * .1:.1f} {hx - r * 1.6:.1f},{top - r * .1:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<path d="M{hx - r * .75:.1f},{top + r * .02:.1f} L{hx - r * .65:.1f},{hy - r * 1.35:.1f} Q{hx:.1f},{hy - r * 1.15:.1f} {hx + r * .65:.1f},{hy - r * 1.35:.1f} L{hx + r * .75:.1f},{top + r * .02:.1f} Z" fill="{c}" {st_}/>')
    elif kind == "top_hat":
        o.append(f'<ellipse cx="{hx:.1f}" cy="{top:.1f}" rx="{r * 1.25:.1f}" ry="{r * .18:.1f}" fill="#2a2a2e" {st_}/>')
        o.append(f'<rect x="{hx - r * .7:.1f}" y="{top - r * 1.3:.1f}" width="{r * 1.4:.1f}" height="{r * 1.3:.1f}" fill="#2a2a2e" {st_}/>')
    elif kind in ("fez", "tarboosh"):
        c = hc or "#b5262b"
        o.append(f'<path d="M{hx - r * .62:.1f},{top + r * .08:.1f} L{hx - r * .48:.1f},{hy - r * 1.55:.1f} L{hx + r * .48:.1f},{hy - r * 1.55:.1f} L{hx + r * .62:.1f},{top + r * .08:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<path d="M{hx + r * .1:.1f},{hy - r * 1.55:.1f} Q{hx + r * .7:.1f},{hy - r * 1.45:.1f} {hx + r * .62:.1f},{hy - r * .85:.1f}" fill="none" stroke="#1c1a18" stroke-width="{r * .1:.1f}"/>')
    elif kind in ("sultan", "royal_turban", "sultan_turban"):
        c = hc or "#f3ead6"
        o.append(f'<ellipse cx="{hx:.1f}" cy="{hy - r * 1.05:.1f}" rx="{r * 1.2:.1f}" ry="{r * .95:.1f}" fill="{c}" {st_}/>')
        for q in range(3):
            o.append(f'<path d="M{hx - r * 1.1:.1f},{hy - r * (.7 + q * .35):.1f} Q{hx:.1f},{hy - r * (.45 + q * .35):.1f} {hx + r * 1.1:.1f},{hy - r * (.95 + q * .3):.1f}" fill="none" stroke="{shade(c, .8)}" stroke-width="{ow * .7}"/>')
        o.append(f'<circle cx="{hx:.1f}" cy="{hy - r * 1.0:.1f}" r="{r * .2:.1f}" fill="#c4262b" stroke="#e0b43a" stroke-width="{ow}"/>')
        o.append(f'<path d="M{hx:.1f},{hy - r * 1.2:.1f} Q{hx + r * .3:.1f},{hy - r * 2.2:.1f} {hx + r * .7:.1f},{hy - r * 2.5:.1f} Q{hx + r * .2:.1f},{hy - r * 1.8:.1f} {hx + r * .1:.1f},{hy - r * 1.2:.1f}" fill="#f6f6f2" {st_}/>')
    elif kind in ("conical", "helmet_ancient", "spartan", "warrior"):
        c = hc or "#aeb6c2"
        o.append(f'<path d="M{hx - r * 1.05:.1f},{top + r * .25:.1f} Q{hx - r * 1.0:.1f},{hy - r * 1.3:.1f} {hx:.1f},{hy - r * 1.75:.1f} Q{hx + r * 1.0:.1f},{hy - r * 1.3:.1f} {hx + r * 1.05:.1f},{top + r * .25:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<rect x="{hx - r * 1.08:.1f}" y="{top + r * .05:.1f}" width="{r * 2.16:.1f}" height="{r * .2:.1f}" fill="{shade(c, .75)}" {st_}/>')
        o.append(f'<rect x="{hx - r * .06:.1f}" y="{top + r * .2:.1f}" width="{r * .12:.1f}" height="{r * .55:.1f}" fill="{shade(c, .75)}"/>')
    elif kind in ("hood", "hooded"):
        c = hc or "#3a3346"
        o.append(f'<path d="M{hx - r * 1.25:.1f},{hy + r * .9:.1f} Q{hx - r * 1.4:.1f},{hy - r * 1.5:.1f} {hx:.1f},{hy - r * 1.45:.1f} Q{hx + r * 1.4:.1f},{hy - r * 1.5:.1f} {hx + r * 1.25:.1f},{hy + r * .9:.1f} '
                 f'L{hx + r * .9:.1f},{hy + r * .7:.1f} Q{hx + r * 1.0:.1f},{hy - r * 1.0:.1f} {hx:.1f},{hy - r * 1.05:.1f} Q{hx - r * 1.0:.1f},{hy - r * 1.0:.1f} {hx - r * .9:.1f},{hy + r * .7:.1f} Z" fill="{c}" {st_}/>')
    elif kind in ("headband", "bandana_head", "tribal"):
        c = hc or "#c4453a"
        o.append(f'<path d="M{hx - r * 1.02:.1f},{hy - r * .45:.1f} Q{hx:.1f},{hy - r * .75:.1f} {hx + r * 1.02:.1f},{hy - r * .45:.1f} L{hx + r * 1.0:.1f},{hy - r * .25:.1f} Q{hx:.1f},{hy - r * .55:.1f} {hx - r * 1.0:.1f},{hy - r * .25:.1f} Z" fill="{c}" {st_}/>')
        if kind == "tribal":
            o.append(f'<path d="M{hx + r * .5:.1f},{hy - r * .6:.1f} Q{hx + r * .9:.1f},{hy - r * 1.6:.1f} {hx + r * .7:.1f},{hy - r * 2.0:.1f} Q{hx + r * .6:.1f},{hy - r * 1.3:.1f} {hx + r * .35:.1f},{hy - r * .6:.1f}" fill="#e0b43a" {st_}/>')
    elif kind in ("keffiyeh", "ghutra"):
        c = hc or "#f6f6f2"
        o.append(f'<path d="M{hx - r * 1.15:.1f},{hy + r * 1.1:.1f} Q{hx - r * 1.3:.1f},{hy - r * 1.4:.1f} {hx:.1f},{hy - r * 1.35:.1f} Q{hx + r * 1.3:.1f},{hy - r * 1.4:.1f} {hx + r * 1.15:.1f},{hy + r * 1.1:.1f} '
                 f'L{hx + r * .95:.1f},{hy - r * .4:.1f} Q{hx:.1f},{hy - r * .9:.1f} {hx - r * .95:.1f},{hy - r * .4:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<ellipse cx="{hx:.1f}" cy="{hy - r * .72:.1f}" rx="{r * 1.0:.1f}" ry="{r * .16:.1f}" fill="#1c1a18"/>')
    elif kind in ("turban", "pagri"):
        c = hc or "#f2efe6"
        o.append(f'<path d="M{hx - r * 1.08:.1f},{top + r * .2:.1f} Q{hx - r * 1.1:.1f},{top - r * .9:.1f} {hx:.1f},{top - r * .95:.1f} Q{hx + r * 1.1:.1f},{top - r * .9:.1f} {hx + r * 1.08:.1f},{top + r * .2:.1f} Z" fill="{c}" {st_}/>')
        o.append(f'<path d="M{hx - r:.1f},{top:.1f} Q{hx:.1f},{top - r * .5:.1f} {hx + r:.1f},{top - r * .1:.1f}" stroke="{shade(c, .7)}" stroke-width="3" fill="none"/>')
    elif kind in ("helmet", "army"):
        c = hc or "#5d6a3f"
        o.append(f'<path d="M{hx - r * 1.15:.1f},{top + r * .2:.1f} Q{hx - r * 1.1:.1f},{hy - r * 1.35:.1f} {hx:.1f},{hy - r * 1.3:.1f} Q{hx + r * 1.1:.1f},{hy - r * 1.35:.1f} {hx + r * 1.15:.1f},{top + r * .2:.1f} Z" fill="{c}" {st_}/>')
    elif kind in ("headscarf", "hijab"):
        c = hc or "#7a5a9e"
        o.append(f'<path d="M{hx - r * 1.15:.1f},{hy + r * .6:.1f} Q{hx - r * 1.25:.1f},{hy - r * 1.3:.1f} {hx:.1f},{hy - r * 1.25:.1f} Q{hx + r * 1.25:.1f},{hy - r * 1.3:.1f} {hx + r * 1.15:.1f},{hy + r * .6:.1f} '
                 f'Q{hx + r * .9:.1f},{hy - r * .7:.1f} {hx:.1f},{hy - r * .78:.1f} Q{hx - r * .9:.1f},{hy - r * .7:.1f} {hx - r * 1.15:.1f},{hy + r * .6:.1f} Z" fill="{c}" {st_}/>')
    elif kind in ("headphones", "headset"):
        c = hc or "#2d2d33"
        o.append(f'<path d="M{hx - r * 1.08:.1f},{hy - r * .05:.1f} Q{hx - r * 1.15:.1f},{hy - r * 1.45:.1f} {hx:.1f},{hy - r * 1.4:.1f} Q{hx + r * 1.15:.1f},{hy - r * 1.45:.1f} {hx + r * 1.08:.1f},{hy - r * .05:.1f}" '
                 f'fill="none" stroke="{c}" stroke-width="{r * .2:.1f}" stroke-linecap="round"/>')
        for sx in (-1, 1):
            o.append(f'<rect x="{hx + sx * r * 1.08 - r * .24:.1f}" y="{hy - r * .38:.1f}" width="{r * .48:.1f}" height="{r * .7:.1f}" rx="{r * .18:.1f}" fill="{c}" {st_}/>'
                     f'<rect x="{hx + sx * r * 1.08 - r * .1:.1f}" y="{hy - r * .25:.1f}" width="{r * .2:.1f}" height="{r * .44:.1f}" rx="4" fill="#ff4fa0"/>')
    elif kind == "beret":
        c = hc or "#2d2d31"
        o.append(f'<ellipse cx="{hx + r * .15:.1f}" cy="{hy - r * .85:.1f}" rx="{r * 1.05:.1f}" ry="{r * .35:.1f}" fill="{c}" {st_}/>')
    return o


def character_svg(look, state=None, uid="c", pad=40):
    """Full standalone SVG (for testing / caching) of one character."""
    body, defs = svg(look, state, uid)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{300 + 2 * pad}" height="{440 + 2 * pad}" '
            f'viewBox="{-pad} {-pad} {300 + 2 * pad} {440 + 2 * pad}"><defs>{defs}</defs>{body}</svg>')
