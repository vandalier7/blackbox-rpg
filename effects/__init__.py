"""Call effects.burn.play(view, target) or dispatch by combat status."""

from statuses import GOOD_STATUSES
from . import bleed, buff, burn, debuff, heal, poison, stun, weaken, rooted
from .boons import BOONS
from .particles import DURATION

STATUS_EFFECTS = {"Bleeding": bleed, "Poisoned": poison, "Burning": burn, "Stunned": stun,
                  "Weakened": weaken, "Hesitant": weaken, "Blunted": weaken,
                  "Rooted": rooted, **BOONS}


GOOD = GOOD_STATUSES | set(BOONS)


def status(view, who, name, *, audible=True, **options):
    effect = STATUS_EFFECTS.get(name, buff if name in GOOD_STATUSES else debuff)
    if not audible:
        options["sfx"] = None
    if effect is bleed:
        options["intensity"] = 2
    effect.play(view, who, **options)
