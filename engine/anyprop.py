"""Any prop, any script: turns ANY object name into a picture.

Order: our hand-drawn props -> synonyms of them -> one of ~3,700 emoji pictures (Noto Color Emoji,
free OFL font, works offline) -> optional AI icon from Cloudflare (cached) -> small label box.
"""
import os, re, threading
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EMOJI_FONT = os.path.join(ROOT, "assets", "fonts", "NotoColorEmoji.ttf")
AI_ICONS = os.path.join(ROOT, "cache", "props")

# words people write -> the best picture we have (drawn prop name or emoji name)
SYN = {
    "pottery": "amphora", "vase": "amphora", "urn": "amphora", "jug": "amphora",
    "paper": "page_facing_up", "letter": "envelope", "newspaper": "newspaper", "document": "page_facing_up",
    "law": "scroll", "contract": "scroll", "treaty": "scroll", "map": "world_map", "globe": "globe_showing_europe-africa",
    "gun": "rifle", "pistol": "water_pistol", "cannon": "bomb", "bomb": "bomb", "dynamite": "firecracker",
    "knife": "kitchen_knife", "dagger": "dagger", "bow": "bow_and_arrow", "arrow": "arrow", "shield": "shield",
    "castle": "castle", "church": "church", "mosque": "mosque", "temple": "classical_building", "palace": "castle",
    "factory": "factory", "school": "school", "hospital": "hospital", "bank": "bank", "prison": "chains", "jail": "chains",
    "ship": "boat", "train": "locomotive", "car": "automobile", "plane": "airplane", "rocket": "rocket",
    "bicycle": "bicycle", "bike": "bicycle", "horse": "horse", "camel": "camel", "cow": "cow",
    "computer": "laptop", "laptop": "laptop", "phone": "phone", "telephone": "telephone", "radio": "radio",
    "light": "light_bulb", "idea": "light_bulb", "bulb": "light_bulb", "electricity": "high_voltage",
    "germ": "microbe", "germs": "microbe", "bacteria": "microbe", "virus": "microbe", "disease": "microbe",
    "dna": "dna", "brain": "brain", "heart": "heart", "lungs": "lungs", "bone": "bone", "skull": "skull",
    "blood": "drop_of_blood", "pill": "pill", "medicine": "medicine", "doctor": "doctor", "syringe": "syringe",
    "vaccine": "syringe", "injection": "syringe", "thermometer": "thermometer",
    "money": "money_bag", "cash": "dollar_banknote", "gold": "gold", "treasure": "gem_stone", "diamond": "gem_stone",
    "tax": "money_with_wings", "price": "label", "receipt": "receipt",
    "food": "meat", "chicken": "chicken", "egg": "egg", "milk": "glass_of_milk", "cheese": "cheese_wedge",
    "rice": "cooked_rice", "pizza": "pizza", "burger": "hamburger", "salt": "salt", "sugar": "candy",
    "coffee": "hot_beverage", "tea": "teacup_without_handle", "chocolate": "chocolate_bar",
    "time": "clock", "calendar": "calendar", "hourglass": "hourglass_done", "clock": "clock",
    "music": "music", "guitar": "guitar", "drum": "drum", "trumpet": "trumpet", "violin": "violin",
    "book": "book", "pen": "fountain_pen", "pencil": "pencil", "writing": "writing_hand", "painting": "framed_picture",
    "art": "artist_palette", "camera": "camera", "photo": "camera", "movie": "film_frames", "film": "film_frames",
    "tv": "tv", "television": "tv", "game": "video_game", "ball": "soccer_ball", "football": "american_football",
    "trophy": "trophy", "medal": "1st_place_medal", "crown": "crown", "king": "crown", "queen": "crown",
    "fire": "fire", "water": "water", "ice": "ice", "snow": "snowflake", "rain": "cloud_with_rain",
    "storm": "cloud_with_lightning_and_rain", "volcano": "volcano", "earthquake": "house", "tornado": "tornado",
    "sun": "sun", "moon": "moon", "star": "star", "planet": "ringed_planet", "earth": "globe_showing_europe-africa",
    "telescope": "telescope", "microscope": "microscope", "magnet": "magnet", "battery": "battery",
    "robot": "robot", "alien": "alien", "ghost": "ghost", "devil": "demon", "angel": "baby_angel",
    "toilet": "toilet", "shower": "shower", "bath": "bathtub", "soap": "soap", "toothbrush": "toothbrush",
    "bed": "bed", "chair": "chair", "door": "door", "window": "window", "key": "key", "lock": "locked",
    "chain": "chains", "rope": "knot", "box": "package", "gift": "wrapped_gift", "bag": "bag",
    "tree": "tree", "flower": "flower", "rose": "rose", "grass": "herb", "plant": "potted_plant", "seed": "seedling",
    "wheat": "wheat", "corn": "ear_of_corn", "stone": "rock", "pope": "crown", "farm": "field", "property": "deed",
    "ownership": "deed", "title": "deed", "squatter": "tent", "sheep_farm": "sheep", "landlord": "money_bag", "apple": "apple", "banana": "banana", "grapes": "grapes",
    "dinosaur": "t-rex", "dino": "t-rex", "whale": "whale", "shark": "shark", "octopus": "octopus",
    "spider": "spider", "bee": "honeybee", "ant": "ant", "butterfly": "butterfly", "worm": "worm",
    "mosquito": "mosquito", "bat": "bat", "rat": "rat", "mouse": "mouse", "eagle": "eagle", "penguin": "penguin",
    "shoe": "shoe", "hat": "top_hat", "glasses": "glasses", "dress": "dress", "shirt": "shirt", "ring": "ring",
    "lipstick": "lipstick", "perfume": "perfume", "makeup": "lipstick", "wig": "top_hat",
    "flag": "flag", "vote": "ballot", "ballot": "ballot", "election": "ballot_box",
    "warning": "warning", "danger": "warning", "stop": "stop_sign", "check": "check", "wrong": "x",
    "love": "heart", "kiss": "kiss_mark", "baby": "baby", "wedding": "wedding", "pregnant": "pregnant_woman",
    "death": "skull", "coffin": "coffin", "grave": "headstone", "mummy": "skull",
    "pyramid": "pyramid", "sphinx": "pyramid", "statue": "moai", "column": "classical_building",
    "tent": "tent", "cave": "cave", "mountain": "mountain", "island": "desert_island", "desert": "desert",
    "boat": "boat", "anchor": "anchor", "compass": "compass",
    # history words -> closest picture we have
    "pharaoh": "crown", "emperor": "crown", "sultan": "crown", "throne": "crown", "kingdom": "castle",
    "knight": "shield", "armor": "shield", "armour": "shield", "warrior": "crossed_swords", "battle": "crossed_swords",
    "war": "crossed_swords", "army": "crossed_swords", "soldier": "military_helmet", "helmet": "military_helmet",
    "chariot": "horse", "cart": "wheel", "wagon": "wheel", "carriage": "horse",
    "catapult": "rock", "guillotine": "axe", "gallows": "knot", "execution": "skull", "torture": "chains",
    "papyrus": "scroll", "parchment": "scroll", "manuscript": "scroll", "tablet": "wax_tablet", "clay_tablet": "wax_tablet",
    "printing_press": "book", "press": "book", "library": "books", "bible": "book", "quran": "book",
    "perfume": "bottle", "potion": "bottle", "poison": "skull_and_crossbones", "wine": "wine", "beer": "beer",
    "bitcoin": "coin", "coins": "coin", "silver": "coin", "jewel": "gem_stone", "jewelry": "ring",
    "windmill": "house", "mill": "house", "farm": "wheat", "farmer": "wheat", "harvest": "wheat",
    "engine": "locomotive", "steam_engine": "locomotive", "railway": "railway_track", "car": "automobile",
    "lighthouse": "boat", "harbor": "anchor", "port": "anchor", "pirate": "skull_and_crossbones",
    "plague": "microbe", "pandemic": "microbe", "smallpox": "microbe", "surgery": "syringe", "hospital": "hospital",
    "slave": "chains", "slavery": "chains", "prisoner": "chains", "freedom": "dove", "peace": "dove",
    "religion": "place_of_worship", "god": "sun", "gods": "sun", "prayer": "folded_hands", "magic": "magic_wand",
    "witch": "magic_wand", "wizard": "mage", "spell": "magic_wand", "ritual": "candle", "candle": "candle",
    "oil": "oil_drum", "lamp": "light_bulb", "torch": "fire", "fireworks": "fireworks", "gunpowder": "firecracker",
    "invention": "light_bulb", "inventor": "light_bulb", "science": "test_tube", "chemistry": "test_tube",
    "experiment": "test_tube", "lab": "test_tube", "math": "abacus", "abacus": "abacus", "calculator": "abacus",
    "news": "newspaper", "message": "envelope", "mail": "envelope", "post": "envelope", "pigeon": "dove",
    "spy": "detective", "detective": "detective", "police": "police_car_light", "crime": "police_car_light",
    "thief": "money_bag", "court": "balance_scale", "judge": "balance_scale", "justice": "balance_scale",
    "trade": "handshake", "deal": "handshake", "market": "shopping_cart", "shop": "shopping_cart",
    "city": "cityscape", "village": "house", "home": "house", "building": "office_building", "wall": "brick",
    "bridge": "bridge_at_night", "road": "motorway", "tower": "tokyo_tower",
    "ocean": "water_wave", "sea": "water_wave", "wave": "water_wave", "river": "water_wave", "flood": "water_wave",
    "forest": "evergreen_tree", "jungle": "palm", "desert": "cactus", "sand": "cactus", "rock": "rock",
    "dog": "dog", "wolf": "wolf", "fox": "fox", "deer": "deer", "monkey": "monkey", "gorilla": "gorilla",
    "smell": "stink", "stink": "stink", "sound": "speaker_high_volume", "noise": "speaker_high_volume",
    "loud": "loudspeaker", "speech": "speech", "talk": "speech", "question": "question", "secret": "shushing_face",
    "happy": "grinning_face", "sad": "crying_face", "angry": "pouting_face", "scared": "fearful_face",
    "sick": "nauseated_face", "vomit": "face_vomiting", "drunk": "woozy_face", "dead": "skull", "sleep": "zzz",
}

_lock = threading.Lock()


def norm(name):
    n = (name or "").lower().strip()
    n = re.sub(r"[^a-z0-9]+", "_", n).strip("_")
    return n


def _singular(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxz":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


@lru_cache(maxsize=1)
def _emoji_index():
    """name -> emoji char, and token -> [(len, name)]  (built from engine/emoji_names.json: only
    emoji that our font can really draw)."""
    import json
    try:
        with open(os.path.join(HERE, "emoji_names.json"), encoding="utf-8") as f:
            names = json.load(f)
    except Exception:
        return {}, {}
    tokens = {}
    for k in names:
        for t in k.split("_"):
            tokens.setdefault(t, []).append((len(k), k))
    for t in tokens:
        tokens[t].sort()
    return names, tokens


BAD_EMOJI = ("face", "woman", "man_", "_man", "person", "people", "girl", "boy", "family", "couple", "pregnant",
             "kiss_", "health_worker", "teacher", "judge", "cook", "farmer", "mage", "elf", "vampire", "zombie",
             "superhero", "supervillain", "ninja", "detective", "guard", "construction_worker", "office_worker",
             "scientist", "technologist", "singer", "artist", "pilot", "astronaut", "firefighter", "police_officer",
             "baby_angel", "older", "child", "adult", "bride", "groom", "prince", "princess", "santa", "mx_claus")


def _ok_emoji(k):
    """Our characters are stick figures: never use emoji people or faces as props (they look 'off')."""
    return not any(b in k for b in BAD_EMOJI) or k in ("clown_face",)


def emoji_for(name):
    """Best emoji character for a prop name, or None."""
    n = norm(name)
    if not n:
        return None
    names, tokens = _emoji_index()
    if not names:
        return None
    tries = [n, _singular(n), norm(SYN.get(n, "")), norm(SYN.get(_singular(n), ""))]
    for t in tries:
        if t and t in names and _ok_emoji(t):
            return names[t]
    # every word of the query must appear in the emoji name; prefer the shortest name
    words = [_singular(w) for w in n.split("_") if w and w not in ("a", "an", "the", "of", "old", "big", "small", "ancient")]
    for w in list(words):
        if w in SYN and norm(SYN[w]) in names and len(words) == 1 and _ok_emoji(norm(SYN[w])):
            return names[norm(SYN[w])]
    best = None
    if words:
        pool = tokens.get(words[-1]) or tokens.get(words[0]) or []
        for ln, k in pool:
            ks = set(k.split("_"))
            if all(w in ks for w in words) and _ok_emoji(k):
                best = k
                break
        if not best:
            # main noun (last word) alone
            for w in reversed(words):
                if w in SYN and norm(SYN[w]) in names and _ok_emoji(norm(SYN[w])):
                    return names[norm(SYN[w])]
                if w in names and _ok_emoji(w):
                    return names[w]
                # only emoji whose name ENDS with the word ("steam_locomotive" for "locomotive"),
                # never "field_hockey" for "field" or "gem_stone" for "stone"
                lst = [x for x in (tokens.get(w) or []) if _ok_emoji(x[1]) and x[1].endswith("_" + w)
                       and x[1] not in ("gem_stone",)]
                if lst:
                    best = lst[0][1]
                    break
    return names.get(best) if best else None


@lru_cache(maxsize=1)
def _efont():
    try:
        return ImageFont.truetype(EMOJI_FONT, 109)
    except Exception:
        return None


@lru_cache(maxsize=512)
def emoji_image(ch, px):
    """RGBA picture of an emoji, px tall, with a white sticker border like our drawn props."""
    f = _efont()
    if f is None:
        return None
    im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    try:
        ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
    except Exception:
        return None
    bb = im.getbbox()
    if not bb:
        return None
    im = im.crop(bb)
    w, h = im.size
    pad = 10
    can = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    can.paste(im, (pad, pad), im)
    a = can.split()[3].point(lambda v: 255 if v > 40 else 0)
    border = a.filter(ImageFilter.MaxFilter(9))
    out = Image.new("RGBA", can.size, (255, 255, 255, 0))
    out.putalpha(border)
    out.alpha_composite(can)
    sc = px / max(out.size)
    return out.resize((max(2, int(out.size[0] * sc)), max(2, int(out.size[1] * sc))), Image.LANCZOS)


def ai_icon_path(name):
    p = os.path.join(AI_ICONS, norm(name) + ".png")
    return p if os.path.exists(p) else None


@lru_cache(maxsize=256)
def _ai_icon(path, px):
    try:
        im = Image.open(path).convert("RGBA")
    except Exception:
        return None
    sc = px / max(im.size)
    return im.resize((max(2, int(im.size[0] * sc)), max(2, int(im.size[1] * sc))), Image.LANCZOS)


def picture(name, px):
    """RGBA image for a name that has no hand-drawn prop (AI icon first if cached, else emoji)."""
    p = ai_icon_path(name)
    if p:
        im = _ai_icon(p, int(px))
        if im is not None:
            return im
    ch = emoji_for(name)
    if ch:
        return emoji_image(ch, int(px))
    return None


STOP = set("""about above after again against also always another anything around away back been before being below
between both came come could does doing done down during each even ever every first from have having here into just
know last like little long made make many might more most much must never next once only other over really right
said same some something still such take than that their them then there these they thing things think this those
though through time today together under until upon very want well went were what when where which while will with
without would year years your yours people person someone everyone nobody because maybe actually basically honestly
okay right pretty kind sort lots look looked looks going gonna called named""".split())


def exact(word):
    """Picture name for a single spoken word, only when we are sure (no fuzzy guessing)."""
    from . import draw as D
    w = norm(word)
    if len(w) < 4 or w in STOP:
        return None
    if D.prop_name(w):
        return D.prop_name(w)
    names, _ = _emoji_index()
    for k in (w, _singular(w)):
        if k in ABSTRACT:
            return None
        if k in SYN and emoji_for(k) or (k in SYN and D.prop_name(SYN[k])):
            return k
        if k in names and _ok_emoji(k):
            return k
    return None


ABSTRACT = set("""idea news secret question answer problem reason way thing part side end start point fact story history
time day week month year moment truth lie rule law plan deal trade work job money price love hate fear peace war power
sick happy sad angry scared drunk dead sleep smell sound noise loud talk speech god gods magic science invention
experiment research test proof sign signs method answer world life death good bad best worst""".split())


def known(name):
    """True when ANY picture exists for the name (drawn, emoji or AI)."""
    from . import draw as D
    return bool(D.prop_name(name) or ai_icon_path(name) or emoji_for(name))


ICON_STYLE = ("Single object icon for a cartoon explainer video: ONE {name}, flat 2D cartoon, thick clean black outline, "
              "simple flat bright colours, centered, fills most of the picture, plain pure white background, "
              "no shadow, no text, no letters, no people unless the object is a person.")


def _cut_white(img):
    """White background -> transparent (flood from the corners), plus a white sticker border."""
    from PIL import ImageDraw as _D
    im = img.convert("RGB")
    w, h = im.size
    mask = Image.new("L", (w, h), 0)
    seed_img = im.copy()
    for c in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        _D.floodfill(seed_img, c, (255, 0, 255), thresh=40)
    px = seed_img.load()
    mp = mask.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] != (255, 0, 255):
                mp[x, y] = 255
    out = im.convert("RGBA")
    out.putalpha(mask.filter(ImageFilter.MinFilter(3)))
    bb = out.getbbox()
    return out.crop(bb) if bb else out


def prefetch_ai_icons(names, settings, log=print, limit=25):
    """Missing props (no drawing, no emoji) -> AI icon from Cloudflare (free), cached in cache/props."""
    acc, tok = (settings or {}).get("cf_account"), (settings or {}).get("cf_token")
    missing = []
    for n in names:
        if n and not known(n) and norm(n) not in missing:
            missing.append(norm(n))
    if not missing:
        return 0
    if not (acc and tok):
        log(f"NOTE: {len(missing)} props ki tasveer nahi mili ({', '.join(missing[:6])}...) - label box banega. "
            "Cloudflare key ho to AI icons ban jate hain.")
        return 0
    from . import ai_images as AI, net
    import json as _j
    os.makedirs(AI_ICONS, exist_ok=True)
    made = 0
    for n in missing[:limit]:
        try:
            if AI.used_today() + AI.COST_FALLBACK > AI.DAILY_LIMIT:
                break
            url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{AI.FALLBACK}"
            body = _j.dumps({"prompt": ICON_STYLE.format(name=n.replace("_", " ")), "steps": 6, "seed": 7}).encode()
            st, hd, b = net.request(url, "POST", {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                                    body, timeout=120, retries=2)
            img = AI._decode(st, hd, b)
            AI._spend(AI.COST_FALLBACK)
            img = img.resize((384, 384), Image.LANCZOS)
            _cut_white(img).save(os.path.join(AI_ICONS, n + ".png"))
            made += 1
        except Exception as e:
            log(f"AI icon '{n}' nahi bana: {str(e)[:100]}")
            if "QuotaHit" in type(e).__name__ or "Permission" in type(e).__name__:
                break
    if made:
        log(f"AI icons: {made} naye props ban gaye (cache/props).")
    return made


def script_prop_names(data):
    out = []
    for sc in data.get("scenes", []):
        for s in sc.get("shots", []):
            for k in ("prop", "think"):
                if s.get(k):
                    out.append(str(s[k]))
            for p in (s.get("props") or []):
                out.append(str(p))
            for pe in (s.get("people") or []) if isinstance(s.get("people"), list) else []:
                if isinstance(pe, dict) and pe.get("hold"):
                    out.append(str(pe["hold"]))
            for it in (s.get("items") or []) + (s.get("steps") or []):
                if isinstance(it, (list, tuple)) and it:
                    out.append(str(it[0]))
            for it in (s.get("points") or []):
                if isinstance(it, (list, tuple)) and len(it) > 1:
                    out.append(str(it[1]))
    return out
