"""The seven named weapons, one for each class. Each is found once, in an
Explore draw (testcontent/draws.py). They come with eight open enchant slots.
PLACEHOLDER names and numbers."""
from .base import Weapon

# (Weapon, description)
LEGENDS = [
    (Weapon("Dawnkeeper", "Sword", 28, 106, 0, {'BRU': 0.2}, special="Keen"),
     "The edge is always a little bright,\neven at night. Critical hits +8%."),
    (Weapon("Old Thunder", "Greatsword", 39, 97, -30, {'BRU': 0.4}, special="Searing"),
     "It hums before a storm.\nEach hit burns for 3 more."),
    (Weapon("Last Harvest", "Axe", 37, 92, -10, {'BRU': 0.4}, special="Barbed"),
     "Somebody cut a whole field with it once.\nHits can cause Bleeding."),
    (Weapon("Twin Sparrows", "Dual Blades", 25, 98, 40, {'BRU': 0.1, 'DEX': 0.15}, special="Keen"),
     "Two small blades that never\nleave each other. Critical hits +8%."),
    (Weapon("Heron's Reach", "Spear", 28, 108, 10, {'BRU': 0.05, 'DEX': 0.1}, special="Lifebloom"),
     "Patient, and then very quick.\nHeals Clest 2 HP each hit."),
    (Weapon("Evening Star", "Bow", 34, 88, -10, {'DEX': 0.5}, special="Keen"),
     "The string is one long silver hair.\nCritical hits +8%."),
    (Weapon("Mountain's Word", "Hammer", 45, 92, -50, {'BRU': 0.35, 'VIT': 0.15}, special="Concussive"),
     "It only ever says one thing.\nHits can Stun."),
]
