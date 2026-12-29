"""
sound.py - game audio. Uses pygame for audio ONLY (pygame.mixer):
no pygame window, display, events or input.

    import sound
    sound.init()             # safe: does nothing if pygame is missing
    sound.play("hit")        # a built-in synth sound
    sound.play("sfx/door.wav")
    sound.music("music/town.ogg")
    sound.attach(tui)        # menus, typing, shakes etc. make sounds

Built-in sounds are generated in code, so no files are needed:
    move tab select back error type delete open close hit heal coin
speed speed_foe

To use your own file instead of a built-in one, put it in a "sounds"
folder next to the game with the same name, e.g. sounds/hit.wav
(or .ogg). It's picked up automatically.

Install: pip install pygame
"""

import math
import os
import random
import threading
import time
from array import array
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")  # no hello message
try:
    import pygame.mixer as _mixer
except Exception:          # pygame not installed
    _mixer = None

SOUND_DIR = str(Path(__file__).resolve().parent / "sounds")

_ready = False
_rate = 44100
_channels = 2
_cache = {}                # name/path -> pygame Sound (or list of variants)
_loading = set()           # sound effects that play as soon as they are loaded
_overrides = {}            # name -> path from the sounds folder / load()
_sfx_volume = 0.8
_music_volume = 0.6
_ambience_volume = 0.45 * 0.8
_muted = False
WAV_TARGET_DB = -25.0    # weighted 200 ms level, before per-cue gains
WAV_PEAK_DB = -2.0
SYNTH_TRIM_DB = -6.0
FIRST = ("move", "select", "back", "open", "close", "talk", "type", "error", "tab")
LATE = .25               # a sound that took longer than this to load isn't played anymore
IMPACT_CUES = {"slash", "preciseHit", "strongBluntHit", "bluntHit", "blunt_hit",
               "crash", "crashMagicHit", "buzzMagicHit", "hit"}


# ------------------------------------------------------------------ setup

def init(sound_dir=SOUND_DIR):
    """Start the mixer. Returns True if audio works. Never crashes the
    game: without pygame or an audio device, every call just does nothing."""
    global _ready, _rate, _channels
    if _ready:
        return True
    if _mixer is None:
        return False
    try:
        _mixer.pre_init(44100, -16, 2, 512)
        _mixer.init()
        _mixer.set_num_channels(32)  # overlapping swings, impact layers and voices
        _mixer.set_reserved(6)  # two music and four layered ambience channels
        _rate, _, _channels = _mixer.get_init()
    except Exception:
        return False
    _ready = True
    if os.path.isdir(sound_dir):
        for f in os.listdir(sound_dir):
            name, ext = os.path.splitext(f)
            if ext.lower() in (".wav", ".ogg", ".mp3"):
                _overrides[name] = os.path.join(sound_dir, f)
    # load and build every sound effect now, off the main thread, so that
    # neither the start nor the first time each one plays stalls the game
    threading.Thread(target=_prewarm, daemon=True).start()
    return True


def _level_wav(clip, name):
    """Measure a filtered copy, then apply a single gain to the original PCM."""
    rate, fmt, channels = _mixer.get_init()
    if fmt != -16:
        return clip
    pcm = array("h", clip.get_raw())
    if not pcm:
        return clip
    # Approximate hearing sensitivity. Bass counts less than bright tones.
    # Four overlapping 50 ms steps let sustained tones build up more energy
    # than short attacks, without penalizing silence at the end of the file.
    step = max(1, rate // 20)
    blocks = [0.0] * math.ceil(len(pcm) / (step * channels))
    alpha = 1 - math.exp(-2 * math.pi * 500 / rate)
    for channel in range(channels):
        low = 0.0
        samples = pcm[channel::channels]
        for i in range(0, len(samples), step):
            energy = 0.0
            for sample in samples[i:i+step]:
                low += alpha * (sample - low)
                high = sample - low
                energy += high * high
            blocks[i // step] += energy
    loudest = max(sum(blocks[i:i+4]) for i in range(len(blocks)))
    rms = math.sqrt(loudest / (4 * step * channels))
    if not rms:
        return clip
    peak = max(max(pcm), -min(pcm))
    target = WAV_TARGET_DB + (3 if name in IMPACT_CUES else 0)
    gain = min(32767 * 10 ** (target / 20) / rms,
               32767 * 10 ** (WAV_PEAK_DB / 20) / peak,
               4.0)  # avoid amplifying near-silence by more than 12 dB
    return _mixer.Sound(buffer=array("h", (int(v * gain) for v in pcm)))


def _prewarm():
    """Every sound effect, those the start menu needs first."""
    for name in dict.fromkeys((*FIRST, *_overrides, *PRESETS)):
        _try(name)


def _try(name):
    """_get() that remembers a broken or missing file instead of failing."""
    try:
        return _get(name)
    except Exception:
        _cache[name] = None


def _background(name, then=None):
    """Load a sound in a thread of its own, then call then(). Returns the thread."""
    def load():
        _try(name)
        if then:
            then()
    thread = threading.Thread(target=load, name="sound", daemon=True)
    thread.start()
    return thread


def available():
    return _ready


# ------------------------------------------------------------------ synth

def _wave(kind, phase):
    if kind == "square":
        return 1.0 if phase % 1.0 < 0.5 else -1.0
    if kind == "tri":
        p = phase % 1.0
        return 4 * p - 1 if p < 0.5 else 3 - 4 * p
    if kind == "saw":
        return 2 * (phase % 1.0) - 1
    if kind == "noise":
        return random.uniform(-1, 1)
    return math.sin(2 * math.pi * phase)


def tone(f0, f1=None, ms=80, wave="square", volume=0.5, attack_ms=3):
    """A list of float samples: one note sliding from f0 to f1 Hz."""
    f1 = f0 if f1 is None else f1
    n = max(1, int(_rate * ms / 1000))
    att = max(1, int(_rate * attack_ms / 1000))
    out = []
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = f0 * (f1 / f0) ** t if f0 > 0 and f1 > 0 else f0 + (f1 - f0) * t
        phase += freq / _rate
        env = min(1.0, i / att) * (1 - t) ** 1.5      # quick in, fade out
        out.append(_wave(wave, phase) * env * volume)
    return out


def mix(*parts):
    """Layer sample lists on top of each other."""
    n = max(len(p) for p in parts)
    return [max(-1.0, min(1.0, sum(p[i] for p in parts if i < len(p))))
            for i in range(n)]


def chain(*parts):
    """Play sample lists one after another."""
    out = []
    for p in parts:
        out.extend(p)
    return out


def after(ms, samples):
    """Start samples later (silence in front), for layering with mix()."""
    return [0.0] * int(_rate * ms / 1000) + samples


def bell(f, ms=900, volume=0.2):
    """A soft ringing note: a sine with a quieter octave on top."""
    return mix(tone(f, ms=ms, wave="sine", volume=volume, attack_ms=4),
               tone(f * 2, ms=ms // 2, wave="sine", volume=volume * 0.3,
                    attack_ms=4))


def to_sound(samples):
    """Float samples (-1..1) -> pygame Sound matching the mixer format."""
    data = array("h")
    for s in samples:
        v = int(max(-1.0, min(1.0, s)) * 32767)
        for _ in range(_channels):
            data.append(v)
    return _mixer.Sound(buffer=data.tobytes())


# built-in sounds: name -> function making samples (or a list of variants)
PRESETS = {
    "move":   lambda: tone(880, ms=22, volume=0.18),
    "tab":    lambda: chain(tone(740, ms=20, volume=0.18),
                            tone(990, ms=28, volume=0.18)),
    "select": lambda: chain(tone(660, 880, ms=45, volume=0.25),
                            tone(990, 1320, ms=60, volume=0.22)),
    "back":   lambda: tone(660, 380, ms=70, volume=0.22),
    "error":  lambda: chain(tone(180, ms=70, volume=0.3),
                            tone(140, ms=90, volume=0.3)),
    "type":   lambda: [tone(f, ms=14, wave="tri", volume=0.25)
                       for f in (1100, 1250, 1400)],
    "delete": lambda: tone(600, 450, ms=22, wave="tri", volume=0.25),
    "talk":   lambda: [tone(f, ms=18, wave="square", volume=0.08)
                       for f in (520, 560, 600)],
    "open":   lambda: tone(440, 700, ms=50, wave="tri", volume=0.25),
    "close":  lambda: tone(700, 440, ms=50, wave="tri", volume=0.25),
    "hit":    lambda: mix(tone(0, ms=140, wave="noise", volume=0.35),
                          tone(170, 50, ms=160, volume=0.4)),
    # something heavy comes down: a thump far below the crack of it
    "slam":   lambda: mix(tone(95, 32, ms=420, wave="sine", volume=0.75, attack_ms=1),
                          tone(150, 40, ms=170, wave="square", volume=0.22, attack_ms=1),
                          tone(0, ms=230, wave="noise", volume=0.3, attack_ms=1)),
    "heal":   lambda: chain(*[tone(f, ms=55, wave="sine", volume=0.3)
                              for f in (523, 659, 784, 1047)]),
    "coin":   lambda: chain(tone(988, ms=60, volume=0.2),
                            tone(1319, ms=160, volume=0.2)),
    # interrupted by an enemy: a sharp "!" blip, then a punch
    "encounter": lambda: chain(
        tone(1568, ms=45, wave="square", volume=0.22, attack_ms=1),
        tone(2093, ms=70, wave="square", volume=0.22, attack_ms=1),
        mix(tone(0, ms=110, wave="noise", volume=0.18),
            tone(420, 90, ms=160, wave="square", volume=0.25))),
    # battle won: a quick fanfare that lands on a held chord
    "victory": lambda: chain(
        *[tone(f, ms=70, wave="square", volume=0.16) for f in (523, 659, 784)],
        mix(tone(1047, ms=520, wave="square", volume=0.14),
            tone(1319, ms=520, wave="tri", volume=0.16),
            tone(784, ms=520, wave="tri", volume=0.12))),
    # new quest: a bright "ta-dah", up a fifth, that rings a little
    "quest_new": lambda: mix(bell(659, ms=500, volume=0.18),
                             after(140, bell(988, ms=800, volume=0.2)),
                             after(140, bell(1319, ms=700, volume=0.1))),
    # quest progress: a short soft two-note ding
    "quest_step": lambda: mix(bell(880, ms=300, volume=0.16),
                              after(90, bell(1175, ms=450, volume=0.16))),
    # speed bonus (Clest): a fast rising whoosh into a bright double blip
    "speed":  lambda: chain(
        mix(tone(0, ms=110, wave="noise", volume=0.14),
            tone(400, 1900, ms=110, wave="tri", volume=0.24)),
        tone(1568, ms=40, wave="square", volume=0.18, attack_ms=1),
        tone(2093, ms=90, wave="square", volume=0.18, attack_ms=1)),
    # speed bonus (enemy): the same rush, lower and harsher
    "speed_foe": lambda: chain(
        mix(tone(0, ms=110, wave="noise", volume=0.16),
            tone(180, 800, ms=110, wave="square", volume=0.2)),
        tone(392, ms=45, wave="square", volume=0.2, attack_ms=1),
        tone(311, ms=100, wave="square", volume=0.2, attack_ms=1)),
    # quest done: a rising chime that rings out
    "quest":  lambda: mix(*[after(i * 110, bell(f, ms=1100 - i * 120))
                            for i, f in enumerate((784, 988, 1175, 1568))]),
}


def _pitched(clip, cents):
    """Resample one cue on the loader thread. Keep the mixer channels together."""
    if isinstance(clip, list):
        return [_pitched(item, cents) for item in clip]
    if clip is None or _mixer.get_init()[1] != -16:
        return clip
    samples = array("h", clip.get_raw())
    frames = len(samples)//_channels
    ratio = 2**(cents/1200)
    out = array("h")
    for n in range(int((frames-1)/ratio)):
        position = n*ratio
        i = int(position)
        f = position-i
        for k in range(i*_channels, (i+1)*_channels):
            out.append(round(samples[k]+f*(samples[k+_channels]-samples[k])))
    return _mixer.Sound(buffer=out)


def _get(name):
    if name in _cache:
        return _cache[name]
    if isinstance(name, tuple):
        cue, cents = name
        _cache[name] = _pitched(_get(cue), cents)
        return _cache[name]
    snd = None
    path = _overrides.get(name)
    if path is None and os.path.isfile(name):
        path = name
    if path:
        snd = _mixer.Sound(path)
        if str(path).lower().endswith(".wav"):
            snd = _level_wav(snd, name)
    elif name in PRESETS:
        made = PRESETS[name]()
        if made and isinstance(made[0], list):
            snd = [to_sound(v) for v in made]     # variants
        else:
            snd = to_sound(made)
    _cache[name] = snd
    return snd


def preload(*names):
    """Generate/load sounds now so the first play has no delay.
    No names = all built-ins."""
    if not _ready:
        return
    for name in names or PRESETS:
        _get(name)


# ------------------------------------------------------------------ playing

def play(name, volume=1.0, *, cents=0):
    """Play a built-in sound name or a file path. Overlaps freely. Never
    waits: one that isn't loaded yet plays when it is, or not at all if that
    takes too long."""
    if not _ready or _muted:
        return
    if cents:
        name = (name, cents)
    if name not in _cache:
        if name not in _loading:
            asked = time.monotonic()
            _loading.add(name)

            def ready():
                _loading.discard(name)
                if time.monotonic() - asked < LATE:
                    try:
                        play(name, volume)
                    except Exception:    # (the game was closed meanwhile)
                        pass
            _background(name, ready)
        return
    snd = _cache[name]
    if snd is None:
        return
    if isinstance(snd, list):
        snd = random.choice(snd)
    if isinstance(name, tuple):
        name = name[0]
    if name in PRESETS and name not in _overrides:
        volume *= 10 ** (SYNTH_TRIM_DB / 20)
    if name == "hit":
        volume *= 10 ** (-8 / 20)
    ch = snd.play()
    if ch is not None:
        ch.set_volume(max(0.0, min(1.0, volume * _sfx_volume)))


def play_clip(clip, volume=1.0):
    """Play a Sound made elsewhere (voices.py). Returns its channel, or None."""
    if not _ready or _muted:
        return None
    ch = clip.play()
    if ch is not None:
        ch.set_volume(max(0.0, min(1.0, volume * _sfx_volume)))
    return ch


def load(name, path):
    """Use a file for a sound name, e.g. load("hit", "sfx/punch.wav")."""
    _overrides[name] = path
    _cache.pop(name, None)


def define(name, samples):
    """Register your own synth sound, e.g. define("zap", tone(1500, 200))."""
    PRESETS[name] = lambda: samples
    _cache.pop(name, None)


def music(path, loop=True, volume=None, fade_ms=500):
    """Start background music (replaces what's playing)."""
    global _music_volume
    if not _ready:
        return
    if volume is not None:
        _music_volume = volume
    try:
        _mixer.music.load(path)
        _mixer.music.set_volume(0 if _muted else _music_volume)
        _mixer.music.play(-1 if loop else 0, fade_ms=fade_ms)
    except Exception:
        pass


def stop_music(fade_ms=500):
    if _ready:
        _mixer.music.fadeout(fade_ms)


class _FadeChannel:
    """One mixer voice with a configurable fade envelope measured in real seconds."""

    def __init__(self, index, seconds, fade_db=None):
        self.channel = _mixer.Channel(index)
        self.seconds = seconds
        self.fade_db = fade_db
        self.started = 0
        self.ends = math.inf
        self.release = None

    def _curve(self, progress):
        if progress <= 0:
            return 0.0
        if progress >= 1:
            return 1.0
        if self.fade_db is None:
            return progress
        return 10 ** (self.fade_db * (1 - progress) / 20)

    def gain(self, now):
        attack = (now - self.started) / self.seconds
        tail = (self.ends - now) / self.seconds
        gain = self._curve(min(attack, tail))
        if self.release is not None:
            start, level = self.release
            gain = min(gain, level * self._curve(1 - (now - start) / self.seconds))
        return max(0, gain)

    def fade_out(self, now):
        if self.release is None and self.channel.get_busy():
            self.release = now, self.gain(now)

    def play(self, clip, now, loop):
        self.started = now
        self.ends = math.inf if loop else now + clip.get_length()
        self.release = None
        self.channel.set_volume(0)
        self.channel.play(clip, loops=-1 if loop else 0)

    def update(self, now, volume):
        if self.channel.get_busy():
            level = self.gain(now)
            if self.release is not None and level <= 0:
                self.channel.stop()
            else:
                self.channel.set_volume(level * volume)


class AreaAudio:
    """Schedule one-shot area music using real seconds supplied by Screen.tick."""

    def __init__(self):
        self.root = Path(__file__).resolve().parent
        self.rng = random.Random()
        self.area = None
        self.due = None
        self.track = None
        self.ambience = {}
        self.music_voices = [_FadeChannel(i, 5, fade_db=-40) for i in (0, 1)]
        self.ambient_voices = [_FadeChannel(i, 1) for i in (2, 3, 4, 5)]
        self.current_music = None
        self.loading = {}            # path -> the thread that loads it

    def _loaded(self, path):
        """Whether a track can start now. If not, load it in a thread of its
        own: a whole song takes long enough to hold up the game."""
        path = str(path)
        if path in _cache:
            self.loading.pop(path, None)
            return True
        if path not in self.loading:
            self.loading[path] = _background(path)
        return False

    def _start(self, voices, path, now, loop=False):
        try:
            loading = time.monotonic()
            clip = _get(str(path))
            if clip is not None:
                # On rapid travel, reuse the quietest outgoing channel.
                voice = min(voices, key=lambda v: v.gain(now) if v.channel.get_busy() else -1)
                voice.play(clip, now + (time.monotonic() - loading), loop)
                return voice
        except Exception:  # optional asset or unsupported decoder
            pass

    def update(self, now, area, track, ambience):
        # Finish outgoing fades before checking whether a new track can start.
        for voice in self.music_voices:
            voice.update(now, 0 if _muted else _music_volume)
        if area != self.area or track != self.track:
            if self.current_music is not None:
                self.current_music.fade_out(now)
            self.current_music = None
            self.area = area
            self.track = track
            self.due = now
            # Every switch gets the same 50% immediate-play roll as area entry.
            if track and self.rng.random() >= 0.5:
                self.due += self.rng.uniform(60, 180)
        if track:
            if self.due is None:
                if self.current_music is None or not self.current_music.channel.get_busy():
                    self.due = now + self.rng.uniform(180, 300)
            elif (now >= self.due and self._loaded(self.root / "music" / track) and not any(
                    voice.channel.get_busy() for voice in self.music_voices)):
                self.current_music = self._start(self.music_voices, self.root / "music" / track, now)
                self.due = None

        desired = set() if _muted else set(ambience or ())
        for name in list(self.ambience):
            if name not in desired:
                self.ambience.pop(name).fade_out(now)
        for name in sorted(desired - self.ambience.keys()):
            available = [v for v in self.ambient_voices
                         if v not in self.ambience.values()]
            if available and self._loaded(self.root / "ambience" / name):
                voice = self._start(available, self.root / "ambience" / name,
                                    now, loop=True)
                if voice is not None:
                    self.ambience[name] = voice
        self._update_volumes(now)

    def _update_volumes(self, now):
        for voice in self.music_voices:
            voice.update(now, 0 if _muted else _music_volume)
        for voice in self.ambient_voices:
            voice.update(now, 0 if _muted else _ambience_volume)

    def close(self):
        """Stop all audio immediately on exit; never wait for fades."""
        _mixer.music.stop()
        _mixer.stop()
        for thread in self.loading.values():     # (the mixer must not go away under it)
            thread.join(timeout=2)


def volumes():
    return {"music": _music_volume, "sfx": _sfx_volume,
            "ambience": _ambience_volume}


def set_volume(sfx=None, music=None, ambience=None):
    """Set independent gains between 0.0 and 1.0."""
    global _sfx_volume, _music_volume, _ambience_volume
    if sfx is not None:
        _sfx_volume = max(0.0, min(1.0, sfx))
    if music is not None:
        _music_volume = max(0.0, min(1.0, music))
        if _ready and not _muted:
            _mixer.music.set_volume(_music_volume)
    if ambience is not None:
        _ambience_volume = max(0.0, min(1.0, ambience))


def mute(on=True):
    global _muted
    _muted = on
    if _ready:
        _mixer.music.set_volume(0 if on else _music_volume)
        if on:
            for index in range(_mixer.get_num_channels()):
                channel = _mixer.Channel(index)
                if index < 4:
                    channel.set_volume(0)
                else:
                    channel.stop()


def toggle_mute():
    mute(not _muted)
    return _muted


# ------------------------------------------------------------------ tui hookup

# UI event -> sound name. Change entries or set one to None to silence it.
UI_SOUNDS = {
    "move": "move", "tab": "tab", "select": "select", "back": "back", "error": "error",
    "type": "type", "delete": "delete", "open": "open", "close": "close",
    "shake": "hit", "bar_up": "heal", "wait_done": "coin",
    "job_done": "coin", "talk": "talk",
    "hit": "hit", "slam": "slam", "heal": "heal", "coin": "coin",   # game code: tui.sfx(...)
    "quest": "quest", "encounter": "encounter", "victory": "victory",
    "quest_new": "quest_new", "quest_step": "quest_step",
    "dawn": "dawn", "night": "night",  # one-shot time-of-day transitions
    "speed": "speed", "speed_foe": "speed_foe",     # a speed-bonus turn
    "purchase": "purchase",                          # sounds/purchase.mp3
}


def attach(tui_module, mapping=None):
    """Make tui play sounds for its UI events. tui doesn't need pygame:
    it just calls tui.on_sound(event), which this sets up."""
    if mapping:
        UI_SOUNDS.update(mapping)

    def on_sound(event):
        name = UI_SOUNDS.get(event)
        if name:
            play(name)

    tui_module.on_sound = on_sound
    # tui is a package: the hook lives in tui.core, where _sfx reads it
    core = getattr(tui_module, "core", None)
    if core is not None:
        core.on_sound = on_sound
