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
                    r"reels?|instagram|shorts)\b", re.I)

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
- Facts only from the research. If unsure, leave it out. No financial advice ("this is not advice" is NOT needed - just
  never tell people to buy or sell anything)."""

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


def _scrub(data):
    """Drop any line that names a platform / asks to follow or subscribe. Returns how many were removed."""
    n = 0
    for ch in data.get("chapters") or []:
        keep = []
        for sh in ch.get("shots") or []:
            say = str(sh.get("say") or "")
            if BANNED.search(say):
                parts = [x for x in re.split(r"(?<=[.!?])\s+", say) if x and not BANNED.search(x)]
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


def _plan(key, topic, fmt, parts, res, show):
    p = f"""You plan a TikTok series about money/finance in animated cartoon style. TOPIC: "{topic}". FORMAT: {fmt}. PARTS: {parts}.
RESEARCH (only these facts): {json.dumps(res, ensure_ascii=False)[:14000]}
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


def _write_part(key, topic, fmt, pl, part, parts, res, show):
    hosts = HOSTS if fmt in ("podcast",) else ({"leo": HOSTS["leo"]} if fmt == "explainer" else {})
    cast = dict(pl.get("cast") or {})
    p = f"""Write PART {part} of {parts} of the TikTok "{pl.get('series_title') or topic}" as a SHOT LIST (9:16 cartoon).
FORMAT: {fmt}. SHOW NAME (for the podcast sign): {pl.get('show_name') or show or 'MONEY TALK'}
PLAN FOR THIS PART: {json.dumps((pl.get('parts') or [{}])[min(part - 1, len(pl.get('parts') or [1]) - 1)], ensure_ascii=False)}
ALL PARTS: {json.dumps([x.get('beats') for x in pl.get('parts') or []], ensure_ascii=False)[:3000]}
CAST (story people): {json.dumps({k: v.get('name') for k, v in cast.items()}, ensure_ascii=False)}
{"HOSTS: " + json.dumps({k: v['style'] for k, v in hosts.items()}) if hosts else ""}
FACTS: {json.dumps({k: res.get(k) for k in ("timeline", "numbers", "quotes")}, ensure_ascii=False)[:9000]}

{COMMON}
{FMT_RULES[fmt]}
{W.VISUAL_RULES}
{W.schema_doc()}

ONE MINUTE: 140-160 spoken words in total (55-65 seconds), 20-26 shots, 4-9 words per shot. {"End on the cliffhanger." if part < parts else "End on the strongest line of the whole series."}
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


def write_tiktok(key, topic, fmt="story", parts=1, out_dir=None, progress=None, voice="g:Charon", show=None):
    """Topic -> research -> plan the series -> one 9:16 script per part. Returns a list of paths."""
    def step(p, m):
        if progress:
            progress(p, m)
    fmt = fmt if fmt in FORMATS else "story"
    parts = max(1, min(5, int(parts or 1)))
    step(4, "Research (facts + numbers)...")
    res = STY.research(key, topic)
    step(22, "Planning the series...")
    pl = _plan(key, topic, fmt, parts, res, show)
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    base = slug(pl.get("series_title") or topic, 38)
    for k in range(1, parts + 1):
        step(25 + int(70 * (k - 1) / parts), f"Writing part {k}/{parts}...")
        js, hosts = _write_part(key, topic, fmt, pl, k, parts, res, show)
        cast = dict(pl.get("cast") or {})
        cast.update(hosts)
        data = {"format": "studio", "platform": "tiktok", "vertical": True, "tiktok_format": fmt,
                "title": js.get("title") or pl.get("series_title") or topic, "topic": topic, "part": k, "parts": parts,
                "series": pl.get("series_title") or topic, "music": "tension" if fmt == "story" else "calm",
                "narrator": {"voice": voice, "kokoro": "bm_george", "speed": 1.15,
                             "style": "gripping, warm, fast-paced storyteller"},
                "cast": cast, "chapters": js.get("chapters"), "tiktok": js.get("tiktok") or {},
                "thumbnail": js.get("thumbnail") or {}, "seo": js.get("seo") or {}, "made_by": "tiktok-writer",
                "show": pl.get("show_name") or show or "MONEY TALK",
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
                        sh["set"] = sh.get("set") or "podcast_studio"
                        sh.setdefault("sign", pl.get("show_name") or show or "MONEY TALK")
                        cc = {c.get("who"): c for c in (sh.get("cast") or []) if isinstance(c, dict)}
                        sh["cast"] = [dict(cc.get("maya") or {}, who="maya", x=.33), dict(cc.get("leo") or {}, who="leo", x=.67)]
                        sh.setdefault("camera", f"close:{sh['speaker']}")
        removed = _scrub(data)
        W.check_and_fix(data)
        data = B.normalize(data)
        name = f"tiktok-{fmt}-{base}" + (f"-p{k}" if parts > 1 else "") + ".json"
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
