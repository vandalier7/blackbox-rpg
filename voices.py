"""The voices people talk with, like in Celeste: no words, but syllables.

A line of text is planned first (plan): where its syllables are, which vowel
each has, which are stressed, and how every sentence ends. They follow the
typing, so the voice says "o" when the text does. Then the takes of whoever is
talking (sounds/voices/, drawn by tools/make_voices.py) are strung together
into one sound for the line, so that the rhythm never depends on the frames.

    voices.attach(tui)             # conversations talk from now on
    voices.prepare(["Clest"])      # load ahead; nothing here ever waits
    voices.speak("Clest", chars, times, end)   # -> Speech, or None: no voice

Celeste's rules: one syllable at a time, never the same take twice in a row, a
stressed one now and then, an ending when the text ends. Whoever is
interrupted just stops.
"""
import json
import random
import re
import threading
import time
from array import array
from collections import namedtuple
from pathlib import Path

import sound

ON = False                                   # the owner found them distracting: every line has the typing sound instead
DIR = Path(__file__).resolve().parent / "sounds" / "voices"
VOLUME = .9
PACE = .108                                  # seconds from one syllable to the next, at least
SLOW = .14                                   # the same when someone is quiet
LAZY = 1.35                                  # never slower than this many times that
SPILL = .16                                  # how far a piece may run on after its last letter
TAIL = .3                                    # and the end of the line after its last mark
LONGEST = .3                                 # no take is longer
HUSH = 90                                    # ms in which an interrupted voice is gone
STRESS = .22                                 # how many of the longer words are stressed
KEEP = 6                                     # voices in memory

# at: seconds into the line; room: until the next one; kind: quick, stress, fall or rise
Syllable = namedtuple("Syllable", "at room vowel kind mood high")
WORD = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")
NUCLEUS = re.compile(r"[aeiouy]+")
SOUNDS = {"ee": "i", "ea": "i", "ie": "i", "oo": "u", "ou": "a", "ai": "e", "ay": "e", "ey": "e", "oa": "o", "oi": "o",
          "oy": "o", "au": "o", "ue": "u", "ew": "u", "ei": "e"}
SHORT = dict(a="a", e="e", i="e", o="o", u="a", y="e")     # as in hat, wet, it, lost, but
LONG = dict(a="e", e="i", i="a", o="o", u="u", y="i")      # as in place, he, fire, no, rude, very
WHOLE = {"i": "a", "i'm": "a", "i'll": "a", "i'd": "a", "i've": "a", "my": "a", "by": "a", "why": "a", "you": "u", "your": "o",
         "to": "u", "do": "u", "who": "u", "one": "a", "what": "a", "was": "a", "a": "a", "the": "e", "don't": "o", "some": "a"}
NUMBERS = dict(zip("0123456789", "ouuioaieei"))


# ------------------------------------------------------------- what to say
def syllables(word):
    """[(where in the word, vowel)]"""
    word = word.lower().replace("\u2019", "'")
    if word.isdigit():
        return [(i, NUMBERS[c]) for i, c in enumerate(word)]
    if word in WHOLE:
        return [(0, WHOLE[word])]
    found = [(m.start(), m.group()) for m in NUCLEUS.finditer(word)]
    silent = len(found) > 1 and found[-1][1] == "e" and word.endswith("e") and not word.endswith("le")
    if silent:
        found.pop()
    out = []
    for n, (at, vowel) in enumerate(found):
        begins = 0 if n == 0 else max(found[n-1][0] + len(found[n-1][1]), at-1)
        shape = SOUNDS.get(vowel) or SOUNDS.get(vowel[:2])
        if shape is None:                    # one letter: it depends on what comes after it
            closed = at+1 < len(word) and not (silent and n == len(found)-1)
            shape = SHORT[vowel[0]] if closed else LONG[vowel[0]]
        out.append((begins, shape))
    return out or [(0, "u")]                 # "Mhm."


def phrases(text):
    """(start, end, mood, how it ends) of every piece between two marks."""
    for m in re.finditer(r"[^.!?\u2026]*(?:[.!?\u2026]+[\"'\u201d\u2019)]*|$)", text):
        part = m.group()
        if not WORD.search(part):
            continue
        marks = part[max(w.end() for w in WORD.finditer(part)):]
        loud = "!" in marks or any(len(w) > 1 and w.isupper() for w in WORD.findall(part))
        led = re.search(r"(\.\.\.|\u2026)[\"'\s]*$", text[:m.start()])
        quiet = not loud and ("..." in marks or "\u2026" in marks or bool(led))
        mood = "loud" if loud else "quiet" if quiet else "calm"
        pieces = [p for p in re.finditer(r"[^,;:]+[,;:]*", part) if WORD.search(p.group())]
        for p in pieces:
            ending = None if p is not pieces[-1] or "--" in marks else "rise" if "?" in marks else "fall"
            yield m.start()+p.start(), m.start()+p.end(), mood, ending


def plan(chars, times, end, rng=random):
    """The syllables of a line. times: the second each letter appears; end: of the typing.

    A piece starts with its first letter and says its syllables evenly until
    its last word is there. The text is faster than anyone talks, so what
    doesn't fit is swallowed, the insides of long words first."""
    out, rested, free = [], 9, 0.
    for start, stop, mood, ending in phrases(chars):
        words = list(WORD.finditer(chars, start, stop))
        every = [(m.start()+i, vowel, n == 0, m.group()) for m in words for n, (i, vowel) in enumerate(syllables(m.group()))]
        pace = SLOW if mood == "quiet" else PACE
        begins = max(free, times[words[0].start()])
        after = [k for k in range(words[-1].end(), len(times))]
        closes = next((times[k] for k in after if chars[k].isalnum()), end+TAIL)     # when the next piece begins
        typed = times[words[-1].end()-1]     # the last letter
        room = max(pace, typed + SPILL - begins)
        while len(every) > 1 and pace*len(every) > room:
            inside = [k for k in range(1, len(every)-1) if not every[k][2]] or list(range(1, len(every)-1)) or [0]
            every.pop(inside[len(inside)//2])
        beat = min(LAZY*pace, max(pace, room/len(every)))
        for n, (_, vowel, first, word) in enumerate(every):
            final, kind = n == len(every)-1, "quick"
            shout = len(word) > 1 and word.isupper()
            if final and ending:
                kind = ending
            elif first and rested > 1 and (shout or len(word) > 3 and rng.random() < STRESS*(2 if mood == "loud" else 1)):
                kind, rested = "stress", -1
            rested += 1
            at = begins + n*beat
            free = at + max(.06, closes-at) if final else at+beat
            out.append(Syllable(at, free-at, vowel, kind, mood, 1 - n/max(1, len(every)-1)))
        free = min(free, out[-1].at + LONGEST)
    return out


# Words: for the opening cutscene. at, room: as above; vowels: one per syllable;
# ending: fall or rise if a sentence ends with it; level: 0 is the highest
Word = namedtuple("Word", "at room vowels mood ending level")
LEAST, EACH = .075, .085                     # seconds a word would like: some, and some per syllable


def plan_words(chars, times, end, rng=random):
    """Every word of a line, each with its own start and end. They begin with
    their first letter, or as soon as the one before is over."""
    out, free = [], 0.
    for start, stop, mood, ending in phrases(chars):
        words = list(WORD.finditer(chars, start, stop))
        shapes = [[v for _, v in syllables(m.group())] for m in words]
        closes = next((times[k] for k in range(words[-1].end(), len(times)) if chars[k].isalnum()), end+TAIL)
        begins = max(free, times[words[0].start()])
        likes = [LEAST + EACH*len(v) for v in shapes]
        last = .12 if ending else 0          # the end of a sentence takes its time
        typed = times[words[-1].end()-1] + .1 - begins
        long = min(max(sum(likes), typed) + last, max(.1, closes-begins))
        scale = (long-last)/sum(likes)
        at = begins
        for n, vowels in enumerate(shapes):
            final = n == len(words)-1
            room = likes[n]*scale + (last if final else 0)
            if final and ending:
                room = max(room, .29)        # (what a rise or fall takes)
            down = n/max(1, len(words)-1)*2.4 + rng.uniform(-.8, .8)      # a sentence comes down, not too neatly
            out.append(Word(at, room, vowels, "quiet" if mood == "quiet" else "calm", ending if final else None, max(0, min(3, round(down)))))
            at += room
        free = at
    return out


def talking(said, t):
    """Whether the mouth is open, t seconds into the line."""
    if said and isinstance(said[0], Word):
        return any(s.at <= t < s.at+s.room and (t-s.at)/s.room*len(s.vowels) % 1 < .68 for s in said)
    return any(s.at <= t < s.at + min(s.room*.6, .16 if s.kind in ("quick", "stress") else .2) for s in said)


# ------------------------------------------------------------- whose voice
_banks = {}                                  # file -> {mood: {kind: {vowel: [pcm]}}}, or None
_lock = threading.Lock()
_files = None


def file_of(name):
    """Whose takes to use. Somebody without their own borrows the same ones every time."""
    global _files
    if _files is None:
        _files = sorted(p.stem for p in DIR.glob("*.json") if not p.stem.endswith("_words")) if DIR.is_dir() else []
    own = name.lower().replace(" ", "_")
    if own in _files:
        return own
    others = [f for f in _files if f not in ("clest", "pine")]
    return others[sum(map(ord, own)) % len(others)] if others else None


def words_of(name):
    """The pieces of words of somebody who has them (tools/make_voices.py, WORDS), or None."""
    file = name.lower().replace(" ", "_") + "_words"
    return file if (DIR/f"{file}.json").is_file() else None


def _load(file):
    """Cut the takes out of the file. Slow: never on the game's thread."""
    with _lock:
        if file in _banks:
            return _banks[file]
        try:
            rate, form, channels = sound._mixer.get_init()
            if form != -16:
                raise ValueError("not 16 bit")
            whole = memoryview(sound._mixer.Sound(str(DIR/f"{file}.ogg")).get_raw())
            size = 2*channels
            index = json.loads((DIR/f"{file}.json").read_text())
            waves = index.pop("waves", None)
            bank = {mood: {kind: {vowel: [array("h", bytes(whole[round(at*rate)*size:round((at+long)*rate)*size])) for at, long in takes]
                                  for vowel, takes in vowels.items()} for kind, vowels in kinds.items()} for mood, kinds in index.items()}
            if waves:
                bank["waves"] = waves
        except Exception:                    # no such file, or no way to read it: the old blips
            bank = None
        _banks[file] = bank
        while len(_banks) > KEEP:
            _banks.pop(next(iter(_banks)))
        return bank


def prepare(names, words=False):
    """Load these people's voices in the background. words: the pieces of words, for a cutscene."""
    if not ON or not sound.available():
        return
    files = [f for f in dict.fromkeys(words and words_of(n) or file_of(n) for n in names if n) if f and f not in _banks]
    if files:
        threading.Thread(target=lambda: [_load(f) for f in files], name="voices", daemon=True).start()


def string(bank, said, rate, channels, rng=random):
    """One sound out of many takes."""
    out, last = array("h"), None
    for s in said:
        takes = bank[s.mood][s.kind][s.vowel]
        # A sentence starts high and comes down: the first takes are the higher ones.
        picks = [k for k in range(len(takes)) if (s.vowel, s.kind, k) != last]
        want = (1-s.high)*(len(takes)-1)
        k = min(picks, key=lambda k: abs(k-want) + rng.random()*2.2)
        last = s.vowel, s.kind, k
        begins = round(s.at*rate)*channels
        if len(out) < begins:
            out.frombytes(bytes(2*(begins-len(out))))
        take = takes[k]
        room = max(1, round(s.room*rate))*channels
        if len(take) > room:
            take = take[:room]
            fade = min(room//channels, rate//110)
            for i in range(fade):
                for c in range(channels):
                    j = len(take) - 1 - i*channels - c
                    take[j] = take[j]*i//fade
        out.extend(take)
    return out


DIP = .013                                   # seconds on each side of a new syllable inside a word
SEAM = .45                                   # how quiet it gets there


def compose(bank, word, rate, channels):
    """One word: it opens (the synth builds), stays flat, and ends."""
    kinds, wave = bank[word.mood], rate/bank["waves"][word.mood][word.level]
    get = lambda kind, vowel: kinds[f"{kind}{word.level}"][vowel][0]
    size = round(word.room*rate)
    first, final = word.vowels[0], word.vowels[-1]
    roomy = word.room/len(word.vowels) > .17 or len(word.vowels) > 1 and word.room/len(word.vowels) > .1
    opening = get("open" if roomy else "open_short", first)
    ending = get(word.ending or ("end" if roomy else "end_short"), final)
    if len(opening) + len(ending) > size*channels:
        opening = get("open_short", first)
    out = array("h", opening)
    seams = []
    stop = size - len(ending)//channels      # the flat part lasts until then
    for n, vowel in enumerate(word.vowels):
        if n:
            seams.append(len(out)//channels)
        until = stop if n == len(word.vowels)-1 else min(stop, size*(n+1)//len(word.vowels))
        flat = get("flat", vowel)
        whole = len(flat)//channels
        need = max(0, round((until - len(out)//channels)/wave))      # in whole waves, or it would click
        while need > 0:
            waves = min(need, int(whole/wave + .5))
            out.extend(flat[:min(whole, round(waves*wave))*channels])
            need -= waves
    out.extend(ending)
    half = round(DIP*rate)
    for seam in seams:
        for i in range(max(0, seam-half), min(len(out)//channels, seam+half)):
            gain = SEAM + (1-SEAM)*abs(i-seam)/half
            for c in range(channels):
                out[i*channels+c] = int(out[i*channels+c]*gain)
    return out


def string_words(bank, said, rate, channels):
    out = array("h")
    for word in said:
        begins = round(word.at*rate)*channels
        if len(out) < begins:
            out.frombytes(bytes(2*(begins-len(out))))
        out.extend(compose(bank, word, rate, channels))
    return out


class Speech:
    """A line being said."""

    def __init__(self, file, said):
        self.said, self.channel, self.over = said, None, False
        self.began = time.monotonic()
        self.guard = threading.Lock()
        if file in _banks:
            self.start(_banks[file])
        else:
            threading.Thread(target=lambda: self.start(_load(file)), name="voice", daemon=True).start()

    def start(self, bank):
        if not bank or not self.said:
            return
        try:
            rate, _, channels = sound._mixer.get_init()
            how = string_words if isinstance(self.said[0], Word) else string
            pcm = how(bank, self.said, rate, channels)
            late = int((time.monotonic()-self.began)*rate)*channels
            if late > rate*channels//50:     # it had to be loaded: come in where the text is now
                pcm = pcm[late:]
            with self.guard:
                if pcm and not self.over:
                    self.channel = sound.play_clip(sound._mixer.Sound(buffer=pcm), VOLUME)
        except Exception:                    # (the game was closed meanwhile)
            pass

    def stop(self):
        with self.guard:
            self.over = True
            if self.channel is not None:
                self.channel.fadeout(HUSH)
                self.channel = None


_now = None                                  # the one being said


def speak(name, chars, times, end, said=None):
    """Say a line; whoever was talking stops. None if there is no voice for it."""
    global _now
    hush()
    if not ON or not name or not sound.available():
        return None
    file = file_of(name)
    if said and isinstance(said[0], Word):
        file = words_of(name)
    if file is None or file in _banks and _banks[file] is None:
        return None
    _now = Speech(file, plan(chars, times, end) if said is None else said)
    return _now


def hush():
    global _now
    if _now is not None:
        _now.stop()
        _now = None


def attach(tui_module):
    """Give conversations their voices. tui needs no audio: it only calls core.on_voice."""
    tui_module.core.on_voice = speak
    tui_module.core.on_cast = prepare
