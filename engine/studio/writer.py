"""Studio writer: topic -> research -> plan (chapters, cast with looks + voices, retention) -> every chapter as
a shot list where EVERY spoken line has its own picture (a new shot every 2-3 seconds) -> automatic checks + fixes."""
import json, os, re, time
from .. import gemini as G
from .. import script as SC
from .. import draw as D
from .. import story as STY
from ..pipeline import safe_write_json, slug
from . import sets as ST
from . import props as P
from . import build as B

WPM = 150


def schema_doc():
    sets = ", ".join(sorted(ST.PRESETS))
    poses = ", ".join(sorted(D.POSES))
    faces = ", ".join(D.FACES)
    props = ", ".join(sorted(set(P.PROPS)))[:1600]
    return f"""SHOT JSON (one shot = one picture for ONE short spoken line, 5-12 words, about 2-3 seconds):
{{"say": "the spoken line", "speaker": "narrator" or a cast key (then that character SAYS the line in their own voice),
 "set": SET or {{"kind":"interior","wall":"wood|plain|stripes|panel|brick|tiles|wallpaper|curtain","wall_color":"#hex","floor":"wood|checker|tile|carpet|concrete",
          "window":"day|night|dusk|none","decor":["clock","frame","sign:TEXT","chalkboard:LINE1|LINE2","shelves:candy|jars|books","poster:TEXT","bookshelf","calendar:1956","ticker:TEXT","menu","flag","chart"],
          "furniture":"desk|counter|glass_counter|table|couch|bench|podium|chairs|bed|podcast_desk|none"}}
        or {{"kind":"exterior","sky":"day|dusk|night|overcast|snow","far":"city|hills|trees|sea|none","buildings":["house","shop:TEXT","store:TEXT","tower","factory:TEXT","bank:TEXT","school:TEXT","fastfood:TEXT","warehouse","barn","church"],
          "ground":"road|grass|snow|sand|plaza|dirt|rails","near":["lamp","tree","bush","fence","car","hydrant"]}},
 "sign": "TEXT on the main sign of the set (shop name, bank name...)", "time": "day|night|dusk",
 "cast": [{{"who": cast key, "age": "kid|teen|adult|old", "x": 0.1-0.9, "pose": POSE, "face": FACE, "hold": "object",
           "do": "enter_left|enter_right|exit_left|exit_right|walk_to:0.7|jump|sit|turn|tremble|duck|fall", "at": "word from say",
           "react": FACE, "react_pose": POSE, "behind": true (stands behind the counter/desk), "depth": "back", "in": "car|taxi|truck|bus"}}],
 "items": [{{"kind": "prop", "name": "object noun", "x": 0-1, "y": 0-1, "size": 0.08-0.3, "at": "word", "anim": "pop|fall|slide_left|slide_right|grow"}},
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
POSES: {poses}
FACES: {faces}
DRAWN OBJECTS (best quality; any other simple noun also works, it gets drawn automatically): {props}
CAST LOOK: {{"female": bool, "age": "kid|teen|adult|old", "skin": "light|fair|tan|olive|brown|dark", "hair": "short|side_part|thin_combed|bald|balding|buzz|curly|afro|long|bob|ponytail|bun|spiky|slick",
  "hair_color": "brown|dark_brown|black|blonde|red|grey|white|silver|auburn", "glasses": "none|round|square|thick", "facial": "none|mustache|beard|goatee|stubble",
  "build": "slim|normal|heavy", "outfit": "suit|shirt|polo|uniform|sweater|tshirt|dress|coat|apron|overalls|robe|hoodie|vest", "color": "navy|grey|charcoal|black|brown|tan|beige|cream|white|red|maroon|green|dark_green|olive|yellow|mustard|orange|pink|purple|teal|khaki|denim|blue|light_blue",
  "color2": second colour (trousers / tie), "tie": colour, "hat": "none|cap|fedora|hardhat|police|chef|crown|beanie|cowboy|top_hat|turban|helmet|headscarf|beret|headphones", "hat_color": colour, "badge": bool}}"""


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


LONG_URDU = """LANGUAGE: URDU (long video for a Pakistani audience). Every spoken "say" line is in URDU SCRIPT (اردو): natural,
everyday Pakistani Urdu like a good Urdu storyteller on YouTube (not bookish, not Hindi). Common English words are fine but
WRITE THEM IN URDU SCRIPT (اسٹاک، کمپنی، بزنس). Every number in "say" is written as Urdu WORDS, never digits.
End sentences with ۔ or ؟. Every shot ALSO has "say_en": the same line in simple English (for the creator to read; it
is NOT spoken). On-screen text (cards, big, tag, stamp, label, list items, document lines, headlines) is Urdu script,
1-5 words; years on screen may be digits (1976); money as "800 ڈالر" (never "$800"); percent as "10 فیصد", never "%".
Character names stay the real people."""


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
  'The THUMBNAIL text is 2-4 big ENGLISH words. Chapter cards and on-screen text inside the video stay Urdu.') if lang_rules else ""}"""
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


def write(key, topic, minutes=12, out_dir=None, progress=None, lang="en", voice=None):
    def step(p, m):
        if progress:
            progress(p, m)
    minutes = max(3.0, min(25.0, float(minutes)))
    ur = lang == "ur"
    lang_rules = LONG_URDU if ur else ""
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
        data["voice_provider"] = str(voice).split(":")[0] if str(voice or "").startswith(("gc:", "az:")) else "g"
        data["seo"]["titles"] = [t for t in [pl.get("title_en"), pl.get("title_roman")] + list(pl.get("titles") or []) if t]
        if pl.get("title_en"):
            data["seo"]["title"] = pl["title_en"]
        nar = dict(data["narrator"])
        nar.update(voice=voice or "g:Charon", speed=1.05)
        data["narrator"] = nar
        for v_ in data["cast"].values():
            if not str(v_.get("voice", "")).startswith("g:"):
                v_["voice"] = "g:Iapetus" if v_.get("gender") != "female" else "g:Leda"
    step(88, "Checks: every line has its picture, speakers on screen...")
    notes = check_and_fix(data)
    data = B.normalize(data)
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, ("urdu-long-" + (slug(fname, 46) or time.strftime("%m%d-%H%M"))) if ur
                        else "studio-" + slug(data["title"], 46)) + ".json"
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
