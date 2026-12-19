"""Starter armor catalog. Each item occupies its own equipment slot."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Armor:
    kind: str
    slot: str
    defense: float
    resistance: float
    speed: float
    evasion: float
    price: int
    desc: str

    def stats(self):
        return (f"DEF +{self.defense:g}\nRES +{self.resistance:g}%\n"
                f"SPD {self.speed:+g}\nEVA +{self.evasion:g}")


ARMOR = {
    "Leather Cap": Armor("Leather", "Headgear", .3, .5, 0, 2, 30, "A soft cap that barely weighs a thing."),
    "Leather Vest": Armor("Leather", "Chestplate", .6, 1, 0, 2, 60, "Flexible leather keeps movement unrestricted."),
    "Leather Leggings": Armor("Leather", "Leg Plates", .4, .5, 0, 1, 35, "Supple protection for the legs."),
    "Leather Boots": Armor("Leather", "Boots", .2, 0, 0, 3, 25, "Light soles for quick footwork."),
    "Chain Coif": Armor("Chain", "Headgear", .5, 1.5, -.1, 0, 45, "Interlocking rings protect the head."),
    "Chainmail": Armor("Chain", "Chestplate", 1.2, 3, -.4, 1, 85, "Woven metal rings disperse the force of a blow."),
    "Chain Leggings": Armor("Chain", "Leg Plates", .8, 2, -.3, 0, 50, "Flexible mail guards the legs."),
    "Iron Helm": Armor("Metal", "Headgear", .9, .5, -.3, 0, 55, "A sturdy iron helm."),
    "Iron Breastplate": Armor("Metal", "Chestplate", 2, 2, -.8, 0, 100, "Solid plates cover the torso."),
    "Iron Greaves": Armor("Metal", "Leg Plates", 1.3, 1, -.5, 0, 60, "Strapped iron guards for the legs."),
    "Iron Sabatons": Armor("Metal", "Boots", .8, .5, -.4, 0, 45, "Heavy, articulated iron footwear."),
}


def bonuses(gear):
    """Only equipped items in their proper slots contribute."""
    pieces = [ARMOR[name] for slot, name in gear.items()
              if name in ARMOR and ARMOR[name].slot == slot]
    return {key: sum(getattr(piece, attr) for piece in pieces)
            for key, attr in (("DEF", "defense"), ("RES", "resistance"),
                              ("SPD", "speed"), ("EVA", "evasion"))}
