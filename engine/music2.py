"""Background music v2: a small procedural composer (no files, no licences). Real drums, bass, chords, a melody that
repeats like a song (A A B A), stereo-free but with a room reverb. Styles x moods:

  styles: modern (documentary), oriental (Ottoman / Arab / Mughal / Persian: Hijaz scale, oud, darbuka, ney, mehter drums),
          lofi (podcast: swung drums, rhodes, vinyl), epic (cinematic drums + strings)
  moods:  calm, hope, tension, danger, sad, epic, upbeat, mystery

bed(mood, style, seed) -> mono float32 loop at 48 kHz (seamless, ~20-30 s)."""
import numpy as np

SR = 48000
_CACHE = {}


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a, r, hold=0.0):
    e = np.ones(n, np.float32)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na)
    if nr < n:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def lp(x, cut):
    """One-pole-ish low pass via FFT (fast, zero phase)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (f / cut) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


def hp(x, cut):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (cut / np.maximum(f, 1)) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)


def reverb(x, secs=1.6, wet=.25, seed=3):
    """Circular FFT convolution -> the loop stays seamless."""
    rng = np.random.default_rng(seed)
    n = int(secs * SR)
    ir = rng.standard_normal(n).astype(np.float32) * np.exp(-np.arange(n) / SR * (6.9 / secs)).astype(np.float32)
    ir = lp(ir, 5000)
    ir[:int(.012 * SR)] = 0
    L = len(x)
    if n > L:
        ir = ir[:L]
    h = np.zeros(L, np.float32)
    h[:len(ir)] = ir
    y = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(h), L).astype(np.float32)
    y *= (np.sqrt(np.mean(x ** 2)) + 1e-9) / (np.sqrt(np.mean(y ** 2)) + 1e-9)
    return x + wet * y


def place(buf, s, i):
    if i >= len(buf):
        return
    e = min(len(buf), i + len(s))
    buf[i:e] += s[:e - i]
    if i + len(s) > len(buf):                    # wrap the tail around: seamless loop
        rest = s[e - i:]
        buf[:len(rest)] += rest[:len(buf)]


# ------------------------------------------------------------------ instruments
def kick(v=1.0, low=45):
    n = int(.45 * SR)
    t = np.arange(n) / SR
    f = low + 85 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 7) * v).astype(np.float32)


def snare(v=1.0, seed=1):
    n = int(.3 * SR)
    t = np.arange(n) / SR
    nz = hp(np.random.default_rng(seed).standard_normal(n).astype(np.float32), 1800) * np.exp(-t * 30)
    tone = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 25)
    return ((nz * .3 + tone * .6) * v).astype(np.float32)


def hat(v=1.0, open_=False, seed=2):
    n = int((.25 if open_ else .06) * SR)
    t = np.arange(n) / SR
    nz = hp(np.random.default_rng(seed).standard_normal(n).astype(np.float32), 7000)
    return (nz * np.exp(-t * (12 if open_ else 70)) * .2 * v).astype(np.float32)


def doum(v=1.0):                                  # darbuka low
    n = int(.4 * SR)
    t = np.arange(n) / SR
    f = 95 + 40 * np.exp(-t * 40)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * v).astype(np.float32)


def tek(v=1.0, seed=4):                           # darbuka high
    n = int(.12 * SR)
    t = np.arange(n) / SR
    nz = hp(np.random.default_rng(seed).standard_normal(n).astype(np.float32), 2500)
    tone = np.sin(2 * np.pi * 620 * t) + .5 * np.sin(2 * np.pi * 1130 * t)
    return ((nz * .15 + tone * .5) * np.exp(-t * 55) * v).astype(np.float32)


def taiko(v=1.0, seed=5):
    n = int(1.0 * SR)
    t = np.arange(n) / SR
    f = 55 + 30 * np.exp(-t * 18)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5)
    nz = lp(np.random.default_rng(seed).standard_normal(n).astype(np.float32), 900) * np.exp(-t * 20) * .5
    return ((body + nz) * v).astype(np.float32)


def bass(m, dur, v=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi(m)
    s = np.sin(2 * np.pi * f * t) + .35 * np.sin(4 * np.pi * f * t) + .12 * np.sin(6 * np.pi * f * t)
    return (s * env(n, .01, min(.15, dur * .4)) * np.exp(-t * .8) * v).astype(np.float32)


def pad(notes, dur, v=1.0, bright=1800, seed=0):
    """Warm string pad: detuned saw stack, low passed, slow swell."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    for k, m in enumerate(notes):
        f = midi(m)
        for det in (-.09, 0.0, .1):
            ff = f * 2 ** (det / 12)
            ph = (ff * t + (k * .17 + det)) % 1.0
            out += (2 * ph - 1).astype(np.float32)
    out = lp(out, bright)
    return out * env(n, min(.8, dur * .3), min(.9, dur * .35)) * .045 * v


def ep(notes, dur, v=1.0):
    """Rhodes-like electric piano: sine + soft bell partial, tremolo."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    for m in notes:
        f = midi(m)
        out += (np.sin(2 * np.pi * f * t) + .25 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t * 6)) * np.exp(-t * 1.4)
    out *= (1 + .12 * np.sin(2 * np.pi * 4.5 * t))
    return (out * env(n, .005, .2) * .09 * v).astype(np.float32)


def piano(m, dur, v=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi(m)
    s = sum(np.sin(2 * np.pi * f * h * (1 + .0004 * h * h) * t) / h ** 1.6 * np.exp(-t * (1.2 + h * .6)) for h in range(1, 7))
    return (s * env(n, .003, .15) * .22 * v).astype(np.float32)


def pluck(m, dur, v=1.0, oud=False):
    """Plucked string (guitar / oud): additive harmonics with fast high decay + tiny pitch drop."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = midi(m) * (1 + (.006 * np.exp(-t * 30) if oud else 0))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.zeros(n, np.float32)
    for h in range(1, 9):
        s += np.sin(ph * h) / h ** (1.1 if oud else 1.4) * np.exp(-t * (2.2 + h * (1.6 if oud else 1.0)))
    return (s * env(n, .002, .08) * .2 * v).astype(np.float32)


def ney(m, dur, v=1.0, seed=0):
    """Breathy flute (ney): sine + 2nd partial, vibrato, breath noise."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    vib = 1 + .006 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / .4, 0, 1)
    ph = 2 * np.pi * np.cumsum(midi(m) * vib) / SR
    s = np.sin(ph) + .18 * np.sin(2 * ph)
    br = lp(np.random.default_rng(seed).standard_normal(n).astype(np.float32), 2500) * .04
    return ((s + br) * env(n, min(.25, dur * .3), min(.3, dur * .4)) * .12 * v).astype(np.float32)


def zurna(m, dur, v=1.0):
    """Nasal double reed (mehter band): bright pulse wave, low passed, vibrato."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    vib = 1 + .008 * np.sin(2 * np.pi * 6 * t)
    ph = (np.cumsum(midi(m) * vib) / SR) % 1.0
    s = np.where(ph < .3, 1.0, -.43).astype(np.float32)
    return (lp(s, 2600) * env(n, .03, .08) * .06 * v).astype(np.float32)


def crackle(n, seed=7):
    rng = np.random.default_rng(seed)
    x = np.zeros(n, np.float32)
    idx = rng.integers(0, n, int(n / SR * 9))
    x[idx] = rng.uniform(-.25, .25, len(idx))
    return lp(x, 4000) + lp(rng.standard_normal(n).astype(np.float32), 1200) * .004


# ------------------------------------------------------------------ harmony
MAJ = [0, 2, 4, 5, 7, 9, 11]
MIN = [0, 2, 3, 5, 7, 8, 10]
HIJAZ = [0, 1, 4, 5, 7, 8, 10]
RAST = [0, 2, 4, 5, 7, 9, 10]

PROG = {  # (root midi, scale, chords as scale degrees)
    "calm": (48, MAJ, [0, 5, 3, 4]), "hope": (50, MAJ, [0, 4, 5, 3]), "upbeat": (52, MAJ, [0, 4, 5, 3]),
    "sad": (45, MIN, [0, 5, 2, 6]), "tension": (50, MIN, [0, 0, 5, 6]), "danger": (52, MIN, [0, 5, 6, 4]),
    "epic": (50, MIN, [0, 5, 2, 6]), "mystery": (49, MIN, [0, 1, 5, 4]),
}


def chord(root, scale, deg, size=3, inv=0):
    out = []
    for k in range(size):
        d = deg + 2 * k
        o, i = divmod(d, 7)
        out.append(root + 12 * o + scale[i])
    return out


def note_in(root, scale, d):
    o, i = divmod(d, 7)
    return root + 12 * o + scale[i]


def melody(rng, bars, steps_per_bar=8, density=.45, span=(0, 9)):
    """A song-like line: phrase A, A', B, A (scale degrees, None = rest)."""
    def phrase():
        d = rng.integers(2, 5)
        ph = []
        for _ in range(steps_per_bar * 2):
            if rng.random() < density:
                d = int(np.clip(d + rng.choice([-2, -1, -1, 1, 1, 2, 0]), span[0], span[1]))
                ph.append(d)
            else:
                ph.append(None)
        ph[0] = ph[0] if ph[0] is not None else d
        return ph
    A, B = phrase(), phrase()
    A2 = list(A)
    A2[-4:] = [None, A[0], None, None]
    seq = (A + A2 + B + A) * max(1, bars // 8)
    return seq[:bars * steps_per_bar]


# ------------------------------------------------------------------ styles
def _arrange(mood, style, seed):
    rng = np.random.default_rng(seed * 101 + sum(map(ord, mood + style)))
    oriental = style == "oriental"
    root, scale, degs = PROG.get(mood, PROG["calm"])
    if oriental:
        scale = RAST if mood in ("hope", "upbeat", "calm") else HIJAZ
        root = 50
        degs = [0, 0, 3, 4] if mood != "calm" else [0, 3, 0, 4]
    bpm = {"calm": 84, "hope": 96, "upbeat": 112, "sad": 70, "tension": 76, "danger": 120, "epic": 88, "mystery": 72}.get(mood, 84)
    if style == "lofi":
        bpm = 82 if mood not in ("danger", "upbeat") else 92
    beat = 60 / bpm
    bars = 8
    bar = beat * 4
    n = int(bars * bar * SR)
    drums, harm, lead, low = (np.zeros(n, np.float32) for _ in range(4))
    s16 = beat / 4

    def at(b, step):           # time index of bar b, 16th step
        return int((b * bar + step * s16) * SR)

    # ---- drums
    for b in range(bars):
        fill = b == bars - 1
        if style == "lofi":
            sw = .18 * s16
            for st in range(16):
                swing = sw if st % 2 else 0
                i = int((b * bar + st * s16 + swing) * SR)
                if st in (0, 7, 10) or (fill and st == 14):
                    place(drums, kick(.8, 50), i)
                if st in (4, 12):
                    place(drums, lp(snare(.6, st + b), 3500), i)
                if st % 2 == 0:
                    place(drums, hat(.5 + .2 * (st % 4 == 0), seed=st), i)
        elif oriental and mood not in ("sad",):
            if mood == "epic" or mood == "danger":        # mehter: heavy davul on 1 and 3, kos rolls
                for st in (0, 8):
                    place(drums, taiko(.9), at(b, st))
                for st in (6, 14) if mood == "danger" else (14,):
                    place(drums, taiko(.5, st), at(b, st))
                for st in range(0, 16, 2 if mood == "danger" else 4):
                    place(drums, tek(.45, st), at(b, st + 2))
            elif mood == "tension" or mood == "mystery":
                place(drums, doum(.8), at(b, 0))
                place(drums, doum(.5), at(b, 10))
                place(drums, tek(.25), at(b, 6))
            else:                                       # maqsum: D T - T D - T -
                for st, kind in ((0, "D"), (4, "T"), (6, "T"), (8, "D"), (12, "T"), (2, "t"), (10, "t"), (14, "t")):
                    if kind == "D":
                        place(drums, doum(.8), at(b, st))
                    else:
                        place(drums, tek(.55 if kind == "T" else .25, st + b), at(b, st))
        elif mood in ("tension", "mystery"):
            place(drums, kick(.7, 40), at(b, 0))
            if b % 2:
                place(drums, kick(.45, 40), at(b, 10))
            for st in range(0, 16, 2):
                place(drums, hat(.25 + .15 * (st % 4 == 0), seed=st), at(b, st))
        elif mood in ("danger", "epic"):
            for st in (0, 8) if mood == "epic" else (0, 6, 8, 14):
                place(drums, taiko(.8 if st in (0, 8) else .5, st), at(b, st))
            if mood == "danger":
                for st in range(16):
                    place(drums, hat(.3, seed=st), at(b, st))
            if fill:
                for st in (12, 13, 14, 15):
                    place(drums, taiko(.5, st), at(b, st))
        elif mood in ("calm", "hope", "upbeat"):
            for st in ((0, 10) if mood != "upbeat" else (0, 4, 8, 12)):
                place(drums, kick(.7), at(b, st))
            for st in (4, 12):
                place(drums, snare(.45 if mood != "upbeat" else .6, st), at(b, st))
            for st in range(0, 16, 2):
                place(drums, hat(.35, seed=st), at(b, st))
    # ---- harmony + bass
    for b in range(bars):
        dg = degs[b % len(degs)]
        ch = chord(root + 12, scale, dg, 4 if style == "lofi" else 3)
        bn = note_in(root - 12, scale, dg)
        if style == "lofi":
            for st in (0, 6):
                place(harm, ep(ch, bar * .6, .9), at(b, st))
            place(low, bass(bn, bar * .45, .9), at(b, 0))
            place(low, bass(bn + 7, bar * .2, .6), at(b, 10))
        elif oriental:
            place(harm, pad([root - 12 + 0, root - 5, root], bar, .9, 900), at(b, 0))     # drone (tonic + fifth)
            if mood in ("epic", "danger"):
                place(harm, pad(ch, bar, .8, 1400), at(b, 0))
            place(low, bass(root - 12, bar * .9, .7), at(b, 0))
        else:
            place(harm, pad(ch, bar, 1.0, 1600 if mood != "sad" else 1100), at(b, 0))
            if mood in ("calm", "hope", "sad", "upbeat"):
                arp = [0, 1, 2, 1, 2, 1, 0, 2]
                for k, ai in enumerate(arp):
                    if mood == "sad" and k % 2:
                        continue
                    place(harm, piano(ch[ai % len(ch)] + 12, beat * 1.5, .55), at(b, k * 2))
            if mood in ("tension", "danger"):
                for st in range(0, 16, 2 if mood == "tension" else 1):
                    place(low, bass(bn, s16 * 1.6, .5 + .3 * (st % 4 == 0)), at(b, st))
            else:
                place(low, bass(bn, bar * .48, .85), at(b, 0))
                place(low, bass(bn, bar * .3, .6), at(b, 8 if mood != "epic" else 10))
    # ---- lead melody (song-like phrase)
    steps = 8
    mel = melody(rng, bars, steps, density={"sad": .3, "tension": .22, "mystery": .25, "danger": .5, "upbeat": .55}.get(mood, .42))
    for k, d in enumerate(mel):
        if d is None:
            continue
        b, st = divmod(k, steps)
        m = note_in(root + 12, scale, d)
        dur = beat * (1.2 if mood not in ("sad", "tension") else 2.2)
        if oriental:
            inst = zurna(m, dur * .8, .9) if mood in ("epic", "danger") else (ney(m, dur * 1.4, .9, k) if mood in ("sad", "tension", "mystery") else pluck(m - 12, dur * 1.6, 1.0, True))
        elif style == "lofi":
            inst = ep([m], dur, .6)
        elif mood in ("danger", "epic", "tension", "mystery"):
            inst = pad([m], dur * 1.2, 1.4, 2400) if mood != "tension" else ney(m, dur * 1.3, .5, k)
        else:
            inst = pluck(m, dur * 1.5, .8)
        place(lead, inst, at(b, st * 2))
    lead_gain = {"tension": .6, "mystery": .6, "sad": .8}.get(mood, 1.0)
    mix = drums * .5 + reverb(harm, 2.2, .35, seed) + low * .9 + reverb(lead, 1.6, .3, seed + 1) * lead_gain * 1.4
    if style == "lofi":
        mix = lp(mix, 6000) + crackle(n, seed)
    mix -= mix.mean()
    pk = np.abs(mix).max()
    return (mix / (pk + 1e-9) * .5).astype(np.float32)


STYLE_WORDS = {
    "oriental": ("ottoman", "sultan", "empire", "caliph", "mughal", "persian", "arab", "islam", "bazaar", "silk road", "istanbul",
                 "constantinople", "baghdad", "egypt", "pharaoh", "mongol", "akbar", "babur", "saladin", "andalus", "spice",
                 "عثمانی", "سلطان", "مغل", "سلطنت", "خلافت", "usmani", "mughal", "saltanat"),
    "epic": ("war", "battle", "rome", "roman", "napoleon", "viking", "conquest", "army", "alexander", "genghis"),
}


def auto_style(text, podcast=False):
    t = str(text or "").lower()
    for st, words in STYLE_WORDS.items():
        if any(w in t for w in words):
            return st
    return "lofi" if podcast else "modern"


def bed(mood, style="modern", seed=1):
    mood = mood if mood in PROG else "calm"
    style = style if style in ("modern", "oriental", "lofi", "epic") else "modern"
    if style == "epic" and mood in ("calm", "hope"):
        pass
    elif style == "epic":
        mood = "epic" if mood in ("tension", "danger") else mood
    key = (mood, style, seed % 4)
    if key not in _CACHE:
        _CACHE[key] = _arrange(mood, style, seed % 4)
    return _CACHE[key]
