"""1-Minute Story Short: one true story, told in ~55 seconds, full-screen 9:16.

Same shot language as the long Witness videos (camera, size, mood, fx, clock, odds, sfx, music),
but rendered full-bleed vertical with fast cuts and big word-synced captions.

Script format (scripts/<name>.json):
{
  "format": "story_short", "title": "...", "voice": "bm_george", "speed": 1.08, "music": "tension",
  "cast": {"stanley": {"wear": "blue", "hat": "short_hair"}},
  "cover": {"text": "HE SAW THE PLANE", "shot": 0},          # thumbnail text + which shot to use
  "seo": {"title": "...", "description": "...", "tags": [...]},
  "scenes": [{"chapter": "1", "say": "...", "shots": [{"say": "...", "type": "draw", ...}]}]
}
"""
import os, json, hashlib, shutil, traceback
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from . import script as SC
from . import voice as V
from . import audio as A
from . import render as R
from . import shots as S
from . import draw as D
from . import fx as FX
from . import captions as CAP
from .pipeline import (OUT, Progress, safe_write_json, slug, plan_timeline, assign_ends, split_long, framing,
                       people_sig, shot_timing, sfx_events, camera_style, hud_states, sound_plan)

VW, VH = 1080, 1920
CAP_Y = .72          # captions sit just under the middle: clear of the HUD and of YouTube's bottom text


# ---------------------------------------------------------------------------- writer
SHORT_RULES = """You write 1-MINUTE TRUE STORY SHORTS for YouTube Shorts / TikTok, in the "Witness" style:
one real, ordinary person inside a famous event, told minute by minute.

HARD RULES
- 130-155 words of narration in total (about 55 seconds). Short sentences. Present tense.
- Second 0-2: the most shocking true moment FIRST (the hook). No intro, no "this is the story of".
- Then jump back ("Seventeen minutes earlier...") and run forward. A new beat every 3-4 seconds.
- A clock time on screen for every key beat ("clock": "9:03 AM").
- Survival odds ("odds": 0-100) that move with the danger. They are a storytelling device, keep them plausible.
- RETENTION ENGINE (checked by code):
  * 0-2 s: the most dangerous true moment (tension 9-10) + clock + odds. Shot 1 is tagged "loop": "plant:L1"
    (the question the whole short answers: will he get out?).
  * by 8 s: a second loop "plant:L2" (a smaller mystery: why didn't he leave? who heard him?).
  * ~45-55% (25-30 s): the RE-HOOK shot, "rehook": true - a sudden twist that raises the stakes ("Then a stranger
    hears him.", "The stairs below are on fire."), tension jumps 3+ points.
  * a FALSE RELIEF just before the re-hook (tension drops 2+ points).
  * climax at 75-90%, then "pay:L1"; "pay:L2" earlier or in the last line.
  * Every shot gets "tension": 1-10.
- The ending is a twist or a gut-punch fact, in one line. The last line should make people replay or comment
  (best: it echoes the first line, so the loop restarts seamlessly).
- Only true, checkable facts. If unsure of a detail, leave it out. No gore, no bodies, respectful tone.
- 12-18 shots. Each shot has its own "say" (one sentence or half a sentence, 4-14 words).

VISUALS (each shot)
- "type": "draw" (people + props on a background), "big" (huge text, 1-3 words), or "card" (black card: "text" + "sub").
- draw shots: "bg", "people": [{"who": cast_key, "pose", "face"}], "props": [...], "camera": push|pull|pan_left|pan_right|static,
  "size": establishing|medium|close_up, "mood": normal|night|fire|smoke|dark|danger|flashback|dawn,
  "fx": [shake|smoke|ash|dust|embers|flicker|sparks|rain], "sfx": [boom|impact|alarm|crowd|heartbeat|whoosh|rumble|glass],
  "music": calm|tension|danger|sad|hope|silence, "transition": flash|whip|fade.
- poses: stand, run, scared, point, sit, crossed, think, wave, walk, lean, hold, carry, lie, look, present.
- ACTING: people can react on a word: {"who":"k","pose":"stand","face":"neutral","react":"shocked","react_pose":"scared","at":"plane"}
  and move: "move": duck | fall | jump | enter_left | enter_right | exit_left | exit_right | approach | tremble.
- CAMERA extra: "camera": crash | tilt_up | tilt_down, "punch": "word", "shake_at": "word", "dutch": "left".
- LIGHT: "light": fire_left | fire_below | window | moon | lamp | candle | spot | emergency | torch, "darkness": 0-0.9;
  fx also: fire_glow, fog, blackout, heavy_rain, alarm_light, water_rise (+ "water_from"/"water_to" 0-1).
- PROPS as objects for big moments: {"name":"airplane","at":"window","size":1.6,"anim":"approach"} (approach, fall, slide_left, rise, sink, shake).
- faces: neutral, happy, sad, scared, shocked, worried, angry, thinking, sweating.
""" + "{shot_doc}" + """

Return ONLY JSON:
{"title": "<= 60 chars, shocking + curious", "music": "tension",
 "cast": {"<key>": {"wear": "<color>", "hat": "<hair or hat>"}},
 "cover": {"text": "2-4 WORDS FOR THE THUMBNAIL", "shot": <index of the best shot for the cover>},
 "seo": {"title": "...", "description": "2 lines + 3 hashtags incl #shorts", "tags": ["...", "..."]},
 "scenes": [{"chapter": "1", "shots": [{"say": "...", "type": "draw", ...}, ...]}]}
"""


def write(key, topic, voice="g:Puck", speed=1.08, out_dir=None, progress=None):
    from . import gemini
    from . import story
    say = progress or (lambda *a: None)
    say("Research")
    facts = story.research(key, topic) if hasattr(story, "research") else ""
    say("Writing the 1-minute story")
    prompt = SHORT_RULES.replace("{shot_doc}", story.shot_doc() if hasattr(story, "shot_doc") else "") + \
        f"\n\nTOPIC: {topic}\n\nVERIFIED FACTS TO USE:\n{facts}\n"
    txt = gemini.generate(key, prompt, temperature=0.9)
    data = SC.parse_json_text(txt)
    data = normalize(data)
    for _ in range(2):
        pp = short_problems(data)
        if not pp:
            break
        say(f"Retention check: {len(pp)} fixes")
        data = fix_short(key, data, pp)
    data["voice"], data["speed"] = voice, float(speed)
    data["voice_style"] = data.get("voice_style") or "Tense, gripping true-story narrator. Fast but clear. Serious and respectful, never cheerful."
    out_dir = out_dir or os.path.join(os.path.dirname(OUT), "scripts")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "short-" + slug(topic, 40) + ".json")
    safe_write_json(path, data)
    return path, data


def short_problems(data):
    """Local retention checks for a 1-minute story."""
    shots = [s for sc in data.get("scenes", []) for s in sc.get("shots", []) if S.norm_type(s.get("type")) != "cta"]
    probs = []
    n = len(shots)
    words = sum(len(str(s.get("say", "")).split()) for s in shots)
    if words < 120 or words > 165:
        probs.append(f"narration is {words} words; it must be 130-155 (about 55 seconds)")
    if n < 10:
        probs.append("fewer than 10 shots: cut faster (a new picture every 3-4 seconds)")
    if not shots:
        return ["no shots"]
    if not (shots[0].get("clock") or shots[0].get("odds") is not None):
        probs.append("shot 1 needs a clock time and survival odds")
    tags = [str(s.get("loop") or "") for s in shots]
    if not any(t.startswith("plant:") for t in tags[:3]):
        probs.append("plant the main loop (loop: plant:L1) in the first 3 shots")
    if not any(t.startswith("pay:") for t in tags[int(n * .6):]):
        probs.append("pay the main loop (loop: pay:L1) near the end")
    rh = [k for k, s in enumerate(shots) if s.get("rehook")]
    if not rh or not (n * .35 <= rh[0] <= n * .65):
        probs.append("add the mid re-hook shot (rehook: true) at 45-55% of the short")
    for k, s in enumerate(shots):
        if len(str(s.get("say", "")).split()) > 16:
            probs.append(f"shot {k} line is too long (max 14 words)")
    return probs


def fix_short(key, data, probs):
    from . import gemini
    p = f"""Fix this 1-minute true-story short so it passes these checks: {json.dumps(probs)}
Keep the facts and the JSON shape. Return ONLY the full JSON.
{json.dumps(data, ensure_ascii=False)}"""
    try:
        js = SC.parse_json_text(gemini.generate(key, p, temperature=0.6))
        if isinstance(js, dict) and js.get("scenes"):
            return normalize(js)
    except Exception:
        pass
    return data


def normalize(data):
    """Make any short script safe to render."""
    data["format"] = "story_short"
    data.setdefault("style", "witness")
    data["max_narrator"] = 0
    scenes = data.get("scenes") or []
    if not scenes and data.get("shots"):
        scenes = [{"chapter": "1", "shots": data["shots"]}]
    for i, sc in enumerate(scenes):
        sc.setdefault("chapter", str(i + 1))
        sc["shots"] = [s for s in sc.get("shots", []) if isinstance(s, dict) and (s.get("say") or "").strip()]
        sc["say"] = " ".join(s["say"].strip() for s in sc["shots"])
    data["scenes"] = [sc for sc in scenes if sc["shots"]]
    if data.get("cta", True) is not False and data["scenes"]:
        last = data["scenes"][-1]["shots"]
        if S.norm_type(last[-1].get("type")) != "cta":
            cast = data.get("cast") or {}
            hero = next(iter(cast.values()), {}) if isinstance(cast, dict) else {}
            last.append({"type": "cta", "say": data.get("cta_say") or "Want the full video? Comment below. And subscribe.",
                         "text": "WANT THE FULL VIDEO?", "sub": "COMMENT BELOW", "hud": False, "music": "hope",
                         "people": [{"wear": hero.get("wear"), "hat": hero.get("hat")}], "sfx": ["ding"]})
            data["scenes"][-1]["say"] = " ".join(x["say"].strip() for x in last)
    return data


# ---------------------------------------------------------------------------- cover / thumbnails
def _shot_image(shot, w, h, zoom=1.0):
    src = R.ShotSource(shot, w, h, seed=3, timing=None)
    st = R.frame_states(shot, 2, None, 3)
    img = src.compose(src.get(*st[0]), 90).convert("RGB")
    img = img.resize((w, h), Image.LANCZOS)
    if zoom > 1:
        fx_, fy_ = src.focus
        cw, ch = w / zoom, h / zoom
        x0 = max(0, min(w - cw, fx_ * w - cw / 2))
        y0 = max(0, min(h - ch, fy_ * h - ch * .45))
        img = img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((w, h), Image.LANCZOS)
    return img


def _big_text(img, text, box, align="center", sub=None):
    """Huge Bangers title, white with yellow last line, thick black outline + soft shadow."""
    W, H = img.size
    x0, y0, mw, mh = box
    words = text.upper().split()
    lines = []
    if len(words) <= 2:
        lines = [" ".join(words)]
    else:
        half = (len(words) + 1) // 2
        lines = [" ".join(words[:half]), " ".join(words[half:])]
    size = int(H * .2)
    while size > 30:
        f = D.font("bangers", size)
        if max(f.getlength(l) for l in lines) <= mw and len(lines) * size * .95 <= mh:
            break
        size -= 4
    f = D.font("bangers", size)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ds, dl = ImageDraw.Draw(sh), ImageDraw.Draw(lay)
    for i, l in enumerate(lines):
        lw_ = f.getlength(l)
        x = x0 + (mw - lw_) / 2 if align == "center" else x0
        y = y0 + i * size * .95
        ds.text((x + 10, y + 14), l, font=f, fill=(0, 0, 0, 200), stroke_width=int(size * .09), stroke_fill=(0, 0, 0, 200))
        col = D.YELLOW if i == len(lines) - 1 else (255, 255, 255)
        dl.text((x, y), l, font=f, fill=col, stroke_width=int(size * .08), stroke_fill=D.INK)
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    out = Image.alpha_composite(img.convert("RGBA"), sh)
    out = Image.alpha_composite(out, lay)
    if sub:
        d = ImageDraw.Draw(out)
        fs = D.font("oswald", int(size * .32), "Medium")
        tw = d.textlength(sub.upper(), font=fs)
        yy = y0 + len(lines) * size * .95 + size * .12
        bx = x0 + (mw - tw) / 2 if align == "center" else x0
        d.rounded_rectangle([bx - 22, yy - 8, bx + tw + 22, yy + size * .42], 12, fill=(214, 40, 36))
        d.text((bx, yy), sub.upper(), font=fs, fill=(255, 255, 255))
    return out.convert("RGB")


def _grade(img, mood):
    img = FX.grade(img, mood or "danger", 1.0)
    img = ImageEnhance.Contrast(img).enhance(1.12)
    return ImageEnhance.Color(img).enhance(1.18)


def _shade(img, top=True, strength=170):
    W, H = img.size
    m = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(m)
    if top:
        d.rectangle([0, 0, W, int(H * .36)], fill=strength)
    else:
        d.rectangle([int(W * .5), 0, W, H], fill=strength)
    m = m.filter(ImageFilter.GaussianBlur(int(H * .06)))
    return Image.composite(Image.new("RGB", img.size, (0, 0, 0)), img, m)


def make_covers(data, folder):
    """cover_vertical.jpg (Shorts cover frame, 1080x1920) + thumbnail_16x9.jpg (1280x720)."""
    allshots = [s for sc in data["scenes"] for s in sc["shots"]]
    cov = data.get("cover") or {}
    k = cov.get("shot", 0)
    shot = dict(allshots[k if isinstance(k, int) and 0 <= k < len(allshots) else 0])
    shot.pop("text", None)
    shot.pop("label", None)
    text = cov.get("text") or data.get("title", "")[:24]
    sub = cov.get("sub")
    v = _grade(_shot_image(shot, VW, VH, 1.08), shot.get("mood"))
    v = _shade(v, top=True)
    v = _big_text(v, text, (60, VH * .07, VW - 120, VH * .26), sub=sub)
    if shot.get("clock"):
        v = FX.hud(v, clock=shot.get("clock"), odds=None)
    p1 = os.path.join(folder, "cover_vertical.jpg")
    v.save(p1, quality=93)
    h = _grade(_shot_image(shot, 1920, 1080, 1.35), shot.get("mood"))
    h = _shade(h, top=False)
    h = _big_text(h, text, (1920 * .5, 1080 * .12, 1920 * .46, 1080 * .6), sub=sub)
    h = h.resize((1280, 720), Image.LANCZOS)
    p2 = os.path.join(folder, "thumbnail_16x9.jpg")
    h.save(p2, quality=93)
    return [p1, p2]


# ---------------------------------------------------------------------------- render
def make_short(script_path, settings=None, out_name=None, log=print):
    settings = settings or {}
    A.set_levels(settings)
    data = normalize(SC.read_json(script_path))
    steps = ["Reading", "Voice", "Planning shots", "Drawing frames", "Sound", "Joining", "Cover + info"]
    name = out_name or ("short-" + slug(os.path.splitext(os.path.basename(script_path))[0], 50))
    folder = os.path.join(OUT, name)
    pr = Progress(folder, steps)
    try:
        pr.set(0)
        res = str(settings.get("resolution") or data.get("resolution") or "1080").lower()
        global VW, VH
        VW, VH = (2160, 3840) if res in ("4k", "2160", "2160p", "uhd") else (1080, 1920)
        cast = data.get("cast") or {}
        for sc in data["scenes"]:
            for sh in sc["shots"]:
                try:
                    SC.apply_cast(sh, cast)
                except Exception:
                    pass
        voice, speed = data.get("voice", "g:Puck"), float(data.get("speed", 1.08))
        if settings.get("voice") and settings.get("voice_override"):
            voice = settings["voice"]
        V.GEMINI_KEY = settings.get("gemini_key") or V.GEMINI_KEY
        V.set_keys(settings)
        if data.get("voice_style"):
            V.GEMINI_STYLE = data["voice_style"]
        pr.set(1)
        texts = [sc["say"] for sc in data["scenes"]]
        try:
            audio, words = V.narrate(texts, voice, speed, gap=0.12, chunk_gaps=[0.1] * len(texts))
        except V.GeminiVoiceFailed as e:
            log(f"NOTE: Gemini voice failed ({str(e)[:100]}), using Kokoro bm_george.")
            audio, words = V.narrate(texts, "bm_george", speed, gap=0.12, chunk_gaps=[0.1] * len(texts))
        lead, tail = 0.08, 1.2
        audio = np.concatenate([np.zeros(int(lead * V.SR), np.float32), audio, np.zeros(int(tail * V.SR), np.float32)])
        for w in words:
            w["s"] += lead
            w["e"] += lead
        total = len(audio) / V.SR
        pr.set(2, 0, f"{total:.1f}s")
        flat = plan_timeline(data, words)
        flat = assign_ends(flat, total)
        flat = split_long(flat, max_len=3.4)
        groups = R.caption_groups(words, max_words=3, max_chars=16)
        work = os.path.join(folder, "_work")
        os.makedirs(work, exist_ok=True)
        huds = hud_states(flat, data)
        tasks, prev_sig, run_len, prev_scene = [], None, 0, -1
        for i, f in enumerate(flat):
            n = f["f1"] - f["f0"]
            cam, pop = camera_style(i, f)
            if not f["shot"].get("camera") and not f.get("part"):
                cam = ("push", "in", "pan_right", "pull")[i % 4] if S.norm_type(f["shot"].get("type")) == "draw" else cam
            timing = shot_timing(f)
            sig = people_sig(f["shot"])
            same = bool(sig and sig == prev_sig)
            timing["enter"] = not (f.get("part") or same)
            run_len = (run_len + 1) if same and not f.get("part") else (run_len if f.get("part") else 0)
            timing["frame"] = framing(f["shot"], run_len, f.get("part", 0))
            prev_sig = sig
            t0 = f["f0"] / R.FPS
            mine = [g for g in groups if g[-1]["e"] + .7 >= t0 and g[0]["s"] - .1 <= f["f1"] / R.FPS]
            if S.norm_type(f["shot"].get("type")) in ("card", "big", "cta"):
                mine = []                                  # the words are already big on screen
            key = hashlib.sha1((json.dumps(f["shot"], sort_keys=True) + json.dumps(timing) + json.dumps(mine) +
                                f"ss1{n}{cam}{pop}{f['f0']}" + json.dumps(huds[i], sort_keys=True)).encode()).hexdigest()[:10]
            tasks.append(dict(idx=i, shot=f["shot"], frames=n, W=VW, H=VH, seed=i * 7 + 1, cam=cam, pop=pop,
                              env=R.mouth_envelope(audio, t0, n), out=os.path.join(work, f"seg_{i:04d}_{key}.mp4"),
                              reuse=True, stopfile=pr.stop, ai_path=None, timing=timing, transition=False,
                              t0=t0, hud=huds[i], groups=mine, cap_y=CAP_Y, crf=19))
            prev_scene = f["scene"]
        pr.set(3, 0, f"{len(tasks)} shots")
        res = R.run_pool(tasks, progress=lambda fr: pr.set(3, fr, f"{int(fr * len(tasks))}/{len(tasks)} shots"))
        segs = [res[i] for i in range(len(tasks))]
        pr.set(4)
        evs = [(t, k) for (t, k) in sfx_events(flat) if k != "whoosh"]
        for f in flat:
            if not f.get("part") and (f["shot"].get("transition") or "") in ("whip", "flash"):
                evs.append((max(0.0, f["f0"] / R.FPS - .12), "whoosh"))
        last = -9.0
        for tk in tasks:
            for (te, kind) in R.segment_events(tk["out"]):
                ta = flat[tk["idx"]]["f0"] / R.FPS + te
                if ta - last > .35:
                    evs.append((ta, "soft"))
                    last = ta
        moods, amb = sound_plan(flat, data)
        mixd = A.mix(audio, sorted(evs), music_db=-21.0, seed=3, moods=moods, ambience=amb)
        wav = os.path.join(work, "audio.wav")
        A.write_wav(wav, mixd)
        pr.set(5)
        mp4 = os.path.join(folder, "short.mp4")
        R.concat(segs, wav, mp4, work)
        pr.set(6)
        CAP.write_srt(words, os.path.join(folder, "short.srt"))
        VW, VH = 1080, 1920
        covers = make_covers(data, folder)
        seo = data.get("seo") or {}
        title = (seo.get("title") or data.get("title") or "")[:100]
        desc = seo.get("description") or title
        if "#shorts" not in desc.lower():
            desc += "\n\n#shorts"
        tags = seo.get("tags") or []
        with open(os.path.join(folder, "info.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"TITLE:\n{title}\n\nDESCRIPTION:\n{desc}\n\nTAGS:\n{', '.join(tags)}\n\n"
                     f"COVER: pick the first frame or upload cover_vertical.jpg. thumbnail_16x9.jpg is for the long-video page / community post.\n"
                     f"Length: {total:.1f} s\n")
        shutil.rmtree(work, ignore_errors=True)
        meta = dict(title=title, duration=round(total, 1), shots=len(flat), covers=[os.path.basename(c) for c in covers])
        safe_write_json(os.path.join(folder, "meta.json"), meta)
        pr.finish(dict(folder=folder, **meta))
        log(f"DONE: {folder}")
        return folder
    except KeyboardInterrupt:
        pr.finish(error="Stopped.")
        raise
    except Exception as e:
        pr.finish(error=str(e))
        traceback.print_exc()
        raise
