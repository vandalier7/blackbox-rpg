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
