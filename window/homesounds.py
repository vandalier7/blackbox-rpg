"""What Clest and Pine sound like in the Lotus home.

An Ear listens to a Place (testcontent/homehud.py): once per frame it looks at
how the two are posed and at the props between them, and whatever just began
makes its sound. So a new scene in scenes.py has its sounds right away: a
mouth that opens is a voice, a heart that appears chimes, a splash splashes.
CUES is for the few things nobody can tell from that.

The files are sounds/home_*.wav. sound.py loads them in the background when
the game starts, and never waits for one. VOLUME: how loud each may be.
"""
import random

import sound

from . import catalogue, scenes

VOLUME = {"voice": .5, "laugh": .6, "call": 1, "gasp": .7, "hm": .6, "grumble": .65, "no": .7, "sneeze": .9, "snore": .5,
          "hum": .45, "whistle": .3, "pat": .5, "squish": .6, "boing": .6, "hop": .36, "land": .45, "moss": .6, "poof": .75,
          "swish": .45, "whirl": .4, "splash": .8, "plip": .5, "gush": .8, "blub": .42, "scrub": .4, "puff": .38, "dizzy": .32,
          "munch": .42, "sip": .5, "dish": .38, "pop": .28, "dot": .22, "heart": .5, "twinkle": .35, "glow": .6, "clap": .7,
          "poke": .48, "cut": .6, "door": .6, "tile": .4}
VARIANTS = {"clest": 5, "pine": 5, "clest_laugh": 2, "pine_laugh": 2, "clest_munch": 2, "pine_munch": 2, "pat": 3, "munch": 2, "blub": 2}
GAP = {"heart": .5, "twinkle": .6, "puff": .4, "splash": .15, "plip": .3, "blub": .55, "scrub": .3, "whirl": .34, "dizzy": .85,
       "poof": .12, "hop": .12, "land": .12, "squish": .14, "pat": .12, "swish": .15, "munch": .2, "dish": .15}
CHEW = .5                                    # noms of one of them
LANDS = {"couch": "moss", "table": "poof", "bath": "splash", "stool": "squish"}      # how a piece takes somebody
# scene -> (seconds since it began, sound): what can't be seen in poses and props
_sneezes = tuple((at-.36, "sneeze") for at in (2.3, 4.5, 6.7))
_pokes = tuple((at, "poke") for at in (.9, 1.3, 1.7, 4.8, 5.2)) + ((5.95, "clap"),)
CUES = {scenes.sneeze: _sneezes, scenes.sneeze_alone: _sneezes, scenes.tease: _pokes, scenes.high_five: ((1.5, "clap"),),
        scenes.swat: ((2.18, "clap"),), scenes.shove: ((2.8, "poof"),)}
HUSH = .3                                    # nobody talks right after one of those


class Ear:
    def __init__(self, play=None):
        self.play = play or (lambda name, volume: sound.play(name, volume))
        self.rng = random.Random()
        self.now, self.last = 0., {}         # when each sound was made last
        self.scene = None                    # (scene, seconds into it) of the last frame
        self.seen, self.poses, self.stages = {}, {}, {}
        self.trip = self.call = None

    def make(self, name, of=None, volume=1.):
        """of: whose voice, or None; name: one of VOLUME."""
        if self.now - self.last.get((name, of), -9) < (CHEW if of and name == "munch" else GAP.get(name, 0)):
            return
        self.last[name, of] = self.now
        file = name if of is None else of if name == "voice" else f"{of}_{name}"
        if file in VARIANTS:
            file += str(self.rng.randint(1, VARIANTS[file])) if file not in ("clest", "pine") else f"_{self.rng.randint(1, VARIANTS[file])}"
        self.play("home_"+file, VOLUME[name.rstrip("0123456789")]*volume)

    def set_down(self, piece):
        """A piece of furniture finds its place."""
        self.play("home_land", VOLUME["land"]*1.6)
        if piece in LANDS:
            self.play("home_"+LANDS[piece], VOLUME[LANDS[piece]]*.8)

    def hear(self, place, dt):
        self.now += dt
        tg, call = place.together, place.call
        self.cues(tg)
        self.steps(tg)
        self.doorway(place.trip)
        self.calls(place, call)
        props = [(*prop, None) for prop in tg.props] if tg else []
        if call:
            props += [(kind, x, y, more, who.name) for who, kind, x, y, more in call.props()]
        self.things(props, tg)
        for who in place.present:
            self.body(who, props, tg)

    # ---- one kind of thing after the other
    def cues(self, tg):
        was, self.scene = self.scene, None
        if not tg or not tg.playing:
            return
        scene = tg.book[tg.scene][0]
        self.scene = scene, tg.t
        since = was[1] if was and was[0] is scene and was[1] <= tg.t else 0
        for at, name in CUES.get(scene, ()):
            if since <= at < tg.t:
                self.make(name)

    def steps(self, tg):
        """Up on it, and down again."""
        was, self.stages = self.stages, {}
        if not tg or tg.name == catalogue.MEET:
            return
        for who, part in tg.parts.items():
            self.stages[who.name] = part.stage
            before = was.get(who.name)
            if before == part.stage or before is None:
                continue
            if part.stage in ("hop", "off"):
                self.make("hop")
                if part.stage == "off" and tg.name == "bath":
                    self.make("plip", volume=1.2)
            elif part.stage == "sit" and part.seat.z:
                self.make(LANDS.get(tg.name, "land"))
            elif before == "off":
                self.make("land")

    def doorway(self, trip):
        stage = trip.stage if trip else None
        if stage != self.trip and stage in ("leave", "enter"):
            self.make("door")
        self.trip = stage

    def calls(self, place, call):
        if call and call is not self.call:
            self.make("call", call.who.name)
        self.call = call

    def things(self, props, tg):
        """What has just appeared, or changed enough to be heard."""
        was, self.seen = self.seen, {}
        for kind, x, y, more, _ in props:
            self.seen.setdefault(kind, []).append((x, y, more))
        for kind, of_it in self.seen.items():
            old = was.get(kind, [])
            fresh = len(of_it) > len(old)
            if kind == "bubble":
                for x, y, more in of_it:
                    if not any(o[2] == more and abs(o[0]-x) < 6 for o in old):
                        self.bubble(x, more, props, tg)
            elif kind == "heart" and (fresh or min(m for _, _, m in of_it) < min(m for _, _, m in old) - .3):
                self.make("heart")
            elif kind == "stool":
                low, turn = of_it[0][2]
                before = old[0][2][0] if old else 0
                if low - before >= 1 and self.now - self.last.get(("low", None), -9) > .25:
                    self.last["low", None] = self.now
                    self.make("squish", volume=.6 + .1*low)
                elif before - low >= 3:
                    self.make("boing")
            elif kind in ("splash", "arc") and fresh:
                strong = max(m[1] for _, _, m in of_it) if kind == "splash" else 3 if max(m[3] for _, _, m in of_it) > 20 else 1
                self.make(("gush" if strong > 1 else "plip") if kind == "arc" else "splash" if strong > 1 else "plip")
            elif kind == "suds" and int(self.now/.6) != int((self.now-.02)/.6):
                self.make("blub")
            elif kind == "foam" and "hand" in self.seen and self.rubs(props):
                self.make("scrub")
            elif kind in ("puff", "spore") and fresh:
                self.make("puff", volume=1.3 if kind == "spore" else 1)
            elif kind == "feather" and fresh:
                self.make("poof")
            elif kind == "pillow" and fresh:
                self.make("swish")
            elif kind == "whoosh":
                self.make("whirl")
            elif kind == "dizzy":
                self.make("dizzy")
            elif kind == "slash" and (fresh or of_it[0][2][2] != old[0][2][2]):
                self.make("cut")
            elif kind == "spark" and fresh:
                self.make("twinkle", volume=.7)
            elif kind in ("light", "mote") and fresh:
                self.make("glow", volume=1 if kind == "light" else .7)
            elif kind == "note":
                for _, _, (t, n) in of_it:
                    if not any(m[1] == n for _, _, m in old):
                        hers = tg and (tg.alone or "clest") == "clest"
                        self.make(("hum" if hers else "whistle") + str(n % 4 + 1))
            elif kind == "zzz":
                part = int(of_it[0][2]*.45)
                if not old or part != int(old[0][2]*.45):
                    self.make("snore")
            elif kind in ("plate", "pile", "bowl", "cup", "picture") and fresh:
                self.make("dish" if kind != "picture" else "pop")
            elif kind == "bowl" and any(y < 0 <= o[1] for (_, y, _), o in zip(of_it, old)):
                self.make("sip")
            elif kind == "cup" and old and of_it[0][1] < 2 <= old[0][1]:
                self.make("sip")
            elif kind == "leaf" and fresh:
                self.make("pop", volume=.6)
        if len(was.get("bun", ())) > len(self.seen.get("bun", ())):
            self.make("munch")
            left = [round(x) for x, _, _ in self.seen.get("bun", ())]
            for x, _, _ in was["bun"]:       # whoever is nearest has it in their mouth now
                if round(x) not in left:
                    self.last["bun", tg and tg.alone or self.near(x)] = self.now

    @staticmethod
    def rubs(props):
        """A hand near the foam that isn't hers."""
        return any(kind == "hand" and more == "pine" for kind, _, _, more, _ in props)

    def bubble(self, x, what, props, tg):
        """What one of them thinks or says. Which one: the closer one."""
        of = next((who for kind, bx, _, more, who in props if kind == "bubble" and bx == x and more == what and who), None)
        of = of or tg and tg.alone or self.near(x)
        if what == "!":
            self.make("gasp", of)
        elif what == "?":
            self.make("hm", of)
        elif what == "no":
            self.make("no", of)
        elif what == "angry":
            self.make("grumble" if of == "clest" else "hm", of)
        elif what == "smile":
            self.make("laugh", of)
        elif what.strip("."):
            self.make("pop")
        else:
            self.make("dot")

    def near(self, x):
        """Whose bubble is at x."""
        return min(self.poses, key=lambda name: abs(self.poses[name]["x"]-x), default="clest")

    def body(self, who, props, tg):
        pose, was = who.pose, self.poses.get(who.name, {})
        x = 0
        if tg:
            x = (who.a-who.b - tg.a+tg.b)*12
        now = self.poses[who.name] = {"mouth": bool(pose and pose.mouth), "dip": bool(pose and pose.dip), "up": pose.up if pose else 0, "x": x}
        if not pose or not was:
            return
        if now["mouth"] and not was["mouth"]:
            busy = [self.now - self.last.get(key, -9) < wait for key, wait in ((("bun", who.name), 1.), (("sneeze", None), .9), (("clap", None), HUSH))]
            if "note" in self.seen:          # humming
                pass
            elif busy[0] or self.scene and self.scene[0] is scenes.shove and self.scene[1] > 4.5:     # (a mouthful)
                self.make("munch", who.name)
            elif not any(busy) and not (self.call and self.call.who is who and self.call.t < self.call.SHOUT):
                glad = pose.eyes is False and (pose.stand or pose.blush or pose.up > 0)
                if glad and self.now - self.last.get(("laugh", who.name), -9) > .5:
                    self.make("laugh", who.name)
                elif not glad:
                    self.make("voice", who.name)
        if now["dip"] and not was["dip"] and any(kind == "hand" for kind, *_ in props):
            self.make("pat")
        if was["up"] <= 1 < now["up"] and now["up"] - was["up"] > 0:
            self.make("hop")
        elif was["up"] > 1 >= now["up"] and "stool" not in self.seen:
            self.make("land" if not tg or tg.name not in ("couch",) else "moss", volume=.7)
