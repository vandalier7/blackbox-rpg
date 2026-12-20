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
                "The menu that has your keys has a heavy border and a > before its name. "
                "The bottom edge of the screen lists the keys that work right now.\n"
                "F6 in battle compares Clest with the enemy. F1 opens the cheat console for chapters and items.",
    "Time of Day": "Every action takes game time: travel, exploring, cooking, resting. "
                   "Morning, afternoon, evening and night follow each other. Shops keep "
                   "hours, and more things come out after dark.",
    "Saving": "The game saves itself after fights, purchases, quests and most actions. "
              "Quitting from the menu keeps your progress.",
    "Currency": "100 copper is 1 silver, and 100 silver is 1 gold. Your funds show in "
                "every shop.",
    "Inventory": "Select an item to feed, learn, equip, light or apply it. Recovery "
                 "items restore HP, SP or MP here. Battle effects require Pine's turn. "
                 "Tools and banes work while carried. Equip a bag to open Status > Pine.",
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
    "Speed": "The fastest fighter (excluding Pine) builds their side's visible counter "
             "by the gap against the fastest opponent. Clest needs 8, enemies share 10. "
             "Each side retains its progress; equal opposing speed adds nothing.",
    "Extra Turns": "A free turn comes from speed, or from skills like Gale Step. It's "
                   "taken in the following round.",
    "Fleeing": "Run tries to get away. Being faster helps. You can't run from an ambush "
               "while asleep, or from some bosses.",
    "Defeat": "If Clest falls, the fight is lost. She and Pine wake up back in town and "
              "lose some copper. Pine being knocked out is not a defeat.",
    "Commanding the Keeper": "On Pine's turn, choose Spell, Inventory, Wait or Run. "
                             "Inventory lists battle items. Select a fighter on the field "
                             "when asked. Esc cancels without using the item.",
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
              "more than one enemy. [Sweeping Blow] and <Thornburst> can hit the whole pack. [Piercing Thrust] hits one extra foe.",
    "Loadout": "Only equipped skills and spells can be used in battle. Slots grow "
               "with Pine's levels. Change either loadout at a Lotus. Learned spells "
               "do not take up slots until equipped.",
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
    H.Entry("Bestiary", _fought, "Open Journal and switch to Bestiary. Choose a foe "
            "you have met to review its base stats, counters and special moves. "
            "Level and pack size can change the numbers in battle."),
    H.Entry("Area Completion", lambda g: True, "Journal > Areas tracks the average "
            "exploration of all patches in each visited wilderness. Map every patch "
            "fully to reach 100%. Bosses and quests are tracked separately."),
    H.Entry("On the Road", lambda g: True, "Clest and Pine flag a full bag, nightfall "
            "or a finished map. Beyond Lush Expanse, a quiet trip can turn up wood "
            "or a little copper. Finds go straight into your supplies."),
    H.Entry("Targeting", _fought,
            "Pick an action, then use the arrows to move the marker between fighters. "
            "Enter confirms. Esc cancels without spending the turn. Clest remembers "
            "her last confirmed foe while it lives. A lone target is automatic."),
    H.Entry("Next Moves", _fought,
            "Every enemy shows what it will do next, and who it's aimed at (-> Pine). Red "
            "moves hit someone; magenta ones don't. Defend, Ward and debuffs are best "
            "used before the big ones."),
    H.Entry("Packs", _fought,
            "From Looming Forest onward, enemies can come in twos and threes. Each one in a "
            "pack is a bit weaker, and each drops its own loot."),
    H.Entry("Pine Knocked Out", _fought,
            "At 0 HP Pine is knocked out: no spells, no items. He gets back up after "
            "three rounds, or at once if Clest uses Help Pine. The fight only ends if "
            "Clest falls."),
    H.Entry("Damage Numbers", _fought,
            "Numbers beside fighters show damage in orange for enemies and red for "
            "allies. Yellow with ! means a critical hit. Green means healing. "
            "SPEED +1 means the fighter gets an extra turn."),
    H.Entry("Weakening Enemies", _fought,
            "Throwables (Bitter Dust, Glare Flask, Sap Snare) weaken a target. Apply oils from Inventory to "
            "Clest's weapon for a few fights. Charms (banes) in the bag make her hit one "
            "family of enemies harder."),
    H.Entry("Healing in Battle", _fought,
            "Brews and salves heal; some clear poison or add Regen. MP drinks refill "
            "Pine. Pine uses them on his turn; pick who they're for."),
    H.Entry("Repellents", lambda g: H.camp_known(g),
            "Smudge Sticks, Reed Smoke and Heather Smoke make it less likely something "
            "finds you while resting or travelling. Light them from Inventory."),
    H.Entry("Bags", lambda g: H.camp_known(g),
            "Equip up to three bags in Status > Pine. Select a worn bag to swap or remove it."),
    H.Entry("Passive Web", _runes,
            "A second skill web at the Lotus with always-on passives. It shares Clest's "
            "skill points. Passive runes add more."),
    H.Entry("Villages", lambda g: bool(getattr(g, "camps", None)),
            "A village has a hearth that's always lit, and one or two services "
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
