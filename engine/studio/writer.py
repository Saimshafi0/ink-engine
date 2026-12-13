"""Studio writer: topic -> research -> plan (chapters, cast with looks + voices, retention) -> every chapter as
a shot list where EVERY spoken line has its own picture (a new shot every 2-3 seconds) -> automatic checks + fixes."""
import json, os, re, time, random
from .. import gemini as G
from .. import script as SC
from .. import draw as D
from .. import story as STY
from ..pipeline import safe_write_json, slug
from . import sets as ST
from . import props as P
from . import build as B

WPM = 150


EXAMPLE_SHOTS = '\n\nEXAMPLE SHOTS (this is the QUALITY we want - copy the level of detail, not the content):\n{"say": "Money is older than writing. Let\'s speed-run it.", "speaker": "max", "set": "startup_office", "cast": [{"who": "max", "x": 0.5, "pose": "present", "face": "happy"}], "items": [{"kind": "big", "text": "MONEY SPEED-RUN"}], "camera": "close:max", "music": "upbeat"}\n{"say": "Before coins, people traded and kept score of who owed what.", "speaker": "max", "vo": true, "set": "village", "cast": [{"who": "hunter", "x": 0.35, "pose": "give", "hold": "wheat", "face": "happy"}, {"who": "bilal", "x": 0.68, "face": "confused", "pose": "think"}], "items": [{"kind": "label", "text": "I OWE YOU", "x": 0.5, "y": 0.16}], "camera": "two_shot"}\n{"say": "So my cousin still owes me for an ox?", "speaker": "bilal", "set": "village", "cast": [{"who": "bilal", "x": 0.5, "pose": "shrug", "face": "laugh"}], "camera": "close:bilal", "items": [{"kind": "prop", "name": "ox", "x": 0.2, "y": 0.72, "size": 0.24, "anim": "walk_right"}]}\n{"say": "The sultan paid his janissaries in silver, every three months.", "speaker": "sana", "vo": true, "set": "divan", "cast": [{"who": "sultan", "x": 0.3, "pose": "give", "hold": "coin_bag", "face": "smug"}, {"who": "janissary", "x": 0.68, "face": "happy", "pose": "hips"}], "items": [{"kind": "label", "text": "SALARY DAY", "x": 0.5, "y": 0.16}], "camera": "two_shot", "music": "epic"}\n{"say": "In 1720 the bubble burst. Even Isaac Newton lost a fortune.", "speaker": "max", "vo": true, "full": {"kind": "chart", "title": "South Sea shares, 1720", "series": [{"name": "Price", "values": [128, 330, 550, 1000, 800, 290, 150], "end_label": "CRASH"}], "labels": ["Jan", "Mar", "May", "Jun", "Aug", "Sep", "Dec"]}, "sfx": ["boom"], "music": "tension"}\n{"say": "He signed it. Twelve days later, he wanted out.", "speaker": "narrator", "set": "office", "cast": [{"who": "wayne", "x": 0.45, "pose": "think", "face": "worried", "react": "scared", "react_pose": "facepalm", "at": "twelve"}], "items": [{"kind": "prop", "name": "signed_contract", "x": 0.78, "y": 0.45, "size": 0.18, "anim": "slide_left"}, {"kind": "stamp", "text": "12 DAYS", "at": "twelve"}], "camera": "push"}\n{"say": "Wait. Eight hundred dollars? For ten percent of Apple?", "speaker": "maya", "set": "podcast_studio", "cast": [{"who": "maya", "x": 0.33, "face": "shocked", "pose": "shrug"}, {"who": "leo", "x": 0.67, "face": "smug"}], "items": [{"kind": "price", "text": "$800", "at": "eight"}], "camera": "close:maya"}\nWhat makes them good: one short line per shot; the right place for THAT moment; real characters doing something\n(pose + face, a reaction ON the key word with "react"/"at"); 1-2 objects that pop on the exact word; animals walking in;\nnumbers as a full-screen chart; the camera picks the face that matters; music changes with the mood.'


def schema_doc():
    sets = ", ".join(sorted(ST.PRESETS))
    poses = ", ".join(sorted(D.POSES))
    faces = ", ".join(D.FACES)
    props = ", ".join(sorted(k for k in set(P.PROPS) if not k.endswith("_b")))[:2800]
    doc = f"""SHOT JSON (one shot = one picture for ONE short spoken line, 5-12 words, about 2-3 seconds):
{{"say": "the spoken line", "speaker": "narrator" or a cast key (then that character SAYS the line in their own voice),
 "set": SET or {{"kind":"interior","wall":"wood|plain|stripes|panel|brick|tiles|wallpaper|curtain|palace|stone|glass","wall_color":"#hex","floor":"wood|checker|tile|carpet|concrete",
          "window":"day|night|dusk|none","decor":["clock","frame","sign:TEXT","chalkboard:LINE1|LINE2","shelves:candy|jars|books","poster:TEXT","bookshelf","calendar:1956","ticker:TEXT","menu","flag","chart","lanterns","tapestry","screens","whiteboard:LINE1|LINE2","logo:TEXT","weapons","map_wall"],
          "furniture":"desk|counter|glass_counter|table|couch|bench|podium|chairs|bed|podcast_desk|throne|cushions|stall|desk_laptop|trading_desks|war_table|none"}}
        or {{"kind":"exterior","sky":"day|dusk|night|overcast|snow","far":"city|hills|trees|sea|dunes|istanbul|mountains|medieval|palms|none","buildings":["house","shop:TEXT","store:TEXT","tower","factory:TEXT","bank:TEXT","school:TEXT","fastfood:TEXT","warehouse","barn","church","palace","mosque","bazaar:TEXT","castle","tent","temple:TEXT","hut","bank_old:TEXT","office_tower:TEXT"],
          "ground":"road|grass|snow|sand|plaza|dirt|rails","near":["lamp","tree","bush","fence","car","hydrant","palm","crates","barrels","banner","cart","rocks","campfire","camel","horse","plant_pot"]}},
 "sign": "TEXT on the main sign of the set (shop name, bank name...)", "time": "day|night|dusk",
 "cast": [{{"who": cast key, "age": "kid|teen|adult|old", "x": 0.1-0.9, "pose": POSE, "face": FACE, "hold": "object",
           "do": "enter_left|enter_right|exit_left|exit_right|walk_to:0.7|jump|sit|turn|tremble|duck|fall", "at": "word from say",
           "react": FACE, "react_pose": POSE, "behind": true (stands behind the counter/desk), "depth": "back", "in": "car|taxi|truck|bus"}}],
 "items": [{{"kind": "prop", "name": "object noun", "x": 0-1, "y": 0-1, "size": 0.08-0.3, "at": "word", "anim": "pop|fall|slide_left|slide_right|grow|walk_right|walk_left|cross_right|cross_left"}}  (animals - horse, camel, elephant, ox, dog, horse_rider - walk with moving legs: walk_* = walks in and stops, cross_* = crosses the whole frame),
           {{"kind": "tag|label|price|big|stamp|note|speech|thought|calendar|ticker", "text": "SHORT TEXT", "on": cast key (sits above/next to them) or {{"x":0.7,"y":0.3}}, "at": "word", "up": true|false (price arrows)}},
           {{"kind": "newspaper", "title": "THE DAILY NEWS", "headline": "..."}}, {{"kind": "document", "title": "...", "lines": ["...", "..."], "signature": "..."}},
           {{"kind": "check", "to": "...", "amount": "$..."}}, {{"kind": "chart", "title": "...", "series": [{{"name": "...", "values": [numbers], "end_label": "$..."}}], "labels": ["1965", "2024"]}},
           {{"kind": "list", "title": "...", "items": ["...", "..."], "highlight": "1"}}],
 "full": {{one of the paper/chart/list/newspaper/document/check items above, shown full screen on a desk}},
 "type": "card", "card": "Chapter title", "sub": "Place, year"   (black card, handwritten title; say "" for a silent card),
 "camera": "auto|wide|two_shot|push|pull|pan_left|pan_right|crash|tilt_up|tilt_down|static|close:<who>",
 "mood": "normal|night|dawn|danger|flashback|dark|fire|cold", "fx": ["rain","snow","fog","smoke","shake","dust","embers","flicker","lightning"],
 "light": "window|lamp|candle|spot|fire_left|moon|emergency", "sfx": ["ding","pop","whoosh","hit","boom","crowd","door","footsteps","tick","alarm","bell","riser"],
 "music": "calm|tension|danger|sad|hope|silence", "transition": "fade|whip|flash"}}
SETS (presets): {sets}
ANY OTHER PLACE (when no preset fits the story - a Viking longship, a 1920s Chicago speakeasy, a Mughal court, a Wall
Street pit in 1929, a Chinese porcelain workshop...): "set": "gen: <short English description of the place, era and mood>".
It is drawn once in the same cartoon style and reused - keep the SAME text for every shot in that place.
POSES: {poses}
FACES: {faces}
DRAWN OBJECTS (best quality; any other simple noun also works, it gets drawn automatically): {props}
CAST LOOK: {{"female": bool, "age": "kid|teen|adult|old", "skin": "light|fair|tan|olive|brown|dark", "hair": "short|side_part|thin_combed|bald|balding|buzz|curly|afro|long|bob|ponytail|bun|spiky|slick",
  "hair_color": "brown|dark_brown|black|blonde|red|grey|white|silver|auburn", "glasses": "none|round|square|thick", "facial": "none|mustache|beard|goatee|stubble",
  "build": "slim|normal|heavy", "outfit": "suit|shirt|polo|uniform|sweater|tshirt|dress|coat|apron|overalls|robe|hoodie|vest|kurta|kaftan|sultan|armor|soldier|janissary|tribal|toga|cloak|villain|lab_coat", "color": "navy|grey|charcoal|black|brown|tan|beige|cream|white|red|maroon|green|dark_green|olive|yellow|mustard|orange|pink|purple|teal|khaki|denim|blue|light_blue",
  "color2": second colour (trousers / tie), "tie": colour, "hat": "none|cap|fedora|hardhat|police|chef|crown|beanie|cowboy|top_hat|turban|helmet|headscarf|beret|headphones|fez|sultan|helmet_ancient|hood|headband|keffiyeh", "hat_color": colour, "badge": bool}}"""
    return doc + EXAMPLE_SHOTS


VISUAL_RULES = """VISUAL RULES (this is what makes the video feel premium):
- EVERY line gets its own shot. A new shot every 5-12 spoken words (2-3 seconds). Never a long line on one picture.
- The picture shows EXACTLY what the line says: the place, the person, the object, the number. If the line says
  "$3.17", a price shows $3.17. If it says "he bought three shares", he holds a stock certificate and a label says "3 SHARES".
- Numbers, ages, years, prices and names appear as tags / labels / prices / calendars on screen, popping in on their word ("at").
- Explanations use full-screen charts, lists, documents, newspapers, checks - like a smart friend drawing on paper.
- Characters ACT: react on words (react/at), enter and exit, walk, hold things, point, celebrate, sit. Listeners react.
- When a real person said something memorable (or would naturally say it), let HIM say it: "speaker": his key, a short line,
  and he is on screen (close:<him> or two_shot). Use 1 dialogue line every ~4-6 shots. Keep real quotes accurate; otherwise
  write natural, in-character lines that state only true facts.
- The same place for 2-5 shots in a row with different cameras (auto, close:x, two_shot, push, pull), then a new place.
- Recurring characters keep their look; show their age with "age" (kid / adult / old).
- Each chapter starts with a "card" shot (title + place/year).
- Cold open: start at the most surprising true moment of the story, then go back to the beginning.
- Bookend: the last chapter returns to the opening scene.
- MATCH THE WORLD OF THE STORY (only what fits THIS topic): IF the story is historical / an empire, use the history sets (ottoman_palace, divan, grand_bazaar,
  desert_caravan, army_camp, battlefield, castle, ancient_harbor, ancient_rome, village, treasury...), period clothes
  (sultan, kaftan, janissary, armor, toga, tribal, cloak) and animals (horses, camels walking in). A tech / business topic
  uses tech_office, startup_office, control_room, trading_floor, silicon_valley, and objects like website, laptop, monitor,
  server, credit_card, building, shop. Villains look villainous (cloak/villain outfit, smug or angry face), wild people
  look wild (tribal, fur), kings look royal. A modern story NEVER gets ancient sets or period clothes.
  Something new happens on screen in EVERY shot.
- No gore. Respectful. Facts only from the research."""


def _json(key, prompt, temp=0.8, search=False, tries=3):
    """Ask Gemini for JSON. A broken answer is retried (cooler, stricter) instead of stopping the whole job."""
    last = None
    for k in range(tries):
        try:
            txt = G.generate(key, prompt, temperature=max(.2, temp - .25 * k), json_mode=not search, search=search)
            return SC.parse_json_text(txt)
        except G.QuotaError:
            raise
        except Exception as e:
            last = e
            if "IMPORTANT: reply with ONLY" not in prompt:
                prompt += ("\n\nIMPORTANT: reply with ONLY ONE valid JSON object, nothing before or after it, "
                           "no comments, no second object. Keep it shorter if needed so it is complete.")
            time.sleep(1.5)
    raise G.GeminiError(f"Gemini ka jawab 3 dafa bhi theek JSON nahi tha ({str(last)[:120]}). Thori der baad dobara try karein.")


LONG_URDU = """LANGUAGE: URDU (long video for a Pakistani audience). Every spoken "say" line is written in URDU SCRIPT (اردو)
(the voice engine needs it) but the LANGUAGE is the casual Urdu-English mix young Pakistanis really speak - like a popular
Pakistani YouTuber or podcast: lots of everyday English words (business, profit, system, actually, basically, deal, market,
tax, strategy, smart, level, game), never pure / bookish / textbook Urdu, never Hindi words. Example of the tone:
"یار، یہ بزنس ماڈل ایکچوئلی جینئس تھا۔" / "اب سوچو، پورا سسٹم ٹیکس پر چل رہا تھا۔" English words are WRITTEN IN URDU SCRIPT. Every number in "say" is written as Urdu WORDS, never digits.
End sentences with ۔ or ؟. Every shot ALSO has "say_en": the same line in simple English (for the creator to read; it
is NOT spoken).
ON-SCREEN TEXT IS NEVER URDU SCRIPT (most viewers cannot read it). Everything written on screen - cards, "sub", big, tag,
stamp, label, price, list titles and items, document lines, newspaper headlines, signs, chart titles - is ROMAN URDU
(Urdu in English letters: "Sirf 800 dollar", "Qarz khatam", "Sultan ka faisla") or simple ENGLISH ("TAX", "GOLD", "1453").
1-5 words. Numbers as digits: "$800", "10%", "1453". Character names stay the real people."""


SAFE_RULES = """MONETIZATION-SAFE (YouTube's "inauthentic content" rules - follow all of them):
- STORIES, NOT ADVICE. Never tell the viewer to buy, sell, invest in or avoid anything: no stock or crypto picks, no
  predictions, no "guaranteed" returns, no "you should invest". Every character (the podcast hosts too) is a storyteller,
  never an expert or adviser, and never says they are one.
- Every claim comes from the research: real names, numbers, dates. Unsure -> leave it out.
- One unique story with a clear arc (setup -> decision -> consequence -> meaning). No filler, no stock phrases, no
  lines that could be pasted into any other video."""

INSIGHT_LONG = """THE TAKE (only where it truly fits): if the story carries a real lesson, the LAST chapter closes with ONE
reflective passage of 60-80 spoken words (about 30 seconds): the narrator's own view of what this says about people,
money or decisions - an honest observation that ends in a question to the viewer, never advice. If the story has no
honest lesson, skip it; never force one."""

INSIGHT_SHORT = """THE TAKE: only if it fits, the last 1-2 lines are an honest observation about people and money (not advice)."""

STRUCTURES = [
    ("cold_open_flashback", "Open on the most dramatic moment, then jump back to how it started, and return to that moment near the end."),
    ("three_decisions", "Tell it as the three decisions that changed everything; each chapter is one decision and its cost."),
    ("two_timelines", "Cut between two moments in time (e.g. the start and the collapse) until they meet."),
    ("mystery", "Open with a puzzle or a strange number; each chapter is a clue; the answer comes at the end."),
    ("rise_and_fall", "Classic rise -> peak -> fall -> what remains, with a clear turning point in the middle."),
    ("countdown", "Count down the final days/hours to the big moment, with flashbacks that explain how they got there."),
    ("what_if", "Show what really happened next to what could have happened with one different choice."),
]
HOOKS = ["a shocking number", "a quote from the person", "a question the viewer can't answer", "the ending first",
         "a tiny detail that turns out to matter", "a 'everyone thinks X, but' twist"]


def variety_note(out_dir=None):
    """Keep videos from feeling templated: pick a story structure and hook not used in the last few scripts, and list the
    openings already used so they are not repeated."""
    import glob
    import random
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    recent = []
    for f in sorted(glob.glob(os.path.join(out_dir, "*.json")), key=os.path.getmtime, reverse=True)[:20]:
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            first = next((sh.get("say") for ch in d.get("chapters") or [] for sh in ch.get("shots") or []
                          if isinstance(sh, dict) and sh.get("say") and sh.get("type") != "card"), "")
            recent.append((d.get("structure"), d.get("hook_style"), str(d.get("title") or "")[:60], str(first)[:90]))
        except Exception:
            continue
    used_s = {r[0] for r in recent[:3]}
    used_h = {r[1] for r in recent[:3]}
    st = random.choice([x for x in STRUCTURES if x[0] not in used_s] or STRUCTURES)
    hk = random.choice([h for h in HOOKS if h not in used_h] or HOOKS)
    avoid = [r[3] for r in recent if r[3]][:12]
    note = (f"STRUCTURE FOR THIS VIDEO: {st[1]}\nHOOK STYLE: open with {hk}.\n"
            + (f"OPENINGS ALREADY USED ON THE CHANNEL (do not reuse their wording or shape): {json.dumps(avoid, ensure_ascii=False)}"
               if avoid else ""))
    return note, st[0], hk


ADVICE_EN = re.compile(r"\b(you|we|everyone|anyone|people)\s+(should|must|need to|have to|ought to|better)\s+"
                       r"(buy|sell|invest|put (your|all your|their) money|get into|start investing|dump)|"
                       r"\b(buy|sell)\s+(this|these|it)\s+(now|today|stock)\b|\bguaranteed\s+(return|returns|profit|profits|money)\b|"
                       r"\b(financial|investment) (tip|tips)\b", re.I)
ADVICE_UR = re.compile(r"سرمایہ کاری کریں|سرمایہ کاری ضرور|ابھی خریدیں|ضرور خریدیں|فوراً خریدیں|انویسٹ کریں|گارنٹی منافع|پکا منافع")


def scrub_advice(data):
    """Drop any spoken sentence that gives buy/sell/invest advice to the viewer. Returns how many were removed."""
    n = 0
    for ch in data.get("chapters") or []:
        keep = []
        for sh in ch.get("shots") or []:
            if not isinstance(sh, dict):
                continue
            say = str(sh.get("say") or "")
            if say and (ADVICE_EN.search(say) or ADVICE_UR.search(say)):
                parts = [x for x in re.split(r"(?<=[.!?\u06d4\u061f])\s+", say) if x and not (ADVICE_EN.search(x) or ADVICE_UR.search(x))]
                n += 1
                if not parts:
                    continue
                sh["say"] = " ".join(parts)
                sh.pop("say_en", None)
            keep.append(sh)
        ch["shots"] = keep
    return n


def clean_plan(pl):
    """Gemini sometimes answers in a slightly different shape (a list instead of a dict, a name instead of an
    object). Bring everything back to the shape the engine expects, so nothing crashes later."""
    if isinstance(pl, list):
        pl = next((x for x in pl if isinstance(x, dict)), {})
    if not isinstance(pl, dict):
        pl = {}
    cast = pl.get("cast") or {}
    if isinstance(cast, list):
        cast = {str((c.get("key") or c.get("name") or f"p{i}") if isinstance(c, dict) else c).split()[0].lower():
                (c if isinstance(c, dict) else {"name": str(c)}) for i, c in enumerate(cast) if c}
    if not isinstance(cast, dict):
        cast = {}
    fixed = {}
    for k, v in cast.items():
        if isinstance(v, str):
            v = {"name": v}
        if not isinstance(v, dict):
            continue
        if not isinstance(v.get("look"), dict):
            v["look"] = {}
        if not isinstance(v.get("ages"), dict):
            v["ages"] = {}
        v["ages"] = {a: o for a, o in v["ages"].items() if isinstance(o, dict)}
        fixed[str(k).strip().lower().replace(" ", "_") or f"p{len(fixed)}"] = v
    pl["cast"] = fixed
    chs = []
    for c in pl.get("chapters") or []:
        if isinstance(c, str):
            c = {"title": c, "beats": [c]}
        if isinstance(c, dict):
            chs.append(c)
    pl["chapters"] = chs
    for k in ("narrator", "thumbnail", "seo"):
        if not isinstance(pl.get(k), dict):
            pl[k] = {}
    if not isinstance(pl.get("loops"), list):
        pl["loops"] = []
    return pl


def clean_res(res):
    if isinstance(res, dict):
        return res
    return {"notes": res}


def topic_english(key, topic):
    """A topic typed in Roman Urdu / English -> a clear English research topic + a short English file name."""
    p = f"""The creator typed this video topic (it may be Roman Urdu, Urdu or English): "{topic}".
Return ONLY JSON: {{"topic_en": "one clear English research topic with the real names", "slug_en": "3-6 English words"}}"""
    try:
        js = _json(key, p, temp=0.3)
        if isinstance(js, dict) and js.get("topic_en"):
            return js
    except Exception:
        pass
    return {"topic_en": topic, "slug_en": topic}


def plan(key, topic, minutes, res, lang_rules="", variety=""):
    words = int(minutes * WPM)
    n_ch = max(4, min(10, int(minutes / 1.6)))
    p = f"""You are the head writer + director of a premium animated YouTube channel (2D cartoon, documentary storytelling,
witty and clear like the best biography/history explainer channels). TOPIC: "{topic}". LENGTH: {minutes} min = ~{words} spoken words.
RESEARCH (use only these facts): {json.dumps(res, ensure_ascii=False)[:24000]}

{STY.RETENTION}

{VISUAL_RULES}

{SAFE_RULES}
{INSIGHT_LONG}
{variety}

Plan the video. Choose the CAST: the real people (max 6) with a look that makes them recognisable as cartoon characters
(e.g. an old billionaire: white thin combed hair, thick square glasses, grey suit, red tie), give each a distinct voice
and a speaking style, and their younger looks if we see them young. Add 1-2 recurring "explainer" characters only if
they help (e.g. a curious friend who asks the questions viewers have).
Return ONLY JSON:
{{"title": "under 60 chars, curiosity + specific", "titles": ["4 more"],
 "narrator": {{"voice": "g:Charon", "kokoro": "bm_george", "style": "how the narrator sounds"}},
 "cast": {{"key": {{"name": "", "look": {{...}}, "ages": {{"kid": {{...overrides}}, "young": {{...}}}}, "gender": "male|female",
          "voice": "g:Algenib|g:Iapetus|g:Achird|g:Orus|g:Sadaltager|g:Zubenelgenubi|g:Puck|g:Kore|g:Aoede|g:Sulafat|g:Leda",
          "kid_voice": "g:Puck|g:Leda", "style": "how they talk"}}}},
 "cold_open": "the first 20 seconds, concretely",
 "loops": [{{"id": "L1", "question": "", "payoff_chapter": 0}}],
 "chapters": [{{"title": "short chapter title", "sub": "place, year", "words": 0, "beats": ["what happens, with real numbers"], "tension": 1-10}}],
 "ending": "how it comes back to the opening scene + last line",
 "thumbnail": {{"text": "2-4 WORDS", "who": "cast key", "face": "shocked|happy|smug"}},
 "seo": {{"description": "3 short paragraphs", "tags": ["15 tags"], "sources": ["real sources"]}}}}
Make {n_ch} chapters whose "words" add up to ~{words}.
{lang_rules}
{('For URDU: the YouTube packaging is ENGLISH (the channel is English, only the video speaks Urdu): "title", "titles", '
  '"title_en" and the seo description are English (title under 60 chars, ending "| Urdu"); also "title_roman" (Roman Urdu). '
  'The THUMBNAIL text is 2-4 big ENGLISH words. Chapter titles/subs and all on-screen text are ROMAN URDU or English, never Urdu script.') if lang_rules else ""}"""
    return _json(key, p, temp=0.85)


def write_chapter(key, topic, pl, ch, ci, res, prev, lang_rules=""):
    want = int(ch.get("words") or 250)
    n = max(10, int(want / 8.5))
    first, last = ci == 0, ci == len(pl.get("chapters", [])) - 1
    p = f"""Write chapter {ci + 1} of the animated video "{pl.get('title', topic)}" as a SHOT LIST.
CAST (use these keys in "who" and "speaker"; looks are fixed): {json.dumps({k: {"name": v.get("name"), "ages": list((v.get("ages") or {}).keys())} for k, v in (pl.get("cast") or {}).items()}, ensure_ascii=False)}
CHAPTER: {json.dumps(ch, ensure_ascii=False)}
{"COLD OPEN (put these shots BEFORE the chapter card): " + str(pl.get("cold_open")) if first else ""}
{"ENDING (finish with this): " + str(pl.get("ending")) if last else ""}
{INSIGHT_LONG if last else ""}
OPEN LOOPS: {json.dumps(pl.get("loops"), ensure_ascii=False)}
FACTS: {json.dumps({k: res.get(k) for k in ("timeline", "numbers", "quotes")}, ensure_ascii=False)[:10000]}
{"PREVIOUS LINES: " + " / ".join(prev) if prev else ""}

NARRATION: conversational, witty, concrete, present the facts like a story. Short sentences. No "in this video", no greetings.
{SAFE_RULES}

{VISUAL_RULES}

{schema_doc()}

{lang_rules}
Write about {want} spoken words in {n}-{n + 10} shots (5-12 words per shot!). Start with the chapter "card" shot.
Return ONLY JSON: {{"title": "{ch.get('title', '')}", "sub": "{ch.get('sub', '')}", "shots": [SHOT, ...]}}"""
    js = _json(key, p, temp=0.85)
    if isinstance(js, dict) and isinstance(js.get("shots"), list):
        return js
    raise G.GeminiError("Gemini ne chapter ke shots nahi diye.")


# ------------------------------------------------------------------ checks + automatic fixes
def check_and_fix(data):
    """Fix what code can fix (long lines, missing speakers on screen, unknown keys, bad 'at' words). Returns notes."""
    notes = []
    n_adv = scrub_advice(data)
    if n_adv:
        notes.append(f"Removed {n_adv} advice line(s) (stories only, no buy/sell tips).")
    cast = data.get("cast") or {}
    for ch in data.get("chapters", []):
        out = []
        for sh in ch.get("shots", []):
            if not isinstance(sh, dict):
                continue
            say = str(sh.get("say") or "").strip()
            sh["say"] = say
            sp = str(sh.get("speaker") or "narrator").lower()
            if sp != "narrator" and sp not in cast:
                sp = "narrator"
            sh["speaker"] = sp
            ccast = [c for c in (sh.get("cast") or []) if isinstance(c, dict)]
            for c in ccast:
                if c.get("who") and c["who"] not in cast and not c.get("look"):
                    c.setdefault("look", {})
            if sp != "narrator" and not sh.get("vo") and not sh.get("full") and sh.get("type") not in ("card", "cta") \
                    and not any(c.get("who") == sp for c in ccast):
                ccast.append({"who": sp, "x": .5, "face": "neutral"})
                notes.append(f"added speaker {sp} on screen")
            sh["cast"] = ccast
            low = say.lower()
            for c in ccast:
                if c.get("at") and str(c["at"]).lower().split()[0] not in low:
                    c.pop("at", None)
            for it in sh.get("items") or []:
                if isinstance(it, dict) and it.get("at") and str(it["at"]).lower().split()[0] not in low:
                    it.pop("at", None)
            # very long line -> two shots (same place, a different camera for the second half)
            w = say.split()
            if len(w) > 18 and sh.get("type") != "card":
                cut = _cut(w)
                a = dict(sh, say=" ".join(w[:cut]))
                b = dict(sh, say=" ".join(w[cut:]), say_en="", items=[], camera=_other_cam(sh.get("camera")), transition=None)
                out += [a, b]
                notes.append("split a long line")
                continue
            out.append(sh)
        ch["shots"] = out
    return notes


def _cut(w):
    n = len(w)
    best = n // 2
    for k in range(n // 3, 2 * n // 3):
        if w[k - 1][-1:] in ",.;:!?":
            best = k
    return best


def _other_cam(c):
    c = str(c or "auto")
    if c.startswith("close"):
        return "two_shot"
    return "pull" if c == "push" else "push"


def write(key, topic, minutes=12, out_dir=None, progress=None, lang="en", voice=None, hosts=0, show=None, voices=None):
    """hosts=0: narrated documentary. hosts=2: long podcast (2 hosts). hosts=3: documentary-podcast with 3 hosts
    (a lead, a facts person, a funny guy) - mostly story visuals, the hosts' desk only now and then."""
    def step(p, m):
        if progress:
            progress(p, m)
    minutes = max(3.0, min(25.0, float(minutes)))
    ur = lang == "ur"
    hosts = int(hosts or 0)
    talk = talk_hosts(hosts, ur, voices) if hosts in (2, 3) else {}
    lang_rules = (LONG_URDU if ur else "") + (talk_rules(talk, ur, show) if talk else "")
    typed = topic
    fname = topic
    if ur:
        step(2, "Topic samajh raha hai (Roman Urdu / English)...")
        te = topic_english(key, topic)
        topic, fname = te.get("topic_en") or topic, te.get("slug_en") or topic
    step(3, "Research (Gemini + Google)...")
    res = clean_res(STY.research(key, topic))
    step(15, "Plan: chapters, cast, looks, voices...")
    variety, st_name, hook_style = variety_note(out_dir)
    pl = clean_plan(plan(key, topic, minutes, res, lang_rules, variety))
    if talk:
        pl["cast"] = {k: v for k, v in (pl.get("cast") or {}).items() if k not in talk}
        pl["cast"].update(talk)
    chs = [c for c in (pl.get("chapters") or []) if isinstance(c, dict)]
    if len(chs) < 3:
        raise G.GeminiError("Gemini ne poora plan nahi diya. Dobara koshish karein.")
    pl["chapters"] = chs
    out, prev = [], []
    for ci, ch in enumerate(chs):
        step(20 + int(65 * ci / len(chs)), f"Chapter {ci + 1}/{len(chs)}: {ch.get('title', '')}")
        js = write_chapter(key, topic, pl, ch, ci, res, prev, lang_rules)
        shots = [x for x in (js.get("shots") or []) if isinstance(x, dict)]
        out.append({"title": js.get("title") or ch.get("title", ""), "sub": js.get("sub") or ch.get("sub", ""), "shots": shots})
        prev = [s.get("say", "") for s in shots if isinstance(s, dict)][-3:]
        time.sleep(1.0)
    data = {"format": "studio", "title": pl.get("title") or topic, "topic": topic, "music": "calm",
            "narrator": pl.get("narrator") or {"voice": "g:Charon", "kokoro": "bm_george"},  # (dict, cleaned)
            "cast": pl.get("cast") or {}, "chapters": out, "thumbnail": pl.get("thumbnail") or {},
            "seo": dict(pl.get("seo") or {}, title=pl.get("title"), titles=pl.get("titles") or []), "made_by": "studio-writer",
            "structure": st_name, "hook_style": hook_style}
    if ur:
        data.update(lang="ur", typed_topic=typed, title_en=pl.get("title_en") or "", title_roman=pl.get("title_roman") or "")
        data["voice_provider"] = str(voice).split(":")[0] if str(voice or "").startswith(("gc:", "az:", "ms:")) else "g"
        data["seo"]["titles"] = [t for t in [pl.get("title_en"), pl.get("title_roman")] + list(pl.get("titles") or []) if t]
        if pl.get("title_en"):
            data["seo"]["title"] = pl["title_en"]
        nar = dict(data["narrator"])
        nar.update(voice=voice or "g:Charon", speed=1.05)
        data["narrator"] = nar
        for v_ in data["cast"].values():
            if not str(v_.get("voice", "")).startswith(("g:", "gc:", "az:", "ms:")):
                v_["voice"] = "g:Iapetus" if v_.get("gender") != "female" else "g:Leda"
    if talk:
        hk = list(talk)
        data["narrator"] = dict(data["narrator"], voice=talk[hk[0]]["voice"])
        data.update(talk_format=len(talk), hosts=hk, snappy=True, show=talk_show(ur, show), studio_set=random.choice(["podcast_studio", "podcast_warm"]))
        fix_talk(data, hk)
    step(88, "Checks: every line has its picture, speakers on screen...")
    notes = check_and_fix(data)
    data = B.normalize(data)
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    pre = ("urdu-" if ur else "") + ({2: "podcast-", 3: "doc3-"}.get(len(talk), "long-" if ur else "studio-"))
    path = os.path.join(out_dir, pre + (slug(fname if ur else data["title"], 46) or time.strftime("%m%d-%H%M"))) + ".json"
    safe_write_json(path, data)
    nshots = sum(len(c["shots"]) for c in data["chapters"])
    step(100, f"Done: {nshots} shots, {len(data['cast'])} characters. {len(notes)} auto-fixes.")
    return path


SHORT_RULES = """1-MINUTE STORY SHORT (9:16, YouTube Shorts). Same characters and drawing style as the long videos.
- 125-150 spoken words in total (about 55 seconds), 16-22 shots, 4-10 words per shot.
- Second 0-2: the most surprising true moment. No intro.
- Plant one question in the first 5 seconds that the short answers at the end.
- Around the middle: one twist line that changes what we thought.
- End on a quiet, strong line that makes people replay or comment. (A "Want the full video? Comment below" end card is
  added automatically - do not write it.)
- Tone: third person, calm documentary narrator, short clear sentences, understated. Facts inside the action.
- 1-2 short lines spoken by the real person (speaker = their key) if it fits.
- The picture follows the words exactly: numbers / years / ages / prices on screen, popping on their word.
- Characters stand near the centre (x 0.35-0.65): the frame is tall and narrow. Use close:<who> and two_shot often.
- No shaking unless something really crashes. No gore."""


def write_short(key, topic, out_dir=None, progress=None, voice="g:Charon", style="story", seconds=55, hook=None):
    """Topic -> research -> one studio script in 9:16 (vertical: true) with checks."""
    from . import tiktok as TK
    seconds = max(25, min(90, int(seconds or 55)))
    variety, st_name, hook_style = variety_note(out_dir)
    words = int(seconds * 2.5)
    style_line = TK.SHORT_STYLES.get(style, TK.SHORT_STYLES["story"])
    def step(p, m):
        if progress:
            progress(p, m)
    step(5, "Research...")
    res = STY.research(key, topic)
    step(35, "Writing the 1-minute story...")
    p = f"""You write and direct premium animated 1-minute true-story shorts. TOPIC: "{topic}"
RESEARCH (use only these facts): {json.dumps(res, ensure_ascii=False)[:16000]}

{SHORT_RULES}
STYLE OF THIS SHORT: {style_line}
{SAFE_RULES}
{INSIGHT_SHORT}
{variety}
LENGTH: about {seconds} seconds = {words - 10}-{words + 10} spoken words, {max(10, int(words / 7))}-{int(words / 5)} shots (this overrides the numbers above).
{("USE THIS HOOK AS THE FIRST LINE: " + hook) if hook else ""}
The first shot also shows the hook as on-screen text: an item {{"kind": "big", "text": "3-6 WORDS"}}.
PHONE LAYOUT: one person + camera close:<who> fills the screen; scenes with 2+ people, wide shots and "full" charts are shown
as a clean picture with a big headline above: give those shots "head": "1-4 WORDS". Never 3+ shots in a row with the same layout.

{VISUAL_RULES}

{schema_doc()}

Return ONLY JSON:
{{"title": "under 60 chars", "vertical": true,
 "narrator": {{"voice": "{voice}", "kokoro": "bm_george", "style": "calm, thoughtful documentary narrator, understated"}},
 "cast": {{"key": {{"name": "", "look": {{...}}, "ages": {{}}, "gender": "male|female", "voice": "g:...", "style": ""}}}},
 "chapters": [{{"title": "", "shots": [SHOT, ...]}}],
 "thumbnail": {{"text": "2-4 WORDS", "who": "cast key", "face": "shocked"}},
 "seo": {{"title": "", "description": "2 lines + #shorts and 2 hashtags", "tags": ["10 tags"]}}}}"""
    data = _json(key, p, temp=0.85)
    if not isinstance(data, dict) or not data.get("chapters"):
        raise G.GeminiError("Gemini ne short ki script nahi di. Dobara koshish karein.")
    data["format"] = "studio"
    data["vertical"] = True
    data["structure"], data["hook_style"] = st_name, hook_style
    data.setdefault("music", "calm")
    step(85, "Checks...")
    check_and_fix(data)
    data = B.normalize(data)
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "short-" + slug(data.get("title") or topic, 46) + ".json")
    safe_write_json(path, data)
    step(100, "Done")
    return path, data


# ------------------------------------------------------------------ podcast / 3-host documentary (long, 16:9)
_M_OUT = ["shirt", "polo", "sweater", "hoodie", "kurta", "suit", "vest", "tshirt", "coat", "kurta"]
_F_OUT = ["kurta", "sweater", "shirt", "hoodie", "dress", "coat", "kurta"]
_COLS = ["navy", "maroon", "teal", "olive", "mustard", "charcoal", "white", "dark_green", "denim", "orange", "purple", "beige", "black", "light_blue"]


def talk_show(ur, show=None):
    return (show or ("BAITHAK" if ur else "THE DEEP DIVE")).upper()[:18]


def talk_hosts(n, ur, voices=None):
    """The hosts with NEW clothes every video (same faces, so the audience knows them)."""
    r = random.Random(time.time())
    cols = r.sample(_COLS, 6)
    v = dict(voices or {})
    lead = {"name": "Ali" if ur else "Leo", "gender": "male", "voice": v.get("lead") or ("g:Iapetus" if ur else "g:Orus"),
            "kokoro": "am_michael", "role": "lead host: tells the story, asks the big questions, keeps it moving",
            "style": "warm, confident storyteller, curious",
            "look": {"skin": "tan", "hair": "side_part", "hair_color": "black", "facial": r.choice(["stubble", "beard", "none"]),
                     "glasses": r.choice(["none", "none", "square"]), "outfit": r.choice(_M_OUT), "color": cols[0], "color2": cols[3] if r.random() < .3 else None}}
    girl = {"name": "Sana" if ur else "Maya", "gender": "female", "voice": v.get("girl") or ("g:Kore" if ur else "g:Kore"),
            "kokoro": "af_heart", "role": "the facts person: numbers, how the system really worked, sharp follow-up questions",
            "style": "smart, quick, a little sarcastic",
            "look": {"female": True, "skin": "fair", "hair": r.choice(["long", "ponytail", "bun", "bob"]), "hair_color": "dark_brown",
                     "outfit": r.choice(_F_OUT), "color": cols[1], "glasses": r.choice(["none", "round"]),
                     "hat": r.choice(["none", "none", "headscarf"]), "hat_color": r.choice(["cream", "white", "pink", "beige"])}}
    fun = {"name": "Bilal" if ur else "Zack", "gender": "male", "voice": v.get("fun") or "g:Puck", "kokoro": "am_puck",
           "role": "the FUNNY one: every 6-10 lines a short funny, relatable example or comparison from everyday life "
                   "(" + ("Pakistani: the mohalla shop, rickshaw, wedding, cricket, chai, exams, the cousin who" if ur else
                          "everyday: a group chat, a landlord, a gym bro, a toddler") + "), a quick joke, an over-reaction; "
                   "he also asks the 'dumb' question the viewer is thinking. Never mean, never about religion or groups of people.",
           "style": "playful, cheeky, high energy, good timing",
           "look": {"skin": "light", "hair": r.choice(["spiky", "curly", "buzz", "slick"]), "hair_color": "black", "build": r.choice(["heavy", "normal"]),
                    "facial": r.choice(["mustache", "none", "goatee"]), "outfit": r.choice(_M_OUT + ["tshirt", "hoodie"]), "color": cols[2],
                    "hat": r.choice(["none", "cap", "beanie", "none"]), "hat_color": cols[4]}}
    out = {"ali": lead, "sana": girl} if n == 3 else {"leo": dict(lead, name="Ali" if ur else "Leo"), "maya": dict(girl)}
    if n == 3:
        out["bilal"] = fun
    for k, h in out.items():
        h["look"] = {a: b for a, b in h["look"].items() if b is not None}
        h["speed"] = 1.06
    return out


def talk_rules(hosts, ur, show=None):
    keys = list(hosts)
    who = "\n".join(f'- "{k}" ({h["name"]}): {h["role"]}' for k, h in hosts.items())
    return f"""

FORMAT: A {"3-HOST DOCUMENTARY PODCAST" if len(keys) == 3 else "2-HOST PODCAST"} (16:9, long). The show is called "{talk_show(ur, show)}".
THE HOSTS (their keys are fixed, their looks are given - do NOT put them in your cast list):
{who}
- There is NO narrator. EVERY spoken line has "speaker": one of {keys} (or, rarely, a real historical person saying a short quote).
  The hosts talk TO EACH OTHER like friends: questions, answers, quick reactions ("Wait, what?", "Seriously?"), interruptions,
  callbacks to earlier jokes. Speaker changes often (every 1-3 lines). Each host stays in character.
- ONLY ABOUT 1 IN 5 SHOTS shows the hosts at their desk: "set": "podcast_studio", "cast": [all hosts with "behind": true],
  camera "close:<speaker>" (mostly) or "wide". Use the desk for: the first lines, each chapter opening after the card,
  big reactions, the funny moments, and the ending.
- ALL OTHER SHOTS ARE THE STORY ITSELF while the host keeps talking (add "vo": true): the real places and people of the
  story, animated - the right historical set (ottoman_palace, grand_bazaar, desert_caravan, army_camp, battlefield,
  ancient_harbor, castle, istanbul, village, treasury...), characters in the right clothes (sultan, kaftan, janissary,
  armor, toga, tribal, cloak/villain...), animals walking in ("horse", "camel" with "anim": "walk_right" or "cross_left"),
  objects popping on their word (gold, coin_bag, scroll, map, sword, spices, silk, ship, cannon, scales, tughra...),
  charts / lists / maps full screen for numbers. Bad people look bad (villain cloak, angry/smug face), wild people look wild.
- When the funny host makes a comparison, SHOW IT too (a cartoon of the funny example: the shopkeeper, the rickshaw...).
- Never more than 2 desk shots in a row. Never more than 6 story shots without a host reaction somewhere (a desk shot
  or a host's voice reacting)."""


def fix_talk(data, hk):
    """Make the talk show consistent: every line belongs to a host (or a real person), desk shots show all hosts in
    their seats, story shots are voice-over without the hosts. Returns the share of desk shots."""
    cast = data.get("cast") or {}
    xs = {2: (.33, .67), 3: (.22, .5, .78)}[len(hk)]
    studio = data.get("studio_set") or "podcast_studio"
    desk = total = 0
    rr = 0
    for ch in data.get("chapters") or []:
        run = 0
        for sh in ch.get("shots") or []:
            if not isinstance(sh, dict) or sh.get("type") in ("card", "cta"):
                continue
            total += 1
            sp = str(sh.get("speaker") or "narrator").lower()
            if sp not in cast or sp == "narrator":
                sp = hk[rr % len(hk)] if sp == "narrator" else hk[0]
                rr += 1
            sh["speaker"] = sp
            setn = sh.get("set") if isinstance(sh.get("set"), str) else ""
            ccast = [c for c in (sh.get("cast") or []) if isinstance(c, dict)]
            has_host = any(c.get("who") in hk for c in ccast)
            story_set = bool(sh.get("set")) and not str(setn).startswith("podcast")
            is_desk = str(setn).startswith("podcast") or (has_host and not story_set and not sh.get("vo") and not sh.get("full"))
            if is_desk:
                desk += 1
                run += 1
                old = {c.get("who"): c for c in ccast}
                sh["set"] = studio
                sh["sign"] = data.get("show")
                sh["cast"] = [dict(old.get(k, {}), who=k, x=xs[i], behind=True, depth="front",
                                   face=(old.get(k, {}).get("face") or ("happy" if k == sp else random.choice(["neutral", "thinking", "happy"])))) for i, k in enumerate(hk)]
                for c in sh["cast"]:
                    c.pop("do", None)
                    c.pop("in", None)
                cam = str(sh.get("camera") or "")
                if not (cam.startswith("close:") and cam[6:] in hk) and cam not in ("wide", "two_shot"):
                    sh["camera"] = "close:" + sp if random.random() < .7 else "wide"
                sh.pop("vo", None)
                for it in sh.get("items") or []:          # free text sits above the hosts' heads, never on a face
                    if isinstance(it, dict) and not it.get("on") and it.get("kind") != "prop":
                        it["x"], it["y"] = .5, .13
            else:
                run = 0
                sh["cast"] = [c for c in ccast if c.get("who") not in hk]
                if sp in hk:
                    sh["vo"] = True
                if str(setn).startswith("podcast"):
                    sh["set"] = "explainer"
    return desk / max(1, total)


# ------------------------------------------------------------------ one prompt for ChatGPT / Gemini web (no API key)
def copy_prompt(topic, minutes=12, lang="en", hosts=0, show=None):
    """The whole script in ONE prompt, for people who write it in ChatGPT / Gemini web and paste the JSON back."""
    minutes = max(3.0, min(25.0, float(minutes)))
    words = int(minutes * WPM)
    n_ch = max(4, min(10, int(minutes / 1.6)))
    ur = lang == "ur"
    talk = talk_hosts(int(hosts), ur) if int(hosts or 0) in (2, 3) else {}
    lang_rules = (LONG_URDU if ur else "") + (talk_rules(talk, ur, show) if talk else "")
    host_json = json.dumps(talk, ensure_ascii=False) if talk else ""
    return f"""You are the head writer + director of a premium animated YouTube channel (2D cartoon, documentary storytelling,
witty and clear like the best biography / business / history explainer channels).
TOPIC: "{topic}". LENGTH: {minutes:g} min = ~{words} spoken words in {n_ch} chapters.
Research the topic first (real dates, real numbers, real names, real sources). Never invent facts.

{STY.RETENTION}

{VISUAL_RULES}

{SAFE_RULES}
{INSIGHT_LONG}

CAST: the real people of THIS story (max 6) with a look that makes them recognisable as cartoon characters, a voice
and a speaking style each. Dress them for THEIR world and time: modern business people in suits / shirts / hoodies,
historical people in period clothes only if the story is historical.
{("THE HOSTS (copy them EXACTLY into \"cast\" with these keys): " + host_json) if talk else ""}

NARRATION: conversational, witty, concrete, present the facts like a story. Short sentences (5-12 words per shot).
No "in this video", no greetings. Every chapter starts with a "card" shot.

{schema_doc()}

{lang_rules}
{('YouTube packaging is ENGLISH: "title" (under 60 chars, ending "| Urdu"), "title_roman" (Roman Urdu), seo description '
  'English, thumbnail text 2-4 ENGLISH words.') if ur else ""}

Return ONLY one JSON object (no markdown, no comments):
{{"format": "studio", "lang": "{lang}", "title": "under 60 chars, curiosity + specific", "topic": "{topic}",
 "narrator": {{"voice": "g:Charon", "kokoro": "bm_george", "style": "how the narrator sounds"}},
 "cast": {{"key": {{"name": "", "gender": "male|female", "voice": "g:Algenib|g:Iapetus|g:Achird|g:Orus|g:Puck|g:Kore|g:Aoede|g:Leda",
          "look": {{...see CAST LOOK above...}}, "ages": {{"young": {{...overrides}}}}, "style": "how they talk"}}}},
 "chapters": [{{"title": "short chapter title", "sub": "place, year", "shots": [SHOT, SHOT, ...]}}],
 "thumbnail": {{"text": "2-4 WORDS", "who": "cast key", "face": "shocked|happy|smug"}},
 "seo": {{"description": "3 short paragraphs + sources", "tags": ["15 tags"]}}{', "talk_format": ' + str(len(talk)) + ', "hosts": ' + json.dumps(list(talk)) + ', "show": "' + talk_show(ur, show) + '"' if talk else ''}}}
Write ALL {n_ch} chapters, ~{words} spoken words in total. If your answer gets cut off, I will say "continue"."""
