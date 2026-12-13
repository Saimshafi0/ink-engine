"""High level: script -> finished video folder (video, captions, thumbnails, SEO, shorts)."""
import os, json, time, re, shutil, random, hashlib, traceback
import numpy as np
from . import script as SC
from . import voice as V
from . import audio as A
from . import render as R
from . import shots as S
from . import thumb as T
from . import seo as SEO
from . import captions as CAP
from . import fx as FX_

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")


def safe_write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def slug(s, n=50):
    s = re.sub(r"[^A-Za-z0-9]+", "-", s or "video").strip("-").lower()
    return s[:n].strip("-") or "video"


class Progress:
    def __init__(self, folder, steps):
        self.folder = folder
        self.steps = steps
        self.t0 = time.time()
        self.cur = 0
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, "status.json")
        self.stop = os.path.join(folder, "STOP")
        if os.path.exists(self.stop):
            os.remove(self.stop)

    def set(self, i, frac=0.0, msg=""):
        self.cur = i
        tot = len(self.steps)
        pct = int(100 * (i + max(0.0, min(1.0, frac))) / tot)
        st = dict(step=self.steps[i], step_no=i + 1, steps=tot, pct=pct, msg=msg,
                  elapsed=int(time.time() - self.t0), done=False, error=None)
        safe_write_json(self.path, st)
        print(f"@@PROGRESS {pct}% | {self.steps[i]} {msg}", flush=True)
        if os.path.exists(self.stop):
            raise KeyboardInterrupt("Stopped by user")

    def finish(self, extra=None, error=None):
        st = dict(step="Done" if not error else "Error", pct=100 if not error else 0, done=True, error=error,
                  elapsed=int(time.time() - self.t0))
        if extra:
            st.update(extra)
        safe_write_json(self.path, st)


# ---------------------------------------------------------------------
def plan_timeline(data, words):
    """Assign start/end to every shot from word timings. Returns flat shot list."""
    flat = []
    for ci, sc in enumerate(data["scenes"]):
        texts = SC.shot_texts(sc)
        cw = [w for w in words if w["chunk"] == ci]
        idx = 0
        for k, (shot, txt) in enumerate(zip(sc["shots"], texts)):
            n = len(txt.split())
            ws = cw[idx: idx + n]
            idx += n
            if not ws:
                continue
            flat.append(dict(shot=shot, scene=ci, chapter=sc["chapter"], words=ws, start=ws[0]["s"], text=txt))
    for i, f in enumerate(flat):
        f["start"] = 0.0 if i == 0 else max(0.0, f["start"] - 0.1)
    return flat


def assign_ends(flat, total):
    for i, f in enumerate(flat):
        f["end"] = flat[i + 1]["start"] if i + 1 < len(flat) else total
    # frame-exact boundaries
    for f in flat:
        f["f0"] = int(round(f["start"] * R.FPS))
        f["f1"] = int(round(f["end"] * R.FPS))
    for i in range(len(flat) - 1):
        flat[i]["f1"] = flat[i + 1]["f0"]
    return [f for f in flat if f["f1"] > f["f0"]]


def split_long(flat, max_len=5.5):
    """Very long shots get a second 'camera' segment so the picture never sits still too long."""
    out = []
    for f in flat:
        f["sf0"], f["sf1"] = f["f0"], f["f1"]
        n = f["f1"] - f["f0"]
        if n > max_len * R.FPS:
            parts = int(np.ceil(n / (4.0 * R.FPS)))
            step = n // parts
            for p in range(parts):
                g = dict(f)
                g["f0"] = f["f0"] + p * step
                g["f1"] = f["f0"] + (p + 1) * step if p < parts - 1 else f["f1"]
                g["part"] = p
                out.append(g)
        else:
            f["part"] = 0
            out.append(f)
    return out


def framing(shot, run_len, part):
    """Camera distance: the same people several shots in a row -> wide, medium, close, wide...
    so it looks like a filmed scene, not one fixed camera."""
    if S.norm_type(shot.get("type")) != "draw" or not shot.get("people"):
        return "wide"
    if shot.get("frame") in ("wide", "medium", "close"):
        return shot["frame"]
    sz = SIZE_ALIAS.get(str(shot.get("size") or shot.get("shot") or "").lower().strip())
    if sz:
        if sz != "wide" and (shot.get("text") or shot.get("label") or shot.get("think")):
            return "wide"
        return sz
    n = len(shot.get("people") or [])
    k = (run_len + part) % 3
    words_on_top = bool(shot.get("text") or shot.get("label") or shot.get("think"))
    if n >= 3 or words_on_top:
        return "wide"           # never cut text, labels or a crowd
    p0 = (shot.get("people") or [{}])[0]
    pose = str(p0.get("pose", "")) if isinstance(p0, dict) else ""
    if n >= 2 or pose in ("celebrate", "point_up", "flex", "scared", "throw", "lie", "walk", "run"):
        return ("wide", "medium", "wide")[k]
    return ("wide", "medium", "close")[k]


def people_sig(shot):
    """Who is on screen (ignoring poses): same people in the next shot -> no pop-in, it feels continuous."""
    if S.norm_type(shot.get("type")) != "draw":
        return None
    ppl = shot.get("people") or []
    if not isinstance(ppl, list):
        return None
    return (str(shot.get("bg")), tuple((str(p.get("hat")), str(p.get("wear")), bool(p.get("beard"))) if isinstance(p, dict) else ""
                                     for p in ppl))


def shot_timing(f):
    """Word times relative to the start of the shot (all parts of a long shot share them)."""
    s0 = f.get("sf0", f["f0"]) / R.FPS
    return dict(words=[(R._norm_word(w["w"]), round(w["s"] - s0, 3)) for w in f.get("words", [])],
                offset=round((f["f0"] - f.get("sf0", f["f0"])) / R.FPS, 3),
                dur=round((f.get("sf1", f["f1"]) - f.get("sf0", f["f0"])) / R.FPS, 3))


def sfx_events(flat):
    ev = []
    prev_t, prev_scene = None, -1
    for f in flat:
        if f.get("part"):
            continue
        t = f["f0"] / R.FPS
        for k, kind in enumerate(A.norm_sfx(f["shot"].get("sfx"))):
            ev.append((t + .05 + k * .35, kind))
        if f["shot"].get("rehook"):                 # mid-point re-hook: rising sound, then a hit on the cut
            ev.append((max(0.0, t - 1.1), "riser"))
            ev.append((t, "hit"))
        if FX_.norm_fx(f["shot"].get("fx")) and "lightning" in FX_.norm_fx(f["shot"].get("fx")):
            for tt in FX_.lightning_times(t, f.get("sf1", f["f1"]) / R.FPS, f.get("_seed", 1)):
                ev.append((tt + .25, "thunder"))
        typ = S.norm_type(f["shot"].get("type"))
        if f["scene"] != prev_scene and f["scene"] > 0:
            ev.append((max(0, t - 0.15), "whoosh"))
        elif typ == "big":
            ev.append((t, "ding"))
        elif typ == "me" and (prev_t is None or prev_t != "me"):
            ev.append((t, "pop"))
        prev_t, prev_scene = typ, f["scene"]
    return ev


CAM_ALIAS = {"push": "push", "push_in": "push", "slow_push_in": "push", "slow_push": "push", "zoom_in": "push",
             "pull": "pull", "pull_back": "pull", "pull_out": "pull", "reveal": "pull", "zoom_out": "pull",
             "pan_left": "pan_left", "pan_right": "pan_right", "pan": "pan_right", "track": "pan_right",
             "static": "static", "still": "static", "hold": "static", "crash": "crash", "crash_zoom": "crash",
             "snap_zoom": "crash", "tilt_up": "tilt_up", "tilt_down": "tilt_down", "tilt": "tilt_up"}
SIZE_ALIAS = {"establishing": "wide", "establishing_wide": "wide", "wide": "wide", "full": "wide", "medium": "medium",
              "two_shot": "medium", "over_shoulder": "medium", "close": "close", "close_up": "close", "closeup": "close",
              "close_up_face": "close", "extreme_close_up": "close", "face": "close"}


def camera_style(i, f):
    cam = CAM_ALIAS.get(str(f["shot"].get("camera") or "").lower().strip())
    if f["shot"].get("rehook") and not f.get("part"):
        return "crash", False
    if cam and not f.get("part"):
        return cam, False
    try:
        ten = float(f["shot"].get("tension"))
    except Exception:
        ten = None
    if ten is not None and not f.get("part") and S.norm_type(f["shot"].get("type")) == "draw":
        if ten >= 8:
            return ("push", "crash")[i % 2] if ten >= 9 else "push", False
        if ten <= 3:
            return ("pan_right", "pull", "pan_left")[i % 3], False
    typ = S.norm_type(f["shot"].get("type"))
    if typ == "big":
        return "in", True
    if typ == "map":
        return "in", False
    if f.get("part"):
        return ("pan" if i % 2 else "out"), False
    if typ == "me":
        return ("in" if i % 3 else "out"), (i % 2 == 0)
    return ("in", "out", "pan")[i % 3], (i % 4 == 0)


def hud_states(flat, data):
    """Clock + survival odds carried forward from shot to shot. None for shots without a HUD."""
    out = []
    clock, odds, prev, t_change = None, None, None, 0.0
    use = any((f["shot"].get("clock") or f["shot"].get("odds") is not None) for f in flat) and data.get("hud", True) is not False
    for f in flat:
        sh = f["shot"]
        t = f["f0"] / R.FPS
        if not f.get("part"):
            if "clock" in sh and sh["clock"] in ("", "-", None, False):
                clock = None                              # hide the clock when the time isn't known
            elif sh.get("clock") and str(sh["clock"]) != str(clock):
                clock, t_change = str(sh["clock"]), t
            if sh.get("odds") is not None:
                try:
                    o = max(0, min(100, int(round(float(str(sh["odds"]).strip("% "))))))
                except Exception:
                    o = odds
                if o != odds:
                    prev, odds, t_change = (odds if odds is not None else o), o, t
        typ = S.norm_type(sh.get("type"))
        if not use or sh.get("hud") is False or typ not in ("draw", "crowd") or (clock is None and odds is None):
            out.append(None)
            continue
        out.append(dict(clock=clock, odds=odds, prev_odds=prev, t_in0=round(t - t_change, 3)))
    return out


def sound_plan(flat, data):
    """Music mood per stretch of time + ambience beds, from shot fields (music / mood / tension / ambience)."""
    moods, amb = [], []
    default = data.get("music", "calm")
    for f in flat:
        if f.get("part"):
            continue
        sh = f["shot"]
        t0, t1 = f["f0"] / R.FPS, f.get("sf1", f["f1"]) / R.FPS
        m = sh.get("music")
        if not m:
            ten = sh.get("tension")
            if isinstance(ten, (int, float)):
                m = "calm" if ten <= 3 else ("tension" if ten <= 7 else "danger")
            else:
                m = {"fire": "danger", "danger": "danger", "dark": "tension", "night": "tension", "smoke": "tension",
                     "flashback": "sad", "cold": "sad"}.get(str(sh.get("mood") or ""), None)
        moods.append((t0, t1, A.norm_music(m or default)))
        a = sh.get("ambience") or sh.get("ambient")
        if a:
            amb.append((t0, t1, str(a)))
    return moods, amb


def ai_paths(flat, data, mode, settings, log):
    """Mode B: get AI images for draw shots (cached). Returns {id(shot): path}."""
    if mode != "B":
        return {}
    try:
        from . import ai_images as AI
    except Exception as e:
        log(f"AI module error: {e}")
        return {}
    # hybrid: AI background + our own animated characters (characters stay the same in every shot)
    try:
        return AI.fetch_backgrounds([f for f in flat if not f.get("part")], data, settings, log)
    except Exception as e:
        log(f"AI backgrounds nahi bane ({str(e)[:120]}). Drawn backgrounds use honge.")
        return {}


# ---------------------------------------------------------------------
def make_video(script_path, preview=False, mode="A", settings=None, out_name=None, shorts=True, log=print):
    settings = settings or {}
    A.set_levels(settings)
    steps = ["Reading script", "Making the voice", "Planning shots", "AI pictures" if mode == "B" else "Preparing pictures",
             "Drawing video frames", "Mixing music + sound", "Joining video", "Captions + thumbnails + SEO"]
    if shorts and not preview:
        steps.append("Making Shorts")
    data, warns = SC.load(script_path)
    name = out_name or (slug(os.path.splitext(os.path.basename(script_path))[0]) + ("-test" if preview else ""))
    folder = os.path.join(OUT, name)
    os.makedirs(folder, exist_ok=True)
    pr = Progress(folder, steps)
    try:
        pr.set(0, 0, f"{len(data['scenes'])} scenes")
        for w in warns:
            log("NOTE: " + w)
        if preview:
            data = SC.preview_cut(data, 60)
        # scene check: rules first, then (if a Gemini key is there) the Gemini art director looks at every shot
        try:
            from . import qa
            for n, msg in qa.lint(data)[:40]:
                log(f"CHECK shot {n}: {msg}")
            if settings.get("gemini_key") and settings.get("director", True) is not False:
                pr.set(0, .5, "Director: har scene check ho raha hai (Gemini)")
                nfix = qa.director(data, settings["gemini_key"], os.path.join(folder, "storyboard-before"), log)
                log(f"Director: {nfix} shots theek kiye.")
            if settings.get("storyboard", True) is not False:
                qa.sheets(data, os.path.join(folder, "storyboard"))
        except Exception as e:
            log(f"NOTE: scene check skip ({str(e)[:140]})")
        voice, speed = data.get("voice", "am_michael"), data.get("speed", 1.0)
        if settings.get("voice"):
            voice = settings["voice"] if settings.get("voice_override") else voice
        V.GEMINI_KEY = settings.get("gemini_key") or V.GEMINI_KEY
        V.set_keys(settings)
        if data.get("voice_style"):
            V.GEMINI_STYLE = data["voice_style"]
        pr.set(1, 0)
        try:
            audio, words = V.narrate([sc["say"] for sc in data["scenes"]], voice, speed,
                                     progress=lambda f: pr.set(1, f, f"{int(f * 100)}%"))
        except V.GeminiVoiceFailed as e:
            log(f"NOTE: Gemini awaaz nahi bani ({str(e)[:140]}). Kokoro awaaz (am_michael) use ho rahi hai.")
            voice = "am_michael"
            audio, words = V.narrate([sc["say"] for sc in data["scenes"]], voice, speed,
                                     progress=lambda f: pr.set(1, f, f"Kokoro {int(f * 100)}%"))
        total = len(audio) / V.SR
        pr.set(2, 0, f"{total / 60:.1f} min")
        flat = plan_timeline(data, words)
        flat = assign_ends(flat, total)
        flat = split_long(flat)
        pr.set(3, 0)
        try:
            from . import anyprop
            anyprop.prefetch_ai_icons(anyprop.script_prop_names(data), settings, log)
        except Exception as e:
            log(f"NOTE: AI icons step skip ({str(e)[:100]})")
        aimap = ai_paths(flat, data, mode, settings, log)
        work = os.path.join(folder, "_work")
        os.makedirs(work, exist_ok=True)
        tasks = []
        prev_scene = -1
        prev_sig = None
        run_len = 0
        huds = hud_states(flat, data)
        RW, RH = (3840, 2160) if str(settings.get("resolution") or data.get("resolution") or "").lower() in ("4k", "2160", "2160p", "uhd") else (1920, 1080)
        for i, f in enumerate(flat):
            n = f["f1"] - f["f0"]
            cam, pop = camera_style(i, f)
            timing = shot_timing(f)
            sig = people_sig(f["shot"])
            same = bool(sig and sig == prev_sig)
            timing["enter"] = not (f.get("part") or same)
            run_len = (run_len + 1) if same and not f.get("part") else (run_len if f.get("part") else 0)
            timing["frame"] = framing(f["shot"], run_len, f.get("part", 0))
            prev_sig = sig
            trans = (not f.get("part")) and f["scene"] != prev_scene and i > 0
            prev_scene = f["scene"]
            key = hashlib.sha1((json.dumps(f["shot"], sort_keys=True) + json.dumps(timing) +
                                f"v5{RW}{n}{cam}{pop}{trans}{f['f0']}" + json.dumps(huds[i], sort_keys=True)).encode()).hexdigest()[:10]
            tasks.append(dict(idx=i, shot=f["shot"], frames=n, W=RW, H=RH, seed=i * 7 + 1, cam=cam, pop=pop,
                              env=R.mouth_envelope(audio, f["f0"] / R.FPS, n), out=os.path.join(work, f"seg_{i:04d}_{key}.mp4"),
                              reuse=True, stopfile=pr.stop, ai_path=aimap.get(id(f["shot"])), timing=timing,
                              transition=trans, t0=f["f0"] / R.FPS, hud=huds[i]))
        pr.set(4, 0, f"{len(tasks)} shots")
        res = R.run_pool(tasks, progress=lambda fr: pr.set(4, fr, f"{int(fr * len(tasks))}/{len(tasks)} shots"))
        segs = [res[i] for i in range(len(tasks))]
        pr.set(5, 0)
        evs = sfx_events(flat)
        last_pop = -9.0
        for tk in tasks:
            for (te, kind) in R.segment_events(tk["out"]):
                ta = tk["timing"]["offset"] * 0 + flat[tk["idx"]]["f0"] / R.FPS + te
                if ta - last_pop > .35:
                    evs.append((ta, "soft"))
                    last_pop = ta
        moods, amb = sound_plan(flat, data)
        mixd = A.mix(audio, sorted(evs), seed=abs(hash(data.get("title", ""))) % 3, moods=moods, ambience=amb)
        wav = os.path.join(work, "audio.wav")
        A.write_wav(wav, mixd)
        pr.set(6, 0)
        mp4 = os.path.join(folder, "video.mp4")
        R.concat(segs, wav, mp4, work)
        pr.set(7, 0)
        CAP.write_srt(words, os.path.join(folder, "captions.srt"))
        tspecs = make_thumbs(data, folder, aimap, flat)
        try:
            from . import thumbai
            thumbai.make(data, tspecs, folder, settings, log)
        except Exception as e:
            log(f"NOTE: AI thumbnails nahi bane ({str(e)[:120]}). Drawn thumbnails tayyar hain.")
        seo_ = data.setdefault("seo", {})
        paired = [t["title"] for t in tspecs if t.get("title")]
        if paired:
            seo_["best_title"] = paired[0]
            seo_["titles"] = paired + [t for t in (seo_.get("titles") or []) if t not in paired]
        chs = [(f["start"], f["chapter"]) for f in flat if not f.get("part")]
        best, tlist = SEO.titles(data)
        with open(os.path.join(folder, "title.txt"), "w", encoding="utf-8") as fh:
            fh.write(best + "\n\nOther options:\n" + tlist + "\n")
        with open(os.path.join(folder, "description.txt"), "w", encoding="utf-8") as fh:
            fh.write(SEO.build_description(data, chs, total))
        with open(os.path.join(folder, "tags.txt"), "w", encoding="utf-8") as fh:
            fh.write(", ".join(SEO.build_tags(data)))
        with open(os.path.join(folder, "upload-settings.txt"), "w", encoding="utf-8") as fh:
            fh.write(SEO.upload_settings(data, mode))
        meta = dict(title=best, duration=round(total, 1), shots=len(flat), preview=preview, mode=mode)
        if shorts and not preview:
            pr.set(8, 0)
            try:
                make_shorts_from_video(data, flat, audio, words, folder, aimap, pr, 8)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                traceback.print_exc()
                log(f"NOTE: Shorts nahi ban sake ({e}). Lambi video, thumbnails aur SEO tayyar hain.")
                meta["shorts_error"] = str(e)
        shutil.rmtree(work, ignore_errors=True)
        safe_write_json(os.path.join(folder, "meta.json"), meta)
        pr.finish(dict(folder=folder, **meta))
        log(f"DONE: {folder}")
        return folder
    except KeyboardInterrupt:
        pr.finish(error="Stopped (aap ne Stop dabaya).")
        raise
    except Exception as e:
        pr.finish(error=f"{e}")
        traceback.print_exc()
        raise


def make_thumbs(data, folder, aimap=None, flat=None):
    """3 click-worthy thumbnails, each paired with its own title."""
    given = [t for t in (data.get("thumbnails") or []) if isinstance(t, dict)]
    auto = T.auto_specs(data)
    specs = []
    for k in range(3):
        sp = dict(auto[k])
        if k < len(given):
            g = dict(given[k])
            # old style entries only had text/face/pose/bg/props/mark: keep auto extras unless given
            sp = dict(g) if any(x in g for x in ("hero", "color", "hold", "above", "sidekick", "arrow")) else dict(sp, **g)
        specs.append(sp)
    seo = data.get("seo") or {}
    titles = [t for t in (seo.get("titles") or []) if t]
    lines = []
    wshots = None
    if data.get("style") == "witness":
        try:
            wshots = T.witness_shots(data)
        except Exception:
            wshots = None
    for k, (letter, sp) in enumerate(zip("ABC", specs)):
        try:
            if wshots:
                img = T.make_witness(wshots[k], sp.get("text") or data.get("thumbnail_text", ""), k)
            else:
                img = T.make_pro(sp, k)
        except Exception as e:
            print(f"NOTE: thumbnail {letter} simple style mein bana ({e})")
            img = T.make_pro(T.auto_specs(data)[k], k)
        name = "thumbnail.jpg" if letter == "A" else f"thumbnail_{letter}.jpg"
        img.save(os.path.join(folder, name), quality=93)
        T.phone_preview(img).save(os.path.join(folder, f"thumbnail_{letter}_phone.png"))
        title = sp.get("title") or (titles[k] if k < len(titles) else data.get("title", ""))
        sp["title"] = title
        lines.append(f"{letter}: {name}\n   Thumbnail text: {sp.get('text')}\n   Title: {title}  [{len(title)} chars]")
    best = specs[0].get("title") or data.get("title", "")
    with open(os.path.join(folder, "thumbnails.txt"), "w", encoding="utf-8") as fh:
        fh.write("THUMBNAILS + TITLES (YouTube Studio > Test & Compare)\n"
                 "=====================================================\n\n" + "\n\n".join(lines) +
                 f"\n\nAgar sirf thumbnails test ho sakte hain: title rakhein -> {best}\n"
                 "Test 2-3 din chalne dein, beech mein kuch na badlein.\n")
    return specs


# ---------------------------------------------------------------------
def pick_short_ranges(data, flat, total, n=4):
    """Pick up to n ranges of shots (30-55 s) with the most surprising content."""
    custom = data.get("shorts") or []
    ranges = []
    scenes = sorted(set(f["scene"] for f in flat))
    if custom:
        for c in custom[:n]:
            sc = c.get("scenes") or ([c["scene"]] if "scene" in c else [])
            sc = [s - 1 if isinstance(s, int) and s >= 1 else s for s in sc]
            fl = [i for i, f in enumerate(flat) if f["scene"] in sc]
            if fl:
                ranges.append((fl, c))
    if len(ranges) < n:
        cand = []
        for s in scenes:
            fl = [i for i, f in enumerate(flat) if f["scene"] == s]
            txt = " ".join(flat[i]["text"] for i in fl if not flat[i].get("part"))
            score = len(re.findall(r"\d", txt)) * .3 + txt.count("!") + txt.count("?") * .7 + sum(
                1 for i in fl if S.norm_type(flat[i]["shot"].get("type")) == "big") * 2
            cand.append((score, s, fl))
        cand.sort(reverse=True)
        used = {tuple(r[0]) for r in ranges}
        for score, s, fl in cand:
            if len(ranges) >= n:
                break
            if tuple(fl) in used:
                continue
            ranges.append((fl, {}))
    out = []
    for fl, c in ranges:
        # trim to <= 55 s, extend if < 25 s by adding next shots
        start = flat[fl[0]]["f0"] / R.FPS
        keep = [i for i in fl if flat[i]["f1"] / R.FPS - start <= 54]
        if not keep:
            keep = fl[:1]
        j = keep[-1] + 1
        scenes_ok = {flat[i]["scene"] for i in fl}
        while flat[keep[-1]]["f1"] / R.FPS - start < 28 and j < len(flat) and flat[j]["scene"] in scenes_ok:
            if flat[j]["f1"] / R.FPS - start > 54:
                break
            keep.append(j)
            j += 1
        out.append((keep, c))
    return out[:n]


def make_shorts_from_video(data, flat, audio, words, folder, aimap, pr, step):
    sdir = os.path.join(folder, "shorts")
    os.makedirs(sdir, exist_ok=True)
    work = os.path.join(folder, "_work", "shorts")
    os.makedirs(work, exist_ok=True)
    picks = pick_short_ranges(data, flat, len(audio) / V.SR)
    info_lines = []
    tasks_all = []
    jobs = []
    for k, (idxs, c) in enumerate(picks):
        t_start = flat[idxs[0]]["f0"] / R.FPS
        t_end = flat[idxs[-1]]["f1"] / R.FPS
        hook = c.get("hook") or _auto_hook(flat, idxs)
        hook_dur = 1.0
        a0, a1 = int(t_start * V.SR), int(t_end * V.SR)
        seg_audio = np.concatenate([np.zeros(int(hook_dur * V.SR), np.float32), audio[a0:a1], np.zeros(int(1.2 * V.SR), np.float32)])
        sw = [dict(w, s=w["s"] - t_start + hook_dur, e=w["e"] - t_start + hook_dur) for w in words if t_start <= w["s"] < t_end]
        groups = R.caption_groups(sw)
        total = len(seg_audio) / V.SR
        shots_t = [(dict(type="big", text=hook), 0.0, hook_dur)]
        for i in idxs:
            f = flat[i]
            shots_t.append((f["shot"], f["f0"] / R.FPS - t_start + hook_dur, f["f1"] / R.FPS - t_start + hook_dur))
        shots_t[-1] = (shots_t[-1][0], shots_t[-1][1], total)
        tasks = vertical_tasks(shots_t, seg_audio, groups, work, f"s{k}", pr.stop, aimap,
                               footer="Full video on the channel", footer_from=total - 2.2)
        jobs.append((k, c, hook, seg_audio, tasks, sw, total))
        tasks_all += tasks
    res = R.run_vertical_pool(tasks_all, progress=lambda fr: pr.set(step, fr * .9, "drawing Shorts"))
    seo = data.get("seo") or {}
    for k, c, hook, seg_audio, tasks, sw, total in jobs:
        ev = [(0.0, "ding")]
        mixd = A.mix(seg_audio, ev, seed=k)
        wav = os.path.join(work, f"s{k}.wav")
        A.write_wav(wav, mixd)
        segs = [res[t["idx"]] for t in tasks]
        R.concat(segs, wav, os.path.join(sdir, f"short_{k + 1}.mp4"), work)
        title = c.get("title") or (hook.title()[:46] + " #shorts")
        desc = c.get("description") or f"{hook} Full story on the channel."
        tags = c.get("hashtags") or ["#shorts", "#history", "#ancienthumans"]
        info_lines.append(f"SHORT {k + 1}  (short_{k + 1}.mp4, {total:.0f} sec)\nTitle: {title[:50]}\nDescription: {desc}\n"
                          f"{' '.join(tags)}\nPinned comment: {c.get('pinned') or seo.get('pinned_comment') or 'Would you survive this? Yes or no?'}\n")
    with open(os.path.join(sdir, "shorts.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(info_lines) + "\n" + SEO.SHORTS_TIME + "\n")


def _auto_hook(flat, idxs):
    for i in idxs:
        s = flat[i]["shot"]
        if S.norm_type(s.get("type")) == "big" and s.get("text"):
            return s["text"]
    t = flat[idxs[0]]["text"]
    q = re.findall(r"[^.?!]*\?", " ".join(flat[i]["text"] for i in idxs))
    if q:
        t = q[0]
    words = t.split()
    return " ".join(words[:6]).upper().rstrip(",.") + ("?" if not t.strip().endswith("?") else "")


_vt_counter = [0]


def vertical_tasks(shots_t, seg_audio, groups, work, tag, stopfile, aimap, footer=None, footer_from=1e9, brand=None):
    tasks = []
    for j, (shot, s0, s1) in enumerate(shots_t):
        f0, f1 = int(round(s0 * R.FPS)), int(round(s1 * R.FPS))
        if f1 <= f0:
            continue
        _vt_counter[0] += 1
        tasks.append(dict(idx=_vt_counter[0], shot=shot, frames=f1 - f0, t0=f0 / R.FPS, seed=j * 5 + 2,
                          env=R.mouth_envelope(seg_audio, f0 / R.FPS, f1 - f0), groups=groups, pop=(j % 2 == 0),
                          out=os.path.join(work, f"{tag}_{j:03d}.mp4"), stopfile=stopfile, ai_path=aimap.get(id(shot)),
                          footer=footer, footer_from=footer_from, brand=brand))
    # fix contiguous frames: recompute so segments don't drop frames
    return tasks
