"""Studio pipeline: studio script -> finished long video folder.

Script format (scripts/<name>.json):
{
 "format": "studio", "title": "...", "topic": "...",
 "narrator": {"voice": "g:Charon", "style": "warm, curious documentary storyteller", "kokoro": "bm_george"},
 "cast": {"warren": {"name": "Warren Buffett", "look": {...chars.py look...}, "ages": {"kid": {...}, "young": {...}},
                     "voice": "g:Algenib", "style": "dry, folksy, Nebraska humour", "kokoro": "am_adam"}},
 "chapters": [{"title": "The Paperboy", "sub": "Omaha, 1941", "shots": [SHOT, ...]}],
 "seo": {"title": "", "description": "", "tags": []}, "thumbnail": {"text": "", "shot": 0}
}
SHOT = {"say": "spoken line", "speaker": "narrator" | cast key,
        "set": preset | {spec}, "sign": "SIGN TEXT", "time": "day|night|dusk",
        "cast": [{"who": key, "age": "kid|young|adult|old", "x": 0..1, "pose": ..., "face": ..., "hold": "burger",
                  "do": "enter_left|enter_right|exit_left|exit_right|walk_to:0.6|jump|sit|turn|tremble|duck|fall",
                  "at": "word", "react": "shocked", "react_pose": "scared", "behind": true, "depth": "back"}],
        "items": [{"kind": "prop", "name": "burger", "x": .6, "y": .6, "size": .14, "at": "burger", "anim": "pop|fall|slide_left|grow"},
                  {"kind": "tag|label|note|stamp|speech|thought|price|big|calendar|ticker", "text": "...", "on": key | {"x","y"}, "at": "word"},
                  {"kind": "newspaper|document|check|chart|list", ...}],
        "full": {"kind": "chart|newspaper|document|check|list", ...}   (a full-screen paper/chart shot),
        "type": "card", "card": "Chapter title", "sub": "...",          (black handwritten card)
        "camera": "auto|wide|push|pull|pan_left|pan_right|crash|tilt_up|tilt_down|static|close:<who>",
        "mood", "fx", "light", "sfx", "music", "transition"}
"""
import subprocess, os, json, re, time, shutil, hashlib, traceback
import numpy as np
from .. import voice as V
from .. import audio as A
from .. import render as R
from .. import script as SC
from .. import captions as CAP
from ..pipeline import OUT, Progress, safe_write_json, slug
from . import stage as SG
from . import genart as GA

SC_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FPS = 30
KOKORO_MEN = ["am_michael", "am_adam", "am_eric", "am_liam", "am_onyx", "am_fenrir", "bm_lewis", "bm_fable"]
KOKORO_WOMEN = ["af_heart", "af_bella", "af_nicole", "bf_emma"]
GEMINI_MEN = ["g:Charon", "g:Algenib", "g:Iapetus", "g:Achird", "g:Orus", "g:Sadaltager", "g:Zubenelgenubi", "g:Puck"]
GEMINI_WOMEN = ["g:Kore", "g:Aoede", "g:Sulafat", "g:Leda"]


# ------------------------------------------------------------------ script
def load(path):
    data = SC.read_json(path)
    return normalize(data)


_URS = re.compile("[\u0600-\u06ff]")


def roman_guard(data):
    """Urdu videos: nothing in Urdu script may appear ON SCREEN (viewers read Roman Urdu / English).
    Last safety net after the writer rules: Urdu-script signs/headlines fall back, such text items are dropped."""
    if str(data.get("lang")) != "ur":
        return 0
    n = 0
    u = lambda v: isinstance(v, str) and bool(_URS.search(v))
    def bad(o):
        if isinstance(o, dict):
            return any(bad(v) for k, v in o.items() if k not in ("at", "on", "say", "who"))
        if isinstance(o, list):
            return any(bad(v) for v in o)
        return u(o)
    for k in ("show", "headline", "cta_text", "cta_sub"):
        if u(data.get(k)):
            data[k] = {"show": "PAISA TALK", "cta_text": "Aap kya karte?", "cta_sub": "Comment mein batayein"}.get(k, "")
            n += 1
    for ci, ch in enumerate(data.get("chapters") or []):
        for k in ("title", "sub"):
            if u(ch.get(k)):
                ch[k] = f"Hissa {ci + 1}" if k == "title" else ""
        for sh in ch.get("shots") or []:
            if not isinstance(sh, dict):
                continue
            for k in ("sign", "head", "card", "sub", "text"):
                if u(sh.get(k)):
                    sh[k] = (data.get("show") or "PAISA TALK") if k == "sign" else (f"Hissa {ci + 1}" if k == "card" else "")
                    n += 1
            its = sh.get("items") or []
            keep = [it for it in its if not bad(it)]
            n += len(its) - len(keep)
            sh["items"] = keep
            if sh.get("full") and bad(sh["full"]):
                sh.pop("full")
                n += 1
    return n


def normalize(data):
    data["format"] = "studio"
    from .writer import clean_plan
    fixed = clean_plan({"cast": data.get("cast") or {}, "narrator": data.get("narrator"), "thumbnail": data.get("thumbnail"),
                        "seo": data.get("seo")})
    cast = fixed["cast"]
    data["cast"] = cast
    data["narrator"] = fixed["narrator"] or {"voice": "g:Charon", "kokoro": "bm_george"}
    data["thumbnail"], data["seo"] = fixed["thumbnail"], fixed["seo"]
    if not isinstance(data.get("tiktok"), dict):
        data["tiktok"] = {}
    chapters = data.get("chapters") or []
    if not chapters and data.get("shots"):
        chapters = [{"title": "", "shots": data["shots"]}]
    out = []
    for ch in chapters:
        if not isinstance(ch, dict):
            continue
        shots = []
        for sh in ch.get("shots") or []:
            if not isinstance(sh, dict):
                continue
            sh["say"] = str(sh.get("say") or "").strip()
            sp = str(sh.get("speaker") or "narrator").lower()
            sh["speaker"] = sp if (sp in cast or sp == "narrator") else "narrator"
            if sh.get("card") and not sh.get("type"):
                sh["type"] = "card"
            shots.append(sh)
        if shots:
            out.append(dict(ch, shots=shots))
    data["chapters"] = out
    tiktok = str(data.get("platform") or "").lower() == "tiktok"
    if tiktok:
        data["vertical"] = True
    if data.get("vertical") and data.get("cta", True) is not False and out:
        last = out[-1]["shots"]
        if str(last[-1].get("type")) != "cta":
            if tiktok:
                # no platform words at all (the same file is posted on TikTok AND YouTube Shorts)
                part, parts = int(data.get("part") or 1), int(data.get("parts") or 1)
                if str(data.get("lang")) == "ur":
                    if parts > part:
                        cta = {"say": data.get("cta_say") or "اگلا حصہ چاہیے؟ کمنٹ میں لکھیں۔",
                               "text": data.get("cta_text") or f"PART {part + 1}?", "sub": data.get("cta_sub") or "Comment karein"}
                    else:
                        cta = {"say": data.get("cta_say") or "آپ ہوتے تو کیا کرتے؟ کمنٹ میں بتائیں۔",
                               "text": data.get("cta_text") or "Aap kya karte?", "sub": data.get("cta_sub") or "Comment mein batayein"}
                elif parts > part:
                    nxt = part + 1
                    cta = {"say": data.get("cta_say") or f"Part {nxt} is next. Comment {nxt} if you want it.",
                           "text": data.get("cta_text") or f"PART {nxt}?", "sub": data.get("cta_sub") or f'COMMENT "{nxt}"'}
                else:
                    cta = {"say": data.get("cta_say") or "What would you have done? Tell me in the comments.",
                           "text": data.get("cta_text") or "WHAT WOULD YOU DO?", "sub": data.get("cta_sub") or "COMMENT BELOW"}
                who = "leo" if (data.get("tiktok_format") == "podcast" and "leo" in cast) else "narrator"
                last.append(dict(cta, type="cta", speaker=who, button=False, sfx=["ding"]))
            else:
                last.append({"type": "cta", "say": data.get("cta_say") or "Want the full video? Comment below. And subscribe.",
                             "speaker": "narrator", "text": "WANT THE FULL VIDEO?", "sub": "COMMENT BELOW", "sfx": ["ding"]})
    # auto voices for anyone without one (different voice per character)
    used = set()
    nar = data.setdefault("narrator", {})
    nar.setdefault("voice", "g:Charon")
    nar.setdefault("kokoro", "bm_george")
    used.add(nar["voice"])
    used.add(nar["kokoro"])
    for k, c in cast.items():
        look = c.get("look") or {}
        fem = bool(look.get("female")) or str(c.get("gender", "")).lower().startswith("f")
        if not c.get("voice"):
            pool = GEMINI_WOMEN if fem else GEMINI_MEN
            c["voice"] = next((v for v in pool if v not in used), pool[0])
        used.add(c["voice"])
        if not c.get("kokoro"):
            pool = KOKORO_WOMEN if fem else KOKORO_MEN
            c["kokoro"] = next((v for v in pool if v not in used), pool[0])
        used.add(c["kokoro"])
    roman_guard(data)
    return data


PODCAST_CLOSE = ("close", "closeup", "close_up", "face")


def direct_vertical(sh, data, seen, first):
    """Decide how a shot is laid out on a phone screen. Returns (shot, extra task fields)."""
    if sh.get("type") in ("card", "cta"):
        return sh, {}
    cast = [c for c in (sh.get("cast") or []) if isinstance(c, dict) and c.get("who")]
    cam = str(sh.get("camera") or "auto").lower()
    cam_kind, _, cam_who = cam.partition(":")
    setname = sh.get("set") if isinstance(sh.get("set"), str) else ""
    podcast = str(setname or "").startswith("podcast") and not sh.get("full") and not sh.get("vo")
    sp = sh.get("speaker") or "narrator"
    names = {k: (v.get("name") or k) for k, v in (data.get("cast") or {}).items()}
    brand = str(data.get("show") or data.get("brand") or "")
    if podcast and cast:
        hosts = [c["who"] for c in sorted(cast, key=lambda c: float(c.get("x", .5)))]
        if len(hosts) >= 2 and cam_kind in ("two_shot", "wide", "auto", "medium", "establishing", "static", "pull"):
            return sh, dict(layout="split", pair=(hosts[0], hosts[1]), cap_y=.5)
        who = cam_who if cam_who in hosts else (sp if sp in hosts else hosts[0])
        one = dict(next(c for c in cast if c["who"] == who), x=.5)
        sh2 = dict(sh, cast=[one], camera="close:" + who)
        ex = dict(layout="single", cap_y=.72)
        if who not in seen:
            seen.add(who)
            ex["tag"] = names.get(who, who)
        return sh2, ex
    wide = cam_kind in ("wide", "establishing", "full")
    if sh.get("full") or len(cast) >= 2 or wide or not cast:
        head = sh.get("head") or (data.get("headline") if first else "") or ""
        if not head:
            for it in sh.get("items") or []:
                if isinstance(it, dict) and it.get("kind") in ("calendar",) and it.get("text"):
                    head = str(it["text"])
        return sh, dict(layout="panel", head=head or data.get("headline") or "", brand=brand, cap_y=.7)
    return sh, dict(layout="single", cap_y=.72)


def flat_shots(data):
    out = []
    for ci, ch in enumerate(data["chapters"]):
        for k, sh in enumerate(ch["shots"]):
            out.append(dict(shot=sh, chapter=ci, k=k))
    return out


# ------------------------------------------------------------------ voices (each speaker with their own voice)
def _age_of(shot, speaker):
    for c in shot.get("cast") or []:
        if isinstance(c, dict) and c.get("who") == speaker:
            return str(c.get("age") or "")
    return ""


def _voice_for(data, speaker, gemini_ok, age=""):
    if speaker == "narrator":
        c = data["narrator"]
    else:
        c = data["cast"].get(speaker) or data["narrator"]
    v = c.get("voice") or "bm_george"
    kok = c.get("kokoro") or "bm_george"
    if age in ("kid", "child", "teen") and speaker != "narrator":
        v = c.get("kid_voice") or v
        kok = c.get("kid_kokoro") or kok
    ur = str(data.get("lang")) == "ur"
    prov = str(data.get("voice_provider") or "")
    pre = v.split(":", 1)[0] if ":" in v else ""
    if ur and prov in ("gc", "az", "ms") and pre in ("g", "gc", "az", "ms") and pre != prov:
        v = prov + ":" + v.split(":", 1)[1]      # Urdu on Google Cloud / Azure / free Microsoft voices
    if v.startswith("g:") and not gemini_ok:
        v = (("gc:" if V.GC_KEY else "ms:") + v[2:]) if ur else kok   # Urdu: Kokoro can't, the cloud / free voices can
    style = c.get("style") or ("calm, warm documentary storyteller" if speaker == "narrator" else "natural, in character")
    if age in ("kid", "child"):
        style += ", sounding like an excited young kid"
    return v, style, kok


def make_audio(data, flat, settings, log=print, progress=None):
    """One voice family per video: if Gemini ran out half way and the free Microsoft voices finished the job,
    the Gemini lines are redone with Microsoft too (same person = same voice all video long)."""
    V.USED.clear()
    V.DEAD.clear()
    out = _make_audio_once(data, flat, settings, log, progress)
    if str(data.get("lang")) == "ur" and "ms" in V.USED and len(V.USED) > 1:
        log("NOTE: awaaz beech mein Microsoft (free) par gayi - poori video ek jaisi awaaz ke liye sab lines Microsoft se.")
        d2 = dict(data, voice_provider="ms")
        V.USED.clear()
        out = _make_audio_once(d2, flat, settings, log, progress)
    return out


def _make_audio_once(data, flat, settings, log=print, progress=None):
    """Returns (audio24, words) where every word has 'shot' = index in flat, plus speaker spans."""
    speed = float(data.get("speed", settings.get("speed") or 1.0))
    gem = bool(settings.get("gemini_key"))
    V.GEMINI_KEY = settings.get("gemini_key") or V.GEMINI_KEY
    V.set_keys(settings)
    pieces, words, t = [], [], 0.0
    spans = []
    i = 0
    n = len(flat)
    prev_sp = None
    while i < n:
        sh = flat[i]["shot"]
        sp = sh.get("speaker", "narrator")
        if not sh.get("say"):
            hold = float(sh.get("hold", 2.2 if sh.get("type") == "card" else .8))
            pieces.append(np.zeros(int(hold * V.SR), np.float32))
            flat[i]["t_start"], flat[i]["t_end"] = t, t + hold
            t += hold
            i += 1
            continue
        j = i
        age = _age_of(sh, sp)
        while j + 1 < n and flat[j + 1]["shot"].get("say") and flat[j + 1]["shot"].get("speaker", "narrator") == sp and \
                flat[j + 1]["shot"].get("type") != "card" and sh.get("type") != "card" and (j + 1 - i) < 12 and \
                _age_of(flat[j + 1]["shot"], sp) == age:
            j += 1
        texts = [flat[q]["shot"]["say"] for q in range(i, j + 1)]
        voice, style, fallback = _voice_for(data, sp, gem, age)
        V.GEMINI_STYLE = style
        gap_before = .25 if prev_sp is not None and prev_sp != sp else .12
        if data.get("tiktok_format") == "podcast" or data.get("snappy"):
            gap_before = .08            # podcast clips: people answer fast, no dead air
        if prev_sp is not None:
            pieces.append(np.zeros(int(gap_before * V.SR), np.float32))
            t += gap_before
        try:
            who = data["narrator"] if sp == "narrator" else (data["cast"].get(sp) or {})
            spd = float(who.get("speed") or speed)
            a, ws = V.narrate([" ".join(texts)], voice, spd, gap=.16, chunk_gaps=[0.0])
        except V.GeminiVoiceFailed as e:
            if str(data.get("lang")) == "ur":
                done = sum(1 for f_ in flat[:i] if f_["shot"].get("say"))
                total_ = sum(1 for f_ in flat if f_["shot"].get("say"))
                if isinstance(e, V.GeminiQuota) and not (V.GC_KEY or V.AZ_KEY) and False:
                    raise RuntimeError(
                        f"Gemini ki free awaaz din mein sirf ~10-15 lines banati hai ({done}/{total_} ban chuki, save hain). "
                        "Lambi video ke liye Google Cloud ya Azure key ZAROORI hai - Settings mein abhi koi nahi. "
                        "Google Cloud: console.cloud.google.com -> billing ON -> 'Cloud Text-to-Speech API' enable -> "
                        "Credentials -> Create API key -> InkEngine Settings mein 'Google Cloud key' -> Save -> dobara Make "
                        "(bani hui lines dobara nahi banengi).")
                raise RuntimeError(
                    f"Urdu awaaz nahi bani ({done}/{total_} lines ban chuki, save hain - dobara Make par wahin se aage). "
                    "Urdu page par 'Awaaz kahan se banegi' mein 'Free (Microsoft, bina key)' chuno aur dobara Make dabao. "
                    "Agar wo bhi na chale to internet check karo / thori dair baad try karo. Detail: " + str(e)[:220])
            log(f"NOTE: Gemini voice for '{sp}' failed ({str(e)[:80]}). Using Kokoro {fallback}.")
            gem = False
            a, ws = V.narrate([" ".join(texts)], fallback, spd, gap=.16, chunk_gaps=[0.0])
        # map words back to shots
        counts = [len(x.split()) for x in texts]
        q, left = i, counts[0]
        for w in ws:
            while left <= 0 and q < j:
                q += 1
                left = counts[q - i]
            words.append(dict(w=w["w"], s=t + w["s"], e=t + w["e"], shot=q))
            left -= 1
        spans.append((t, t + len(a) / V.SR, sp))
        pieces.append(a)
        t += len(a) / V.SR
        prev_sp = sp
        i = j + 1
        if progress:
            progress(i / n)
    pieces.append(np.zeros(int(1.2 * V.SR), np.float32))
    audio = np.concatenate(pieces) if pieces else np.zeros(V.SR, np.float32)
    return audio, words, spans


def timeline(flat, words, total):
    by = {}
    for w in words:
        by.setdefault(w["shot"], []).append(w)
    for i, f in enumerate(flat):
        ws = by.get(i)
        if ws:
            f["t_start"] = ws[0]["s"] - .08
            f["words"] = ws
        else:
            f.setdefault("words", [])
    for i, f in enumerate(flat):
        if "t_start" not in f:
            f["t_start"] = flat[i - 1]["t_start"] + .5 if i else 0.0
    flat[0]["t_start"] = 0.0
    for i, f in enumerate(flat):
        f["t_end"] = flat[i + 1]["t_start"] if i + 1 < len(flat) else total
        f["f0"] = int(round(f["t_start"] * FPS))
    for i, f in enumerate(flat):
        f["f1"] = flat[i + 1]["f0"] if i + 1 < len(flat) else int(round(total * FPS))
    return [f for f in flat if f["f1"] > f["f0"]]


# ------------------------------------------------------------------ render pool
def run_pool(tasks, progress=None):
    from concurrent.futures import ProcessPoolExecutor, as_completed
    from concurrent.futures.process import BrokenProcessPool
    procs = R.safe_procs(tasks)
    res, done = {}, 0
    left = list(tasks)
    while left:
        try:
            with ProcessPoolExecutor(max_workers=procs) as ex:
                futs = [ex.submit(SG.render_shot, t) for t in left]
                for fu in as_completed(futs):
                    i, o = fu.result()
                    res[i] = o
                    done += 1
                    if progress:
                        progress(done / len(tasks))
            left = []
        except BrokenProcessPool:
            left = [t for t in left if t["idx"] not in res]
            if procs == 1:
                raise RuntimeError("Computer ki RAM kam pad gayi. 1080p chunein ya doosre programs band karein.")
            procs = max(1, procs // 2)
    return res


# ------------------------------------------------------------------ main
def make_video(script_path, settings=None, out_name=None, preview=False, log=print):
    settings = settings or {}
    data = load(script_path)
    steps = ["Reading script", "New drawings (objects)", "Voices (every character)", "Planning shots", "Drawing frames",
             "Music + sound", "Joining video", "Captions, storyboard, thumbnail, SEO"]
    name = out_name or ("studio-" + slug(os.path.splitext(os.path.basename(script_path))[0], 50) + ("-test" if preview else ""))
    folder = os.path.join(OUT, name)
    pr = Progress(folder, steps)
    try:
        pr.set(0)
        flat = flat_shots(data)
        if preview:
            keep, wsum = [], 0
            for f in flat:
                keep.append(f)
                wsum += len(f["shot"].get("say", "").split())
                if wsum > 150:
                    break
            flat = keep
        pr.set(1)
        names = []
        for f in flat:
            sh = f["shot"]
            names += [it.get("name") for it in (sh.get("items") or []) if isinstance(it, dict) and it.get("kind", "prop") == "prop"]
            names += [c.get("hold") for c in (sh.get("cast") or []) if isinstance(c, dict) and c.get("hold")]
        if settings.get("gemini_key"):
            try:
                GA.prefetch(names, settings["gemini_key"], log)
            except Exception as e:
                log(f"NOTE: new drawings skipped ({str(e)[:100]})")
            for d_ in sorted({GA.scene_desc(f["shot"].get("set")) for f in flat} - {None}):
                try:
                    if GA.get_scene(d_, settings["gemini_key"]):
                        log(f"Place ready: {d_}")
                except Exception as e:
                    log(f"NOTE: place '{d_}' skipped ({str(e)[:80]})")
        pr.set(2)
        audio, words, spans = make_audio(data, flat, settings, log, progress=lambda f: pr.set(2, f, f"{int(f * 100)}%"))
        total = len(audio) / V.SR
        pr.set(3, 0, f"{total / 60:.1f} min")
        flat = timeline(flat, words, total)
        res_ = str(settings.get("resolution") or data.get("resolution") or "1080").lower()
        big = res_ in ("4k", "2160", "2160p", "uhd")
        small = res_ in ("720", "720p", "hd")
        vert = bool(data.get("vertical"))
        tiktok = str(data.get("platform") or "").lower() == "tiktok"
        if vert:
            OW, OH = (2160, 3840) if big else ((720, 1280) if small else (1080, 1920))
        else:
            OW, OH = (3840, 2160) if big else ((1280, 720) if small else (1920, 1080))
        # finished shots are kept in cache/ (also on the cloud), so a re-run after any error only draws what is missing
        work = os.path.join(SC_ROOT, "cache", "studio", slug(name, 60))
        os.makedirs(work, exist_ok=True)
        groups = R.caption_groups([dict(w=w["w"], s=w["s"], e=w["e"]) for w in words], max_words=3, max_chars=16) if vert else []
        tasks = []
        seen_hosts, first_done = set(), False
        if not data.get("headline"):
            data["headline"] = (data.get("tiktok") or {}).get("hook_text") or (data.get("thumbnail") or {}).get("text") or ""
        for i, f in enumerate(flat):
            sh = f["shot"]
            extra = {}
            if vert:
                sh, extra = direct_vertical(sh, data, seen_hosts, not first_done)
                if sh.get("type") not in ("card", "cta"):
                    first_done = True
            n = f["f1"] - f["f0"]
            t0 = f["f0"] / FPS
            env = None
            if sh.get("speaker", "narrator") != "narrator":
                env = R.mouth_envelope(audio, t0, n)
                env = [float(x) for x in env]
            rel = [(R._norm_word(w["w"]), round(w["s"] - t0, 3)) for w in f.get("words", [])]
            key = hashlib.sha1((json.dumps(sh, sort_keys=True) + json.dumps(rel) + f"st4{n}{OW}x{OH}{tiktok}{data.get('captions')}" + json.dumps(extra, sort_keys=True, default=str) +
                                json.dumps(data["cast"], sort_keys=True)).encode()).hexdigest()[:12]
            t_ = (dict(idx=i, shot=sh, frames=n, W=OW, H=OH, out=os.path.join(work, f"s_{i:04d}_{key}.mp4"), reuse=True,
                              words=rel, cast=data["cast"], env=env, seed=i * 7 + 1, set_seed=(f["chapter"] * 31 + 7),
                              t0=t0, stopfile=pr.stop, gemini_key=settings.get("gemini_key"),
                              groups=([] if data.get("captions") is False else [g for g in groups if g[-1]["e"] + .7 >= t0 and g[0]["s"] - .1 <= f["f1"] / FPS]
                                      if vert and sh.get("type") not in ("card", "cta") and (not sh.get("full") or extra) else []),
                              cap_y=(.7 if tiktok else .74), cap_x=(.48 if tiktok else .5), cap_w=(860 if tiktok else 940),
                              accent=data.get("accent") or "#ff4f6d"))
            t_.update(extra)
            tasks.append(t_)
        pr.set(4, 0, f"{len(tasks)} shots")
        res = run_pool(tasks, progress=lambda fr: pr.set(4, fr, f"{int(fr * len(tasks))}/{len(tasks)} shots"))
        segs = [res[i] for i in range(len(tasks))]
        pr.set(5)
        evs = []
        for i, f in enumerate(flat):
            sh = f["shot"]
            t0 = f["f0"] / FPS
            for k, kind in enumerate(A.norm_sfx(sh.get("sfx"))):
                evs.append((t0 + .05 + k * .3, kind))
            if sh.get("type") == "card" or (i and flat[i - 1]["chapter"] != f["chapter"]):
                evs.append((max(0.0, t0 - .1), "whoosh"))
            elif vert and i and tasks[i].get("layout") != tasks[i - 1].get("layout"):
                evs.append((max(0.0, t0 - .08), "whoosh"))       # a soft swoosh when the picture style changes
            last_pop = -9.0
            for (te, kind) in R.segment_events(tasks[i]["out"]):
                if t0 + te - last_pop > .6:          # a few soft pops, never a wall of sound
                    evs.append((t0 + te, "soft" if kind == "pop" else kind))
                    last_pop = t0 + te
        moods = []
        for f in flat:
            sh = f["shot"]
            m = sh.get("music") or {"danger": "danger", "fire": "danger", "night": "tension", "dark": "tension", "flashback": "sad",
                                    "sad": "sad"}.get(str(sh.get("mood") or ""), None)
            moods.append((f["f0"] / FPS, f["f1"] / FPS, A.norm_music(m or data.get("music", "calm"))))
        def _auto_amb(sh):
            if sh.get("ambience"):
                return str(sh["ambience"])
            nm = json.dumps(sh.get("set") or "").lower()
            for keys, kind in ((("bazaar", "market", "fast_food", "diner", "stock_exchange", "trading"), "crowd"),
                               (("harbor", "beach", "sea", "port"), "sea"), (("desert", "caravan", "battlefield", "mountain", "egypt"), "wind"),
                               (("camp",), "fire"), (("street", "downtown", "city", "istanbul"), "city"), (("park", "village", "farm", "forest"), "forest")):
                if any(k in nm for k in keys):
                    return kind
            return None
        snd = str(settings.get("sound_level") or data.get("sound_level") or "low").lower()     # off | low | normal
        mus = str(settings.get("music_level") or data.get("music_level") or "low").lower()     # off | low | normal
        amb = [(f["f0"] / FPS, f["f1"] / FPS, (_auto_amb(f["shot"]) if snd == "normal" else f["shot"].get("ambience")))
               for f in flat]
        amb = [a_ for a_ in amb if a_[2]] if snd != "off" else []
        if snd == "off":
            evs = [e_ for e_ in evs if False]
        A.AMB_DB, A.SFX_GAIN = (30.0, .3) if snd == "normal" else (36.0, .18)
        try:
            from .. import music2 as M2
            A.STYLE = data.get("music_style") or M2.auto_style(" ".join(str(data.get(k) or "") for k in ("title", "topic", "series")),
                                                              podcast=data.get("format") == "podcast" or data.get("tiktok_format") == "podcast")
        except Exception:
            A.STYLE = "modern"
        talky = data.get("tiktok_format") == "podcast" or data.get("format") == "podcast" or data.get("talk_format")
        mdb = float(data.get("music_db") or (-30.0 if talky else (-25.0 if vert else -26.0)))
        mdb += {"low": -4.0, "normal": 0.0}.get(mus, -4.0)
        mixd = A.mix(audio, sorted(evs), music_db=mdb, seed=3, moods=moods, ambience=amb if not vert else [], music=mus != "off")
        wav = os.path.join(work, "audio.wav")
        A.write_wav(wav, mixd)
        if vert:
            # phone loudness: clean low end, gentle compression, -14 LUFS like the big channels
            w2 = os.path.join(work, "audio_ln.wav")
            r_ = subprocess.run([R.ffmpeg_bin(), "-v", "error", "-y", "-i", wav, "-af",
                                 "highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=8:release=120:makeup=2,"
                                 "loudnorm=I=-14:TP=-1.5:LRA=8", "-ar", str(V.SR), w2], capture_output=True)
            if r_.returncode == 0 and os.path.exists(w2):
                wav = w2
        pr.set(6)
        mp4 = os.path.join(folder, "short.mp4" if vert else "video.mp4")
        R.concat(segs, wav, mp4, work)
        pr.set(7)
        CAP.write_srt([dict(w=w["w"], s=w["s"], e=w["e"], chunk=w["shot"], sent=w["shot"]) for w in words],
                      os.path.join(folder, "captions.srt"))
        try:
            storyboard(segs, folder)
        except Exception as e:
            log(f"NOTE: storyboard skipped ({e})")
        try:
            thumbnail(data, flat, folder, settings)
            if vert:
                thumbnail(data, flat, folder, settings, vertical=True)
        except Exception as e:
            traceback.print_exc()
            log(f"NOTE: thumbnail skipped ({e})")
        try:
            write_seo(data, flat, folder, total)
        except Exception as e:
            log(f"NOTE: SEO text skipped ({e})")
        shutil.rmtree(work, ignore_errors=True)
        meta = dict(title=data.get("title"), duration=round(total, 1), shots=len(flat), style=("tiktok" if tiktok else ("short" if vert else "studio")), preview=preview)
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


def storyboard(segs, folder):
    """One frame from the middle of every shot -> contact sheets (check the whole video in a minute)."""
    from PIL import Image, ImageDraw
    d = os.path.join(folder, "storyboard")
    os.makedirs(d, exist_ok=True)
    thumbs = []
    for i, s in enumerate(segs):
        tmp = os.path.join(d, f"_{i}.jpg")
        try:
            dur = float(os.popen(f'"{R.ffmpeg_bin()}" -i "{s}" 2>&1').read().split("Duration:")[1].split(",")[0].split(":")[-1])
        except Exception:
            dur = 1.0
        os.popen(f'"{R.ffmpeg_bin()}" -v error -y -ss {max(0.0, dur * .6):.2f} -i "{s}" -frames:v 1 -vf scale=384:216 "{tmp}"').read()
        if os.path.exists(tmp):
            thumbs.append(tmp)
    per = 30
    for p in range(0, len(thumbs), per):
        im = Image.new("RGB", (6 * 384, 5 * 216), (0, 0, 0))
        dr = ImageDraw.Draw(im)
        for k, f in enumerate(thumbs[p:p + per]):
            x, y = 384 * (k % 6), 216 * (k // 6)
            im.paste(Image.open(f), (x, y))
            dr.rectangle([x, y, x + 46, y + 20], fill=(0, 0, 0))
            dr.text((x + 4, y + 4), str(p + k + 1), fill=(255, 230, 80))
        im.save(os.path.join(d, f"sheet_{p // per + 1:02d}.jpg"), quality=82)
    for f in thumbs:
        os.remove(f)


def thumbnail(data, flat, folder, settings, vertical=False):
    """Thumbnail: the main character big and close (strong face), one key object/number, huge readable text."""
    from PIL import Image, ImageDraw
    from . import svg as Vs
    from . import props as P
    th = data.get("thumbnail") or {}
    hero = th.get("who") or next(iter(data["cast"].keys()), None)
    k = th.get("shot")
    f = flat[k] if isinstance(k, int) and 0 <= k < len(flat) else None
    if f is None or not f["shot"].get("cast"):
        cands = [g for g in flat if any(isinstance(c, dict) and c.get("who") == hero for c in (g["shot"].get("cast") or []))]
        f = cands[0] if cands else next((g for g in flat if g["shot"].get("cast")), None)
    if f is None:
        return
    sh = dict(f["shot"])
    cast = []
    for c in sh.get("cast") or []:
        if isinstance(c, dict) and c.get("who") == hero:
            c = dict(c, face=th.get("face") or "shocked", react=None, do=None, x=.68)
            for k_ in ("react", "in", "behind", "depth", "react_pose"):
                c.pop(k_, None)
            cast.append(c)
    sh["cast"] = cast or (sh.get("cast") or [])[:1]
    sh["camera"] = "close:" + str(hero)
    sh["items"] = []
    sh.pop("full", None)
    tmp = os.path.join(folder, "_thumb.mp4")
    TW, TH = (1080, 1920) if vertical else (1280, 720)
    SG.render_shot(dict(idx=0, shot=sh, frames=2, W=TW, H=TH, out=tmp, words=[], cast=data["cast"], env=None, seed=3,
                        set_seed=7, gemini_key=settings.get("gemini_key")))
    png = os.path.join(folder, "_thumb.png")
    os.system(f'"{R.ffmpeg_bin()}" -v error -y -i "{tmp}" -frames:v 1 "{png}"')
    base = Image.open(png).convert("RGBA")
    text = (th.get("text") or (data.get("title") or "")[:22]).upper()
    words_ = text.split()
    lines = [" ".join(words_[:max(1, len(words_) // 2)]), " ".join(words_[max(1, len(words_) // 2):])] if len(words_) > 2 else [text]
    y = 60
    for li, l in enumerate([x for x in lines if x]):
        sv, w, h = P.element_svg("big", {"text": l, "color": "#ffe135" if li == len(lines) - 1 else "#ffffff"}, 1.0)
        tim = Vs.render(sv, int(min(TW * (.5 if not vertical else .9), 120 + 70 * len(l) * (1.4 if vertical else 1))))
        x_ = 20 if not vertical else int((TW - tim.size[0]) / 2)
        base.alpha_composite(tim, (x_, y + (int(TH * .06) if vertical else 0)))
        y += int(tim.size[1] * .82)
    name = "cover_vertical.jpg" if vertical else ("thumbnail_16x9.jpg" if data.get("vertical") else "thumbnail.jpg")
    base.convert("RGB").save(os.path.join(folder, name), quality=92)
    for p in (tmp, png, tmp + ".ev.json"):
        try:
            os.remove(p)
        except Exception:
            pass


def write_seo(data, flat, folder, total):
    seo = data.get("seo") or {}
    title = seo.get("title") or data.get("title") or ""
    chs, last = [], None
    for f in flat:
        ci = f["chapter"]
        if ci != last:
            t = int(f["f0"] / FPS)
            name = data["chapters"][ci].get("title") or f"Part {ci + 1}"
            chs.append(f"{t // 60}:{t % 60:02d} {name}")
            last = ci
    if chs:
        chs[0] = "0:00 " + chs[0].split(" ", 1)[1]
    desc = (seo.get("description") or title) + ("\n\nChapters:\n" + "\n".join(chs) if len(chs) >= 3 else "")
    if seo.get("sources"):
        desc += "\n\nSources:\n" + "\n".join(f"- {s}" for s in seo["sources"])
    desc += ("\n\nTrue stories, researched from public sources and told as animated cartoons for education and "
             "entertainment. Nothing in this video is financial advice.")
    with open(os.path.join(folder, "title.txt"), "w", encoding="utf-8") as fh:
        fh.write(title + "\n\nOther options:\n" + "\n".join(seo.get("titles") or []) + "\n")
    with open(os.path.join(folder, "description.txt"), "w", encoding="utf-8") as fh:
        fh.write(desc + "\n")
    with open(os.path.join(folder, "tags.txt"), "w", encoding="utf-8") as fh:
        fh.write(", ".join(seo.get("tags") or []))
    if data.get("vertical"):
        d2 = (seo.get("description") or title) + "\n\nTrue story, told for education and entertainment. Not financial advice."
        if "#shorts" not in d2.lower():
            d2 += "\n\n#shorts"
        with open(os.path.join(folder, "info.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"TITLE:\n{title}\n\nDESCRIPTION:\n{d2}\n\nTAGS:\n{', '.join(seo.get('tags') or [])}\n\n"
                     f"COVER: cover_vertical.jpg\nLength: {total:.1f} s\n")
    if str(data.get("platform") or "").lower() == "tiktok":
        write_tiktok_txt(data, folder, total)


POST_TIMES = [
    ("USA (main money audience)", ["5:00 - 7:00 AM PKT  (= 7-9 PM New York, people relaxing after work)",
                                   "10:00 - 11:30 PM PKT (= 12-1:30 PM New York, lunch break)"]),
    ("UK / Europe", ["11:00 PM - 1:00 AM PKT (= 6-8 PM London)"]),
    ("Pakistan / India / Gulf", ["8:00 - 11:00 PM PKT"]),
]


def write_tiktok_txt(data, folder, total):
    tk = data.get("tiktok") or {}
    seo = data.get("seo") or {}
    cap = (tk.get("caption") or seo.get("title") or data.get("title") or "").strip()
    tags = [("#" + str(t).lstrip("#").replace(" ", "")) for t in (tk.get("hashtags") or seo.get("tags") or [])][:5]
    if not tags:
        tags = ["#money", "#finance", "#story"]
    part, parts = int(data.get("part") or 1), int(data.get("parts") or 1)
    lines = ["=== TIKTOK ===", "", "CAPTION (copy-paste):", f"{cap} {' '.join(tags)}".strip(), "",
             f"ON-SCREEN HOOK (already in the video): {tk.get('hook_text') or '-'}",
             "COVER: cover_vertical.jpg  (or pick the frame at 0.5 s)",
             f"LENGTH: {total:.0f} s" + (f"   |  PART {part} of {parts}" if parts > 1 else ""), "",
             "BEST TIME TO POST (starting point - after 10 videos check TikTok Analytics > Followers > Most active times):"]
    for who, ts in POST_TIMES:
        lines.append(f"  {who}:")
        lines += [f"    - {t}" for t in ts]
    lines += ["  (Mid-March to early November, USA/UK summer time: 1 hour EARLIER.)",
              "  Best days: Tue, Wed, Thu.  Post 1-2 a day at the same times, every day.", "",
              "CHECKLIST:",
              "  - Sound: keep the video's own audio (it has voice + music).",
              "  - First comment yourself: ask the question from the end of the video.",
              "  - Reply to the first comments in the first hour (it pushes the video).",
              "  - The video says nothing about TikTok/subscribe, so the SAME file can go on YouTube Shorts.", "",
              "=== SAME VIDEO ON YOUTUBE SHORTS ===",
              f"TITLE: {(tk.get('yt_title') or seo.get('title') or cap)[:95]}",
              f"DESCRIPTION: {cap}\n\nTrue story, told for education and entertainment. Not financial advice.\n\n#shorts {' '.join(tags[:3])}"]
    if tk.get("next"):
        lines += ["", f"NEXT PART IDEA: {tk['next']}"]
    with open(os.path.join(folder, "tiktok.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
