"""Props and on-screen text elements as SVG (same ink style as characters and sets).

prop_svg(name) -> SVG body in a 200x200 box (centre 100,100) or None if we don't have it (then genart / emoji fallback).
element_svg(kind, args, p) -> (svg_doc, w, h) for text elements: tag, note, stamp, label, speech, thought, newspaper,
document, check, chart, list, calendar, ticker, price, big, card_title. p = 0..1 reveal progress (charts draw, docs write).
"""
import math
from .svg import INK, esc, shade, doc

C = {"red": "#c4453a", "yellow": "#f2c33a", "green": "#3f8a5a", "blue": "#3f6fa0", "paper": "#fbf8f0", "cream": "#f4efe2",
     "brown": "#8a5a36", "grey": "#8d8f93", "money": "#7fbf7a", "gold": "#e8b93a"}
SW = 6


def _s(fill, w=SW):
    return f'fill="{fill}" stroke="{INK}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'


# ------------------------------------------------------------------ props (200 x 200 box)
def _burger():
    return (f'<path d="M30,95 Q30,40 100,40 Q170,40 170,95 Z" {_s("#e0a04a")}/>'
            + "".join(f'<ellipse cx="{x}" cy="{y}" rx="5" ry="3" fill="#fff6d8"/>' for x, y in ((70, 62), (100, 55), (130, 63), (88, 75), (118, 76)))
            + f'<path d="M24,100 L176,100 L168,112 L32,112 Z" {_s("#5aa36b")}/><rect x="28" y="110" width="144" height="26" rx="10" {_s("#7a4a2e")}/>'
            f'<path d="M30,136 L170,136 L160,148 L40,148 Z" {_s("#f2c33a")}/><path d="M30,148 Q30,172 100,172 Q170,172 170,148 Z" {_s("#e0a04a")}/>')


def _fries():
    o = "".join(f'<rect x="{60 + k * 14}" y="{40 + (k % 3) * 8}" width="12" height="80" {_s("#f2c33a", 4)}/>' for k in range(6))
    return o + f'<path d="M50,90 L150,90 L138,180 L62,180 Z" {_s(C["red"])}/><path d="M80,120 Q100,140 120,120" stroke="#f2c33a" stroke-width="8" fill="none"/>'


def _cup():
    return (f'<path d="M60,50 L140,50 L128,180 L72,180 Z" {_s("#f4f1ea")}/><rect x="54" y="40" width="92" height="16" rx="5" {_s("#d9d4c8")}/>'
            f'<line x1="110" y1="40" x2="125" y2="8" stroke="{INK}" stroke-width="7"/><path d="M66,100 L134,100 L130,135 L70,135 Z" fill="{C["red"]}"/>')


def _soda_can(label="COLA", color="#c4453a"):
    return (f'<rect x="62" y="30" width="76" height="150" rx="12" {_s(color)}/><rect x="62" y="30" width="76" height="16" rx="8" {_s("#d0d4d8")}/>'
            f'<rect x="70" y="60" width="12" height="100" fill="#fff" opacity=".25"/>'
            f'<text x="100" y="115" font-family="Bangers" font-size="28" fill="#fff" text-anchor="middle" transform="rotate(-90 100 115)">{esc(label)}</text>')


def _money_stack():
    o = ""
    for q in range(6):
        y = 150 - q * 16
        o += f'<rect x="30" y="{y}" width="140" height="22" rx="4" {_s(C["money"], 4)}/><rect x="88" y="{y}" width="24" height="22" fill="#e9e2c7"/>'
    return o


def _cash():
    return (f'<rect x="25" y="60" width="150" height="80" rx="6" {_s(C["money"])}/><circle cx="100" cy="100" r="24" {_s("#cfe7c8", 4)}/>'
            f'<text x="100" y="110" font-family="Oswald" font-weight="700" font-size="30" fill="{INK}" text-anchor="middle">$</text>'
            f'<rect x="35" y="70" width="130" height="60" rx="4" fill="none" stroke="#4f8f4a" stroke-width="3"/>')


def _coin():
    return (f'<circle cx="100" cy="100" r="62" {_s(C["gold"])}/><circle cx="100" cy="100" r="46" fill="none" stroke="#b88a22" stroke-width="5"/>'
            f'<text x="100" y="118" font-family="Oswald" font-weight="700" font-size="56" fill="#9a6e18" text-anchor="middle">$</text>')


def _briefcase():
    return (f'<rect x="78" y="44" width="44" height="26" rx="8" fill="none" stroke="{INK}" stroke-width="8"/><rect x="25" y="65" width="150" height="105" rx="12" {_s("#7a4a2e")}/>'
            f'<rect x="25" y="100" width="150" height="10" fill="#5a3420"/><rect x="88" y="94" width="24" height="22" rx="4" {_s(C["gold"], 4)}/>')


def _phone_old():
    return (f'<rect x="45" y="90" width="110" height="80" rx="14" {_s("#2d2d31")}/><circle cx="100" cy="130" r="26" {_s("#e9e4d8", 4)}/>'
            f'<path d="M35,80 Q35,50 60,50 L140,50 Q165,50 165,80 L150,90 Q140,70 100,70 Q60,70 50,90 Z" {_s("#2d2d31")}/>')


def _smartphone():
    return f'<rect x="62" y="25" width="76" height="150" rx="14" {_s("#2d2d31")}/><rect x="70" y="40" width="60" height="115" rx="4" fill="#8fc4ea"/>'


def _laptop():
    return (f'<rect x="40" y="45" width="120" height="85" rx="6" {_s("#3a3f48")}/><rect x="48" y="53" width="104" height="69" fill="#9fc8ea"/>'
            f'<path d="M20,135 L180,135 L170,155 L30,155 Z" {_s("#b8bec6")}/>')


def _newspaper_prop():
    return (f'<rect x="30" y="35" width="140" height="130" {_s(C["paper"])}/><rect x="42" y="47" width="116" height="20" fill="{INK}"/>'
            + "".join(f'<line x1="42" y1="{82 + q * 14}" x2="{98 if q < 5 else 158}" y2="{82 + q * 14}" stroke="#9a958a" stroke-width="5"/>' for q in range(6))
            + f'<rect x="108" y="76" width="50" height="40" fill="#c9c3b4"/>')


def _letter():
    return (f'<rect x="25" y="55" width="150" height="100" {_s(C["paper"])}/><path d="M25,55 L100,110 L175,55" fill="none" stroke="{INK}" stroke-width="5"/>'
            f'<rect x="140" y="65" width="24" height="28" fill="{C["red"]}"/>')


def _document():
    return (f'<path d="M45,25 L130,25 L160,55 L160,178 L45,178 Z" {_s(C["paper"])}/><path d="M130,25 L130,55 L160,55" fill="none" stroke="{INK}" stroke-width="5"/>'
            + "".join(f'<line x1="60" y1="{75 + q * 18}" x2="{145 - (q % 2) * 20}" y2="{75 + q * 18}" stroke="#9a958a" stroke-width="5"/>' for q in range(5)))


def _stock_certificate():
    return (f'<rect x="20" y="45" width="160" height="110" {_s("#f6efd8")}/><rect x="30" y="55" width="140" height="90" fill="none" stroke="#3f8a5a" stroke-width="5"/>'
            f'<text x="100" y="92" font-family="Oswald" font-weight="700" font-size="20" fill="#3f8a5a" text-anchor="middle">SHARES</text>'
            f'<circle cx="150" cy="128" r="12" fill="{C["red"]}"/>')


def _book():
    return (f'<path d="M30,50 L100,62 L170,50 L170,160 L100,172 L30,160 Z" {_s(C["paper"])}/><line x1="100" y1="62" x2="100" y2="172" stroke="{INK}" stroke-width="5"/>'
            + "".join(f'<line x1="44" y1="{80 + q * 16}" x2="88" y2="{84 + q * 16}" stroke="#9a958a" stroke-width="4"/>' for q in range(4)))


def _house_prop():
    return (f'<rect x="45" y="90" width="110" height="85" {_s("#e8d7b8")}/><path d="M30,92 L100,35 L170,92 Z" {_s("#9a4a3a")}/>'
            f'<rect x="88" y="125" width="26" height="50" {_s("#7a4a2e", 4)}/><rect x="58" y="108" width="22" height="20" {_s("#bfe0f4", 4)}/><rect x="122" y="108" width="22" height="20" {_s("#bfe0f4", 4)}/>')


def _car_prop():
    from .sets import car
    return f'<g transform="translate(100 0) scale(.28) translate(-100 0)">{car(100, 640, "#9fb7c9", 1.0)}</g>'


def _bicycle():
    return (f'<circle cx="55" cy="130" r="38" fill="none" stroke="{INK}" stroke-width="8"/><circle cx="150" cy="130" r="38" fill="none" stroke="{INK}" stroke-width="8"/>'
            f'<path d="M55,130 L90,80 L140,80 L150,130 M90,80 L110,130 L140,80 M85,68 L100,68 M140,80 L135,60 L150,58" fill="none" stroke="{C["red"]}" stroke-width="8" stroke-linejoin="round"/>')


def _clock_prop():
    return (f'<circle cx="100" cy="100" r="70" {_s(C["paper"])}/><line x1="100" y1="100" x2="100" y2="55" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
            f'<line x1="100" y1="100" x2="135" y2="112" stroke="{INK}" stroke-width="6" stroke-linecap="round"/><circle cx="100" cy="100" r="6" fill="{INK}"/>')


def _trophy():
    return (f'<path d="M60,35 L140,35 L135,90 Q130,115 100,118 Q70,115 65,90 Z" {_s(C["gold"])}/><path d="M60,45 Q30,45 35,70 Q40,90 66,90" fill="none" stroke="{INK}" stroke-width="7"/>'
            f'<path d="M140,45 Q170,45 165,70 Q160,90 134,90" fill="none" stroke="{INK}" stroke-width="7"/><rect x="90" y="118" width="20" height="30" {_s(C["gold"], 4)}/><rect x="65" y="148" width="70" height="22" {_s("#7a4a2e")}/>')


def _gift():
    return (f'<rect x="40" y="80" width="120" height="95" {_s(C["red"])}/><rect x="32" y="62" width="136" height="28" {_s("#d9534a")}/>'
            f'<rect x="92" y="62" width="16" height="113" fill="{C["yellow"]}"/><path d="M100,62 Q70,25 60,55 Q70,65 100,62 Q130,25 140,55 Q130,65 100,62" {_s(C["yellow"], 4)}/>')


def _candy_box(label="CANDIES"):
    return (f'<rect x="25" y="70" width="150" height="90" rx="6" {_s("#f6f1e6")}/><rect x="25" y="92" width="150" height="22" fill="{C["red"]}"/>'
            f'<text x="100" y="108" font-family="Oswald" font-weight="700" font-size="17" fill="#fff" text-anchor="middle">{esc(label)}</text>'
            + "".join(f'<circle cx="{55 + k * 30}" cy="138" r="11" fill="#5a3a26"/>' for k in range(4)))


def _cake():
    return (f'<rect x="40" y="95" width="120" height="70" rx="8" {_s("#f6c6d2")}/><path d="M40,110 Q55,125 70,110 Q85,125 100,110 Q115,125 130,110 Q145,125 160,110" fill="none" stroke="#fff" stroke-width="8"/>'
            + "".join(f'<rect x="{68 + k * 22}" y="65" width="8" height="30" {_s("#9fc8ea", 3)}/><ellipse cx="{72 + k * 22}" cy="58" rx="5" ry="8" fill="#f2c33a"/>' for k in range(3)))


def _rocket_chart_up():
    return (f'<rect x="25" y="30" width="150" height="140" rx="8" {_s(C["paper"])}/><polyline points="40,150 75,120 100,130 130,80 160,45" fill="none" stroke="{C["green"]}" stroke-width="10"/>'
            f'<path d="M160,45 L140,48 L156,64 Z" fill="{C["green"]}"/>')


def _chart_down():
    return (f'<rect x="25" y="30" width="150" height="140" rx="8" {_s(C["paper"])}/><polyline points="40,50 75,80 100,70 130,120 160,150" fill="none" stroke="{C["red"]}" stroke-width="10"/>'
            f'<path d="M160,150 L140,148 L156,132 Z" fill="{C["red"]}"/>')


def _gavel():
    return (f'<rect x="30" y="50" width="90" height="44" rx="10" transform="rotate(-30 75 72)" {_s("#8a5a36")}/>'
            f'<rect x="80" y="80" width="80" height="16" rx="6" transform="rotate(-30 80 88)" {_s("#a67a52")}/><rect x="40" y="150" width="100" height="22" rx="6" {_s("#7a4a2e")}/>')


def _key():
    return f'<circle cx="65" cy="100" r="30" {_s(C["gold"])}/><circle cx="65" cy="100" r="12" fill="#fff"/><path d="M95,92 L170,92 L170,108 L150,108 L150,124 L135,124 L135,108 L95,108 Z" {_s(C["gold"])}/>'


def _lightbulb():
    return (f'<path d="M100,25 Q150,25 150,80 Q150,105 125,125 L125,145 L75,145 L75,125 Q50,105 50,80 Q50,25 100,25 Z" {_s("#ffe27a")}/>'
            f'<rect x="76" y="145" width="48" height="28" rx="4" {_s("#b8bec6")}/><path d="M85,110 L95,85 L105,110 L115,85" fill="none" stroke="#d9a740" stroke-width="5"/>')


def _globe():
    return (f'<circle cx="100" cy="100" r="68" {_s("#7fb8e0")}/><path d="M60,70 Q80,50 100,65 Q95,90 75,95 Q55,90 60,70 Z M110,110 Q140,100 150,120 Q135,150 112,140 Z" fill="#7fbf7a" stroke="{INK}" stroke-width="4"/>')


def _ship():
    return (f'<path d="M20,120 L180,120 L160,165 L40,165 Z" {_s("#2d2d31")}/><rect x="45" y="85" width="110" height="35" {_s("#f4f1ea")}/>'
            f'<rect x="70" y="50" width="22" height="35" {_s(C["red"])}/><rect x="108" y="50" width="22" height="35" {_s(C["red"])}/><path d="M10,170 Q50,160 100,170 Q150,180 190,170" fill="none" stroke="#5f9fcc" stroke-width="8"/>')


def _train():
    return (f'<rect x="20" y="70" width="120" height="75" rx="8" {_s("#e08a3a")}/><rect x="110" y="45" width="60" height="100" rx="8" {_s("#e08a3a")}/>'
            f'<rect x="120" y="58" width="40" height="30" {_s("#bfe0f4", 4)}/><rect x="40" y="40" width="22" height="30" {_s("#2d2d31")}/>'
            + "".join(f'<circle cx="{x}" cy="155" r="17" {_s("#2d2d31")}/>' for x in (45, 85, 145)))


def _crown():
    return f'<path d="M30,140 L25,60 L65,95 L100,45 L135,95 L175,60 L170,140 Z" {_s(C["gold"])}/><rect x="28" y="140" width="144" height="22" {_s("#d9a740")}/>'


def _gun():
    return f'<path d="M25,80 L165,80 L165,105 L95,105 L85,150 L55,150 L62,105 L25,105 Z" {_s("#4a4a50")}/>'


def _pizza():
    return f'<path d="M100,30 L170,160 Q100,185 30,160 Z" {_s("#f2c33a")}/><path d="M30,160 Q100,185 170,160" fill="none" stroke="#c9813a" stroke-width="14"/>' + "".join(f'<circle cx="{x}" cy="{y}" r="11" fill="{C["red"]}"/>' for x, y in ((95, 90), (80, 135), (125, 140)))


def _ice_cream():
    return f'<path d="M65,95 L135,95 L100,180 Z" {_s("#e0a04a")}/><circle cx="100" cy="80" r="42" {_s("#f6c6d2")}/><circle cx="100" cy="40" r="10" fill="{C["red"]}"/>'


def _tv():
    return (f'<rect x="25" y="45" width="150" height="110" rx="14" {_s("#7a4a2e")}/><rect x="38" y="58" width="100" height="84" rx="10" fill="#9fc3dc" stroke="{INK}" stroke-width="5"/>'
            f'<circle cx="157" cy="78" r="7" fill="{INK}"/><circle cx="157" cy="102" r="7" fill="{INK}"/><path d="M80,45 L60,15 M100,45 L125,15" stroke="{INK}" stroke-width="5"/>')


def _vault():
    return (f'<circle cx="100" cy="100" r="78" {_s("#9aa0a8")}/><circle cx="100" cy="100" r="58" {_s("#c0c6cc")}/>'
            + "".join(f'<line x1="100" y1="100" x2="{100 + math.cos(a) * 45:.1f}" y2="{100 + math.sin(a) * 45:.1f}" stroke="{C["gold"]}" stroke-width="10" stroke-linecap="round"/>' for a in (0, 1.05, 2.1, 3.14, 4.2, 5.25))
            + f'<circle cx="100" cy="100" r="12" {_s(C["gold"], 4)}/>')


def _shopping_bag():
    return f'<path d="M45,70 L155,70 L165,175 L35,175 Z" {_s("#d9b07a")}/><path d="M75,70 Q75,30 100,30 Q125,30 125,70" fill="none" stroke="{INK}" stroke-width="7"/>'


def _umbrella():
    return f'<path d="M20,100 Q100,10 180,100 Q160,88 140,100 Q120,88 100,100 Q80,88 60,100 Q40,88 20,100 Z" {_s("#3f6fa0")}/><path d="M100,100 L100,165 Q100,180 85,175" fill="none" stroke="{INK}" stroke-width="7"/>'


def _medal():
    return f'<path d="M70,20 L100,80 L130,20" fill="none" stroke="{C["blue"]}" stroke-width="18"/><circle cx="100" cy="120" r="45" {_s(C["gold"])}/><text x="100" y="135" font-family="Oswald" font-weight="700" font-size="40" fill="#9a6e18" text-anchor="middle">1</text>'


def _bomb():
    return f'<circle cx="95" cy="115" r="58" {_s("#2d2d31")}/><rect x="110" y="40" width="26" height="30" transform="rotate(30 123 55)" {_s("#7d8088")}/><path d="M130,45 Q150,20 165,30" fill="none" stroke="#9a7a5a" stroke-width="5"/><circle cx="168" cy="28" r="10" fill="#f2c33a"/>'


def _flag(color="#3f5f9a"):
    return f'<rect x="48" y="25" width="10" height="160" {_s("#8a7a5a", 4)}/><path d="M58,30 L170,40 L170,105 L58,95 Z" {_s(color)}/>'


def _apple():
    return f'<path d="M100,60 Q140,40 160,80 Q170,140 120,170 Q100,160 80,170 Q30,140 40,80 Q60,40 100,60 Z" {_s(C["red"])}/><path d="M100,60 Q100,40 110,28" stroke="{INK}" stroke-width="6" fill="none"/><path d="M108,40 Q135,25 140,45 Q120,55 108,40 Z" fill="#5aa36b"/>'


def _coffee():
    return f'<path d="M50,70 L150,70 L140,165 L60,165 Z" {_s("#f4f1ea")}/><path d="M150,90 Q180,95 170,120 Q160,140 144,135" fill="none" stroke="{INK}" stroke-width="7"/><ellipse cx="100" cy="72" rx="50" ry="10" fill="#6b4226"/>'


def _ballot():
    return f'<rect x="40" y="90" width="120" height="80" {_s("#3f6fa0")}/><rect x="70" y="85" width="60" height="10" fill="{INK}"/><rect x="78" y="35" width="44" height="60" transform="rotate(8 100 65)" {_s(C["paper"], 4)}/>'


PROPS = {
    "burger": _burger, "hamburger": _burger, "cheeseburger": _burger, "sandwich": _burger, "breakfast": _burger, "mcmuffin": _burger,
    "fries": _fries, "french_fries": _fries, "cup": _cup, "drink": _cup, "soda": _cup, "milkshake": _cup,
    "coke": lambda: _soda_can("COKE"), "cherry_coke": lambda: _soda_can("CHERRY"), "soda_can": lambda: _soda_can("COLA"), "can": lambda: _soda_can("COLA"),
    "pepsi": lambda: _soda_can("COLA", "#2f5fa8"), "beer_can": lambda: _soda_can("BEER", "#d9a740"),
    "money": _money_stack, "money_stack": _money_stack, "cash_stack": _money_stack, "stack_of_money": _money_stack, "dollars": _cash,
    "cash": _cash, "bill": _cash, "dollar": _cash, "banknote": _cash, "coin": _coin, "coins": _coin, "gold_coin": _coin,
    "briefcase": _briefcase, "suitcase": _briefcase, "bag": _shopping_bag, "shopping_bag": _shopping_bag,
    "phone": _phone_old, "telephone": _phone_old, "smartphone": _smartphone, "mobile": _smartphone, "iphone": _smartphone,
    "laptop": _laptop, "computer": _laptop, "newspaper": _newspaper_prop, "paper": _newspaper_prop, "letter": _letter,
    "envelope": _letter, "mail": _letter, "document": _document, "contract": _document, "report": _document, "form": _document,
    "tax_return": _document, "deed": _document, "stock": _stock_certificate, "stocks": _stock_certificate, "shares": _stock_certificate,
    "stock_certificate": _stock_certificate, "certificate": _stock_certificate, "book": _book, "books": _book, "annual_report": _book,
    "house": _house_prop, "home": _house_prop, "car": _car_prop, "bicycle": _bicycle, "bike": _bicycle, "clock": _clock_prop,
    "watch": _clock_prop, "trophy": _trophy, "award": _trophy, "gift": _gift, "present": _gift, "candy": _candy_box,
    "candy_box": _candy_box, "chocolates": _candy_box, "cake": _cake, "birthday_cake": _cake, "chart_up": _rocket_chart_up,
    "graph_up": _rocket_chart_up, "growth": _rocket_chart_up, "chart_down": _chart_down, "crash": _chart_down, "gavel": _gavel,
    "key": _key, "idea": _lightbulb, "lightbulb": _lightbulb, "light_bulb": _lightbulb, "globe": _globe, "world": _globe,
    "ship": _ship, "boat": _ship, "train": _train, "locomotive": _train, "crown": _crown, "gun": _gun, "pistol": _gun,
    "pizza": _pizza, "ice_cream": _ice_cream, "tv": _tv, "television": _tv, "vault": _vault, "safe": _vault, "umbrella": _umbrella,
    "medal": _medal, "bomb": _bomb, "flag": _flag, "apple": _apple, "coffee": _coffee, "mug": _coffee, "ballot": _ballot,
    "ballot_box": _ballot, "vote": _ballot,
}

from . import props_more as _PM
_PM.register(PROPS)


def prop_key(name):
    n = str(name or "").lower().strip().replace(" ", "_").replace("-", "_")
    if n in PROPS:
        return n
    if n.endswith("s") and n[:-1] in PROPS:
        return n[:-1]
    for part in reversed(n.split("_")):
        if part in PROPS:
            return part
    return None


def prop_svg(name):
    k = prop_key(name)
    if not k:
        return None
    return PROPS[k]()


def prop_doc(name, size=200):
    body = prop_svg(name)
    if body is None:
        return None
    return doc(size, size, body, vb="-10 -10 220 220")


# ------------------------------------------------------------------ text elements
def _wrap(text, n):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


def _t(x, y, t, size, fill=INK, font="Oswald", weight="700", anchor="middle", extra=""):
    if any("\u0600" <= ch <= "\u06ff" for ch in str(t)):      # Urdu: Nastaliq, right to left, a bit smaller
        font, weight, size = "Noto Nastaliq Urdu", "700", size * (.78 if size > 60 else .95)
        extra = (extra + ' direction="rtl"').strip()
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-weight="{weight}" font-size="{size:.1f}" fill="{fill}" '
            f'text-anchor="{anchor}" dominant-baseline="middle" {extra}>{esc(t)}</text>')


def element_svg(kind, a, p=1.0):
    """Returns (svg_document, width, height) in px at 1x stage scale."""
    kind = str(kind).lower()
    text = str(a.get("text", "") or "")
    if kind in ("tag", "price_tag"):
        n = max(3, len(text))
        w, h = 46 + n * 21, 70
        body = (f'<g transform="rotate({a.get("tilt", -4)} {w / 2} {h / 2})">'
                f'<path d="M14,8 L{w - 8},8 L{w - 8},{h - 8} L14,{h - 8} L4,{h / 2} Z" {_s(a.get("color", C["yellow"]), 5)}/>'
                f'<circle cx="18" cy="{h / 2}" r="6" fill="#fff" stroke="{INK}" stroke-width="3"/>'
                + _t(w / 2 + 6, h / 2 + 2, text.upper(), 38, INK, "Patrick Hand", "400") + "</g>")
        return doc(w, h, body, vb=f"-6 -10 {w + 12} {h + 20}"), w + 12, h + 20
    if kind in ("label", "caption_label"):
        n = max(3, len(text))
        w, h = 34 + n * 17, 52
        body = f'<rect x="3" y="3" width="{w - 6}" height="{h - 6}" rx="6" {_s("#fbf8f0", 4)}/>' + _t(w / 2, h / 2 + 2, text.upper(), 28, INK, "Patrick Hand", "400")
        return doc(w, h, body), w, h
    if kind == "note":
        lines = _wrap(text, 18)[:5]
        w, h = 360, 70 + 46 * len(lines)
        body = f'<g transform="rotate(-3 {w / 2} {h / 2})"><rect x="10" y="10" width="{w - 20}" height="{h - 20}" {_s("#fffdf5", 4)}/>'
        for i, l in enumerate(lines):
            body += _t(34, 50 + i * 46, l, 34, INK, "Patrick Hand", "400", "start")
        body += "</g>"
        return doc(w + 40, h + 40, body, vb=f"-20 -20 {w + 40} {h + 40}"), w + 40, h + 40
    if kind == "stamp":
        n = max(3, len(text))
        w, h = 60 + n * 30, 110
        col = a.get("color", "#c4302a")
        body = (f'<g transform="rotate({a.get("tilt", -10)} {w / 2} {h / 2})" opacity=".92"><rect x="10" y="18" width="{w - 20}" height="{h - 36}" rx="10" fill="none" stroke="{col}" stroke-width="9"/>'
                + _t(w / 2, h / 2 + 3, text.upper(), 50, col, "Oswald", "700") + "</g>")
        return doc(w, h, body, vb=f"-20 -30 {w + 40} {h + 60}"), w + 40, h + 60
    if kind in ("speech", "thought", "bubble"):
        lines = _wrap(text, 16)[:4]
        w, h = 420, 90 + 48 * len(lines)
        if kind == "thought":
            body = (f'<ellipse cx="{w / 2}" cy="{h / 2 - 20}" rx="{w / 2 - 12}" ry="{h / 2 - 34}" {_s("#fff", 5)}/>'
                    f'<circle cx="80" cy="{h - 30}" r="16" {_s("#fff", 4)}/><circle cx="52" cy="{h - 8}" r="9" {_s("#fff", 3)}/>')
        else:
            body = (f'<rect x="8" y="8" width="{w - 16}" height="{h - 50}" rx="30" {_s("#fff", 5)}/>'
                    f'<path d="M70,{h - 46} L56,{h - 6} L118,{h - 46}" {_s("#fff", 5)}/><rect x="60" y="{h - 52}" width="64" height="10" fill="#fff"/>')
        for i, l in enumerate(lines):
            body += _t(w / 2, 50 + i * 48 - (6 if kind == "thought" else 0), l, 38, INK, "Patrick Hand", "400")
        return doc(w, h, body), w, h
    if kind == "newspaper":
        mast = str(a.get("title") or "THE DAILY NEWS")
        head = str(a.get("headline") or text or "BREAKING NEWS")
        hl = _wrap(head.upper(), 16)[:3]
        w, h = 760, 900
        body = [f'<g transform="rotate(-3 {w / 2} {h / 2})"><rect x="20" y="20" width="{w - 40}" height="{h - 40}" {_s("#f4efe0", 5)}/>',
                _t(w / 2, 90, mast.upper(), 64, INK, "Oswald", "700"),
                f'<line x1="50" y1="130" x2="{w - 50}" y2="130" stroke="{INK}" stroke-width="5"/><line x1="50" y1="142" x2="{w - 50}" y2="142" stroke="{INK}" stroke-width="2"/>']
        for i, l in enumerate(hl):
            body.append(_t(w / 2, 210 + i * 82, l, 76, C["red"] if a.get("red") else INK, "Oswald", "700"))
        y0 = 230 + len(hl) * 82
        body.append(f'<rect x="60" y="{y0}" width="{w * .42}" height="250" fill="#c9c3b4" stroke="{INK}" stroke-width="3"/>')
        for q in range(12):
            yy = y0 + q * 24
            body.append(f'<line x1="{w * .5 + 10}" y1="{yy}" x2="{w - 60}" y2="{yy}" stroke="#9a958a" stroke-width="6"/>')
        for q in range(6):
            body.append(f'<line x1="60" y1="{y0 + 280 + q * 24}" x2="{w - 60}" y2="{y0 + 280 + q * 24}" stroke="#9a958a" stroke-width="6"/>')
        body.append("</g>")
        return doc(w + 60, h + 60, "".join(body), vb=f"-30 -30 {w + 60} {h + 60}"), w + 60, h + 60
    if kind in ("document", "doc", "letter", "form"):
        title = str(a.get("title") or "")
        lines = [str(x) for x in (a.get("lines") or ([text] if text else []))][:8]
        sig = a.get("signature")
        w, h = 760, 880
        body = [f'<g transform="rotate(-2 {w / 2} {h / 2})"><rect x="20" y="20" width="{w - 40}" height="{h - 40}" {_s("#fffdf5", 5)}/>']
        if title:
            body.append(_t(w / 2, 100, title.upper(), 44, INK, "Oswald", "700"))
            body.append(f'<line x1="70" y1="135" x2="{w - 70}" y2="135" stroke="{C["red"]}" stroke-width="4"/>')
        shown = p * max(1, len(lines))
        for i, l in enumerate(lines):
            if i >= shown:
                break
            part = l if i + 1 <= shown else l[: max(0, int(len(l) * (shown - i)))]
            for j, ll in enumerate(_wrap(part, 30)[:2]):
                body.append(_t(80, 200 + i * 80 + j * 40, ll, 36, "#2b3f8a", "Patrick Hand", "400", "start"))
        for q in range(len(lines) * 2, 12):
            body.append(f'<line x1="80" y1="{200 + q * 40}" x2="{w - 80}" y2="{200 + q * 40}" stroke="#d6d0c0" stroke-width="3"/>')
        if sig and p >= .95:
            body.append(_t(w - 120, h - 110, str(sig), 44, "#2b3f8a", "Patrick Hand", "400", "end"))
            body.append(f'<path d="M{w - 380},{h - 85} Q{w - 250},{h - 120} {w - 110},{h - 85}" stroke="#2b3f8a" stroke-width="4" fill="none"/>')
        body.append("</g>")
        return doc(w + 60, h + 60, "".join(body), vb=f"-30 -30 {w + 60} {h + 60}"), w + 60, h + 60
    if kind in ("check", "cheque"):
        to = str(a.get("to") or "")
        amt = str(a.get("amount") or text or "$1,000,000")
        w, h = 860, 380
        body = (f'<g transform="rotate(-4 {w / 2} {h / 2})"><rect x="15" y="15" width="{w - 30}" height="{h - 30}" rx="10" {_s("#eef6ea", 5)}/>'
                f'<rect x="35" y="35" width="{w - 70}" height="{h - 70}" rx="6" fill="none" stroke="#9cc59a" stroke-width="4"/>'
                + _t(70, 105, "PAY TO THE ORDER OF", 26, "#5a7a5a", "Oswald", "500", "start")
                + _t(70, 160, to, 44, "#2b3f8a", "Patrick Hand", "400", "start")
                + f'<line x1="70" y1="185" x2="{w - 330}" y2="185" stroke="#5a7a5a" stroke-width="3"/>'
                f'<rect x="{w - 310}" y="120" width="240" height="80" rx="6" {_s("#fff", 4)}/>'
                + _t(w - 190, 162, amt, _fitsz(amt, 220, 50), "#2b3f8a", "Patrick Hand", "400")
                + f'<path d="M{w - 330},{h - 80} Q{w - 250},{h - 115} {w - 90},{h - 80}" stroke="#2b3f8a" stroke-width="4" fill="none"/></g>')
        return doc(w + 60, h + 60, body, vb=f"-30 -30 {w + 60} {h + 60}"), w + 60, h + 60
    if kind == "chart":
        return _chart(a, p)
    if kind in ("list", "ranking"):
        title = str(a.get("title") or text or "")
        items = [str(x) for x in (a.get("items") or [])][:6]
        hi = a.get("highlight")
        vt = bool(a.get("_vert"))
        fs, step = (54, 110) if vt else (40, 92)
        w, h = (760 if vt else 820), 160 + step * max(1, len(items))
        body = [f'<rect x="15" y="15" width="{w - 30}" height="{h - 30}" rx="10" {_s("#fbf8f0", 5)}/>',
                f'<rect x="15" y="15" width="{w - 30}" height="100" rx="10" {_s(C["red"], 5)}/>', _t(w / 2, 68, title.upper(), _fitsz(title.upper(), w - 60, 56 if vt else 44), "#fff")]
        shown = p * max(1, len(items))
        for i, it in enumerate(items):
            if i >= shown + .01:
                break
            y = 160 + i * step + (12 if vt else 0)
            if hi is not None and (str(hi).lower() == it.lower() or str(hi) == str(i + 1)):
                body.append(f'<rect x="40" y="{y - step * .4}" width="{w - 80}" height="{step * .8}" rx="8" fill="#fff3a8"/>')
            body.append(_t(70, y, f"{i + 1}.", fs, INK, "Patrick Hand", "400", "start"))
            body.append(_t(130, y, it.upper(), _fitsz(it.upper(), w - 170, fs), INK, "Patrick Hand", "400", "start"))
        return doc(w, h, "".join(body)), w, h
    if kind == "calendar":
        w, h = 260, 280
        body = (f'<rect x="10" y="10" width="{w - 20}" height="{h - 20}" rx="10" {_s("#fbf8f0", 5)}/><rect x="10" y="10" width="{w - 20}" height="70" rx="10" {_s(C["red"], 5)}/>'
                + "".join(f'<circle cx="{70 + k * 120}" cy="12" r="10" {_s("#d0d4d8", 3)}/>' for k in range(2))
                + _t(w / 2, 50, str(a.get("month", "")).upper(), 34, "#fff") + _t(w / 2, 175, text, _fitsz(text, 200, 96), INK, "Patrick Hand", "400"))
        return doc(w, h, body), w, h
    if kind == "ticker":
        n = max(8, len(text))
        w, h = 60 + n * 26, 110
        up = a.get("up")
        colr = "#56e07a" if up is not False else "#ff5a4a"
        body = f'<rect x="5" y="5" width="{w - 10}" height="{h - 10}" rx="10" {_s("#14171a", 5)}/>' + _t(w / 2, h / 2 + 3, text.upper(), 54, colr, "Oswald", "500")
        return doc(w, h, body), w, h
    if kind in ("price", "number"):
        up = a.get("up")
        w, h = 160 + 40 * max(3, len(text)), 170
        arrow = ""
        if up is True:
            arrow = f'<path d="M{w - 90},{h / 2 + 26} L{w - 60},{h / 2 - 26} L{w - 30},{h / 2 + 26} Z" fill="#3fb85a" stroke="{INK}" stroke-width="4"/>'
        elif up is False:
            arrow = f'<path d="M{w - 90},{h / 2 - 26} L{w - 60},{h / 2 + 26} L{w - 30},{h / 2 - 26} Z" fill="#e0453a" stroke="{INK}" stroke-width="4"/>'
        col_ = "#3fb85a" if up is True else ("#e0453a" if up is False else INK)
        body = (f'<rect x="8" y="8" width="{w - 16}" height="{h - 16}" rx="14" {_s("#23262b", 5)}/>'
                + _t((w - (90 if up is not None else 0)) / 2 + 10, h / 2 + 4, text, 84, "#f4f1ea" if up is None else col_, "Oswald", "700") + arrow)
        return doc(w, h, body), w, h
    if kind == "big":
        n = max(3, len(text))
        w, h = 120 + n * 70, 220
        body = _t(w / 2, h / 2 + 6, text.upper(), 150, a.get("color", C["yellow"]), "Bangers", "400",
                  extra=f'stroke="{INK}" stroke-width="14" paint-order="stroke" stroke-linejoin="round"')
        return doc(w, h, body), w, h
    # fallback: label
    return element_svg("label", a, p)


def _fitsz(t, w, base):
    return max(18.0, min(base, w / (max(1, len(str(t))) * .5)))


def _chart(a, p):
    """Line chart that draws itself: {"title", "series": [{"name", "values": [...], "color"}], "x": ["1965", "2024"], "money": true}"""
    w, h = (900, 1000) if a.get("_vert") else (1300, 760)     # 9:16: a taller chart, so the text is big
    fk = 1.45 if a.get("_vert") else 1.0
    title = str(a.get("title") or "")
    series = a.get("series") or [{"name": a.get("name", ""), "values": a.get("values") or [1, 2, 3, 5, 8, 13]}]
    allv = [float(v) for s in series for v in (s.get("values") or []) if isinstance(v, (int, float))]
    lo, hi = (min(allv), max(allv)) if allv else (0, 1)
    if hi - lo < 1e-9:
        hi = lo + 1
    if a.get("zero", True) and lo > 0:
        lo = 0
    x0, y0, x1, y1 = 140, 120, w - 80, h - 110
    body = [f'<rect x="10" y="10" width="{w - 20}" height="{h - 20}" rx="12" {_s("#fbf8f0", 5)}/>']
    for q in range(6):
        yy = y0 + q * (y1 - y0) / 5
        body.append(f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="#e3dccb" stroke-width="3"/>')
    body.append(f'<path d="M{x0},{y0 - 20} L{x0},{y1} L{x1 + 20},{y1}" stroke="{INK}" stroke-width="6" fill="none"/>')
    if title:
        body.append(_t(w / 2, 62, title.upper(), int(42 * fk), "#2b3f8a", "Patrick Hand", "400"))
    xs = a.get("labels") or (a.get("x") if isinstance(a.get("x"), list) else [])
    if xs:
        body.append(_t(x0, y1 + 46 * fk, str(xs[0]), int(32 * fk), INK, "Patrick Hand", "400"))
        body.append(_t(x1, y1 + 46 * fk, str(xs[-1]), int(32 * fk), INK, "Patrick Hand", "400"))
    cols = ["#c4302a", "#2f5fa8", "#3f8a5a", "#e08a3a"]
    for si, s in enumerate(series):
        vals = [float(v) for v in (s.get("values") or []) if isinstance(v, (int, float))]
        if len(vals) < 2:
            continue
        n = len(vals)
        pts = [(x0 + (x1 - x0) * i / (n - 1), y1 - (y1 - y0) * (v - lo) / (hi - lo)) for i, v in enumerate(vals)]
        # smooth-ish: dense points by linear interpolation, then cut at progress p
        dense = []
        for i in range(n - 1):
            for k in range(12):
                t = k / 12
                dense.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t))
        dense.append(pts[-1])
        m = max(2, int(len(dense) * max(.02, min(1.0, p))))
        dd = dense[:m]
        colr = s.get("color") or cols[si % 4]
        body.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in dd)}" fill="none" stroke="{colr}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>')
        ex, ey = dd[-1]
        body.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="12" fill="{colr}" stroke="{INK}" stroke-width="4"/>')
        if s.get("name"):
            body.append(_t(ex - 10, ey - 34 * fk, str(s["name"]).upper(), int(30 * fk), colr, "Patrick Hand", "400", "end"))
        if p >= .98 and s.get("end_label"):
            el = str(s["end_label"])
            bw_, bh_ = len(el) * 22 * fk + 40, 56 * fk
            ly = ey - 50 - bh_ if ey - 50 - bh_ > y0 + 10 else ey + 40
            body.append(f'<rect x="{ex - 10 - bw_}" y="{ly}" width="{bw_}" height="{bh_}" rx="6" {_s(C["yellow"], 4)}/>')
            body.append(_t(ex - 10 - bw_ / 2, ly + bh_ / 2 + 2, el, int(34 * fk), INK, "Patrick Hand", "400"))
    return doc(w, h, "".join(body)), w, h


def card_svg(text, sub="", p=1.0, w=1920, h=1080):
    """Black chapter / narration card with handwritten text that writes itself (p = 0..1)."""
    t = str(text or "")
    n = int(round(len(t) * max(0.0, min(1.0, p))))
    shown = t[:n]
    lines = _wrap(shown, max(12, int(w / 64)))[:4] if shown else [""]
    body = [f'<rect x="0" y="0" width="{w}" height="{h}" fill="#0b0b0d"/>']
    for i, l in enumerate(lines):
        body.append(_t(w / 2, h / 2 - (len(lines) - 1) * 62 + i * 124, l, 116, "#f6f3ea", "Patrick Hand", "400"))
    if sub and p >= .99:
        body.append(_t(w / 2, h / 2 + 70 + len(lines) * 62, str(sub).upper(), 46, "#9a968c", "Oswald", "500"))
    return doc(w, h, "".join(body))


def cta_svg(shot, aspect=9 / 16, p=1.0):
    """End screen for shorts: WANT THE FULL VIDEO? / COMMENT BELOW (arrow) / red SUBSCRIBE button."""
    w, h = (1080, 1920) if aspect < 1 else (1920, 1080)
    top = str(shot.get("text") or "WANT THE FULL VIDEO?").upper()
    sub = str(shot.get("sub") or "COMMENT BELOW").upper()
    k = min(1.0, max(0.0, p * 1.6))
    lines = _wrap(top, 13 if aspect < 1 else 24)
    body = [f'<rect width="{w}" height="{h}" fill="#101014"/>',
            f'<circle cx="{w / 2}" cy="{h * .42}" r="{w * .62}" fill="#1d1d26"/>']
    y = h * .22
    for l in lines:
        body.append(_t(w / 2, y, l, 118 if aspect < 1 else 104, "#ffe135", "Bangers", "400",
                       extra=f'stroke="{INK}" stroke-width="10" paint-order="stroke"'))
        y += 130
    body.append(_t(w / 2, y + 60, sub, 74, "#f4f1ea", "Oswald", "700"))
    ay = y + 120
    body.append(f'<path d="M{w / 2 - 40},{ay} L{w / 2 + 40},{ay} L{w / 2 + 40},{ay + 60} L{w / 2 + 90},{ay + 60} L{w / 2},{ay + 150} '
                f'L{w / 2 - 90},{ay + 60} L{w / 2 - 40},{ay + 60} Z" fill="#ffe135" stroke="{INK}" stroke-width="6"/>')
    by = h * (.74 if aspect < 1 else .78)
    if shot.get("button") is False:          # neutral end card: a comment bubble, no platform button
        s_ = .9 + .1 * k
        bw, bh = 520 * s_, 300 * s_
        bx0, by0 = w / 2 - bw / 2, by - bh / 2 - 40
        body.append(f'<path d="M{bx0 + 40},{by0} L{bx0 + bw - 40},{by0} Q{bx0 + bw},{by0} {bx0 + bw},{by0 + 40} L{bx0 + bw},{by0 + bh - 40} '
                    f'Q{bx0 + bw},{by0 + bh} {bx0 + bw - 40},{by0 + bh} L{w / 2 - 20},{by0 + bh} L{w / 2 - 110},{by0 + bh + 90} L{w / 2 - 90},{by0 + bh} '
                    f'L{bx0 + 40},{by0 + bh} Q{bx0},{by0 + bh} {bx0},{by0 + bh - 40} L{bx0},{by0 + 40} Q{bx0},{by0} {bx0 + 40},{by0} Z" '
                    f'fill="#f4f1ea" stroke="{INK}" stroke-width="8"/>')
        for q in range(3):
            body.append(f'<circle cx="{w / 2 - 120 + q * 120}" cy="{by0 + bh / 2}" r="{30 * s_}" fill="#e0262b" stroke="{INK}" stroke-width="5"/>')
        return doc(w, h, "".join(body))
    bw, bh = 640 * (.9 + .1 * k), 150 * (.9 + .1 * k)
    body.append(f'<rect x="{w / 2 - bw / 2}" y="{by - bh / 2}" width="{bw}" height="{bh}" rx="{bh / 2}" fill="#e0262b" stroke="{INK}" stroke-width="6"/>')
    body.append(_t(w / 2 + 30, by + 4, "SUBSCRIBE", 76, "#ffffff", "Oswald", "700"))
    bx = w / 2 - bw / 2 + 95
    body.append(f'<path d="M{bx - 26},{by + 24} L{bx - 20},{by - 12} Q{bx},{by - 42} {bx + 20},{by - 12} L{bx + 26},{by + 24} Z" fill="#fff"/>'
                f'<circle cx="{bx}" cy="{by + 34}" r="8" fill="#fff"/>')
    return doc(w, h, "".join(body))
