"""Every animation of Clest and Pine in the Lotus home, one line each.

    name     what it is called; close to what it shows
    scene    the function in scenes.py that draws it
    long     seconds, or FOREVER: until the player gets up
    where    "meet": Enter next to the other one    "call": they came when called
             "couch", "table", "bath", "stool": on that piece of furniture
    who      "both"; "clest" or "pine": she or he has the piece, the other one
             stands by; "clest alone" or "pine alone": the other one is elsewhere
    kind     "awkward": they'd never admit it    "playful"    "quiet"
             "sweet": openly fond of each other
    used     whether the game plays it. False: it stays here, and nothing in
             the game leads to it. Say True to have it back.
    needs    how far the closeness has to be for it, 1 to 5 (closeness in
             lotus.py, not in use yet: until then nothing has to wait)
    about    what happens

`python -m window.catalogue` prints it as a table.
"""
import math
from collections import namedtuple

from . import scenes as s

FOREVER = math.inf
MEET = "each other"                          # not furniture: they stand and face each other
Entry = namedtuple("Entry", "name scene long where who kind used needs about")

CATALOGUE = [Entry(*line) for line in (
    # ---- Enter next to the other one
    ("swatted headpat", s.swat, 10, "meet", "both", "awkward", True, 1, "She swats his hand away, then comes closer and lets him."),
    ("flower, whatever", s.shrug, 8.6, "meet", "both", "awkward", True, 1, "He holds out a flower and looks away. She shrugs, and keeps it in secret."),
    ("rude whisper", s.rude, 10, "meet", "both", "awkward", True, 1, "She whispers something rude. He stares, and whispers something back."),
    ("radish talk", s.chat, 10.4, "meet", "both", "playful", True, 1, "She talks about food. He tries another subject."),
    ("bragging", s.brag, 8.4, "meet", "both", "playful", True, 1, "What she did to that beast. He claps."),
    ("poking", s.tease, 9.3, "meet", "both", "playful", True, 1, "She pokes him, also from behind. He flicks her forehead."),
    ("headpat", s.pat, 11, "meet", "both", "sweet", False, 2, "She grumbles, then melts, and wants more when he stops."),
    ("ruffled hair", s.ruffle, 8.4, "meet", "both", "sweet", False, 2, "She has to jump to pat him, so he bends down."),
    ("whisper", s.whisper, 8.4, "meet", "both", "sweet", False, 3, "Nobody will know what she said, but he blushes."),
    ("heartlight", s.heartlight, 10, "meet", "both", "sweet", False, 5, "The light she once offered him. How they propose in the story, so it should be rare."),
    # ---- after a Call
    ("hello", s.hello, 4.3, "call", "both", "playful", True, 1, "They wave. All good? All good."),
    ("high five", s.high_five, 3.9, "call", "both", "playful", True, 1, "Up high!"),
    ("news", s.news, 5, "call", "both", "playful", True, 1, "There was this beast, and it fell over a root. Both laugh."),
    ("flower, whatever", s.shrug, 8.6, "call", "both", "awkward", True, 1, "The same as next to each other."),
    ("flower", s.gift, 5.2, "call", "both", "sweet", False, 2, "He gives her a flower, and it goes on her hat."),
    # ---- the moss couch
    ("nap on a shoulder", s.nap, FOREVER, "couch", "both", "quiet", True, 1, "Whoever sits in front falls asleep on the other one."),
    ("pillow fight", s.pillows, 7.6, "couch", "both", "playful", True, 1, "She starts it. He finishes it."),
    ("bouncing", s.bounce, 8, "couch", "both", "playful", True, 1, "She bounces, and he goes up and down with it."),
    ("bouncing alone", s.bounce_alone, 7, "couch", "clest alone", "playful", True, 1, "The whole couch for her."),
    ("dozing off, her", s.doze, FOREVER, "couch", "clest alone", "quiet", True, 1, "With a pillow."),
    ("dozing off, him", s.doze_him, FOREVER, "couch", "pine alone", "quiet", True, 1, "With a pillow."),
    # ---- the low table
    ("shoved bun", s.shove, 9, "table", "both", "awkward", True, 1, "He is too slow, so she shoves it in his face. He chews."),
    ("stolen food", s.steal, 12.2, "table", "both", "playful", True, 1, "Hers is gone. His is right there."),
    ("hot soup", s.soup, 9.2, "table", "both", "quiet", True, 1, "He blows on his. She doesn't."),
    ("eating race", s.race, 8.8, "table", "both", "playful", True, 1, "A pile, one bun left, and one of them wins."),
    ("feeding him", s.feed, 8.3, "table", "both", "sweet", False, 3, "She holds one out to him, and he eats it from her hand."),
    ("snack", s.snack, 7, "table", "clest alone", "quiet", True, 1, "She eats, and looks around for more."),
    ("quiet cup", s.quiet, 9, "table", "pine alone", "quiet", True, 1, "Peace, at last."),
    # ---- the bath barrel
    ("soaking", s.soak, 10.2, "bath", "both", "quiet", True, 1, "She hums. He sinks."),
    ("splash fight", s.splashes, 9.2, "bath", "both", "playful", True, 1, "She splashes. He has more water."),
    ("hair wash", s.wash, 9.8, "bath", "both", "quiet", True, 1, "He washes her hair."),
    ("soaking, her", s.soak_her, 10.2, "bath", "clest alone", "quiet", True, 1, "Humming."),
    ("soaking, him", s.soak_him, 9, "bath", "pine alone", "quiet", True, 1, "Up to the nose."),
    # ---- the mushroom stool
    ("spinning", s.spin, 9.8, "stool", "clest", "playful", True, 1, "He spins her until she is dizzy."),
    ("tall for once", s.tall, 9.8, "stool", "clest", "sweet", False, 2, "She stands on it, taller than him, and gets a headpat for it."),
    ("sinking in", s.sink, 9.2, "stool", "pine", "playful", True, 1, "It lets him down, and springs back."),
    ("spores", s.sneeze, 9.2, "stool", "pine", "playful", True, 1, "It makes him sneeze, three times."),
    ("spinning alone", s.spin_alone, 7.6, "stool", "clest alone", "playful", True, 1, "Who needs him for that?"),
    ("trampoline", s.trampoline, 7.2, "stool", "clest alone", "playful", True, 1, "It is one, if you ask her."),
    ("lookout", s.lookout, 8.2, "stool", "clest alone", "playful", True, 1, "She has seen something. She jumps to see more."),
    ("sinking in alone", s.sink_alone, 9.2, "stool", "pine alone", "playful", True, 1, "Nobody saw that."),
    ("spores alone", s.sneeze_alone, 9.2, "stool", "pine alone", "playful", True, 1, "Nobody heard that."),
    ("secret spin", s.secret_spin, 9.2, "stool", "pine alone", "playful", True, 1, "Is anybody looking? No? Whee."),
    ("nodding off", s.nod_off, 9.6, "stool", "pine alone", "quiet", True, 1, "A stool has no back."),
)]


def play(where, *who):
    """[(scene, seconds)] of what the game plays there."""
    return tuple((e.scene, e.long) for e in CATALOGUE
                 if e.where == where and e.who in who and e.used)


# what together.py picks from: SCENES for two, CHATS after a call, SOLO for one
# of them alone, and LONE: where one has the piece and the other stands by,
# which of the SCENES she has and which he
NEEDS = {e.scene: e.needs for e in CATALOGUE}
PIECES = ("couch", "table", "bath", "stool")
CHATS = play("call", "both")
SCENES = {MEET: play("meet", "both"), **{piece: play(piece, "both", "clest", "pine") for piece in PIECES}}
SOLO = {piece: {who: play(piece, f"{who} alone") for who in ("clest", "pine")} for piece in PIECES}
LONE = {piece: tuple(tuple(i for i, one in enumerate(SCENES[piece]) if one in play(piece, who)) for who in ("clest", "pine"))
        for piece in PIECES if play(piece, "clest") or play(piece, "pine")}


if __name__ == "__main__":
    for e in CATALOGUE:
        print(f"{'yes' if e.used else 'NO ':4}{e.where:7}{e.who:12}{e.kind:9}{e.needs}  {e.name:20}{e.about}")
