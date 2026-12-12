"""More hand-drawn objects: animals (with 2 walk frames), history (empires, trade, war), tech (website, laptop, servers),
places as objects (shop, building, palace) - same flat style as props.py (viewBox 0 0 200 200, ink outline)."""
import math

INK = "#2b2522"


def _s(fill, w=6):
    return f'fill="{fill}" stroke="{INK}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'


# ------------------------------------------------------------------ animals (side view, facing right)
def _legs(xs, top, bot, f, col, w=13):
    o = []
    for i, x in enumerate(xs):
        sw = (14 if (i + f) % 2 == 0 else -14)
        knee_x = x + sw * .4
        o.append(f'<path d="M{x},{top} L{knee_x:.1f},{(top + bot) / 2:.1f} L{x + sw:.1f},{bot}" fill="none" stroke="{INK}" stroke-width="{w + 7}" stroke-linecap="round" stroke-linejoin="round"/>'
                 f'<path d="M{x},{top} L{knee_x:.1f},{(top + bot) / 2:.1f} L{x + sw:.1f},{bot}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
                 f'<rect x="{x + sw - 8:.1f}" y="{bot - 4}" width="16" height="9" rx="3" fill="{INK}"/>')
    return "".join(o)


def _horse(f=0, col="#8a5a36", mane="#3a2a22", saddle=None, rider=False):
    o = [_legs((60, 75), 118, 178, f + 1, "#6e4528"), _legs((135, 148), 118, 178, f + 1, "#6e4528")]
    o.append(f'<path d="M28,92 Q20,120 34,140 Q30,112 40,98 Z" {_s(mane, 5)}/>')                                  # tail
    o.append(f'<ellipse cx="100" cy="105" rx="68" ry="32" {_s(col)}/>')                                           # body
    o.append(f'<path d="M140,95 L158,48 Q162,38 172,40 L192,58 Q196,66 188,70 L170,66 L160,104 Z" {_s(col)}/>')   # neck+head
    o.append(f'<path d="M156,50 Q148,72 146,92 L140,88 Q144,64 152,44 Z" fill="{mane}"/>')                         # mane
    o.append(f'<path d="M165,40 L168,26 L175,38 Z" {_s(col, 4)}/><circle cx="176" cy="52" r="3.5" fill="{INK}"/>')
    o.append(f'<circle cx="189" cy="64" r="2" fill="{INK}"/>')
    o.append(f'<path d="M70,90 Q100,100 132,90" fill="none" stroke="#ffffff" stroke-width="4" opacity=".35"/>')
    if saddle:
        o.append(f'<path d="M78,76 Q100,70 122,76 L120,96 L80,96 Z" {_s(saddle, 5)}/><path d="M100,96 L100,122" stroke="{INK}" stroke-width="4"/>')
    return "".join(o)


def _camel(f=0, col="#d4a868"):
    o = [_legs((62, 76), 120, 182, f, "#b88a50", 12), _legs((132, 146), 120, 182, f, "#b88a50", 12)]
    o.append(f'<path d="M30,100 Q24,118 30,128" fill="none" stroke="{INK}" stroke-width="5"/>')
    o.append(f'<path d="M34,110 Q36,80 62,74 Q76,40 96,70 Q112,44 130,74 Q156,82 160,108 Q150,130 100,132 Q48,132 34,110 Z" {_s(col)}/>')
    o.append(f'<path d="M150,96 Q168,90 172,60 Q176,40 188,42 L198,50 Q200,58 190,60 L184,60 Q182,96 160,114 Z" {_s(col)}/>')
    o.append(f'<circle cx="188" cy="49" r="3" fill="{INK}"/><path d="M182,40 L184,34" stroke="{INK}" stroke-width="4"/>')
    o.append(f'<path d="M66,76 Q80,66 92,72 L92,84 L66,86 Z" fill="#c4453a" stroke="{INK}" stroke-width="4"/>'
             f'<path d="M100,72 Q114,62 126,74 L126,86 L100,84 Z" fill="#3f6fa0" stroke="{INK}" stroke-width="4"/>')
    return "".join(o)


def _horse_rider(f=0):
    body = _horse(f, "#f1ece2", "#b8b0a4", "#c4453a")
    rider = (f'<path d="M86,78 L96,40 L116,40 L120,78 Z" {_s("#3f8a5a")}/><circle cx="106" cy="30" r="15" {_s("#e8b88a")}/>'
             f'<path d="M90,22 Q106,0 122,22 Q106,16 90,22 Z" {_s("#f4efe2", 4)}/><path d="M116,52 L150,46" stroke="{INK}" stroke-width="9" stroke-linecap="round"/>'
             f'<path d="M100,78 L108,110" stroke="{INK}" stroke-width="10" stroke-linecap="round"/>')
    return body + rider


def _elephant(f=0):
    o = [_legs((58, 74), 118, 180, f, "#8d9198", 20), _legs((128, 144), 118, 180, f, "#8d9198", 20)]
    o.append(f'<ellipse cx="100" cy="100" rx="66" ry="46" {_s("#a3a8b0")}/>')
    o.append(f'<path d="M150,70 Q186,66 186,100 Q186,140 176,168 L166,166 Q172,130 164,112 Z" {_s("#a3a8b0")}/>')
    o.append(f'<path d="M138,66 Q120,90 140,118 Q160,108 156,74 Z" {_s("#8d9198", 5)}/><circle cx="170" cy="86" r="3.5" fill="{INK}"/>')
    o.append(f'<path d="M170,118 Q184,124 190,116" fill="none" stroke="#f4efe2" stroke-width="7"/>')
    return "".join(o)


def _ox(f=0):
    o = [_legs((60, 74), 116, 178, f, "#5a3a26", 14), _legs((132, 146), 116, 178, f, "#5a3a26", 14)]
    o.append(f'<path d="M30,96 Q22,120 28,130" fill="none" stroke="{INK}" stroke-width="5"/><ellipse cx="98" cy="100" rx="70" ry="34" {_s("#7a4e32")}/>')
    o.append(f'<path d="M150,80 L184,86 Q192,104 180,118 L156,116 Z" {_s("#7a4e32")}/><path d="M162,82 Q150,62 168,58 M176,84 Q192,64 180,58" fill="none" stroke="#f4efe2" stroke-width="7"/>'
             f'<circle cx="172" cy="96" r="3.5" fill="{INK}"/>')
    return "".join(o)


def _dog(f=0):
    o = [_legs((70, 80), 120, 168, f, "#b07a46", 11), _legs((128, 138), 120, 168, f, "#b07a46", 11)]
    o.append(f'<path d="M56,104 Q40,84 46,74" fill="none" stroke="{INK}" stroke-width="7"/><ellipse cx="104" cy="110" rx="50" ry="22" {_s("#c98d52")}/>')
    o.append(f'<circle cx="156" cy="90" r="22" {_s("#c98d52")}/><path d="M170,92 L190,98 L172,106 Z" {_s("#c98d52", 5)}/><path d="M146,72 Q136,92 146,104 Q156,90 152,72 Z" {_s("#7a4e2a", 4)}/>'
             f'<circle cx="162" cy="86" r="3.5" fill="{INK}"/><circle cx="190" cy="98" r="3" fill="{INK}"/>')
    return "".join(o)


# ------------------------------------------------------------------ history / empire / trade
def _sword():
    return (f'<path d="M100,20 L112,40 L112,140 L88,140 L88,40 Z" {_s("#d8dde3")}/><path d="M100,30 L100,136" stroke="#a8b0ba" stroke-width="4"/>'
            f'<rect x="64" y="140" width="72" height="14" rx="5" {_s("#d9a740")}/><rect x="92" y="154" width="16" height="30" {_s("#6b4226")}/><circle cx="100" cy="188" r="8" {_s("#d9a740", 4)}/>')


def _scimitar():
    return (f'<path d="M60,160 Q50,70 140,26 Q100,80 84,156 Z" {_s("#d8dde3")}/><rect x="52" y="156" width="46" height="12" rx="5" transform="rotate(-10 75 162)" {_s("#d9a740")}/>'
            f'<rect x="60" y="166" width="14" height="26" transform="rotate(-10 67 179)" {_s("#6b4226")}/>')


def _shield():
    return (f'<path d="M100,20 Q150,30 170,40 Q170,130 100,182 Q30,130 30,40 Q50,30 100,20 Z" {_s("#c4453a")}/>'
            f'<path d="M100,40 Q138,48 152,54 Q150,120 100,160 Q50,120 48,54 Q62,48 100,40 Z" fill="none" stroke="#f2c33a" stroke-width="7"/>'
            f'<path d="M86,96 A20,20 0 1 0 118,82 A15,15 0 1 1 86,96 Z" fill="#f4efe2"/><path d="M126,78 l5,10 l11,1 l-8,7 l3,11 l-10,-6 l-9,6 l3,-11 l-8,-7 l11,-1 z" fill="#f4efe2"/>')


def _scroll():
    return (f'<rect x="40" y="40" width="120" height="120" {_s("#f1e3bf")}/><rect x="30" y="28" width="140" height="22" rx="11" {_s("#d9b77a")}/>'
            f'<rect x="30" y="150" width="140" height="22" rx="11" {_s("#d9b77a")}/>'
            + "".join(f'<line x1="56" y1="{70 + i * 16}" x2="{144 - (i % 2) * 22}" y2="{70 + i * 16}" stroke="#8a7a5a" stroke-width="5"/>' for i in range(5)))


def _map():
    return (f'<path d="M20,40 L70,26 L130,42 L180,28 L180,160 L130,174 L70,158 L20,172 Z" {_s("#f1e3bf")}/>'
            f'<path d="M70,26 L70,158 M130,42 L130,174" stroke="{INK}" stroke-width="4" opacity=".5"/>'
            f'<path d="M40,120 Q60,80 90,96 Q120,110 150,70" fill="none" stroke="#c4453a" stroke-width="6" stroke-dasharray="10 9"/>'
            f'<path d="M142,60 l16,16 M158,60 l-16,16" stroke="#c4453a" stroke-width="7"/><path d="M36,60 Q52,50 62,64 Q50,78 36,60 Z" fill="#7fbf7a" stroke="{INK}" stroke-width="3"/>')


def _coin_bag():
    return (f'<path d="M70,60 Q40,90 40,130 Q40,180 100,180 Q160,180 160,130 Q160,90 130,60 Z" {_s("#b88a50")}/>'
            f'<path d="M72,60 L128,60 L118,40 L82,40 Z" {_s("#a07440")}/><path d="M70,62 Q100,74 130,62" fill="none" stroke="#6b4226" stroke-width="8"/>'
            f'<text x="100" y="146" font-family="Oswald" font-weight="700" font-size="54" fill="#6b4226" text-anchor="middle">$</text>'
            f'<circle cx="150" cy="168" r="16" {_s("#f2c33a", 5)}/><circle cx="38" cy="172" r="13" {_s("#f2c33a", 5)}/>')


def _gold_bars():
    o = []
    for x, y in ((30, 130), (86, 130), (142, 130), (58, 94), (114, 94), (86, 58)):
        o.append(f'<path d="M{x},{y + 34} L{x + 8},{y} L{x + 48},{y} L{x + 56},{y + 34} Z" {_s("#f2c33a", 5)}/><path d="M{x + 12},{y + 8} L{x + 30},{y + 8}" stroke="#fff4c0" stroke-width="5"/>')
    return "".join(o)


def _treasure_chest():
    return (f'<rect x="30" y="90" width="140" height="80" {_s("#8a5a36")}/><path d="M30,90 Q30,40 100,40 Q170,40 170,90 Z" {_s("#a06a40")}/>'
            f'<rect x="30" y="86" width="140" height="10" fill="#d9a740" stroke="{INK}" stroke-width="4"/><rect x="88" y="90" width="24" height="30" {_s("#d9a740", 4)}/>'
            + "".join(f'<circle cx="{x}" cy="{y}" r="11" {_s("#f2c33a", 4)}/>' for x, y in ((60, 40), (84, 30), (112, 32), (140, 42))))


def _spice_sack():
    return (f'<path d="M50,60 Q30,120 44,176 L156,176 Q170,120 150,60 Z" {_s("#d9c39a")}/><path d="M50,60 Q100,80 150,60 Q100,44 50,60 Z" {_s("#c4453a")}/>'
            + "".join(f'<circle cx="{80 + (i * 17) % 44}" cy="{56 - (i * 7) % 14}" r="5" fill="#a8321f"/>' for i in range(6))
            + f'<path d="M64,120 L136,120 M70,146 L130,146" stroke="#b8a27a" stroke-width="5"/>')


def _silk():
    return (f'<path d="M30,60 Q100,30 170,60 L170,170 Q100,140 30,170 Z" {_s("#b04a8a")}/><path d="M30,96 Q100,66 170,96 M30,132 Q100,102 170,132" stroke="#f2c33a" stroke-width="6" fill="none"/>'
            f'<circle cx="30" cy="115" r="20" {_s("#8a3a6a")}/>')


def _cannon():
    return (f'<path d="M30,70 L150,104 L144,130 L24,98 Z" {_s("#4a4a50")}/><circle cx="26" cy="84" r="18" {_s("#4a4a50")}/>'
            f'<path d="M150,104 L170,108 L164,134 L144,130 Z" {_s("#3a3a40")}/><circle cx="90" cy="150" r="32" {_s("#8a5a36")}/><circle cx="90" cy="150" r="8" fill="{INK}"/>'
            + "".join(f'<line x1="90" y1="150" x2="{90 + math.cos(a) * 30:.1f}" y2="{150 + math.sin(a) * 30:.1f}" stroke="{INK}" stroke-width="4"/>' for a in (0, 1.05, 2.1, 3.14, 4.2, 5.25)))


def _tent():
    return (f'<path d="M100,30 L180,170 L20,170 Z" {_s("#e8d7b8")}/><path d="M100,30 L100,170" stroke="{INK}" stroke-width="5"/>'
            f'<path d="M100,90 L76,170 L124,170 Z" fill="#5a4030" stroke="{INK}" stroke-width="5"/><path d="M100,30 L100,12 L124,20 L100,28" {_s("#c4453a", 4)}/>')


def _lantern():
    return (f'<path d="M100,20 L100,40" stroke="{INK}" stroke-width="6"/><path d="M70,40 L130,40 L120,56 L80,56 Z" {_s("#d9a740")}/>'
            f'<path d="M78,56 L122,56 Q140,100 122,150 L78,150 Q60,100 78,56 Z" {_s("#f2c33a")}/><path d="M86,70 Q76,100 86,138 M114,70 Q124,100 114,138" stroke="#c4453a" stroke-width="5" fill="none"/>'
            f'<ellipse cx="100" cy="104" rx="12" ry="22" fill="#fff4c0"/><path d="M78,150 L122,150 L112,170 L88,170 Z" {_s("#d9a740")}/>')


def _tughra():   # sultan's seal / royal decree
    return (f'<rect x="30" y="30" width="140" height="140" rx="8" {_s("#f1e3bf")}/>'
            f'<path d="M60,130 Q70,60 80,130 Q90,50 100,130 Q110,60 120,130 M50,130 Q100,160 150,120 Q130,90 150,70 Q110,100 60,90" fill="none" stroke="#2f4f8a" stroke-width="6"/>'
            f'<circle cx="140" cy="150" r="16" {_s("#c4453a", 4)}/>')


def _crescent_flag():
    return (f'<rect x="38" y="20" width="10" height="170" {_s("#8a7a5a", 4)}/><path d="M48,26 L176,34 L176,114 L48,106 Z" {_s("#c4453a")}/>'
            f'<path d="M110,48 A26,26 0 1 0 128,92 A20,20 0 1 1 110,48 Z" fill="#f4efe2"/><path d="M140,62 l4,9 l10,1 l-7,6 l2,10 l-9,-5 l-9,5 l2,-10 l-7,-6 l10,-1 z" fill="#f4efe2"/>')


def _ship_sail():
    return (f'<path d="M20,130 L180,130 L156,170 L44,170 Z" {_s("#8a5a36")}/><rect x="96" y="20" width="8" height="112" fill="{INK}"/>'
            f'<path d="M104,26 Q160,60 104,110 Z" {_s("#f4efe2")}/><path d="M96,36 Q50,70 96,116 Z" {_s("#e8dcc4")}/>'
            f'<path d="M104,18 L130,24 L104,30" {_s("#c4453a", 4)}/><path d="M10,176 Q50,166 100,176 Q150,186 190,176" fill="none" stroke="#5f9fcc" stroke-width="8"/>')


def _scales():
    return (f'<rect x="96" y="30" width="8" height="140" fill="{INK}"/><rect x="60" y="166" width="80" height="14" rx="4" {_s("#d9a740")}/>'
            f'<path d="M40,56 L160,56" stroke="{INK}" stroke-width="8"/><path d="M40,56 L20,110 L60,110 Z M160,56 L140,110 L180,110 Z" fill="none" stroke="{INK}" stroke-width="3"/>'
            f'<path d="M14,110 L66,110 Q40,136 14,110 Z" {_s("#d9a740", 5)}/><path d="M134,110 L186,110 Q160,136 134,110 Z" {_s("#d9a740", 5)}/>')


def _castle_prop():
    return (f'<rect x="40" y="70" width="120" height="100" {_s("#c9c3b4")}/>'
            + "".join(f'<rect x="{x}" y="56" width="16" height="16" {_s("#c9c3b4", 4)}/>' for x in (40, 72, 104, 144))
            + f'<rect x="20" y="40" width="34" height="130" {_s("#b5aea0")}/><rect x="146" y="40" width="34" height="130" {_s("#b5aea0")}/>'
            f'<path d="M16,40 L37,10 L58,40 Z M142,40 L163,10 L184,40 Z" {_s("#3f6fa0")}/><path d="M82,170 L82,124 Q100,104 118,124 L118,170 Z" {_s("#5a4030")}/>')


def _palace_prop():
    return (f'<rect x="40" y="100" width="120" height="70" {_s("#f1e8d6")}/><path d="M50,100 Q100,24 150,100 Z" {_s("#7fa6a8")}/>'
            f'<rect x="14" y="52" width="14" height="118" {_s("#f1e8d6", 4)}/><path d="M12,52 L21,22 L30,52 Z" {_s("#7fa6a8", 4)}/>'
            f'<rect x="172" y="52" width="14" height="118" {_s("#f1e8d6", 4)}/><path d="M170,52 L179,22 L188,52 Z" {_s("#7fa6a8", 4)}/>'
            f'<path d="M100,40 L100,26" stroke="{INK}" stroke-width="4"/><path d="M96,22 A6,6 0 1 0 104,22" fill="none" stroke="#d9a740" stroke-width="4"/>'
            f'<path d="M86,170 L86,138 Q100,120 114,138 L114,170 Z" {_s("#3f6fa0", 4)}/>')


def _pyramid():
    return (f'<path d="M100,30 L190,170 L10,170 Z" {_s("#e2c27c")}/><path d="M100,30 L130,170 L190,170 Z" fill="#c9a660" stroke="{INK}" stroke-width="6"/>'
            + "".join(f'<line x1="{100 - (y - 30) * .64:.1f}" y1="{y}" x2="{100 + (y - 30) * .2:.1f}" y2="{y}" stroke="#b89a5a" stroke-width="3"/>' for y in (70, 110, 150)))


# ------------------------------------------------------------------ business / tech
def _browser(title="WEBSITE", color="#3f6fa0"):
    t = str(title)[:16].upper()
    return (f'<rect x="12" y="30" width="176" height="140" rx="10" {_s("#ffffff")}/><path d="M12,40 Q12,30 22,30 L178,30 Q188,30 188,40 L188,52 L12,52 Z" fill="#e3e6ea" stroke="{INK}" stroke-width="6"/>'
            + "".join(f'<circle cx="{28 + i * 14}" cy="41" r="4" fill="{c}"/>' for i, c in enumerate(("#c4453a", "#f2c33a", "#5aa36b")))
            + f'<rect x="76" y="36" width="100" height="10" rx="5" fill="#ffffff"/>'
            f'<rect x="12" y="52" width="176" height="26" fill="{color}"/><text x="100" y="71" font-family="Oswald" font-weight="700" font-size="17" fill="#fff" text-anchor="middle">{t}</text>'
            f'<rect x="24" y="88" width="72" height="50" rx="5" fill="#cfe0ee"/><path d="M28,132 L48,110 L62,122 L76,104 L92,132 Z" fill="#7fb582"/>'
            f'<rect x="106" y="90" width="70" height="8" rx="4" fill="#bfc6cf"/><rect x="106" y="106" width="56" height="8" rx="4" fill="#bfc6cf"/>'
            f'<rect x="106" y="124" width="52" height="16" rx="8" fill="{color}"/><rect x="24" y="150" width="152" height="8" rx="4" fill="#e3e6ea"/>')


def _monitor():
    return (f'<rect x="20" y="30" width="160" height="104" rx="8" {_s("#2d2d31")}/><rect x="30" y="40" width="140" height="84" fill="#1d3550"/>'
            f'<path d="M40,110 L70,80 L96,96 L130,56 L160,70" fill="none" stroke="#5fd08a" stroke-width="6"/><rect x="88" y="134" width="24" height="26" {_s("#5a5a60", 4)}/>'
            f'<rect x="56" y="158" width="88" height="12" rx="5" {_s("#5a5a60", 4)}/>')


def _server():
    return ("".join(f'<rect x="40" y="{24 + i * 50}" width="120" height="44" rx="5" {_s("#3a3f4a")}/><circle cx="58" cy="{46 + i * 50}" r="5" fill="#5fd08a"/>'
                    f'<circle cx="74" cy="{46 + i * 50}" r="5" fill="#f2c33a"/><rect x="96" y="{40 + i * 50}" width="52" height="10" rx="3" fill="#59606e"/>' for i in range(3)))


def _credit_card():
    return (f'<rect x="20" y="50" width="160" height="104" rx="12" {_s("#3f6fa0")}/><rect x="20" y="70" width="160" height="20" fill="{INK}"/>'
            f'<rect x="36" y="104" width="34" height="24" rx="4" {_s("#f2c33a", 3)}/><rect x="84" y="128" width="80" height="8" rx="4" fill="#cfe0ee"/>')


def _bitcoin():
    return (f'<circle cx="100" cy="100" r="76" {_s("#f2a33a")}/><circle cx="100" cy="100" r="60" fill="none" stroke="#d98a2a" stroke-width="5"/>'
            f'<text x="100" y="128" font-family="Oswald" font-weight="700" font-size="84" fill="#fff" text-anchor="middle">₿</text>')


def _robot():
    return (f'<rect x="50" y="60" width="100" height="78" rx="14" {_s("#c9d3dc")}/><circle cx="80" cy="96" r="12" fill="#3f6fa0" stroke="{INK}" stroke-width="4"/>'
            f'<circle cx="120" cy="96" r="12" fill="#3f6fa0" stroke="{INK}" stroke-width="4"/><rect x="76" y="118" width="48" height="8" rx="4" fill="{INK}"/>'
            f'<path d="M100,60 L100,36" stroke="{INK}" stroke-width="6"/><circle cx="100" cy="32" r="8" {_s("#c4453a", 4)}/>'
            f'<rect x="64" y="140" width="72" height="40" rx="8" {_s("#9fb2c4")}/>')


def _shop_prop(text="SHOP", awning="#c4453a"):
    t = str(text)[:10].upper()
    stripes = "".join(f'<path d="M{20 + i * 20},64 L{40 + i * 20},64 L{40 + i * 20},84 Q{30 + i * 20},94 {20 + i * 20},84 Z" fill="{awning if i % 2 == 0 else "#f4efe2"}" stroke="{INK}" stroke-width="4"/>' for i in range(8))
    return (f'<rect x="24" y="40" width="152" height="136" {_s("#e8d7b8")}/><rect x="24" y="22" width="152" height="30" {_s("#2f3d5c")}/>'
            f'<text x="100" y="45" font-family="Oswald" font-weight="700" font-size="22" fill="#fff" text-anchor="middle">{t}</text>' + stripes
            + f'<rect x="36" y="104" width="64" height="52" {_s("#bfe0f4", 4)}/><rect x="112" y="100" width="50" height="76" {_s("#8a5a36", 4)}/>')


def _building():
    o = [f'<rect x="50" y="14" width="100" height="168" {_s("#9fb2c4")}/>']
    for r_ in range(7):
        for c_ in range(3):
            o.append(f'<rect x="{62 + c_ * 28}" y="{26 + r_ * 22}" width="18" height="13" fill="{"#fff4c0" if (r_ + c_) % 3 == 0 else "#d8e6f0"}" stroke="{INK}" stroke-width="2"/>')
    return "".join(o)


def _store_counter():
    return (f'<rect x="20" y="96" width="160" height="80" {_s("#8a5a36")}/><rect x="14" y="86" width="172" height="16" {_s("#f4efe2")}/>'
            f'<rect x="120" y="60" width="50" height="28" {_s("#3a3f4a", 4)}/><rect x="126" y="66" width="38" height="12" fill="#5fd08a"/>')


def _contract_signed():
    return (f'<rect x="40" y="20" width="120" height="160" {_s("#fbf8f0")}/>' + "".join(f'<line x1="56" y1="{46 + i * 18}" x2="144" y2="{46 + i * 18}" stroke="#bfb6a2" stroke-width="5"/>' for i in range(5))
            + f'<path d="M58,150 Q74,128 86,150 Q98,166 112,142 Q122,130 140,150" fill="none" stroke="#2f4f8a" stroke-width="5"/>')


def _handshake():
    return (f'<path d="M10,90 L60,74 L100,100 L70,128 Z" {_s("#3f6fa0")}/><path d="M190,90 L140,74 L100,100 L130,128 Z" {_s("#5a5a60")}/>'
            f'<path d="M66,94 Q96,74 128,92 Q140,104 128,116 Q100,136 76,120 Q60,108 66,94 Z" {_s("#e8b88a")}/>'
            f'<path d="M88,102 L120,98 M86,112 L118,110" stroke="{INK}" stroke-width="4"/>')


def _hourglass():
    return (f'<rect x="50" y="20" width="100" height="14" rx="5" {_s("#8a5a36")}/><rect x="50" y="166" width="100" height="14" rx="5" {_s("#8a5a36")}/>'
            f'<path d="M62,34 L138,34 Q138,80 104,100 Q138,120 138,166 L62,166 Q62,120 96,100 Q62,80 62,34 Z" {_s("#e3f3fb", 5)}/>'
            f'<path d="M76,52 L124,52 Q118,78 100,92 Q82,78 76,52 Z M72,160 Q100,126 128,160 Z" fill="#f2c33a"/>')


def _fire():
    return (f'<path d="M100,20 Q140,70 150,110 Q160,170 100,182 Q40,170 50,110 Q60,80 80,60 Q84,94 100,96 Q92,60 100,20 Z" {_s("#e8603a")}/>'
            f'<path d="M100,90 Q126,120 124,150 Q120,172 100,174 Q80,172 76,150 Q76,124 100,90 Z" fill="#f2c33a"/>')


def _skull_flag():
    return (f'<rect x="38" y="20" width="10" height="170" {_s("#8a7a5a", 4)}/><path d="M48,26 L176,34 L176,114 L48,106 Z" {_s("#2d2d31")}/>'
            f'<circle cx="112" cy="64" r="20" fill="#f4efe2"/><rect x="100" y="76" width="24" height="14" fill="#f4efe2"/><circle cx="104" cy="62" r="5" fill="#2d2d31"/><circle cx="120" cy="62" r="5" fill="#2d2d31"/>')


ANIMALS = {"horse": _horse, "camel": _camel, "elephant": _elephant, "ox": _ox, "dog": _dog, "horse_rider": _horse_rider,
           "rider": _horse_rider, "cavalry": _horse_rider, "knight_horse": _horse_rider}

MORE = {
    "sword": _sword, "blade": _sword, "scimitar": _scimitar, "saber": _scimitar, "shield": _shield, "scroll": _scroll, "decree": _tughra,
    "firman": _tughra, "tughra": _tughra, "seal": _tughra, "map": _map, "trade_route": _map, "route": _map, "coin_bag": _coin_bag,
    "money_bag": _coin_bag, "purse": _coin_bag, "tax": _coin_bag, "taxes": _coin_bag, "tribute": _coin_bag, "gold": _gold_bars, "gold_bars": _gold_bars,
    "treasury": _treasure_chest, "treasure": _treasure_chest, "chest": _treasure_chest, "treasure_chest": _treasure_chest,
    "spice": _spice_sack, "spices": _spice_sack, "pepper": _spice_sack, "sack": _spice_sack, "grain": _spice_sack, "wheat": _spice_sack,
    "silk": _silk, "cloth": _silk, "textile": _silk, "fabric": _silk, "cannon": _cannon, "artillery": _cannon, "tent": _tent, "camp": _tent,
    "lantern": _lantern, "lamp": _lantern, "ottoman_flag": _crescent_flag, "crescent": _crescent_flag, "turkish_flag": _crescent_flag,
    "sailing_ship": _ship_sail, "galleon": _ship_sail, "galley": _ship_sail, "merchant_ship": _ship_sail, "dhow": _ship_sail,
    "scales": _scales, "justice": _scales, "law": _scales, "trade": _scales, "castle": _castle_prop, "fortress": _castle_prop, "fort": _castle_prop,
    "palace": _palace_prop, "mosque": _palace_prop, "empire": _palace_prop, "pyramid": _pyramid,
    "website": _browser, "web": _browser, "browser": _browser, "online_store": lambda: _browser("SHOP ONLINE", "#3f8a5a"),
    "app": _browser, "internet": _browser, "monitor": _monitor, "screen": _monitor, "dashboard": _monitor, "server": _server,
    "servers": _server, "data_center": _server, "cloud": _server, "credit_card": _credit_card, "card": _credit_card, "debit_card": _credit_card,
    "bitcoin": _bitcoin, "crypto": _bitcoin, "robot": _robot, "ai": _robot, "shop": _shop_prop, "store": _shop_prop, "storefront": _shop_prop,
    "building": _building, "skyscraper": _building, "office_building": _building, "headquarters": _building, "company": _building,
    "counter": _store_counter, "cash_register": _store_counter, "deal": _handshake, "handshake": _handshake, "partnership": _handshake,
    "signed_contract": _contract_signed, "signature": _contract_signed, "hourglass": _hourglass, "time": _hourglass, "fire": _fire,
    "pirate_flag": _skull_flag, "pirate": _skull_flag,
}


def register(PROPS):
    for k, fn in ANIMALS.items():
        PROPS.setdefault(k, (lambda fn=fn: fn(0)))
        PROPS.setdefault(k + "_b", (lambda fn=fn: fn(1)))
    PROPS.setdefault("horses", PROPS["horse"])
    PROPS.setdefault("camels", PROPS["camel"])
    PROPS.setdefault("caravan", PROPS["camel"])
    for k, fn in MORE.items():
        PROPS.setdefault(k, fn)


def walks(name):
    """True if the object has walk frames (animals)."""
    n = str(name or "").lower().replace(" ", "_")
    return any(n == k or n.endswith("_" + k) or n == k + "s" for k in ANIMALS) or n == "caravan"
