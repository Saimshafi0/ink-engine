"""Background music + sound effects made in code, mixing and loudness."""
import subprocess, os
from .ff import ffmpeg
import numpy as np

SR = 48000


def _env(n, a, r):
    e = np.ones(n, np.float32)
    na, nr = int(a * SR), int(r * SR)
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _lp(x, cut):
    a = np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x)
    acc = 0.0
    # vectorised one-pole via lfilter-like loop in chunks (numpy only)
    from itertools import accumulate
    b = 1 - a
    y = np.fromiter(accumulate(x * b, lambda p, v: p * a + v), dtype=np.float32, count=len(x))
    return y


def _midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


PROGS = [
    [[48, 55, 59, 64], [45, 52, 55, 60], [41, 48, 52, 57], [43, 50, 55, 59]],   # Cmaj7 Am F G
    [[50, 57, 60, 65], [46, 53, 57, 62], [41, 48, 53, 57], [48, 55, 60, 64]],   # Dm Bb F C
    [[45, 52, 57, 60], [41, 48, 53, 57], [48, 55, 60, 64], [43, 50, 55, 59]],   # Am F C G
]


def _pluck(freq, dur, bright=0.5, seed=0):
    n = int(dur * SR)
    L = max(2, int(SR / freq))
    rng = np.random.default_rng(seed)
    buf = rng.uniform(-1, 1, L).astype(np.float32)
    out = np.empty(n, np.float32)
    idx = 0
    damp = 0.996 - 0.004 * (1 - bright)
    for i in range(n):
        v = buf[idx]
        nxt = buf[(idx + 1) % L]
        buf[idx] = damp * 0.5 * (v + nxt)
        out[i] = v
        idx = (idx + 1) % L
    return out * _env(n, 0.002, 0.2)


def make_music(seconds, seed=1, mood=None):
    """Soft ambient pad + gentle pluck arpeggio. Returns mono float32 at 48k."""
    rng = np.random.default_rng(seed)
    prog = PROGS[(mood if mood is not None else seed) % len(PROGS)]
    bpm = 84
    beat = 60 / bpm
    bar = beat * 4
    loop_n = int(bar * 4 * SR)
    t = np.arange(int(bar * SR)) / SR
    pad = np.zeros(loop_n, np.float32)
    plk = np.zeros(loop_n, np.float32)
    cache = {}
    for bi, chord in enumerate(prog):
        seg = np.zeros(len(t), np.float32)
        for m in chord:
            f = _midi(m + 12)
            for det in (-0.12, 0.12):
                ff = f * 2 ** (det / 12)
                seg += (np.sin(2 * np.pi * ff * t) + 0.25 * np.sin(4 * np.pi * ff * t + 0.3)).astype(np.float32)
        seg *= _env(len(t), 0.9, 0.9) * 0.05
        s0 = int(bi * bar * SR)
        pad[s0:s0 + len(seg)] += seg[:loop_n - s0]
        # arpeggio: 8th notes, sparse
        pattern = [0, 2, 1, 3, 2, 1, 3, 2]
        for k, pi in enumerate(pattern):
            if rng.random() < 0.25:
                continue
            m = chord[pi] + 24
            key = m
            if key not in cache:
                cache[key] = _pluck(_midi(m), beat * 1.6, seed=m)
            note = cache[key] * 0.16
            st = s0 + int(k * beat / 2 * SR)
            en = min(loop_n, st + len(note))
            plk[st:en] += note[:en - st]
    loop = pad + _lp(plk, 3500)
    # soft bass
    for bi, chord in enumerate(prog):
        f = _midi(chord[0] - 12)
        n = int(bar * SR)
        tt = np.arange(n) / SR
        b = np.sin(2 * np.pi * f * tt).astype(np.float32) * _env(n, 0.05, 1.2) * 0.07
        s0 = int(bi * bar * SR)
        loop[s0:s0 + n] += b[:loop_n - s0]
    reps = int(np.ceil(seconds * SR / loop_n)) + 1
    out = np.tile(loop, reps)[:int(seconds * SR)]
    fade = min(len(out) // 4, int(2.5 * SR))
    if fade > 0:
        out[:fade] *= np.linspace(0, 1, fade)
        out[-fade:] *= np.linspace(1, 0, fade)
    return out.astype(np.float32)


def _fit(x, n):
    """Make an array exactly n samples long (cut or pad with zeros/ones-edge)."""
    x = np.asarray(x, dtype=np.float32)
    if len(x) >= n:
        return x[:n]
    return np.concatenate([x, np.full(n - len(x), x[-1] if len(x) else 0, np.float32)])


def sfx(kind):
    if kind == "soft":
        return sfx("pop") * 0.45
    if kind == "pop":
        n = int(0.09 * SR)
        t = np.arange(n) / SR
        f = 900 * np.exp(-t * 25) + 250
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45)
        return (x * 0.35).astype(np.float32)
    if kind == "whoosh":
        n = int(0.35 * SR)
        rng = np.random.default_rng(3)
        x = rng.normal(0, 1, n).astype(np.float32)
        x = _lp(x, 1800) - _lp(x, 300)
        e = np.sin(np.linspace(0, np.pi, n)) ** 2
        return (x * e * 0.25).astype(np.float32)
    if kind == "ding":
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        x = sum(a * np.sin(2 * np.pi * 1320 * r * t) * np.exp(-t * d) for r, a, d in ((1, 1, 5), (2.76, .35, 9), (5.4, .15, 14)))
        return (x * 0.14 * _env(n, 0.003, 0.05)).astype(np.float32)
    if kind == "boing":
        n = int(0.3 * SR)
        t = np.arange(n) / SR
        f = 200 + 300 * np.sin(t * 30) * np.exp(-t * 6)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
        return (x * 0.25).astype(np.float32)
    return np.zeros(10, np.float32)


def resample(x, sr_in, sr_out=SR):
    if sr_in == sr_out:
        return x.astype(np.float32)
    try:
        p = subprocess.run([ffmpeg(), "-v", "error", "-f", "f32le", "-ar", str(sr_in), "-ac", "1", "-i", "pipe:0",
                            "-af", "aresample=resampler=soxr" if _has_soxr() else "anull", "-ar", str(sr_out),
                            "-f", "f32le", "-ac", "1", "pipe:1"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
        return np.frombuffer(p.stdout, np.float32).copy()
    except Exception:
        n = int(len(x) * sr_out / sr_in)
        return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


_SOXR = None


def _has_soxr():
    global _SOXR
    if _SOXR is None:
        try:
            out = subprocess.run([ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=24000", "-t", "0.05",
                                  "-af", "aresample=resampler=soxr", "-ar", "48000", "-f", "null", "-"], capture_output=True)
            _SOXR = out.returncode == 0
        except Exception:
            _SOXR = False
    return _SOXR


def lufs(x):
    try:
        import pyloudnorm as pyln
        return pyln.Meter(SR).integrated_loudness(np.stack([x, x], 1).astype(np.float64))
    except Exception:
        pass
    try:                                  # no pyloudnorm: let ffmpeg measure it (EBU R128)
        import re as _re
        p = subprocess.run([ffmpeg(), "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0",
                            "-af", "ebur128", "-f", "null", "-"], input=np.asarray(x, np.float32).tobytes(), capture_output=True)
        m = _re.findall(r"I:\s+(-?[\d.]+) LUFS", p.stderr.decode(errors="ignore"))
        if m:
            return float(m[-1]) + 3.0    # mono measured, the stereo file (same signal twice) is ~3 LU louder
    except Exception:
        pass
    rms = np.sqrt(np.mean(np.asarray(x, np.float64) ** 2) + 1e-12)
    return 20 * np.log10(rms) - 0.7


LEVELS = {"music": "low", "sound": "low"}     # set from Settings by set_levels() before every video


def set_levels(settings):
    s = settings or {}
    LEVELS["music"] = str(s.get("music_level") or "low").lower()
    LEVELS["sound"] = str(s.get("sound_level") or "low").lower()


def mix(voice24, events, music_db=-24.0, target_lufs=-14.0, seed=1, music=True, moods=None, ambience=None):
    """Voice + music + sound effects. Settings win: music off/low/normal, sound off/low/normal."""
    if LEVELS["music"] == "off":
        music = False
    elif LEVELS["music"] == "low":
        music_db -= 4.0
    if LEVELS["sound"] == "off":
        events, ambience = [], None
    elif LEVELS["sound"] == "low":
        events = [e for e in events if e[1] not in ("boom", "riser", "crowd", "heartbeat")]
    """voice24: voice at 24k. events: list of (time_sec, kind). Returns stereo int16 bytes-ready float array (n,2)."""
    v = resample(voice24, 24000, SR)
    n = len(v) + int(1.5 * SR)
    out = np.zeros(n, np.float32)
    out[:len(v)] += v
    vl = lufs(v) if len(v) > SR else -20
    if music:
        story = bool(moods)
        m = music_track(n / SR + 0.5, moods, seed) if story else make_music(n / SR + 0.5, seed=seed)
        m = _fit(m, n)
        if story:
            music_db = music_db + 1.0          # story beds are a little quieter by nature
        ml = lufs(m)
        gain = 10 ** ((vl + music_db - ml) / 20) if np.isfinite(ml) and np.isfinite(vl) else 0.05
        # gentle ducking: slightly louder in long pauses
        env = np.abs(v)
        k = int(0.3 * SR)
        if len(env) > k:
            env = np.convolve(env, np.ones(k) / k, mode="same")
        duck = np.ones(n, np.float32)
        duck[:len(env)] = np.where(env > 0.01, 1.0, 1.25)
        duck = np.convolve(duck, np.ones(int(.4 * SR)) / int(.4 * SR), mode="same").astype(np.float32)
        duck = _fit(duck, n)
        out += m * gain * duck
    if ambience:
        am = _fit(ambience_track(n / SR, ambience), n)
        al = lufs(am) if np.abs(am).max() > 0 else float("-inf")
        if np.isfinite(al) and np.isfinite(vl):
            out += am * 10 ** ((vl - AMB_DB - al) / 20)
    sounds = {}
    for t, kind in events:
        if kind not in sounds:
            sounds[kind] = sfx(kind)
        s = sounds[kind] * (10 ** ((vl + 2 - lufs(np.tile(sounds[kind], 8))) / 20) if len(v) > SR else 0.3) * SFX_GAIN
        i = int(t * SR)
        if 0 <= i < n:
            e = min(n, i + len(s))
            out[i:e] += s[:e - i]
    cur = lufs(out)
    if np.isfinite(cur):
        out *= 10 ** ((target_lufs - cur) / 20)
    # soft limiter at -1 dBFS
    lim = 10 ** (-1 / 20)
    over = np.abs(out) > lim * 0.9
    if over.any():
        out = np.where(over, np.sign(out) * (lim * 0.9 + (lim * 0.1) * np.tanh((np.abs(out) - lim * 0.9) / (lim * 0.1))), out)
    return np.stack([out, out], 1)


def write_wav(path, stereo):
    import soundfile as sf
    sf.write(path, stereo, SR, subtype="PCM_16")

# =====================================================================
#  Story sound: more sound effects, mood music beds, ambience (numpy only, all made in code)
# =====================================================================
SFX_KINDS = ("impact", "boom", "rumble", "creak", "heartbeat", "alarm", "tick", "splash", "wind", "thunder",
             "glass", "bell", "horn", "static", "footsteps", "door", "crowd", "whistle", "explosion", "water",
             "pop", "whoosh", "ding", "boing", "soft", "riser", "hit")
SFX_ALIAS = {"metal_creak": "creak", "ship_creak": "creak", "groan": "creak", "heart": "heartbeat", "heart_beat": "heartbeat",
             "siren": "alarm", "clock": "tick", "clock_tick": "tick", "ticking": "tick", "waves": "splash", "wave": "splash",
             "radio": "static", "radio_static": "static", "steps": "footsteps", "door_slam": "door", "slam": "door",
             "murmur": "crowd", "screams": "crowd", "shouting": "crowd", "people": "crowd", "ship_horn": "horn",
             "foghorn": "horn", "blast": "explosion", "bang": "boom", "crash": "impact", "thud": "impact",
             "earthquake": "rumble", "quake": "rumble", "storm": "thunder", "shatter": "glass", "church_bell": "bell",
             "dog_whine": "whistle", "build": "riser", "rise": "riser", "sting": "hit", "stinger": "hit",
             "water_rush": "water", "flood": "water", "rushing_water": "water"}
MUSIC_KINDS = ("calm", "tension", "danger", "sad", "silence", "hope", "epic", "upbeat", "mystery")
AMB_DB = 34.0             # background place sounds (crowd, wind...) this many dB under the voice
SFX_GAIN = 0.22           # whoosh / pop / ding level
STYLE = "modern"          # set by the builder: modern | oriental | lofi | epic (engine/music2.py)
MUSIC_ALIAS = {"rising_tension": "tension", "suspense": "tension", "dark": "tension", "panic": "danger", "action": "danger",
               "climax": "danger", "chase": "danger", "aftermath": "sad", "grief": "sad", "loss": "sad", "quiet": "silence",
               "none": "silence", "neutral": "calm", "setup": "calm", "happy": "hope", "relief": "hope", "warm": "hope",
               "triumph": "epic", "glory": "epic", "war": "epic", "battle": "epic", "march": "epic", "fun": "upbeat", "funny": "upbeat",
               "energetic": "upbeat", "mysterious": "mystery", "secret": "mystery", "curious": "mystery"}
AMB_KINDS = ("sea", "wind", "rain", "fire", "crowd", "hum", "city", "forest")


def norm_sfx(lst):
    if isinstance(lst, str):
        lst = [lst]
    out = []
    for k in lst or []:
        k = str(k).lower().strip().replace(" ", "_")
        k = SFX_ALIAS.get(k, k)
        if k in SFX_KINDS and k not in out:
            out.append(k)
    return out[:3]


def norm_music(m):
    m = str(m or "calm").lower().strip().replace(" ", "_")
    m = MUSIC_ALIAS.get(m, m)
    return m if m in MUSIC_KINDS else "calm"


def _noise(n, seed=0):
    return np.random.default_rng(seed).normal(0, 1, n).astype(np.float32)


def _band(x, lo, hi):
    """Band-pass with FFT (fine for short sounds / loops)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = ((f >= lo) & (f <= hi)).astype(np.float32)
    # soft edges
    m = np.convolve(m, np.ones(9) / 9, mode="same")
    return np.fft.irfft(X * m, n=len(x)).astype(np.float32)


def _norm(x, peak=.5):
    m = float(np.max(np.abs(x))) if len(x) else 0
    return (x / m * peak).astype(np.float32) if m > 0 else x.astype(np.float32)


def _sfx_story(kind):
    t = lambda d: np.arange(int(d * SR)) / SR
    if kind in ("impact", "hit"):
        tt = t(.6)
        body = np.sin(2 * np.pi * (60 + 80 * np.exp(-tt * 12)) * tt) * np.exp(-tt * 7)
        click = _band(_noise(len(tt), 5), 800, 5000) * np.exp(-tt * 60)
        return _norm(body + click * .5, .8)
    if kind in ("boom", "explosion"):
        d = 2.2 if kind == "explosion" else 1.4
        tt = t(d)
        n = _band(_noise(len(tt), 6), 20, 400 if kind == "boom" else 1200)
        e = np.exp(-tt * (2.2 if kind == "explosion" else 3)) * np.minimum(1, tt / .01)
        sub = np.sin(2 * np.pi * 42 * tt) * np.exp(-tt * 2.5)
        return _norm(n * e + sub * .8, .9)
    if kind == "rumble":
        tt = t(3.0)
        n = _band(_noise(len(tt), 7), 20, 160)
        e = np.sin(np.pi * tt / 3.0) ** .7
        return _norm(n * e * (1 + .4 * np.sin(2 * np.pi * 3 * tt)), .8)
    if kind == "creak":
        tt = t(1.6)
        f = 110 + 40 * np.sin(2 * np.pi * .7 * tt) + 15 * np.sin(2 * np.pi * 9 * tt)
        x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * .5 + np.sin(2 * np.pi * np.cumsum(f * 2.01) / SR) * .3
        x = _band(x.astype(np.float32), 80, 1400)
        return _norm(x * np.sin(np.pi * tt / 1.6) ** 1.5, .5)
    if kind == "heartbeat":
        out = np.zeros(int(1.8 * SR), np.float32)
        for st, a in ((0, 1), (.22, .7), (.9, 1), (1.12, .7)):
            tt = t(.18)
            b = np.sin(2 * np.pi * 52 * tt) * np.exp(-tt * 28) * a
            i = int(st * SR)
            out[i:i + len(b)] += b[:len(out) - i]
        return _norm(out, .9)
    if kind == "alarm":
        tt = t(2.0)
        f = np.where((tt * 2.5).astype(int) % 2 == 0, 880, 660)
        x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * .6
        return _norm(_band(x.astype(np.float32), 300, 3000) * np.minimum(1, (2 - tt) * 4), .45)
    if kind == "tick":
        out = np.zeros(int(2.0 * SR), np.float32)
        for k in range(4):
            tt = t(.03)
            c = _band(_noise(len(tt), 20 + k), 2000, 8000) * np.exp(-tt * 300)
            i = int(k * .5 * SR)
            out[i:i + len(c)] += c
        return _norm(out, .5)
    if kind in ("splash", "water"):
        d = 1.2 if kind == "splash" else 3.0
        tt = t(d)
        n = _band(_noise(len(tt), 8), 300, 6000)
        e = (np.exp(-tt * 4) if kind == "splash" else np.sin(np.pi * tt / d)) * (1 + .5 * np.sin(2 * np.pi * 7 * tt))
        return _norm(n * e, .6)
    if kind == "wind":
        tt = t(3.0)
        n = _band(_noise(len(tt), 9), 200, 900)
        return _norm(n * np.sin(np.pi * tt / 3) * (1 + .5 * np.sin(2 * np.pi * .8 * tt)), .5)
    if kind == "thunder":
        tt = t(3.5)
        n = _band(_noise(len(tt), 10), 25, 500)
        e = np.exp(-tt * 1.4) * (1 + .8 * np.sin(2 * np.pi * 2.3 * tt) * np.exp(-tt))
        return _norm(n * e, .9)
    if kind == "glass":
        tt = t(1.0)
        x = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * d) for f, d in ((2300, 9), (3700, 13), (5100, 17), (6900, 22)))
        x = x + _band(_noise(len(tt), 11), 3000, 9000) * np.exp(-tt * 25) * 2
        return _norm(x, .5)
    if kind == "bell":
        tt = t(3.0)
        x = sum(a * np.sin(2 * np.pi * 220 * r * tt) * np.exp(-tt * dd) for r, a, dd in ((1, 1, 1.2), (2.0, .6, 1.8), (2.4, .4, 2.2), (3.0, .3, 3), (4.2, .2, 4)))
        return _norm(x, .5)
    if kind == "horn":
        tt = t(2.6)
        x = sum(np.sin(2 * np.pi * f * tt) for f in (87, 174, 261, 348)) * np.minimum(1, tt * 6) * np.minimum(1, (2.6 - tt) * 3)
        return _norm(_band(x.astype(np.float32), 60, 1200), .6)
    if kind == "static":
        tt = t(1.5)
        n = _band(_noise(len(tt), 12), 800, 6000) * (.6 + .4 * (np.random.default_rng(3).random(len(tt)) > .97))
        return _norm(n * np.sin(np.pi * tt / 1.5), .35)
    if kind == "footsteps":
        out = np.zeros(int(2.0 * SR), np.float32)
        for k in range(5):
            tt = t(.12)
            b = _band(_noise(len(tt), 30 + k), 80, 1500) * np.exp(-tt * 40)
            i = int(k * .38 * SR)
            out[i:i + len(b)] += b
        return _norm(out, .45)
    if kind == "door":
        return _sfx_story("impact") * .8
    if kind == "crowd":
        tt = t(3.0)
        x = np.zeros(len(tt), np.float32)
        for k in range(8):
            n = _band(_noise(len(tt), 40 + k), 250 + k * 60, 900 + k * 120)
            x += n * (0.5 + 0.5 * np.sin(2 * np.pi * (1.5 + k * .37) * tt + k)) ** 2
        return _norm(x * np.sin(np.pi * tt / 3) ** .5, .4)
    if kind == "whistle":
        tt = t(.9)
        f = 900 + 300 * np.sin(np.pi * tt / .9)
        return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / .9), .2)
    if kind == "riser":
        tt = t(2.5)
        n = _band(_noise(len(tt), 13), 400, 5000) * (tt / 2.5) ** 2
        tone = np.sin(2 * np.pi * np.cumsum(200 + 600 * (tt / 2.5) ** 2) / SR) * (tt / 2.5) ** 2
        return _norm(n * .5 + tone * .4, .5)
    return None


_SFX_ORIG = sfx


def sfx(kind):
    x = _sfx_story(kind)
    return x if x is not None else _SFX_ORIG(kind)


# ---------- music beds (short loops, tiled) ----------
def _sine(f, n, phase=0.0):
    return np.sin(2 * np.pi * f * np.arange(n) / SR + phase).astype(np.float32)


def _bed(kind, seed=1):
    L = 16.0
    n = int(L * SR)
    tt = np.arange(n) / SR
    if kind == "silence":
        return np.zeros(n, np.float32)
    try:
        from . import music2 as M2
        return M2.bed(kind, STYLE, seed)
    except Exception:
        pass
    if kind == "calm":
        return make_music(L, seed=seed)
    if kind == "hope":
        return make_music(L, seed=seed, mood=0)
    if kind == "sad":
        prog = [[45, 52, 57, 60], [41, 48, 53, 57], [48, 55, 60, 64], [43, 50, 55, 59]]
        out = np.zeros(n, np.float32)
        seg = n // 4
        for bi, ch in enumerate(prog):
            s0 = bi * seg
            m = np.zeros(seg, np.float32)
            for mm in ch:
                f = _midi(mm + 12)
                m += _sine(f, seg) + .3 * _sine(f * 1.003, seg)
            m *= _env(seg, 1.2, 1.2) * .05
            out[s0:s0 + seg] += m
        return out
    if kind in ("tension", "danger"):
        root = 38 if kind == "tension" else 40                     # D2 / E2
        f0 = _midi(root)
        drone = (_sine(f0, n) + .6 * _sine(f0 * 1.5, n) + .3 * _sine(f0 * 2.003, n))
        drone *= (.6 + .4 * np.sin(2 * np.pi * tt / 8)).astype(np.float32) * .06
        bpm = 64 if kind == "tension" else 112
        beat = 60 / bpm
        pulse = np.zeros(n, np.float32)
        k = 0
        while k * beat < L:
            i = int(k * beat * SR)
            d = int(.25 * SR)
            pt = np.arange(d) / SR
            hitv = np.sin(2 * np.pi * (48 + 40 * np.exp(-pt * 30)) * pt) * np.exp(-pt * (14 if kind == "tension" else 18))
            amp = (.5 if k % 2 else .8) if kind == "tension" else (.9 if k % 4 == 0 else .55)
            pulse[i:i + d] += (hitv * amp)[:n - i]
            k += 1
        pulse *= .12
        high = np.zeros(n, np.float32)
        notes = [62, 65, 62, 61] if kind == "tension" else [64, 67, 66, 64, 71, 67]
        step = L / len(notes)
        for j, mm in enumerate(notes):
            s0 = int(j * step * SR)
            d = int(step * SR)
            high[s0:s0 + d] += (_sine(_midi(mm), d) + .4 * _sine(_midi(mm) * 2, d)) * _env(d, step * .4, step * .4) * (.018 if kind == "tension" else .025)
        if kind == "danger":
            ost = np.zeros(n, np.float32)
            e8 = beat / 2
            pat = [52, 52, 55, 52, 58, 52, 55, 50]
            k = 0
            while k * e8 < L:
                i = int(k * e8 * SR)
                d = int(e8 * .9 * SR)
                ost[i:i + d] += (_sine(_midi(pat[k % len(pat)]), d) * np.exp(-np.arange(d) / SR * 9) * .05)[:n - i]
                k += 1
            high += ost
        return (drone + pulse + high).astype(np.float32)
    return make_music(L, seed=seed)


def music_track(seconds, moods, seed=1):
    """moods: [(t0, t1, kind)]. Crossfades between mood beds (1.5 s)."""
    n = int(seconds * SR)
    rate = 20
    m = int(seconds * rate) + 2
    used = sorted({k for _, _, k in moods} | {"calm"})
    W = {k: np.zeros(m, np.float32) for k in used}
    if not moods:
        W["calm"][:] = 1
    for t0, t1, k in moods:
        W[k][int(t0 * rate):int(t1 * rate) + 1] = 1
    # before the first / gaps: hold the previous mood
    tot = sum(W.values())
    last = "calm"
    for i in range(m):
        if tot[i] == 0:
            W[last][i] = 1
        else:
            for k in used:
                if W[k][i] > 0:
                    last = k
    ker = np.ones(int(1.5 * rate)) / int(1.5 * rate)
    for k in used:
        W[k] = np.convolve(W[k], ker, mode="same").astype(np.float32)
    out = np.zeros(n, np.float32)
    xi = np.linspace(0, m - 1, n).astype(np.float32)
    for k in used:
        if W[k].max() <= 0 or k == "silence":
            continue
        bed = _bed(k, seed)
        reps = int(np.ceil(n / len(bed))) + 1
        w = np.interp(xi, np.arange(m), W[k]).astype(np.float32)
        out += np.tile(bed, reps)[:n] * w
    return out


def _amb_loop(kind):
    L = 8.0
    n = int(L * SR)
    tt = np.arange(n) / SR
    if kind == "sea":
        x = _band(_noise(n, 50), 80, 1200) * (.6 + .4 * np.sin(2 * np.pi * tt / 4) ** 2)
    elif kind == "wind":
        x = _band(_noise(n, 51), 150, 700) * (.5 + .5 * np.sin(2 * np.pi * tt / 2.7) ** 2)
    elif kind == "rain":
        x = _band(_noise(n, 52), 1500, 9000)
    elif kind == "fire":
        x = _band(_noise(n, 53), 100, 900) * .5
        cr = (np.random.default_rng(54).random(n) > .9993).astype(np.float32)
        x += np.convolve(cr, np.exp(-np.arange(200) / 30), mode="same").astype(np.float32) * _band(_noise(n, 55), 1500, 7000)
    elif kind == "crowd":
        x = np.zeros(n, np.float32)
        for k in range(10):
            x += _band(_noise(n, 60 + k), 250 + k * 50, 900 + k * 100) * (0.5 + 0.5 * np.sin(2 * np.pi * (1.3 + k * .31) * tt + k)) ** 2
    elif kind == "hum":
        x = sum(_sine(50 * h, n) / h for h in (1, 2, 3, 4)) + _band(_noise(n, 56), 50, 300) * .3
    elif kind == "city":
        x = _band(_noise(n, 57), 60, 2000) * .7
    elif kind == "forest":
        x = _band(_noise(n, 58), 300, 3000) * .3
        for k in range(6):
            i = int((k * 1.3 + .4) * SR)
            d = int(.25 * SR)
            ch = _sine(2800 + k * 300, d) * np.sin(np.pi * np.arange(d) / d) * .6
            x[i:i + d] += ch[:n - i]
    else:
        return None
    # loop seam: crossfade the ends
    f = int(.5 * SR)
    x = x.astype(np.float32)
    x[:f] = x[:f] * np.linspace(0, 1, f) + x[-f:] * np.linspace(1, 0, f)
    return _norm(x[:-f], .5)


def ambience_track(seconds, amb):
    n = int(seconds * SR)
    out = np.zeros(n, np.float32)
    cache = {}
    for t0, t1, kind in amb:
        kind = str(kind).lower()
        kind = {"ocean": "sea", "waves": "sea", "storm": "rain", "flames": "fire", "people": "crowd", "engine": "hum",
                "machines": "hum", "street": "city", "jungle": "forest", "birds": "forest"}.get(kind, kind)
        if kind not in AMB_KINDS:
            continue
        if kind not in cache:
            cache[kind] = _amb_loop(kind)
        lp = cache[kind]
        i0, i1 = int(t0 * SR), min(n, int(t1 * SR))
        if i1 <= i0:
            continue
        seg = np.tile(lp, int(np.ceil((i1 - i0) / len(lp))) + 1)[:i1 - i0].copy()
        f = min(len(seg) // 3, int(.8 * SR))
        if f > 0:
            seg[:f] *= np.linspace(0, 1, f)
            seg[-f:] *= np.linspace(1, 0, f)
        out[i0:i1] += seg
    return out

