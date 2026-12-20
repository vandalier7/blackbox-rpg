"""Barehanded weapons."""
from .base import Weapon, _acc

STARTER = Weapon("Barehanded", "Barehanded", lambda a: a["BRU"],
                 _acc(90, 1.5), 0)
