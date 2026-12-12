"""Script writer: Gemini writes a full long-video script in several careful steps.

1) research (with Google search when the key allows it)  2) story outline + thumbnails + SEO
3) scenes, a few chapters at a time  4) punch-up of the opening  5) checks + auto-fixes
"""
import json, os, re, time, threading
from . import gemini as G
from . import prompts as PR
from . import script as SC

STYLE = """VOICE OF THE CHANNEL ("Back Then Explained", like Ink Explainer / Casually Explained):
- A funny, curious friend telling a true story out loud. Dry, deadpan humour. Calm, never shouty.
- Talk to the viewer ("you", "imagine you're..."). React to facts like a real person ("Pleats. Somebody pleated this.").
- Lines flow: a "say" can end with a comma and the next shot finishes the sentence.
- Mix short punchy lines with longer flowing ones. NEVER three tiny "Fact. Fact. Fact." lines in a row.
- Spoken connectors: "So picture this,", "Now, here's the thing.", "And honestly?", "Which, to be fair,",
  "Okay, quick question.", "Let me guess.", "...and that's where it gets weird."
- A small joke or funny reaction every 20-30 seconds. No cringe, no "smash that like button", no "in this video".
- Explain WHY things happened, not only WHAT. Real names, places, years and numbers make it feel true.
- Real history only. If historians disagree, say so in one short line.
- Plant a question early in each chapter and pay it off later (open loops). Keep people watching."""

VISUAL_RULES = """VISUAL RULES (the video must be fun to WATCH):
- Every shot = one picture that shows EXACTLY what that line says. If the line says "he threw a rock at the king",
  draw a person throwing, a rock, and a person with a crown.
- Only about 10-15% "me" shots (the narrator talking). NEVER two "me" shots in a row.
  About 55% "draw" scenes, the rest "map", "list", "timeline", "diagram", "compare", "crowd", "big".
- "draw" scenes: always a fitting "bg", 1-3 people with pose + face (+ "hat"/"wear" so they look like the era),
  and 1-3 props. Women: give them "hat":"long_hair" (or egypt_hair, black_hair, blonde_hair...).
- PROPS can be ANY simple object noun in English: "telescope", "pizza", "volcano", "cannon", "crown", "dinosaur".
  Use the exact thing that is mentioned. Name props with simple common words.
- Put the prop's word inside the "say" line: the picture appears exactly when that word is spoken.
- Use "label" to name a person or object ("label":"KING HENRY"). Use "text" for 1-3 word captions.
- Use "cross": true / "tick": true for wrong / right moments.
- Lists, timelines and diagrams appear item by item as the words are spoken, so put the item words in the "say".
- VARIETY like a real documentary: never more than 3 shots in a row with the same background; switch between
  scenes, maps, lists, timelines, big text and the narrator. Show different people (men, women, kids, kings,
  soldiers, farmers) with "wear"/"hat" that fit the era. Give action poses (walk, run, throw, dig, give, point,
  celebrate, scared) instead of everyone just standing. Optional "frame": "close" for emotional moments.
- Never use symbols (!, ?, x) as the only thing in a scene; show the real object or a person reacting.
- Don't put the sun or moon in "props" when the background already has it (desert, sea, grass, night)."""


class Status:
    def __init__(self):
        self.lock = threading.Lock()
        self.d = dict(running=False, step="", pct=0, msg="", error=None, file=None, log=[])

    def set(self, **k):
        with self.lock:
            self.d.update(k)
            if k.get("msg"):
                self.d["log"] = (self.d["log"] + [k["msg"]])[-12:]

    def view(self):
        with self.lock:
            return dict(self.d)


STATUS = Status()


def _json(key, prompt, temp=0.8, search=False, tries=2):
    last = None
    for _ in range(tries):
        txt = G.generate(key, prompt, temperature=temp, json_mode=True, search=search)
        try:
            return SC.parse_json_text(txt)
        except Exception as e:
            last = e
            prompt = prompt + "\n\nIMPORTANT: your last answer was not valid JSON. Reply with ONLY valid JSON."
    raise G.GeminiError(f"Gemini ka jawab JSON nahi tha: {last}")


def research(key, topic):
    p = f"""You are a meticulous history researcher for an educational YouTube channel. Topic: "{topic}".
Search and collect the most SURPRISING, specific, TRUE material for a 10-20 minute video for a US audience.
Return ONLY JSON:
{{"angle": "the most interesting way to tell this story in one sentence",
 "facts": [{{"id": 1, "fact": "one sentence", "detail": "why it matters / funny detail", "year": "", "place": "",
            "number": "", "source": "Title - Author or Organisation (Year)", "url": ""}}],
 "stories": [{{"title": "", "who": "", "when": "", "where": "", "what_happened": "3-5 sentences", "why_great": ""}}],
 "myths": [{{"myth": "", "truth": ""}}],
 "modern_link": "how this connects to the viewer's life today",
 "debates": ["where historians disagree"]}}
Give 25-40 facts and 4-8 stories with real names, dates and numbers. No invented facts."""
    try:
        return _json(key, p, temp=0.4, search=True)
    except G.QuotaError:
        raise
    except Exception:
        return _json(key, p, temp=0.4, search=False)


OPENINGS = ["COLD OPEN in the middle of the strangest real moment: one real person, exact place and year, doing something "
            "weird, described as it happens (\"Egypt, 1350 BC. A woman squats over two bags of grain.\")",
            "COLD OPEN with a shocking real quote or court case / record, read out like evidence, then what it means",
            "COLD OPEN on a strange object or picture described in detail before revealing what it is and why it exists",
            "COLD OPEN with a funny disaster: the moment something went hilariously wrong, then rewind to explain how we got there"]
BANNED = ("right now", "have you ever", "imagine ", "did you know", "in this video", "today we", "welcome", "hey guys",
          "let's talk about", "hello")


def outline(key, topic, minutes, facts, opening_style):
    n_ch = max(6, min(22, int(round(minutes * 1.15))))
    p = f"""You are the head writer of a hit YouTube channel (stick-figure history explainers like Ink Explainer).
TOPIC: "{topic}"   LENGTH: about {minutes} minutes ({int(minutes * 150)} spoken words).
RESEARCH (use only these facts, pick the best):
{json.dumps(facts, ensure_ascii=False)[:24000]}

{STYLE}

{PR.HOOK_RULE}

Design the STORY. Opening style for THIS video: {opening_style}.
Structure: hook (first 15 s) -> promise -> chapters that each answer one question and plant the next one ->
a twist in the middle ("but here's the weird part") -> ending that calls back to the opening and asks the viewer a question.
Return ONLY JSON:
{{"title": "the exact question people type into YouTube search (under 60 chars), e.g. 'How Did Ancient People Vote?'",
 "opening": "what happens in the first 15 seconds, concretely",
 "chapters": [{{"chapter": "2-4 word name with a keyword", "question": "what this chapter answers",
               "beats": ["4-7 short story beats with the facts/numbers to use"], "open_loop": "question planted for later",
               "joke": "one dry joke idea", "words": 0}}],
 "ending": "callback + question for the comments",
 "thumbnails": [{{"text": "2-4 WORDS ALL CAPS, must contain the topic word (e.g. FIRST VOTE?, PEE ON WHEAT?!)",
                 "title": "a searchable title for this thumbnail (under 60 chars)",
                 "image": "ONE shocking, funny, very clear scene for a YouTube thumbnail: who, doing what, with what, where. Then vs now split, big emotions, 1-3 characters, a big red arrow or red circle allowed."}}],
 "seo": {{"titles": ["5 searchable titles"], "best_title": "", "description_hook": "2 lines with the main keyword",
          "paragraphs": ["2-3 short paragraphs with related keywords"], "sources": ["real sources from the research"],
          "tags": ["15-20 tags"], "hashtags": ["#history", "#topic"], "pinned_comment": "one question"}}}}
Make exactly {n_ch} chapters and 3 very different thumbnails. Set each chapter's "words" so they add up to about {int(minutes * 150)}."""
    return _json(key, p, temp=0.85)


def scenes_batch(key, topic, plan, batch, prev_lines, facts, first=False, last=False):
    want = sum(int(c.get("words") or 150) for c in batch)
    p = f"""You write the final narration + shot list for a stick-figure history video. TOPIC: "{topic}".
FULL PLAN (for context): {json.dumps([c.get('chapter') for c in plan['chapters']], ensure_ascii=False)}
{"OPENING TO WRITE: " + plan.get("opening", "") if first else ""}
{"ENDING TO WRITE (last chapter): " + plan.get("ending", "") if last else ""}
THE CHAPTERS TO WRITE NOW (follow their beats, use their facts and numbers):
{json.dumps(batch, ensure_ascii=False)}
FACTS: {json.dumps(facts, ensure_ascii=False)[:9000]}
{"THE PREVIOUS LINES WERE: " + " / ".join(prev_lines) if prev_lines else ""}

{STYLE}

{VISUAL_RULES}

{PR.SHOT_DOC}

Rules: each chapter = one scene with 8-16 shots. Every shot has its own "say" (one spoken thought, 5-20 words) and the
shot shows exactly that. About {want} words in total for these {len(batch)} chapters.
{"OPENING RULES: " + PR.HOOK_RULE if first else "Continue smoothly from the previous lines."}
Numbers may be digits ("1,200", "3000 BC").
Return ONLY JSON: {{"scenes": [{{"chapter": "Chapter Name", "shots": [{{"type": "...", "say": "...", ...}}]}}]}}"""
    js = _json(key, p, temp=0.9)
    sc = js.get("scenes") if isinstance(js, dict) else js
    if not isinstance(sc, list):
        raise G.GeminiError("Gemini ne scenes nahi diye.")
    return sc


def punch_up(key, scene):
    p = f"""Here is the OPENING scene of a YouTube history video (JSON). Make the first 20 seconds irresistible:
start INSIDE the strangest real moment (person, place, year, action), a surprising fact in the first 5 seconds,
a clear promise, one dry joke. Keep it true. NEVER start with: Right now, Have you ever, Imagine, Did you know,
In this video, Today, Welcome.
Keep the same JSON shape and shot types; you may rewrite "say", "text", "label" and swap props to match.
Keep "say" lines natural and spoken. Return ONLY the JSON scene object.
{json.dumps(scene, ensure_ascii=False)}"""
    try:
        js = _json(key, p, temp=0.8, tries=1)
        if isinstance(js, dict) and isinstance(js.get("shots"), list) and len(js["shots"]) >= 4:
            return js
    except Exception:
        pass
    return scene


def write(key, topic, minutes=12, voice="am_michael", speed=1.0, out_dir=None, progress=None):
    """Writes the script and returns the saved file path."""
    def step(pct, msg):
        if progress:
            progress(pct, msg)
    minutes = max(3.0, min(25.0, float(minutes)))
    step(3, "Research (Gemini + Google search)...")
    res = research(key, topic)
    facts = dict(facts=res.get("facts", [])[:45], stories=res.get("stories", [])[:8], myths=res.get("myths", [])[:6],
                 modern=res.get("modern_link", ""), angle=res.get("angle", ""))
    step(18, f"{len(facts['facts'])} facts mile. Kahani ka dhancha ban raha hai...")
    style = OPENINGS[int(time.time()) % len(OPENINGS)]
    plan = outline(key, topic, minutes, facts, style)
    chapters = [c for c in plan.get("chapters", []) if isinstance(c, dict)]
    if len(chapters) < 3:
        raise G.GeminiError("Gemini ne poori outline nahi di. Dobara koshish karein.")
    plan["chapters"] = chapters
    scenes, prev = [], []
    size = 3
    batches = [chapters[i:i + size] for i in range(0, len(chapters), size)]
    for bi, b in enumerate(batches):
        step(25 + int(60 * bi / len(batches)), f"Scenes likh raha hai ({bi + 1}/{len(batches)}): " + ", ".join(c.get("chapter", "") for c in b))
        got = scenes_batch(key, topic, plan, b, prev, facts, first=(bi == 0), last=(bi == len(batches) - 1))
        for s in got:
            if isinstance(s, dict) and s.get("shots"):
                scenes.append(s)
        prev = [sh.get("say", "") for s in scenes[-1:] for sh in (s.get("shots") or [])][-3:]
        time.sleep(1.5)
    step(88, "Opening ko aur zabardast bana raha hai...")
    if scenes:
        for _ in range(2):
            scenes[0] = punch_up(key, scenes[0])
            first = (scenes[0].get("shots") or [{}])[0].get("say", "").lower()
            if not any(first.startswith(b) for b in BANNED):
                break
    thumbs = [t for t in plan.get("thumbnails", []) if isinstance(t, dict)][:3]
    data = {"title": plan.get("title") or topic, "thumbnail_text": (thumbs[0].get("text") if thumbs else topic.upper()),
            "voice": voice, "speed": speed, "more_visuals": True, "topic": topic,
            "thumbnails": [dict(t, ai_prompt=t.get("image", "")) for t in thumbs],
            "seo": plan.get("seo") or {}, "scenes": scenes, "made_by": "gemini-writer"}
    if data["seo"].get("titles") is None:
        data["seo"]["titles"] = [data["title"]]
    step(94, "Check kar raha hai...")
    data, warns = SC.validate(data)
    words = sum(len(s["say"].split()) for s in data["scenes"])
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    base = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:50] or "script"
    path = os.path.join(out_dir, base + ".json")
    i = 2
    while os.path.exists(path):
        path = os.path.join(out_dir, f"{base}-{i}.json")
        i += 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    step(100, f"Tayyar: {len(data['scenes'])} scenes, {words} lafz (~{words / 150:.0f} min).")
    return path


def start(key, topic, minutes, voice, speed, style="witness", hosts=0, show=None):
    if STATUS.view().get("running"):
        raise RuntimeError("Ek script pehle se likhi ja rahi hai.")
    STATUS.set(running=True, step="", pct=0, msg="Shuru...", error=None, file=None, log=[])

    def run():
        try:
            if style == "studio":
                from .studio import writer as SW
                path = SW.write(key, topic, minutes, progress=lambda p, m: STATUS.set(pct=p, msg=m), hosts=hosts, show=show)
            elif style == "witness":
                from . import story
                path = story.write(key, topic, minutes, voice, speed, progress=lambda p, m: STATUS.set(pct=p, msg=m))
            else:
                path = write(key, topic, minutes, voice, speed, progress=lambda p, m: STATUS.set(pct=p, msg=m))
            STATUS.set(running=False, file=os.path.basename(path), pct=100)
        except Exception as e:
            STATUS.set(running=False, error=str(e), msg="Ruk gaya: " + str(e))

    threading.Thread(target=run, daemon=True).start()
    return STATUS.view()
