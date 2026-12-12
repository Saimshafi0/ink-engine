"""TikTok writer: finance stories of real people (multi-part), a 2-host cartoon podcast, and 60-second explainers.
Same Studio drawing engine, 9:16, safe zones for the TikTok buttons, and NO platform words anywhere (the same file
can go on TikTok and YouTube Shorts)."""
import json, os, re, time
from .. import gemini as G
from .. import story as STY
from ..pipeline import safe_write_json, slug
from . import writer as W
from . import build as B

FORMATS = ("story", "podcast", "explainer")

# the channel's two recurring podcast hosts (same faces in every episode = people recognise the show)
HOSTS = {
    "maya": {"name": "Maya", "gender": "female", "voice": "g:Kore", "kokoro": "af_heart", "speed": 1.12,
             "style": "sharp, curious, a little sarcastic; asks what the viewer is thinking",
             "look": {"female": True, "skin": "tan", "hair": "ponytail", "hair_color": "dark_brown", "outfit": "hoodie",
                      "color": "teal", "hat": "headphones", "hat_color": "#2d2d33"}},
    "leo": {"name": "Leo", "gender": "male", "voice": "g:Puck", "kokoro": "am_puck", "speed": 1.12,
            "style": "upbeat money nerd who tells the story with energy and real numbers",
            "look": {"skin": "light", "hair": "curly", "hair_color": "brown", "glasses": "round", "facial": "beard",
                     "outfit": "shirt", "color": "orange", "hat": "headphones", "hat_color": "#2d2d33"}},
}

BANNED = re.compile(r"\b(tik ?tok|youtube|you tube|subscribe|subscribed|subscribers?|follow(ing)? (me|us|for)|like and|"
                    r"smash (that|the)|hit the (like|bell)|notification|link in (the )?bio|my channel|this channel|our channel|"
                    r"reels?|instagram|shorts)\b|ٹک ٹاک|ٹِک ٹاک|یوٹیوب|یو ٹیوب|سبسکرائب|سبسکرایب|فالو کر|چینل|لائک کر", re.I)

URDU_RULES = """LANGUAGE: URDU. Every spoken "say" line is written in URDU SCRIPT (اردو) (the voice engine needs it), but the
language is the casual Urdu-English mix young Pakistanis speak: lots of everyday English words (business, profit, deal,
actually, basically, smart, level), never pure / bookish Urdu, never Hindi words. English words are WRITTEN IN URDU SCRIPT
(اسٹاک، کمپنی، ڈالر، بزنس، ایکچوئلی). Write every number in "say" as Urdu WORDS (آٹھ سو ڈالر، انیس سو چھہتر), never digits.
End sentences with ۔ or ؟. Lines stay short: 4-10 words.
ON-SCREEN TEXT IS NEVER URDU SCRIPT (most viewers cannot read it). "big", "head", "tag", "stamp", "label", "price",
list items, document lines, newspaper headline, signs: ROMAN URDU (Urdu in English letters: "Sirf 800 dollar",
"Apple ka 10%", "Bari ghalti") or simple ENGLISH. 1-4 words. Numbers as digits ("$800", "10%", "1976").
Names of people stay the same people.
Podcast hosts in Urdu are Ali (key "leo") and Sana (key "maya") - keep those keys.
The caption and hook_text in "tiktok" are ROMAN URDU (English letters), hashtags in English."""

COMMON = """TIKTOK RULES (finance niche, 9:16, cartoon):
- Second 0-1.5: the hook. One shocking, specific, TRUE line with a number or a twist ("He bought it for $5. It became $50 billion.").
  The first shot also shows the hook as on-screen text: an item {"kind": "big", "text": "3-6 WORDS"}.
- No intro, no greeting, no "in this video", no "let me tell you". Start inside the action.
- Every 2-3 seconds something new on screen (new shot, a number popping, a reaction, a chart).
- Short spoken lines: 4-9 words per shot. Simple English a 14-year-old understands. Money numbers always on screen.
- PHONE LAYOUT (the engine builds it from your shots):
  * a shot with ONE person and camera close:<who>  -> that person fills the phone screen.
  * a podcast desk shot with camera "two_shot"      -> split screen, both hosts stacked (use it for quick back-and-forth).
  * any scene with 2+ people, a wide camera, or a "full" chart/document -> a clean picture in the middle with a big
    headline above it: give these shots "head": "1-4 WORDS" (e.g. "2008 CRASH", "THE BET", "$2.2M CHECK").
  Mix the three: never more than 3 shots in a row with the same layout.
- An open question in the first 5 seconds that is only answered near the end.
- Around 60% one twist line.
- Never say or show: TikTok, YouTube, subscribe, follow, like, channel, link in bio, "part of a series on..." -
  the same video is posted on several apps. (An end card asking for a comment is added automatically - do not write it.)
- Characters stand near the centre (x 0.35-0.65). Nothing important in the bottom 25% or at the far right
  (app buttons cover it). Use close:<who> a lot - faces sell emotion.
- Facts only from the research. If unsure, leave it out.
- STORIES, NOT ADVICE (YouTube does not pay for "AI podcast hosts giving financial tips"): nobody - narrator, hosts,
  characters - ever tells the viewer to buy, sell, invest in or avoid anything; no picks, no predictions, no
  "guaranteed" returns. The hosts are cartoon storytellers reacting to a true story, never experts or advisers.
- THE TAKE: only if it fits, the last 1-2 lines are an honest observation about people and money (not advice)."""

FMT_RULES = {
    "story": """FORMAT: TRUE MONEY STORY of real people (biography moment, rise and fall, a big bet, a scam, a mistake).
- Third-person narrator (calm, gripping) + 2-4 short lines spoken by the real people (speaker = their key).
- Show places, years, ages, prices, cheques, newspapers, charts exactly when they are said.
- It must feel like a mini movie: setting -> want -> problem -> decision -> result -> what it means.""",
    "podcast": """FORMAT: CARTOON PODCAST CLIP. Two hosts at a podcast desk: "leo" (tells the story / explains) and "maya" (reacts,
asks the viewer's questions, makes the joke). NO narrator lines - every line is spoken by "leo" or "maya".
- Every talking shot: "set": "podcast_studio", "sign": SHOW NAME, cast: [{"who": "maya", "x": 0.33}, {"who": "leo", "x": 0.67}]
  (both always in the cast), camera close:<speaker> most of the time, sometimes close:<listener> for a reaction
  (react face on a word), and "two_shot" for fast banter.
- Listeners REACT (react + at on a word: shocked, laughing, skeptical...).
- Every 3-4 lines a CUTAWAY while the host keeps talking: "vo": true, "full": a chart / list / document / newspaper / check,
  OR a story scene in another set with the real people acting (the host's voice continues over it).
- It sounds like a real conversation: interruptions, "wait, what?", "no way", a callback joke. Never scripted-sounding.
- Last line: a punchline or a question to the viewer.""",
    "explainer": """FORMAT: 60-SECOND MONEY EXPLAINER. One concept (compound interest, inflation, how a short squeeze works...)
explained with ONE concrete real example and real numbers.
- Narrator explains, OR the host "leo" explains on the "explainer" set while pointing at full-screen charts / lists.
- Structure: shocking fact -> the simple idea in one sentence -> the real example step by step with numbers on screen ->
  the "so what" for a normal person -> one line that makes people rewatch or comment.
- Lots of full charts, lists, prices and labels; a picture for every number.""",
}


def _scrub(data):  # noqa: C901
    """Drop any line that names a platform / asks to follow or subscribe. Returns how many were removed."""
    n = 0
    for ch in data.get("chapters") or []:
        keep = []
        for sh in ch.get("shots") or []:
            say = str(sh.get("say") or "")
            if BANNED.search(say):
                parts = [x for x in re.split(r"(?<=[.!?\u06d4\u061f])\s+", say) if x and not BANNED.search(x)]
                n += 1
                if not parts:
                    continue
                sh["say"] = " ".join(parts)
            for it in list(sh.get("items") or []):
                if isinstance(it, dict) and BANNED.search(json.dumps(it)):
                    sh["items"].remove(it)
            keep.append(sh)
        ch["shots"] = keep
    return n


def _plan(key, topic, fmt, parts, res, show, lang_rules="", own=None):
    src = (f"THE CREATOR'S OWN SCRIPT (keep its story, facts and order; do not add facts): {own[:9000]}" if own
           else f"RESEARCH (only these facts): {json.dumps(res, ensure_ascii=False)[:14000]}")
    p = f"""You plan a TikTok series about money/finance in animated cartoon style. TOPIC: "{topic}". FORMAT: {fmt}. PARTS: {parts}.
{src}
{lang_rules}
Also return "slug_en": 3-6 English words for the file name.
{COMMON}
{FMT_RULES[fmt]}
Each part is about 60 seconds and must work ALONE (someone who never saw part 1 still understands), but every part except the
last ends on a cliffhanger that makes people want the next part.
Return ONLY JSON:
{{"series_title": "", "show_name": "{show or 'MONEY TALK'}",
 "cast": {{"key": {{"name": "", "look": {{...}}, "ages": {{}}, "gender": "male|female", "voice": "g:Algenib|g:Iapetus|g:Achird|g:Orus|g:Sadaltager|g:Zubenelgenubi|g:Aoede|g:Sulafat|g:Leda", "style": ""}}}},
 "parts": [{{"part": 1, "hook": "first line, word for word", "hook_text": "3-6 WORDS ON SCREEN", "beats": ["..."], "cliffhanger": "..."}}]}}
The cast is the REAL people of the story (not the hosts). Cast looks must make them recognisable (hair, glasses, age, outfit).
LOOK fields: female, age kid|teen|adult|old, skin, hair, hair_color, glasses, facial, build, outfit, color, color2, tie, hat."""
    return W._json(key, p, temp=0.85)


def _write_part(key, topic, fmt, pl, part, parts, res, show, lang_rules="", own=None, variety=""):
    hosts = HOSTS if fmt in ("podcast",) else ({"leo": HOSTS["leo"]} if fmt == "explainer" else {})
    cast = dict(pl.get("cast") or {})
    p = f"""Write PART {part} of {parts} of the TikTok "{pl.get('series_title') or topic}" as a SHOT LIST (9:16 cartoon).
FORMAT: {fmt}. SHOW NAME (for the podcast sign): {pl.get('show_name') or show or 'MONEY TALK'}
PLAN FOR THIS PART: {json.dumps((pl.get('parts') or [{}])[min(part - 1, len(pl.get('parts') or [1]) - 1)], ensure_ascii=False)}
ALL PARTS: {json.dumps([x.get('beats') for x in pl.get('parts') or []], ensure_ascii=False)[:3000]}
CAST (story people): {json.dumps({k: v.get('name') for k, v in cast.items()}, ensure_ascii=False)}
{"HOSTS: " + json.dumps({k: v['style'] for k, v in hosts.items()}) if hosts else ""}
{("THE CREATOR'S OWN SCRIPT - use its sentences as the spoken lines, word for word, in the same order (only split long "
   "sentences into shots); add the visuals: " + own[:9000]) if own else
  ("FACTS: " + json.dumps({k: res.get(k) for k in ("timeline", "numbers", "quotes")}, ensure_ascii=False)[:9000])}
{lang_rules}
{variety}

{COMMON}
{FMT_RULES[fmt]}
{W.VISUAL_RULES}
{W.schema_doc()}

{"LENGTH: as long as the creator's script." if own else ""} ONE MINUTE: 140-160 spoken words in total (55-65 seconds), 20-26 shots, 4-9 words per shot. {"End on the cliffhanger." if part < parts else "End on the strongest line of the whole series."}
Return ONLY JSON:
{{"title": "under 60 chars", "chapters": [{{"title": "", "shots": [SHOT, ...]}}],
 "tiktok": {{"caption": "1-2 lines that make people watch to the end (no hashtags here)", "hashtags": ["3-5 hashtags, niche + broad"],
            "hook_text": "the on-screen hook", "yt_title": "YouTube Shorts title under 70 chars", "next": "what the next part is about"}},
 "thumbnail": {{"text": "2-4 WORDS", "who": "cast key", "face": "shocked"}},
 "seo": {{"title": "", "tags": ["10 tags"]}}}}"""
    js = W._json(key, p, temp=0.88)
    if not isinstance(js, dict) or not js.get("chapters"):
        raise G.GeminiError("Gemini ne TikTok script nahi di. Dobara koshish karein.")
    return js, hosts


def write_tiktok(key, topic, fmt="story", parts=1, out_dir=None, progress=None, voice="g:Charon", show=None,
                 lang="en", voice2=None, own_text=None, captions=True):
    """Topic -> research -> plan the series -> one 9:16 script per part. Returns a list of paths.
    lang="ur": everything spoken and written in Urdu. own_text: the creator's own script (no research, 1 part)."""
    def step(p, m):
        if progress:
            progress(p, m)
    fmt = fmt if fmt in FORMATS else "story"
    ur = lang == "ur"
    lang_rules = URDU_RULES if ur else ""
    own = (own_text or "").strip() or None
    parts = 1 if own else max(1, min(5, int(parts or 1)))
    if own:
        res = {}
        topic = topic or own[:80]
    else:
        if ur:
            step(2, "Topic samajh raha hai (Roman Urdu / English)...")
            topic = W.topic_english(key, topic).get("topic_en") or topic
        step(4, "Research (facts + numbers)...")
        res = W.clean_res(STY.research(key, topic))
    step(22, "Planning...")
    pl = W.clean_plan(_plan(key, topic, fmt, parts, res, show, lang_rules, own))
    if not isinstance(pl.get("parts"), list):
        pl["parts"] = []
    pl["parts"] = [x if isinstance(x, dict) else {"beats": [str(x)]} for x in pl["parts"]]
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    base = slug(pl.get("slug_en") or pl.get("series_title") or topic, 38) or time.strftime("%m%d-%H%M")
    import random as _r
    variety, st_name, hook_style = W.variety_note(out_dir)
    desk = _r.choice(["podcast_studio", "podcast_warm"])          # not the same room every episode
    music = _r.choice(["tension", "calm", "hope"]) if fmt == "story" else _r.choice(["calm", "hope"])
    for k in range(1, parts + 1):
        step(25 + int(70 * (k - 1) / parts), f"Writing part {k}/{parts}...")
        js, hosts = _write_part(key, topic, fmt, pl, k, parts, res, show, lang_rules, own, variety)
        cast = dict(pl.get("cast") or {})
        if ur:
            hosts = {k_: dict(v_, name={"leo": "Ali", "maya": "Sana"}[k_],
                              voice=(voice if k_ == "leo" else (voice2 or "g:Aoede")), speed=1.05) for k_, v_ in hosts.items()}
            for v_ in cast.values():
                if not str(v_.get("voice", "")).startswith(("g:", "gc:", "az:", "ms:")):
                    v_["voice"] = "g:Iapetus" if v_.get("gender") != "female" else "g:Leda"
        cast.update(hosts)
        data = {"format": "studio", "platform": "tiktok", "vertical": True, "tiktok_format": fmt,
                "title": js.get("title") or pl.get("series_title") or topic, "topic": topic, "part": k, "parts": parts,
                "series": pl.get("series_title") or topic, "music": music, "structure": st_name, "hook_style": hook_style,
                "narrator": {"voice": voice, "kokoro": "bm_george", "speed": (1.05 if ur else 1.15),
                             "style": "gripping, warm, fast-paced storyteller"},
                "lang": lang, "captions": bool(captions),
                "voice_provider": (str(voice).split(":")[0] if str(voice).startswith(("gc:", "az:", "ms:")) else "g"),
                "cast": cast, "chapters": js.get("chapters"), "tiktok": js.get("tiktok") or {},
                "thumbnail": js.get("thumbnail") or {}, "seo": js.get("seo") or {}, "made_by": "tiktok-writer",
                "show": pl.get("show_name") or show or ("PAISA TALK" if ur else "MONEY TALK"),
                "headline": (js.get("tiktok") or {}).get("hook_text") or ""}
        if fmt == "podcast":
            for ch in data["chapters"]:
                for sh in ch.get("shots") or []:
                    if not isinstance(sh, dict):
                        continue
                    if str(sh.get("speaker", "")).lower() == "narrator":
                        sh["speaker"] = "leo"
                    studio = (not sh.get("vo") and not sh.get("full") and sh.get("type") not in ("card", "cta")
                              and str(sh.get("set") or "podcast_studio").startswith("podcast"))
                    if studio:          # the desk shot: both hosts always there, in their seats
                        sh["set"] = desk
                        sh.setdefault("sign", pl.get("show_name") or show or "MONEY TALK")
                        cc = {c.get("who"): c for c in (sh.get("cast") or []) if isinstance(c, dict)}
                        sh["cast"] = [dict(cc.get("maya") or {}, who="maya", x=.33), dict(cc.get("leo") or {}, who="leo", x=.67)]
                        sh.setdefault("camera", f"close:{sh['speaker']}")
        removed = _scrub(data)
        W.check_and_fix(data)
        data = B.normalize(data)
        name = ("urdu-" if ur else "tiktok-") + f"{fmt}-{base}" + (f"-p{k}" if parts > 1 else "") + ".json"
        path = os.path.join(out_dir, name)
        safe_write_json(path, data)
        paths.append(path)
        if removed:
            step(25 + int(70 * k / parts), f"Part {k}: removed {removed} platform word(s)")
        time.sleep(.8)
    step(100, f"Done: {len(paths)} part(s)")
    return paths


SHORT_STYLES = {
    "story": "true money story (third-person narrator + real people's lines)",
    "explainer": "one money idea explained with one real example and numbers on screen",
    "what_if": "'what if you had invested $X in Y in YEAR' - real prices, a chart, the twist (fees, crashes, the human who sold)",
    "mistake": "the biggest money mistake of a real person/company: the decision, the cost, the lesson",
    "rise_fall": "rise and fall: from nothing to the top to the crash, in under a minute",
}


def ideas(key, category, n=12, avoid=()):
    """Gemini: fresh ideas for a category. Returns [{"title","hook","format"}]."""
    p = f"""Give {n} NEW video ideas for a cartoon finance channel (money stories of real people, companies, scams, explainers).
CATEGORY: {category}
Each idea must be TRUE (real people / companies / numbers), surprising, and explainable in 60-90 seconds or 8-12 minutes.
Avoid these (already used): {json.dumps(list(avoid)[:60], ensure_ascii=False)}
Return ONLY JSON: {{"ideas": [{{"title": "short topic line", "hook": "first spoken line, specific, with a number or twist", "format": "story|podcast|explainer"}}]}}"""
    js = W._json(key, p, temp=1.0)
    out = []
    for x in (js.get("ideas") if isinstance(js, dict) else js) or []:
        if isinstance(x, dict) and x.get("title"):
            out.append({"title": str(x["title"])[:140], "hook": str(x.get("hook") or "")[:220],
                        "format": x.get("format") if x.get("format") in FORMATS else "story"})
    return out
