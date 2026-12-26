"""Daggers became Dual Blades and staves Spears (2026-12-26); old saves follow."""
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import active_skills
import city
import game
import saving
import story
from combat import ENEMIES
from items import weapons


class RenamedWeapons(unittest.TestCase):
    def test_nothing_is_a_dagger_or_a_staff_any_more(self):
        gone = {"Dagger", "Staff"}
        self.assertFalse(gone & {w.cls for w in weapons.WEAPONS.values()})
        names = set(weapons.WEAPONS) | set(game.ITEMS) | set(game.STARTING_WEAPONS) | set(story.WEAPON_TEXT)
        names |= {row[0] for rows in city.STOCK["weaponsmith"].values() for row in rows}
        names |= {item for enemy in ENEMIES.values() for item in enemy.get("gear", ())}
        self.assertFalse(set(weapons.RENAMED) & names)
        for skill in active_skills.SKILLS.values():
            self.assertFalse(gone & set(skill.weapons or ()), skill.name)
        for new in weapons.RENAMED.values():
            self.assertIn(new, weapons.WEAPONS)

    def test_an_old_save_is_brought_over(self):
        here = tempfile.TemporaryDirectory()
        self.addCleanup(here.cleanup)
        slot = [os.path.join(here.name, n) for n in ("run.json", "progress.json")]
        with patch.object(saving, "DIR", here.name), patch.object(saving, "RUN", slot[0]), patch.object(saving, "PROGRESS", slot[1]):
            saving.save(game.Game(seed=4))
            with open(slot[1], encoding="utf-8") as f:
                prog = json.load(f)
            hp = [[{"e": "HP", "r": "Common", "from": None, "v": 9}]]
            one = lambda base: {"base": base, "rarity": "Common", "slots": hp}
            prog["game"].update(starting_weapon="Dagger", enchanted={
                "Staff +1": one("Staff"), "Spear +1": one("Spear"), "Dagger +1": one("Dagger")})
            prog["game"]["equipment"]["Clest"] = {"Weapon": "Staff +1"}
            prog["game"]["known_recipes"] = {"__s": ["Lily Rod"]}
            prog["bag"]["items"] = {"Dagger": 1, "Dual Blades": 1, "Spear +1": 1, "Dagger +1": 1, "Sprite-Glass Staff": 2}
            prog["bag"]["ever"] = ["Dagger", "Staff"]
            talk = prog["quests"]["quests"]["opening"]["convo"]["lines"]
            talk[3][2] = "Those are for your weapon. Since you lost your dagger--"
            with open(slot[1], "w", encoding="utf-8") as f:
                json.dump(prog, f)
            g = saving.load()
        self.assertEqual(g.starting_weapon, "Dual Blades")
        self.assertEqual(g.equipment["Clest"]["Weapon"], "Spear +1 (2)")
        self.assertEqual(g.clest.weapon.cls, "Spear")
        self.assertEqual(g.enchanted["Spear +1 (2)"], one("Spear"))
        self.assertEqual(g.bag.items, {"Dual Blades": 2, "Spear +1": 1, "Dual Blades +1": 1, "Sprite-Glass Spear": 2})
        self.assertIn("Lily Spear", g.known_recipes)
        self.assertEqual(g.quests["opening"].convo.lines[3], story.OPENING.lines[3])


if __name__ == "__main__":
    unittest.main()
