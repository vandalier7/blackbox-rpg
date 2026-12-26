"""Draws what everybody sounds like when they talk: sounds/voices/*.ogg.

    python tools/make_voices.py [name ...]        (needs numpy, scipy and soundfile)

The way Celeste's voices were made: a simple synth tone per character, pushed
through the shape of a mouth. A vowel is a few peaks in the sound, "formants",
and gliding them from one place to another is what makes a tone say "wa" or
"doy". Everybody gets, for each mood, quick syllables to talk in, stressed
ones, and endings that fall or rise. voices.py strings them together.

To change a voice, change its line in WHO and run this with its name.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile

RATE = 44100
OUT = Path(__file__).resolve().parent.parent / "sounds" / "voices"
GAP = .01                                    # silence between two takes in the file

# where the peaks of a vowel are, in Hz, for a grown man's mouth
VOWELS = {"a": (800, 1250, 2650), "e": (530, 1850, 2600), "i": (310, 2300, 3050), "o": (500, 880, 2500), "u": (330, 720, 2350)}
# where they come from: lips, tongue, throat
ONSETS = {"b": (240, 780, 2200), "d": (270, 1750, 2700), "g": (260, 2150, 2500), "w": (280, 600, 2200), "y": (260, 2350, 3100)}
GLIDES = {"a": "i", "e": "i", "i": "e", "o": "u", "u": "a"}     # a stressed vowel moves on to this one
WIDTH = (110, 150, 240)
PEAK = (1., .8, .4)

# pitch: Hz. mouth: how small it is. dull: how fast the overtones fade. hollow: 0 a saw, 1 a square.
# lively: how far the pitch moves. long: how long syllables are. air: breath. shake: vibrato. rough: a second, detuned tone
PLAIN = dict(pitch=280, mouth=1.1, dull=1.1, hollow=.4, lively=1., long=1., air=.02, shake=.1, rough=.15)
WHO = {
    "clest":      dict(pitch=455, mouth=1.34, dull=.95, hollow=.15, lively=1.35, long=.92, air=.015),
    "pine":       dict(pitch=290, mouth=1.1, dull=1.55, hollow=.75, lively=.6, long=1.12, air=.05),
    "kroy":       dict(pitch=235, mouth=1., dull=.85, hollow=0., lively=1.4, rough=.3),
    "mia":        dict(pitch=500, mouth=1.3, dull=1.5, hollow=.5, lively=1.2, long=1.12, air=.05, shake=.2),
    "trader":     dict(pitch=250, mouth=1.03, dull=1., hollow=.6, lively=1.5, long=.95),
    "wren":       dict(pitch=350, mouth=1.18, dull=1.3, hollow=.3, lively=.8, long=1.08),
    "hollis":     dict(pitch=310, mouth=1.14, dull=1.2, hollow=.2, lively=.7, long=1.15, shake=.25),
    "guild receptionist": dict(pitch=430, mouth=1.25, dull=1.35, hollow=.9, lively=.8, long=.95),
    "guild clerk": dict(pitch=325, mouth=1.15, dull=1.1, hollow=1., lively=.4, long=.95),
    "nessa":      dict(pitch=390, mouth=1.22, dull=1.45, hollow=.25, lively=1., long=1.1, air=.06, shake=.3),
    "mosk":       dict(pitch=190, mouth=.95, dull=1.2, hollow=.2, lively=.7, long=1.15, rough=.35),
    "dace":       dict(pitch=335, mouth=1.13, dull=.95, hollow=.1, lively=.9, rough=.35),
    "maro":       dict(pitch=265, mouth=1.06, dull=1.4, hollow=.6, lively=1.3, long=1.1),
    "fennick":    dict(pitch=305, mouth=1.2, dull=1., hollow=.7, lively=1.5, long=.88),
    "sedge":      dict(pitch=215, mouth=1., dull=1.45, hollow=.5, lively=.5, long=1.2, air=.04),
    "callum":     dict(pitch=420, mouth=1.32, dull=1.15, hollow=.7, lively=1.3, long=.9),
    "tarn":       dict(pitch=175, mouth=.93, dull=1., hollow=.3, lively=.6, long=1.1, rough=.4),
    "ashka":      dict(pitch=370, mouth=1.16, dull=1.6, hollow=.1, lively=.5, long=1.2, air=.08),
    "perla":      dict(pitch=400, mouth=1.2, dull=.85, hollow=0., lively=1.5, rough=.25),
    "nan rook":   dict(pitch=345, mouth=1.1, dull=1.1, hollow=.4, lively=1.1, long=1.15, air=.05, shake=.7),
    "hobb":       dict(pitch=285, mouth=1.12, dull=1., hollow=1., lively=1.6, long=.88),
    "juno":       dict(pitch=410, mouth=1.24, dull=1.05, hollow=.35, lively=1.1),
    "ines":       dict(pitch=365, mouth=1.18, dull=1.5, hollow=.4, lively=.6, long=1.15, air=.05, shake=.2),
    "wick":       dict(pitch=520, mouth=1.42, dull=1.2, hollow=.5, lively=1.4, long=.86),
    "bandit":     dict(pitch=200, mouth=.96, dull=.8, hollow=.2, lively=1., rough=.5),
    "hedge mage": dict(pitch=240, mouth=1.02, dull=1.2, hollow=.9, lively=1.3, long=1.15, air=.05, shake=.5),
    "deserter":   dict(pitch=225, mouth=1., dull=1.1, hollow=.5, lively=.6, rough=.35),
    "poacher":    dict(pitch=255, mouth=1.08, dull=.85, hollow=.1, lively=1.1, long=.92, rough=.4),
}
# semitones up, livelier, louder (dB), duller, the mouth wider open, longer, breath
MOODS = {"calm": (0, 1., 0, 0., 1., 1., 1.), "loud": (3.5, 1.7, 3, -.25, 1.15, .95, 1.), "quiet": (-2, .55, -4.5, .3, .9, 1.12, 2.5)}
LEVEL = -27.                                 # dB, as sound.py weighs its files
QUICK = ((2.6, 1.), (.9, -1.6), (-.8, 1.4), (-2.4, -1.))        # semitones up, and how far each slides


def curve(points, n):
    at, to = zip(*points)
    k = np.interp(np.linspace(0, 1, n), at, np.arange(len(at)))
    part = np.minimum(k.astype(int), len(at)-2)
    k = k - part
    k = k*k*(3 - 2*k)                        # (no corners: a mouth has none)
    to = np.array(to, float)
    return to[part]*(1-k) + to[part+1]*k


def syllable(who, seconds, pitch, vowels, onset, rng, mood, attack=.012, release=.04):
    """pitch: [(0..1, semitones)]; vowels: [(0..1, vowel)]."""
    up, _, _, dull, wide, long, air = MOODS[mood]
    n = int(seconds*long*who["long"]*RATE)
    t = np.arange(n)/RATE
    semis = curve(pitch, n) + up + who["shake"]*np.sin(2*np.pi*6.2*t)*np.minimum(1, t/.1)
    f0 = who["pitch"]*2**(semis/12)
    shapes = [(0, ONSETS[onset])] if onset else []
    first = min(.32, .035/(n/RATE))
    shapes += [(max(at, first) if onset else at, VOWELS[v]) for at, v in vowels]
    if shapes[-1][0] < 1:
        shapes.append((1, shapes[-1][1]))
    peaks = [curve([(at, shape[k]) for at, shape in shapes], n)*who["mouth"]*(wide if k == 0 else 1) for k in range(3)]

    def mouth(f):
        return .07 + sum(g/(1 + ((f-peak)/w)**2) for g, peak, w in zip(PEAK, peaks, WIDTH))
    out = np.zeros(n)
    for detune, share in ((1., 1.), (1.011, who["rough"]*1.6)):
        phase = 2*np.pi*np.cumsum(f0*detune)/RATE + detune*40
        for h in range(1, 64):
            f = h*f0
            if f.min() > 11000:
                break
            even = 1 - who["hollow"] if h % 2 == 0 else 1
            fade = np.clip((11000-f)/2000, 0, 1)
            out += share*even*fade*h**-(who["dull"]+dull)*mouth(f)*np.sin(h*phase)
    hiss = np.convolve(rng.standard_normal(n), np.array([.25, .5, .25]), "same")
    out += who["air"]*air*np.sqrt(np.mean(out**2))*2*hiss*(1 + 2*np.exp(-t/.012)*(onset in ("d", "g")))
    env = np.minimum(1, t/attack)*np.minimum(1, (n/RATE - t)/release)
    env *= 1 - .35*t/t[-1]
    return out*np.clip(env, 0, 1)**.8


def level(x):
    """dB, the way sound._level_wav hears it: bass counts for less."""
    from scipy.signal import lfilter
    a = 1 - np.exp(-2*np.pi*500/RATE)
    high = x - lfilter([a], [1, a-1], x)
    e = np.convolve(high**2, np.ones(int(.06*RATE)), "full").max()/int(.06*RATE)
    return 10*np.log10(e + 1e-12)


def takes(who, rng):
    """(mood, kind, vowel, sound) of everything somebody can say."""
    for mood, (_, livelier, louder, *_) in MOODS.items():
        move = who["lively"]*livelier

        def done(kind, vowel, x, db=0.):
            x = x*10**((LEVEL + louder + db - level(x))/20)
            return mood, kind, vowel, x
        for v in VOWELS:
            onsets = [o for o in ("b", "d", "g", "w", "y", None) if (o, v) not in (("w", "u"), ("y", "i"))]
            picks = rng.permutation(len(onsets))
            for n, (base, slide) in enumerate(QUICK):
                yield done("quick", v, syllable(who, .155 + .012*(n % 2), [(0, (base-slide/2)*move), (1, (base+slide/2)*move)],
                                                [(.3, v)], onsets[picks[n]], rng, mood), -1)
            for n in range(2):
                yield done("stress", v, syllable(who, .175, [(0, 1.5*move), (.35, (4.5+n)*move), (1, (1.5-n)*move)],
                                                 [(.2, v), (.55, v), (1, GLIDES[v])] if n else [(.2, v)], onsets[picks[n]], rng, mood), 1)
            for kind, pitch in (("fall", [(0, 1.*move), (.25, 1.5*move), (1, -4.5*move)]), ("rise", [(0, -1.5*move), (.3, -1.5*move), (1, 5.5*move)])):
                for n in range(2):
                    yield done(kind, v, syllable(who, .25 + .04*n, pitch, [(.15, v), (.5, v), (1, GLIDES[v])] if n else [(.15, v)],
                                                 onsets[picks[n+2]], rng, mood, release=.11))


def part(who, seconds, pitch, vowel, base, mood, build=0., close=0.):
    """A piece of a word. It meets its neighbours at `base` semitones, at full
    strength and at the same point of a wave, so that they join without a seam.
    build: the seconds in which the synth builds up; close: in which it closes again."""
    _, _, _, dull, wide, _, air = MOODS[mood]
    n = int(seconds*RATE)
    t = np.arange(n)/RATE
    f0 = who["pitch"]*2**((curve(pitch, n) + base)/12)
    if not build and not close:              # flat: a whole number of waves
        n = int(round(round(seconds*f0[0])*RATE/f0[0]))
        t, f0 = np.arange(n)/RATE, np.full(n, f0[0])
    there = np.ones(n)                       # how far the mouth is open
    if build:
        k = np.minimum(1, t/build)
        there = k*k*(3-2*k)
    if close:
        k = np.minimum(1, (n/RATE - t)/close)
        there = there*k*k*(3-2*k)
    shut = (250, 700, 2250)
    peaks = [(c + (v-c)*there**.7)*who["mouth"]*(wide if k == 0 else 1) for k, (c, v) in enumerate(zip(shut, VOWELS[vowel]))]
    tilt = who["dull"] + dull + 1.3*(1-there)                  # it starts as a hum and gets its overtones
    phase = 2*np.pi*(np.cumsum(f0) - f0[0])/RATE
    if build:
        phase -= phase[-1] + 2*np.pi*f0[-1]/RATE
    phase += np.pi/2                         # (they join where the wave is smooth, not at its edge)
    out = np.zeros(n)
    for h in range(1, 64):
        f = h*f0
        if f.min() > 11000:
            break
        even = 1 - who["hollow"] if h % 2 == 0 else 1
        gain = .07 + sum(g/(1 + ((f-peak)/w)**2) for g, peak, w in zip(PEAK, peaks, WIDTH))
        out += even*np.clip((11000-f)/2000, 0, 1)*h**-tilt*gain*np.sin(h*phase)
    hiss = np.convolve(np.random.default_rng(3).standard_normal(n), np.array([.25, .5, .25]), "same")
    out += who["air"]*air*np.sqrt(np.mean(out**2))*2*hiss
    return out*there**1.2


LEVELS = (3.2, 1.2, -.8, -2.6)               # semitones a word can sit at
WORDS = ("clest", "pine")                    # who has the pieces of words


def pieces(who):
    """(mood, kind + level, vowel, sound): everything a word is made of. open: the
    synth builds; flat: it goes on from there; end: it closes. Short ones for short
    words; fall and rise are the ends of a sentence."""
    for mood in ("calm", "quiet"):
        up, livelier, louder, *_ = MOODS[mood]
        move = who["lively"]*livelier
        for n, high in enumerate(LEVELS):
            base = up + high*move
            for v in VOWELS:
                flat = part(who, .3, [(0, 0), (1, 0)], v, base, mood)
                gain = 10**((LEVEL + louder - level(flat))/20)
                yield mood, f"flat{n}", v, flat*gain
                for kind, args in (("open", (.095, [(0, -3*move), (1, 0)], v, base, mood, .09)), ("open_short", (.05, [(0, -2*move), (1, 0)], v, base, mood, .045)),
                                   ("end", (.1, [(0, 0), (1, -2*move)], v, base, mood, 0, .09)), ("end_short", (.06, [(0, 0), (1, -1*move)], v, base, mood, 0, .055)),
                                   ("fall", (.24, [(0, 0), (1, -4.5*move)], v, base, mood, 0, .16)), ("rise", (.24, [(0, 0), (1, 5.5*move)], v, base, mood, 0, .13))):
                    yield mood, f"{kind}{n}", v, part(who, *args)*gain


def draw(name):
    who = {**PLAIN, **WHO[name]}
    save(name.replace(" ", "_"), takes(who, np.random.default_rng(sum(map(ord, name)))))
    if name in WORDS:
        waves = {mood: [who["pitch"]*2**((MOODS[mood][0] + high*who["lively"]*MOODS[mood][1])/12) for high in LEVELS] for mood in ("calm", "quiet")}
        save(name + "_words", pieces(who), waves)


def save(file, sounds, waves=None):
    index, parts, at = {}, [], 0
    quiet = np.zeros(int(GAP*RATE))
    for mood, kind, vowel, x in sounds:
        x = np.tanh(x*1.1)/1.1
        index.setdefault(mood, {}).setdefault(kind, {}).setdefault(vowel, []).append([round(at/RATE, 6), round(len(x)/RATE, 6)])
        parts += [x, quiet]
        at += len(x) + len(quiet)
    if waves:
        index["waves"] = waves               # Hz of each level
    OUT.mkdir(parents=True, exist_ok=True)
    whole = np.concatenate(parts)
    with soundfile.SoundFile(OUT/f"{file}.ogg", "w", RATE, 1, format="OGG", subtype="VORBIS", compression_level=.6 if waves else .95) as f:
        for i in range(0, len(whole), RATE):     # (libsndfile chokes on one big block)
            f.write(whole[i:i+RATE])
    (OUT/f"{file}.json").write_text(json.dumps(index, separators=(",", ":")))
    print(f"{file}: {len(whole)/RATE:.1f} s, peak {abs(whole).max():.2f}")


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        list(pool.map(draw, [n.lower() for n in sys.argv[1:]] or WHO))
