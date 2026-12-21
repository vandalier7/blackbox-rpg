"""Weapon data uses neutral ATK and bonuses before attribute efficiency."""

SPEED_SCALE = 10
BASE_SPD = 7 * SPEED_SCALE
START_ATTR = 10
EFFICIENCY = {"BRU": 1, "DEX": 1, "VIT": .6, "TEN": .6}
CEILINGS = {"Common": 1.5, "Uncommon": 1.75, "Rare": 2, "Epic": 2.4, "Legendary": 3}


class Weapon:
    def __init__(self, name, cls, starting_atk, acc, spd, bonuses, special=None):
        self.name, self.cls = name, cls
        self.starting_atk, self.acc, self.spd = starting_atk, acc, spd
        self.special = special
        self.bonuses = dict(bonuses)
        self.coefficients = {k: (1 + v) * EFFICIENCY[k] for k, v in bonuses.items()}

    def atk(self, attrs):
        return self.starting_atk + sum((attrs[k] - START_ATTR) * scale
                                       for k, scale in self.coefficients.items())

    def accuracy(self, attrs):
        return self.acc

    def budget_warning(self, rarity):
        """Optional authoring check. Never adjust approved item data."""
        budget = min(CEILINGS[rarity] - 1, .25 - .003 * self.spd - .01 * (self.acc - 100))
        used = sum(self.bonuses.values())
        if budget < -1e-12 or used > budget + 1e-12:
            return f"{self.name}: allocated {used:g}, budget {budget:g}"
