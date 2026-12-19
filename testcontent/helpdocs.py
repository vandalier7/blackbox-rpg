"""
helpdocs.py - [TEST] the Help screen's articles (owner, 2026-12-19: "fill
out the help screen too"). help_screen.py lists the entries with empty
bodies; this fills every one for the test build and adds entries for the
test build's systems. An entry still only shows once the player has met
what it explains. Text DRAFT, written to match the test build.
"""

import help_screen as H

BODIES = {
    "Controls": "Arrows (or W A S D) move. Enter or Space picks. Esc or Q goes back.\n"
                "The menu that has your keys has a heavy border and a ▶ before its name. "
                "The bottom edge of the screen lists the keys that work right now.\n"
                "F6 in battle compares Clest with the enemy. F1 opens the chapter list.",
    "Time of Day": "Every action takes game time: travel, exploring, cooking, resting. "
                   "Morning, afternoon, evening and night follow each other. Shops keep "
                   "hours, and more things come out after dark.",
    "Saving": "The game saves itself after fights, purchases, quests and most actions. "
              "Quitting from the menu keeps your progress.",
    "Currency": "100 copper is 1 silver, and 100 silver is 1 gold. Your funds show in "
                "every shop.",
    "Inventory": "The bag holds a set number of stacks. Tabs sort it by kind. Picking "
                 "food feeds Clest or Pine; picking a rune learns it. The bag stays open "
                 "after you use something.\nBags crafted at camp (Pine's menu) add room.",
    "Item Rarity": "Names are coloured by rarity: Common, Uncommon, Rare, Epic, Legendary. "
                   "Rarer things sell for more and turn up less.",
    "Foraging": "Forage looks for one kind of thing (materials, food...). Only that kind "
                "turns up, but much more often. It takes as long as exploring.",
    "Camping": "A camp is a fire you can cook, craft and rest by. Villages have a hearth "
               "that is always lit.",
    "Building a Camp": "Build Camp costs wood and lights a fire that lasts 12 hours.",
    "Extending a Campfire": "Add wood to a lit camp to keep it burning longer.",
    "Resting": "Resting takes a few hours and brings HP, SP and MP back. Camp gear "
               "(Bedroll, Windbreak, Ward Stones) and a Smudge Stick make it safer and "
               "better.",
    "Camp Vulnerability": "Every patch has a chance that something finds you while you "
                          "rest. It's higher at night. Explore a patch to learn it; gear "
                          "and repellents lower it.",
    "Sleep Ambushes": "If something finds you asleep, the fight starts and you can't run.",
    "Equipment": "Clest wears a weapon and armor (head, chest, legs, boots). Status shows "
                 "what she has on. Better armor is bought or crafted.",
    "Hunting": "Hunt picks a creature you've already met in this patch and goes looking "
               "for it.",
    "Attacking": "Attack costs a little SP. The Info box shows, for the target, the "
                 "chance to hit, about how much it will do, and the crit chance.",
    "Defending": "Defend restores SP and braces Clest. If she's hit that round she loses "
                 "a little of it again.",
    "Accuracy": "Hit chance comes from the attacker's accuracy against the defender's "
                "evasion. F6 shows both sides.",
    "Evasion": "Evasion makes hits miss. Smoke, Gale Step and some skills raise it.",
    "Speed": "The faster side builds a hidden counter each round. When it fills, that "
             "side gets a free turn (SPEED BONUS!).",
    "Extra Turns": "A free turn comes from speed, or from skills like Gale Step. It's "
                   "taken right away.",
    "Fleeing": "Run tries to get away. Being faster helps. You can't run from an ambush "
               "while asleep, or from some bosses.",
    "Defeat": "If Clest falls, the fight is lost. She and Pine wake up back in town and "
              "lose some copper. Pine being knocked out is not a defeat.",
    "Commanding the Keeper": "Pine is yours to command. On his turn, pick Spell, Item or "
                             "Wait. Healing and buffs ask who they're for: Clest or Pine. "
                             "Attacks and debuffs go at Clest's target.",
    "Spells": "Pine's spells cost MP. He gets a little MP back every round. Some spells "
              "come from runes.",
    "Regenerate": "Adds a stack of Regen: a little HP back at the end of every round. "
                  "It can go on Clest or Pine.",
    "Spell Capacity": "Pine can only know so many spells. Levels open more slots (the "
                      "Lotus shows when the next one comes).",
    "Cooking": "Cook at a camp or a Lotus. Food gives buffs, and some foods heal a little "
               "at once.",
    "Recipe Discovery": "Picking up a new material can teach you what it's used in.",
    "Crafting": "Craft at a camp, a Lotus or an inn's workbench: brews, oils, throwables, "
                "camp gear, armor, bags and charms. After you've made something a few "
                "times, you make two at once.",
    "Enchanting": "Gear can take enchants for extra effects.",
    "Food": "Eating gives buffs that last a while. Too many of one kind and the oldest "
            "goes.",
    "Buffs": "Buffs from food show under Clest's and Pine's bars on the main screen.",
    "Travel": "Travel moves you across patches and through exits to other areas. Each "
              "patch takes time to cross.",
    "Travel Interruptions": "Something can jump you on the road. You fight, then carry "
                            "on.",
    "Map": "The map shows the patches you've seen and what you know about them.",
    "Exploring": "Explore searches a patch: it finds materials, meets enemies, and fills "
                 "in what you know about the patch. A fully explored patch can't be "
                 "explored again.",
    "Merchandise Trader": "The city trader buys anything but trash and sells common "
                          "goods. While you owe him, sales pay the debt first.",
    "Lotus Rental": "A city Lotus is rented by the day. Wild Lotuses are free once "
                    "claimed.",
    "Consumption": "Pine levels up by eating items at a Lotus. Rarer things are worth "
                   "more XP.",
    "Keeper Leveling": "Pine's levels raise his HP and MP and give Clest attribute and "
                       "skill points. Some levels open skill and spell slots.",
    "Attributes": "Clest has BRU, DEX, VIT and TEN. Weapons scale with them. Points come "
                  "from Pine's levels; spend them at a Lotus (Attributes).",
    "Brutality": "BRU: raw strength. Heavy weapons and BRU skills hit harder with it.",
    "Dexterity": "DEX: speed and precision. Blades, spears and bows love it.",
    "Vitality": "VIT: HP and toughness. Hammers and guarding skills use it.",
    "Tenacity": "TEN: SP, focus and fire. Staves and burning skills use it.",
    "Skill Points": "One skill point a Pine level. Spend them on the skill webs at a "
                    "Lotus. Runes are learned from the bag and cost no points.",
    "Skills": "Skills cost SP and have cooldowns. Some need certain weapons. Some hit "
              "more than one enemy (Sweeping Blow, Piercing Thrust, Whirlwind).",
    "Loadout": "Only equipped skills can be used in battle. Slots grow with Pine's "
               "levels. Change the loadout at a Lotus.",
    "Guild Quests": "The Guild Hall has jobs. Take one, do it, come back for the reward.",
    "Starred Monsters": "A ★ marks a boss or miniboss: much tougher, with a trick of its "
                        "own. At half HP it gets furious. Prepare before you fight one.",
    "Tracks": "Tracks on the map point toward a starred monster.",
    "Claiming a Lotus": "A wild Lotus can be claimed for free: level Pine there without "
                        "rent.",
    "Rune Crucible": "At a Lotus, the Rune Crucible fuses materials into rune items. "
                     "Their effect stays hidden until you learn one.",
    "Rune Synthesis": "Each area's materials make its runes: skills, spells and "
                      "passives. A rune you already know ranks up (stronger, cheaper).",
    "Ward": "Ward soaks up damage before HP. It can go on Clest or Pine.",
}

def _always(game):
    return True


def _fought(game):
    return H.combat_known(game)


def _runes(game):
    return H.ward_known(game)


EXTRA = (
    H.Entry("Targeting", _fought,
            "Fights can have up to three enemies. ◄ ► picks Clest's target: a ▶ marks it "
            "in the Enemies box and a ▼ over it on the battlefield. When it falls, the "
            "next one is picked for you."),
    H.Entry("Next Moves", _fought,
            "Every enemy shows what it will do next, and who it's aimed at (→ Pine). Red "
            "moves hit someone; magenta ones don't. Defend, Ward and debuffs are best "
            "used before the big ones."),
    H.Entry("Packs", _fought,
            "Past the first forest, enemies can come in twos and threes. Each one in a "
            "pack is a bit weaker, and each drops its own loot."),
    H.Entry("Pine Knocked Out", _fought,
            "At 0 HP Pine is knocked out: no spells, no items. He gets back up after "
            "three rounds, or at once if Clest uses Help Pine. The fight only ends if "
            "Clest falls."),
    H.Entry("Damage Numbers", _fought,
            "Numbers pop over whoever was hit: white or red for damage, yellow with ! "
            "for a crit, green for healing, gray for a miss."),
    H.Entry("Weakening Enemies", _fought,
            "Throwables (Bitter Dust, Glare Flask, Sap Snare) weaken a target. Oils go on "
            "Clest's weapon for a few fights. Charms (banes) in the bag make her hit one "
            "family of enemies harder."),
    H.Entry("Healing in Battle", _fought,
            "Brews and salves heal; some clear poison or add Regen. MP drinks refill "
            "Pine. Pine uses them on his turn; pick who they're for."),
    H.Entry("Repellents", lambda g: H.camp_known(g),
            "Smudge Sticks, Reed Smoke and Heather Smoke make it less likely something "
            "finds you while resting or travelling. Pine's camp menu makes them."),
    H.Entry("Bags", lambda g: H.camp_known(g),
            "Pine can carry extra bags, made at camp. Each adds room in the bag."),
    H.Entry("Passive Web", _runes,
            "A second skill web at the Lotus with always-on passives. It shares Clest's "
            "skill points. Passive runes add more."),
    H.Entry("Villages", lambda g: bool(getattr(g, "camps", None)),
            "Each area's village has a hearth that's always lit, and one or two services "
            "(shown by the village's name in the menu). A village always has the same "
            "ones."),
    H.Entry("City Services", lambda g: H.reached(g, "silver_debt", 1),
            "Every place in a city does something: shops buy and sell, the inn rents a "
            "bed and a workbench, the informant sells tips that mark patches on your map, "
            "the smeltery smelts ore, the runewright reads rune shards."),
    H.Entry("Defeat Cost", _fought,
            "Losing a fight costs a share of the copper you carry."),
)


_installed = False


def install(game_module=None):
    global _installed
    if _installed:
        return
    _installed = True
    filled = tuple(H.Entry(e.name, e.known, BODIES.get(e.name, e.body)) for e in H.ENTRIES)
    H.ENTRIES = filled + EXTRA
