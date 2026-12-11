""""The Witness" story writer: one real historical event, told through ONE ordinary person who could have been there.

Pipeline (Gemini, ~8-12 calls for a 20-minute video):
 1) research   real timeline + facts + what ordinary people went through (Google search grounding)
 2) plan       protagonist (+ max 2 side characters), acts and beats with clock times, survival odds and open loops,
               5 titles, 3 thumbnails, SEO
 3) scenes     act by act, in the engine's shot JSON (clock, odds, mood, fx, camera, sfx, music, cards, cast "who")
 4) punch-up   the first 30 seconds
 5) fact check against the research
 6) retention check (local rules) -> automatic fix pass for the weak parts
"""
import json, os, re, time
from . import gemini as G
from . import script as SC
from . import draw as D

WPM = 150

NARRATION = """NARRATION STYLE ("The Witness"):
- Third person, very close to the main character: we feel what SHE/HE feels, hears and sees, moment by moment.
- Present tense. Short sentences when it's tense ("The lights flicker. Then they go out."), a longer one only to breathe.
- Concrete senses: cold, smell, noise, the floor tilting, a hand shaking. No abstract summaries.
- Real facts are woven in as things the character notices or as quiet narrator asides
  ("The watertight doors are already closed. She doesn't know that yet.") - never a Wikipedia block.
- Every line must earn its place: a new event, a decision, a reveal, a worse condition or an emotional beat.
- A small human detail or a dry, dark joke now and then is welcome (people really talk like that), never silly.
- NO channel talk, no "in this video", no "smash like", no greetings. Never "Have you ever", "Imagine", "Did you know".
- Real history only. Invented: the protagonist and their small private moments. Everything they live through must
  match the real timeline (times, places, numbers, what really happened to people like them)."""

RETENTION = """RETENTION ENGINE (forced - the plan and the script are checked by code and sent back if they break a rule):
1) COLD OPEN (0:00-0:30): start at the most dangerous true moment (tension 8-10), with the clock time, the odds, one
   concrete image and one open question. Then ONE line that jumps back ("Two hours earlier...") and a one-line promise.
2) OPEN LOOPS: plant 3 loops (L1, L2, L3) in the first 15% - concrete unanswered questions the viewer needs answered
   (Will the letter reach her mother? Where is her brother? Why did the officer lie?). Remind/tease each one at least once
   in the middle. Pay L1 around 50-60%, L2 around 75-85%, keep L3 for the very last minute.
   Never close a loop without opening a new, bigger one first ("loop stacking").
3) TENSION CURVE (1-10 per beat): cold open 8-10 -> drop to 3-4 for the calm "before" -> steady climb -> FALSE RELIEF
   around 40% (tension falls 2-3 points: rescue seems close) -> MID-POINT RE-HOOK at 45-55% (tension jumps 3+ points
   in one beat: "And then the lights went out.") -> higher -> CLIMAX at 80-90% (9-10) -> short release + last twist.
4) Something NEW every 30-60 seconds: a new problem, a reversal, a decision, a reveal, a time jump or the odds changing.
5) Every act ENDS ON A CLIFFHANGER line (an unanswered danger or question), except the last act.
6) Micro-hooks inside acts: "But.", "That was the mistake.", "She doesn't know it yet.", "Eleven minutes later..." -
   use them, but never the same one twice.
7) The clock moves forward through the video (real times). The survival odds change at every big beat.
8) The ending: what really happened to people like the protagonist (real numbers), the last loop paid, one final image,
   and one question people will answer in the comments."""

VISUALS = """VISUAL RULES (stick-figure animation, every shot = one picture for one spoken line):
- Shot types: "card" (black title card: time + place, use it to open each act and for big time jumps),
  "draw" (the main scenes, ~70%), "crowd", "map", "big" (one huge word/number for a shock moment),
  "compare", "timeline", "diagram", "list" (only when it helps understanding). NO narrator ("me") shots.
- People are written with "who" (a key of the cast) + "pose" + "face" (+ "hold"). Extras (no "who") get "wear"/"hat".
  Max 3 people per shot. Change poses and faces often: run, look, scared, point, give, carry, sit, lie, think...
- Use "size": "establishing" | "medium" | "close_up" to vary camera distance (close_up for emotion and decisions).
- Use "camera": "push" (slow push-in for tension) | "pull" (reveal) | "pan_left" | "pan_right" | "static".
- "mood" sets the light: night | fire | cold | smoke | dark | danger | flashback | underwater | dawn | normal.
- "fx": any of rain, snow, ash, embers, smoke, dust, flicker, shake, water_rise, flashlight, lightning, heat, bubbles, sparks.
- "sfx" (max 2, on the shot's start): impact, boom, explosion, rumble, creak, heartbeat, alarm, tick, splash, water, wind,
  thunder, glass, bell, horn, static, footsteps, door, crowd, riser, hit.
- "ambience" (background bed while the shot is on): sea, wind, rain, fire, crowd, hum, city, forest.
- "music": calm | tension | danger | sad | hope | silence (set it when the feeling changes; silence before a big reveal).
- "transition": fade (new act / time jump), flash (explosion, impact), whip (sudden change), or nothing (normal cut).
- "clock": "11:40 PM" when time moves on; "odds": 0-100 survival odds when they change (the engine keeps showing them).
- Props: any simple English noun. The prop's word should be in the spoken line (it pops in when the word is said).
  Drawn props that look best here: titanic, iceberg, lifeboat, lantern, life_jacket, pocket_watch, ticket, envelope,
  rope, door, ladder, bell, candle, clock, bucket, bread, coin, map, sword, shield, torch, fire, skull, flag.
- "label" names a person/thing once ("label":"MARGARET, 19"); its arrow points at the LAST prop in "props" (or at the
  first person when there are no props), so put the labelled thing last. "text" = 1-4 CAPS words on top. Keep screens clean.
- ACTING: a person can react ON A WORD: {"who":"anna","pose":"stand","face":"neutral","react":"shocked","react_pose":"scared",
  "at":"iceberg"} (face/pose change when "iceberg" is spoken). "move": duck | fall | jump | enter_left | enter_right |
  exit_left | exit_right | approach | tremble (with "at" for the word it happens on). Use 1-2 reactions per act.
- CAMERA extra: "camera": crash (snap zoom for a shock) | tilt_up | tilt_down; "punch": "word" (quick zoom kick on that
  word); "shake_at": "word" (impact shake on that word); "dutch": "left"/"right" (tilted frame for panic); "handheld": true.
- LIGHT: "light": fire_left | fire_right | fire_below | window | moon | lamp | candle | spot | emergency | screen | torch |
  headlights (one or a list) + "darkness": 0-0.9. Extra fx: fire_glow, fog, blackout, heavy_rain, alarm_light.
- PROPS can be objects: {"name":"iceberg","at":"window|sky|far|left|right|front","size":1.5,"anim":"approach|fall|
  slide_left|slide_right|rise|sink|shake"} (approach = it comes closer through the whole shot - great for danger).
- STORY TAGS on shots: "tension": 1-10 (every shot), "loop": "plant:L1" | "tease:L1" | "pay:L1", "rehook": true on the
  mid-point re-hook shot, "cliff": true on the last shot of an act.
- Never more than 3 shots in a row with the same bg + same framing. Vary sets as the character moves."""


def shot_doc():
    bgs = ", ".join(D.BGS)
    poses = ", ".join(sorted(D.POSES))
    faces = ", ".join(D.FACES)
    return f"""SHOT JSON:
- {{"type":"card","text":"11:40 PM","sub":"F Deck, third class","transition":"fade","sfx":["tick"]}}
- {{"type":"draw","bg":BG,"people":[{{"who":"margaret","pose":P,"face":F,"hold":PROP}}],"props":[PROP],"size":"close_up",
   "camera":"push","mood":"night","fx":["shake"],"sfx":["impact"],"ambience":"sea","music":"tension","clock":"11:40 PM","odds":62,
   "label":"MARGARET, 19","text":"CAPS"}}
- {{"type":"crowd","bg":BG,"count":8,"poses":[P,...],"faces":[F,...],"hold":PROP,"mood":"night"}}
- {{"type":"big","text":"2,224 PEOPLE."}}
- {{"type":"map","region":REGION,"label":"NORTH ATLANTIC","prop":PROP}}
- {{"type":"compare","left":{{"title":"1,178 SEATS","prop":"lifeboat"}},"right":{{"title":"2,224 PEOPLE","prop":"titanic"}}}}
- {{"type":"timeline","title":"CAPS","points":[["11:40 PM",PROP],["12:45 AM",PROP],["2:20 AM",PROP]]}}
- {{"type":"diagram","title":"CAPS","steps":[[PROP,"Caption"],[PROP,"Caption"],[PROP,"Caption"]]}}
- {{"type":"list","title":"CAPS","items":[[PROP,"short text"],[PROP,"short text"]]}}
Every shot also has "say": the spoken line for that picture (6-22 words).
BG (sets): {bgs}
POSES: {poses}
FACES: {faces}
MAP REGIONS: world, Europe, Britain, France, Spain, Rome, Italy, Greece, Turkey, Egypt, Africa, Levant, Mesopotamia, Persia,
 Arabia, India, Pakistan, China, Japan, Russia, Siberia, Scandinavia, Americas, Mexico, Peru, Australia, Atlantic
WEAR: white, robe, toga, fur, rich, red, blue, green, pink, purple, yellow, gold, brown, black, uniform, grey, orange, coat
HAT/HAIR: long_hair, blonde_hair, black_hair, red_hair, curly_hair, short_hair, messy_hair, bob, flat_cap, officer_cap, sailor_cap, crown, helmet, turban"""


# ------------------------------------------------------------------ helpers
def _json(key, prompt, temp=0.8, search=False, tries=3):
    last = None
    for k in range(tries):
        try:
            txt = G.generate(key, prompt, temperature=max(.2, temp - .25 * k), json_mode=not search, search=search)
            return SC.parse_json_text(txt)
        except G.QuotaError:
            raise
        except Exception as e:
            last = e
            if "IMPORTANT: your last answer" not in prompt:
                prompt += "\n\nIMPORTANT: your last answer was not valid JSON. Reply with ONLY ONE valid JSON object, nothing else."
            import time as _t
            _t.sleep(1.5)
    raise G.GeminiError(f"Gemini ka jawab 3 dafa bhi theek JSON nahi tha ({str(last)[:120]}). Thori der baad dobara try karein.")


def acts_for(minutes):
    if minutes <= 11:
        return [("The Calm", .15), ("It Begins", .2), ("Getting Worse", .3), ("The Choice", .22), ("What Really Happened", .13)]
    if minutes <= 16:
        return [("Before", .12), ("The First Sign", .14), ("Denial", .14), ("It Gets Worse", .18), ("False Hope", .12),
                ("The Choice", .18), ("After", .12)]
    return [("Before", .1), ("The First Sign", .1), ("Denial", .12), ("It Gets Worse", .14), ("False Hope", .1),
            ("No Way Back", .14), ("The Choice", .16), ("After", .14)]


# ------------------------------------------------------------------ 1) research
def research(key, topic):
    p = f"""You are a meticulous history researcher. Event: "{topic}".
Collect what a storyteller needs to put an ordinary person INSIDE this event, minute by minute, with zero invented facts.
Return ONLY JSON:
{{"event": "exact name", "when": "date(s)", "where": "place",
 "timeline": [{{"time": "exact clock time or day", "what": "what happened", "where": "where exactly", "source": "short source"}}],
 "numbers": [{{"what": "people on board / killed / temperature / speed ...", "value": ""}}],
 "ordinary_people": "who was there (jobs, classes, families) and what they actually went through, 5-8 sentences",
 "survival": "who survived and who didn't, with real rates by group if known",
 "senses": ["10 concrete sensory details reported by witnesses: sounds, smells, cold, light..."],
 "quotes": [{{"who": "", "quote": "short real quote", "source": ""}}],
 "myths": [{{"myth": "", "truth": ""}}],
 "places": ["the specific locations inside the event (decks, streets, rooms)"],
 "sources": ["Title - Author/Organisation (Year)"],
 "uncertain": ["things historians are not sure about"]}}
Give 15-30 timeline points with real times. Be exact."""
    try:
        return _json(key, p, temp=0.3, search=True)
    except G.QuotaError:
        raise
    except Exception:
        return _json(key, p, temp=0.3, search=False)


# ------------------------------------------------------------------ 2) plan
def plan(key, topic, minutes, res):
    acts = acts_for(minutes)
    words = int(minutes * WPM)
    p = f"""You are the head writer of a hit YouTube channel of dramatized true events with stick-figure animation ("The Witness").
EVENT: "{topic}"   LENGTH: {minutes} minutes = about {words} spoken words.
RESEARCH (only use these facts):
{json.dumps(res, ensure_ascii=False)[:26000]}

{NARRATION}

{RETENTION}

Invent ONE plausible ordinary protagonist who could really have been there (job, age, where exactly they are, what they
want tonight). Give them: a goal, a fear, a flaw that the event tests, and ONE signature item that appears 3 times
(a letter, a watch, a ticket, a toy). Max 2 side characters (helper / rival / authority). Choose their LOOK for
stick figures: "wear" (white, robe, toga, fur, rich, red, blue, green, pink, purple, yellow, gold, brown, black, uniform),
"hat" (long_hair for women, blonde_hair, black_hair, red_hair, curly_hair, short_hair, messy_hair, bob, flat_cap, officer_cap, sailor_cap, helmet, turban, crown),
"beard" true/false. Make the 3 people easy to tell apart (different colours).

Structure the story in these acts (share of the video): {json.dumps(acts)}.
Each act: 3-6 beats. Each beat: real clock time, what happens to the protagonist (tied to a REAL timeline event),
the survival odds (0-100) after the beat, its tension (1-10) and the loop it plants / teases / pays (L1, L2, L3).
Mark exactly one beat "rehook": true (the mid-point re-hook) and one "relief": true (the false relief before it).
Return ONLY JSON:
{{"title_options": ["5 YouTube titles under 60 chars: personal angle + real event + number/time, e.g. 'She Had 2 Hours and 40 Minutes on the Titanic', 'What It Was Really Like Inside Pompeii's Last Day'"],
 "best_title": "",
 "protagonist": {{"key": "lowercase first name", "name": "", "age": 0, "role": "", "goal": "", "fear": "", "flaw": "",
                 "item": "signature item (simple noun)", "wear": "", "hat": "", "beard": false}},
 "side": [{{"key": "", "name": "", "role": "", "wear": "", "hat": "", "beard": false}}],
 "hook": "the first 30 seconds, concretely (time, odds, image, question)",
 "open_loops": [{"id": "L1", "question": "the unanswered question", "payoff": "how/when it is answered"}],
 "acts": [{{"act": "name", "words": 0, "card": {{"text": "11:40 PM", "sub": "place"}},
           "beats": [{{"clock": "", "odds": 0, "tension": 5, "event": "", "real_fact": "", "loop": "plant:L1", "rehook": false, "relief": false, "mood": "night", "set": "bg"}}]}}],
 "ending": "what really happened to people like the protagonist (real numbers) + one last image + a question for comments",
 "thumbnails": [{{"text": "2-4 WORDS CAPS (a number or time is great: 2:20 AM, 18 MINUTES, 1 IN 4)",
                 "title": "matching title under 60 chars",
                 "image": "one dramatic, very clear thumbnail scene: the protagonist in danger + the event (e.g. a young woman in a red coat on a tilting ship deck at night, iceberg behind, freezing water)"}}],
 "seo": {{"description_hook": "2 lines", "paragraphs": ["2-3 short paragraphs with keywords"], "sources": ["real sources"],
          "tags": ["15-20 tags"], "hashtags": ["#history", "#truestory"], "pinned_comment": "a question about the protagonist's choice"}}}}
Make exactly {len(acts)} acts and 3 thumbnails. Set each act's "words" so they add up to about {words}."""
    return _json(key, p, temp=0.85)


# ------------------------------------------------------------------ 2b) plan rules (forced)
def plan_problems(pl):
    """Check the story plan against the retention engine. Returns a list of problems (empty = ok)."""
    probs = []
    beats = [b for a in (pl.get("acts") or []) if isinstance(a, dict) for b in (a.get("beats") or []) if isinstance(b, dict)]
    n = len(beats)
    if n < 8:
        return ["fewer than 8 beats in the plan"]

    def ten(b):
        try:
            return float(b.get("tension"))
        except Exception:
            return None
    T = [ten(b) for b in beats]
    if any(v is None for v in T):
        probs.append("some beats have no tension number (1-10)")
        T = [v if v is not None else 5.0 for v in T]
    if T[0] < 7:
        probs.append("the cold open (first beat) must be tension 8-10")
    if min(T[1:max(2, n // 5)] or [10]) > 5:
        probs.append("after the cold open, tension must drop to 3-5 for the calm before (a breath)")
    lo, hi = int(n * .35), max(int(n * .35) + 1, int(n * .62))
    mid = list(range(lo, hi))
    if not any(T[i] <= T[i - 1] - 2 for i in mid if i > 0):
        probs.append("no false relief around 35-60% (tension must fall 2+ points for one beat)")
    rh = [i for i, b in enumerate(beats) if b.get("rehook")]
    if not rh:
        probs.append("no beat marked rehook:true (mid-point re-hook at 45-55%)")
    else:
        i = rh[0]
        if not (n * .38 <= i <= n * .62):
            probs.append(f"the re-hook is at {int(100 * i / n)}% of the story, it must be at 45-55%")
        if i > 0 and T[i] < T[i - 1] + 2:
            probs.append("the re-hook beat must jump 3+ tension points above the beat before it")
    peak = max(range(n), key=lambda i: T[i])
    if not (n * .68 <= peak <= n * .95):
        probs.append(f"the climax (highest tension) is at {int(100 * peak / n)}%, it must be at 75-90%")
    if T[-1] >= max(T):
        probs.append("the very end must release tension a little (short ending after the climax)")
    tags = [str(b.get("loop") or "") for b in beats]
    planted = {t.split(":")[1] for t in tags[:max(2, int(n * .22))] if t.startswith("plant:") and ":" in t}
    if len(planted) < 2:
        probs.append("plant at least 2-3 open loops (loop: plant:L1, plant:L2...) in the first 20% of the beats")
    paid = {t.split(":")[1]: i for i, t in enumerate(tags) if t.startswith("pay:") and ":" in t}
    for L in planted:
        if L not in paid:
            probs.append(f"loop {L} is planted but never paid off")
    if paid and max(paid.values()) < n * .85:
        probs.append("keep one loop open until the very end (its payoff in the last 15%)")
    early = [L for L, i in paid.items() if i < n * .4]
    if early:
        probs.append(f"loops paid too early (before 40%): {', '.join(early)}")
    return probs


def repair_plan(key, pl, probs):
    p = f"""Fix this story plan so it obeys the retention engine. Problems found by the checker:
{json.dumps(probs, ensure_ascii=False)}

{RETENTION}

Keep the same facts, characters, acts and JSON shape; change beat order / tension numbers / loop tags / rehook / relief /
events as needed (you may add or merge beats). Return ONLY the full corrected JSON plan.
{json.dumps(pl, ensure_ascii=False)[:30000]}"""
    try:
        js = _json(key, p, temp=0.6, tries=1)
        if isinstance(js, dict) and isinstance(js.get("acts"), list) and len(js["acts"]) >= 3:
            return js
    except G.QuotaError:
        raise
    except Exception:
        pass
    return pl


def tension_curve(scenes):
    """Per-shot tension (from 'tension' tags, or guessed from odds/mood/fx) - used by the checker and the engine."""
    out, last = [], 5.0
    for sc in scenes:
        for sh in sc.get("shots", []):
            v = sh.get("tension")
            try:
                v = float(v)
            except Exception:
                v = None
            if v is None:
                g = last
                if sh.get("fx") and set(sh.get("fx")) & {"shake", "fire_glow", "water_rise", "explosion"}:
                    g = max(g, 8)
                if str(sh.get("mood")) in ("danger", "fire"):
                    g = max(g, 7)
                if sh.get("odds") is not None:
                    try:
                        g = max(2.0, min(10.0, 10 - float(sh["odds"]) / 11))
                    except Exception:
                        pass
                v = g
            out.append(v)
            last = v
    return out


# ------------------------------------------------------------------ 3) scenes
def write_act(key, topic, pl, act, res, prev_lines, first=False, last=False):
    want = int(act.get("words") or 250)
    n_shots = max(6, int(want / 13))
    cast = cast_of(pl)
    p = f"""Write the final narration + shot list for ONE act of a stick-figure true-story video. EVENT: "{topic}".
CAST (use "who" with these keys; their look is fixed by the engine): {json.dumps(cast, ensure_ascii=False)}
PROTAGONIST: {json.dumps(pl.get("protagonist"), ensure_ascii=False)}
ALL ACTS: {json.dumps([a.get("act") for a in pl.get("acts", [])], ensure_ascii=False)}
OPEN LOOPS OF THE STORY: {json.dumps(pl.get("open_loops"), ensure_ascii=False)}
{"HOOK (write this as the very first shots): " + str(pl.get("hook", "")) if first else ""}
{"ENDING (finish the video with this): " + str(pl.get("ending", "")) if last else ""}
THIS ACT: {json.dumps(act, ensure_ascii=False)}
REAL FACTS: {json.dumps({k: res.get(k) for k in ("timeline", "numbers", "senses", "quotes")}, ensure_ascii=False)[:12000]}
{"THE PREVIOUS LINES WERE: " + " / ".join(prev_lines) if prev_lines else ""}

{NARRATION}

{RETENTION}

{VISUALS}

{shot_doc()}

Write about {want} spoken words in {n_shots}-{n_shots + 6} shots. Start the act with a "card" shot (its time and place)
{"(the very first shot may instead be the cold open, then the card)" if first else ""}. Put "clock" on the first shot after
each time jump and "odds" whenever they change. Follow the beats in order. Give EVERY shot "tension" (1-10) and copy each
beat's loop tag / rehook flag onto the shot that delivers it. {"The act's LAST shot is a cliffhanger: mark it cliff:true." if not last else "Pay the last open loop in the final shots."}
Return ONLY JSON: {{"chapter": "{act.get('act', 'Act')}", "shots": [{{"type": "...", "say": "...", ...}}]}}"""
    js = _json(key, p, temp=0.9)
    if isinstance(js, dict) and isinstance(js.get("shots"), list):
        js["chapter"] = js.get("chapter") or act.get("act") or "Act"
        return js
    if isinstance(js, dict) and isinstance(js.get("scenes"), list) and js["scenes"]:
        return js["scenes"][0]
    raise G.GeminiError("Gemini ne act ke shots nahi diye.")


def punch_up(key, scene, pl):
    p = f"""This is the FIRST act of a dramatized true-story YouTube video (stick-figure animation). Make the first 30 seconds
impossible to leave: start in the middle of danger or a decision, clock time + survival odds in the first shots, one
concrete image, one open question, then a one-line promise. Short sentences. Present tense. Keep every fact true.
Never start with: Have you ever, Imagine, Did you know, In this video, Today, Welcome, Right now.
Keep the same JSON shape and shot fields. You may rewrite "say", reorder or add up to 3 shots at the start.
Protagonist: {json.dumps(pl.get("protagonist"), ensure_ascii=False)}
Return ONLY the JSON scene object.
{json.dumps(scene, ensure_ascii=False)}"""
    try:
        js = _json(key, p, temp=0.8, tries=1)
        if isinstance(js, dict) and isinstance(js.get("shots"), list) and len(js["shots"]) >= 5:
            return js
    except Exception:
        pass
    return scene


# ------------------------------------------------------------------ 5) fact check
def fact_check(key, scenes, res):
    lines = [{"s": i, "k": k, "say": sh.get("say", "")} for i, sc in enumerate(scenes) for k, sh in enumerate(sc.get("shots", []))]
    p = f"""Fact-check this narration of a dramatized true event against the research. The protagonist and their private
moments are invented on purpose (fine). Flag ONLY lines that state something about the REAL event that contradicts the
research or is very likely false (wrong time, number, place, what happened). Give a corrected line that keeps the
same meaning, length and style.
RESEARCH: {json.dumps(res, ensure_ascii=False)[:16000]}
LINES: {json.dumps(lines, ensure_ascii=False)[:24000]}
Return ONLY JSON: {{"fixes": [{{"s": 0, "k": 0, "problem": "", "say": "corrected line"}}]}}"""
    try:
        js = _json(key, p, temp=0.2, tries=1)
    except G.QuotaError:
        raise
    except Exception:
        return 0
    n = 0
    for fx in (js.get("fixes") or []) if isinstance(js, dict) else []:
        try:
            sh = scenes[int(fx["s"])]["shots"][int(fx["k"])]
            if fx.get("say") and len(fx["say"].split()) >= 3:
                sh["say"] = fx["say"].strip()
                n += 1
        except Exception:
            continue
    return n


# ------------------------------------------------------------------ 6) retention check (local)
WEAK_START = ("have you ever", "imagine", "did you know", "in this video", "today", "welcome", "right now", "hey", "hello",
              "let's talk", "so,")


def retention_report(scenes):
    """Local rules. Returns (score 0-100, problems [(scene_index, text)])."""
    probs = []
    shots = [(i, sh) for i, sc in enumerate(scenes) for sh in sc.get("shots", [])]
    if not shots:
        return 0, [(0, "no shots")]
    first_words = " ".join(sh.get("say", "") for _, sh in shots[:8]).split()[:100]
    fw = " ".join(first_words).lower()
    if any(fw.startswith(b) for b in WEAK_START):
        probs.append((0, "the video starts with a weak/banned opener"))
    if not re.search(r"\d", fw) and not any(sh.get("clock") or sh.get("odds") is not None for _, sh in shots[:6]):
        probs.append((0, "no clock time / number / odds in the first 30 seconds"))
    if "?" not in fw and not re.search(r"\b(but|until|if|unless|doesn't know|does not know)\b", fw):
        probs.append((0, "no open question in the first 30 seconds"))
    # long stretches without anything new (estimate 2.5 words/sec)
    run, last_scene = 0.0, 0
    for i, sh in shots:
        new = bool(sh.get("odds") is not None or sh.get("clock") or sh.get("sfx") or sh.get("type") in ("card", "big")
                   or sh.get("transition") or sh.get("music"))
        run = 0.0 if new else run + len(sh.get("say", "").split()) / 2.5
        if run > 75:
            probs.append((i, "more than 75 seconds without a new event, odds change, sound or time jump"))
            run = 0.0
    # long sentences
    for i, sh in shots:
        for sent in re.split(r"(?<=[.!?])\s+", sh.get("say", "")):
            if len(sent.split()) > 28:
                probs.append((i, f"sentence too long: '{sent[:60]}...'"))
    # repetition
    seen = {}
    for i, sh in shots:
        w = re.findall(r"[a-z']+", sh.get("say", "").lower())
        for k in range(len(w) - 3):
            g = " ".join(w[k:k + 4])
            seen[g] = seen.get(g, 0) + 1
    rep = [g for g, c in seen.items() if c >= 3]
    if rep:
        probs.append((0, "repeated phrases: " + ", ".join(rep[:4])))
    # visuals: same bg too long
    bg_run, prev = 0, None
    for i, sh in shots:
        key = (sh.get("bg"), sh.get("size"))
        bg_run = bg_run + 1 if key == prev and sh.get("type") == "draw" else 0
        prev = key
        if bg_run >= 4:
            probs.append((i, "more than 4 shots in a row with the same set and framing"))
            bg_run = 0
    odds = sum(1 for _, sh in shots if sh.get("odds") is not None)
    if odds < 3:
        probs.append((0, "survival odds change fewer than 3 times"))
    # forced story structure: loops, re-hook, cliffhangers, tension curve
    n = len(shots)
    tags = [str(sh.get("loop") or "") for _, sh in shots]
    planted = {t.split(":", 1)[1]: k for k, t in enumerate(tags) if t.startswith("plant:")}
    paid = {t.split(":", 1)[1]: k for k, t in enumerate(tags) if t.startswith("pay:")}
    if len([k for k in planted.values() if k < n * .2]) < 2:
        probs.append((0, "plant 2-3 open loops (shot tag loop: plant:L1) in the first 20% of the video"))
    for L, k in planted.items():
        if L not in paid:
            probs.append((shots[min(n - 1, k)][0], f"open loop {L} is never paid off (add a shot with loop: pay:{L})"))
    rh = [k for k, (_, sh) in enumerate(shots) if sh.get("rehook")]
    if not rh or not (n * .38 <= rh[0] <= n * .62):
        probs.append((shots[int(n * .5)][0], "no mid-point re-hook at 45-55% (a shock line that raises the stakes, rehook:true)"))
    for si, sc in enumerate(scenes[:-1]):
        last = (sc.get("shots") or [{}])[-1]
        line = str(last.get("say", "")).lower()
        if not (last.get("cliff") or "?" in line or "..." in line or
                re.search(r"\b(but|until|then|suddenly|doesn't know|does not know|yet|wrong)\b", line)):
            probs.append((si, "the act does not end on a cliffhanger"))
    T = tension_curve(scenes)
    if T:
        if max(T[int(len(T) * .6):] or [0]) < max(T) - 1:
            probs.append((len(scenes) - 1, "the climax is too early; the last third must reach the highest tension"))
        if T[0] < 7:
            probs.append((0, "the cold open is not tense enough (start in the most dangerous moment)"))
    score = max(0, 100 - 12 * len(probs))
    return score, probs


def fix_scene(key, scene, problems, pl):
    p = f"""Rewrite this act of a dramatized true-story video to fix these exact problems:
{json.dumps(problems, ensure_ascii=False)}
Keep the facts, the cast keys, the shot fields and roughly the same length. Short tense sentences, present tense.
Protagonist: {json.dumps(pl.get("protagonist"), ensure_ascii=False)}
Return ONLY the full corrected JSON scene object.
{json.dumps(scene, ensure_ascii=False)}"""
    try:
        js = _json(key, p, temp=0.7, tries=1)
        if isinstance(js, dict) and isinstance(js.get("shots"), list) and len(js["shots"]) >= max(3, len(scene.get("shots", [])) // 2):
            return js
    except G.QuotaError:
        raise
    except Exception:
        pass
    return scene


# ------------------------------------------------------------------ cast
COLORS = ["red", "blue", "green", "purple", "yellow", "pink", "brown", "gold"]


def cast_of(pl):
    cast = {}
    people = [pl.get("protagonist") or {}] + list(pl.get("side") or [])[:2]
    used = set()
    for k, p in enumerate(people):
        if not isinstance(p, dict):
            continue
        key = str(p.get("key") or p.get("name") or f"p{k}").split()[0].lower()
        wear = str(p.get("wear") or "").lower() or COLORS[k]
        if wear in used:
            wear = next(c for c in COLORS if c not in used)
        used.add(wear)
        cast[key] = {"wear": wear, "hat": p.get("hat") or ("long_hair" if k == 0 else "short_hair"),
                     "beard": bool(p.get("beard")), "name": p.get("name", key.title())}
    return cast


# ------------------------------------------------------------------ main
def write(key, topic, minutes=15, voice="bm_george", speed=1.0, out_dir=None, progress=None):
    def step(pct, msg):
        if progress:
            progress(pct, msg)
    minutes = max(5.0, min(22.0, float(minutes)))
    step(3, "Research: asli timeline aur facts (Gemini + Google)...")
    res = research(key, topic)
    step(15, f"{len(res.get('timeline') or [])} timeline points. Kahani aur kirdaar ban rahe hain...")
    pl = plan(key, topic, minutes, res)
    for rnd in range(2):
        pp = plan_problems(pl)
        if not pp:
            break
        step(17 + rnd, f"Story rules: {len(pp)} masle - plan theek ho raha hai...")
        try:
            pl = repair_plan(key, pl, pp)
        except G.QuotaError:
            break
    acts = [a for a in (pl.get("acts") or []) if isinstance(a, dict)]
    if len(acts) < 3:
        raise G.GeminiError("Gemini ne poora plan nahi diya. Dobara koshish karein.")
    pl["acts"] = acts
    scenes, prev = [], []
    for ai, act in enumerate(acts):
        step(20 + int(55 * ai / len(acts)), f"Act {ai + 1}/{len(acts)} likh raha hai: {act.get('act', '')}")
        sc = write_act(key, topic, pl, act, res, prev, first=(ai == 0), last=(ai == len(acts) - 1))
        scenes.append(sc)
        prev = [sh.get("say", "") for sh in sc.get("shots", [])][-3:]
        time.sleep(1.0)
    step(77, "Pehle 30 second ko zabardast bana raha hai...")
    scenes[0] = punch_up(key, scenes[0], pl)
    step(82, "Fact check...")
    try:
        nfix = fact_check(key, scenes, res)
        step(85, f"Fact check: {nfix} lines theek ki.")
    except G.QuotaError:
        step(85, "Fact check skip (Gemini limit).")
    score, probs = retention_report(scenes)
    for rnd in range(2):
        if score >= 76 or not probs:
            break
        step(87 + rnd * 4, f"Retention check {score}/100 - kamzor hisse theek ho rahe hain...")
        by_scene = {}
        for i, msg in probs:
            by_scene.setdefault(i, []).append(msg)
        for i, msgs in list(by_scene.items())[:4]:
            try:
                scenes[i] = fix_scene(key, scenes[i], msgs, pl)
            except G.QuotaError:
                break
        score, probs = retention_report(scenes)
    thumbs = [t for t in (pl.get("thumbnails") or []) if isinstance(t, dict)][:3]
    titles = [t for t in (pl.get("title_options") or []) if isinstance(t, str)]
    best = pl.get("best_title") or (titles[0] if titles else topic)
    seo = pl.get("seo") or {}
    seo["titles"] = [best] + [t for t in titles if t != best]
    seo["best_title"] = best
    cast = cast_of(pl)
    data = {"title": best, "style": "witness", "topic": topic, "voice": voice, "speed": speed,
            "voice_style": "Calm, tense, intimate documentary storyteller. Slight urgency. Never cheerful, never shouting.",
            "more_visuals": True, "max_narrator": 0.0, "music": "tension", "cast": cast,
            "thumbnail_text": thumbs[0].get("text") if thumbs else topic.upper(),
            "thumbnails": [dict(t, ai_prompt=t.get("image", "")) for t in thumbs],
            "seo": seo, "scenes": scenes, "made_by": "witness-writer", "retention_score": score,
            "retention_notes": [m for _, m in probs][:8],
            "protagonist": pl.get("protagonist"), "research_sources": res.get("sources", [])}
    step(95, "Script check...")
    data, warns = SC.validate(data)
    words = sum(len(s["say"].split()) for s in data["scenes"])
    out_dir = out_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    base = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:50] or "story"
    path = os.path.join(out_dir, base + ".json")
    i = 2
    while os.path.exists(path):
        path = os.path.join(out_dir, f"{base}-{i}.json")
        i += 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    step(100, f"Tayyar: {len(data['scenes'])} acts, {words} lafz (~{words / WPM:.0f} min), retention {score}/100.")
    return path
