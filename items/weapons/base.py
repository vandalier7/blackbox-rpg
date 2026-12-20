"""Weapon model and accuracy formula."""

class Weapon:
    """One weapon item. atk(attrs) and accuracy(attrs) are its own
    functions. spd is its modifier to final SPD. special is the name of an
    effect it has (None for most); effects live in combat.py."""

    def __init__(self, name, cls, atk, accuracy, spd=0, special=None):
        self.name, self.cls = name, cls
        self.atk = atk
        self.accuracy = accuracy
        self.spd = spd
        self.special = special


def _acc(base, mult):
    """The common ACC rating shape: Base + DEX * mult."""
    return lambda a: float(base + a["DEX"] * mult)
