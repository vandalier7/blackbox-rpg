"""Enemy definitions grouped by their registration stage."""

from weapons import SPEED_SCALE

BASE_ENEMIES = {
    "Grass Sprite": {"accuracy": 80, "level": (1, 3), "hp": 60, "atk": 9, "defense": 2,
                     "spd": 70, "evasion": 7, "sp": 30,
                     "drops": {"Grass Essence": (0.2, 3),
                               "Grass Sprite Bulb": (0.5, 2)}},
    "Flower Sprite": {"accuracy": 100, "level": (2, 4), "hp": 35, "atk": 17, "defense": 1,
                      "spd": 120, "evasion": 12, "sp": 30,
                      "drops": {"Flower Essence": (0.5, 3)}},
    "Rock Sprite": {"accuracy": 85, "level": (3, 5), "hp": 90, "atk": 12, "defense": 4,
                    "spd": 50, "evasion": 4, "sp": 40,
                    "drops": {"Rock Essence": (1.0, 1),
                              "Lesser Golem Core": (0.25, 1)}},
    "Flower Overgrowth": {"boss_portrait": "flowerOvergroth", "accuracy": 105, "level": (4, 4), "hp": 120, "atk": 20,
                          "defense": 1, "spd": 100, "evasion": 8, "sp": 40,
                          "starred": True, "skill": "Thorny Battlefield",
                          "rarity": "Uncommon",
                          "drops": {"Ley Vine": (1.0, 1), "Glowing Moss": (1.0, 1)}},
    "Muddle Sprite": {"accuracy": 90, "level": (3, 5), "hp": 85, "atk": 13, "defense": 3,
                      "spd": 60, "evasion": 6, "sp": 40,
                      "drops": {"Muddle Residue": (0.5, 2)}},
}


# Base stats are each human's level-1 self; make_enemy adds +2 ATK and
# +6 HP per level above that, and the area squeezes the level.
HUMANS = {
    # BRU: hits hard, not much else
    "Bandit": {"accuracy": 90, "level": (1, 12), "hp": 62, "atk": 13, "defense": 2,
               "spd": 80, "evasion": 7, "sp": 30, "role": "BRU",
               "coin": (6, 14),
               "drops": {"Old Coin": (0.3, 1)},
               "gear": {"Sword": 0.10, "Axe": 0.08, "Leather Cap": 0.06,
                        "Leather Vest": 0.05}},
    # DEX: quick, hard to hit, rarely misses
    "Poacher": {"accuracy": 110, "level": (1, 12), "hp": 48, "atk": 11, "defense": 1,
                "spd": 110, "evasion": 13, "sp": 30, "role": "DEX",
                "coin": (4, 10),
                "drops": {"Amber Resin": (0.4, 2), "Grass Sprite Bulb": (0.3, 2)},
                "gear": {"Bow": 0.12, "Dual Blades": 0.05, "Leather Boots": 0.06,
                         "Leather Leggings": 0.05}},
    # VIT: armored, slow, outlasts you
    "Deserter": {"accuracy": 85, "level": (1, 12), "hp": 90, "atk": 10, "defense": 5,
                 "spd": 50, "evasion": 3, "sp": 40, "role": "VIT",
                 "coin": (8, 18),
                 "drops": {"Charcoal Lump": (0.3, 2)},
                 "gear": {"Spear": 0.08, "Greatsword": 0.05, "Chain Coif": 0.06,
                          "Chainmail": 0.04, "Iron Helm": 0.03}},
    # TEN: hexes Clest (Exposed: half DEF) every few turns
    "Hedge Mage": {"accuracy": 95, "level": (1, 12), "hp": 50, "atk": 12, "defense": 1,
                   "spd": 90, "evasion": 9, "sp": 40, "resistance": 10.0, "role": "TEN",
                   "coin": (6, 16),
                   "drops": {"Glowing Moss": (0.4, 2)},
                   "gear": {"Spear": 0.10, "Hammer": 0.05, "Leather Cap": 0.05}},
}

# Scripted Pair. PLACEHOLDER stats and loot until the roles get their own kits.
HUMANS["Seeker"] = dict(HUMANS["Bandit"], pair_keeper="Keeper")
HUMANS["Keeper"] = dict(HUMANS["Hedge Mage"])

GATE_BOSS = "Bandit Chief"

GATE_ENEMY = {     # a human (coin, ambush warning) and a starred boss
    "accuracy": 92, "level": (4, 4), "hp": 250, "atk": 21, "defense": 4,
    "spd": 80, "evasion": 6, "sp": 50, "role": "BRU", "human": True,
    "starred": True, "rarity": "Uncommon", "skill": "Toll Collector",
    "kit": ["ambush", "enrage"], "coin": (60, 80),
    "drops": {"Old Coin": (1.0, 2)}, "gear": {"Sword": 0.5, "Leather Vest": 0.5},
    "desc": "BOSS. Runs the toll on the east road. Opens with a heavy blow; "
            "fights harder when hurt.",
}

def _foe(name, lv, hp, atk, df, spd, acc, eva, sp, drops, kit, traits=(),
         res=0.0, area="", starred=False, signature=None, desc=""):
    e = {"level": lv, "hp": hp, "atk": atk, "defense": df, "spd": spd * SPEED_SCALE,
         "accuracy": acc, "evasion": eva, "sp": sp, "resistance": res,
         "drops": drops, "kit": list(kit), "traits": list(traits),
         "area": area, "desc": desc}
    if starred:
        e.update(starred=True, rarity="Uncommon")
        if signature:
            e["skill"] = signature        # shown as the battle's title
    return e


# For scale: Clest starts at 100 HP, DEF 2, RES 5%, SPD 20-110, EVA 10,
# ATK 18-30 depending on weapon; the old sprites are Lv 1-5 with HP 35-120
# and ATK 9-20. make_enemy adds +2 ATK and +6 HP per level above the
# enemy's lowest. All PLACEHOLDER.
EXPANDED_ENEMIES = {
    # ---- starting areas (existing patch kinds)
    "Thistle Bee": _foe("Thistle Bee", (2, 4), 45, 11, 1, 10, 95, 10, 35,
        {"Thistle Down": (0.6, 2), "Sprite Dust": (0.3, 1), "Thorn Barb": (0.15, 1)}, ["needle_volley", "pollen_haze"],
        area="meadow", desc="Stings in volleys; its pollen makes everything cost more."),
    "Bark Sprite": _foe("Bark Sprite", (2, 4), 75, 10, 4, 5, 85, 4, 40,
        {"Bark Chip": (0.6, 2), "Sprite Dust": (0.3, 1), "Amber Resin": (0.1, 1)}, ["rooting_vines", "bark_skin"],
        area="trees", desc="Slow and stubborn. Roots you in place, then hardens."),
    "Dust Sprite": _foe("Dust Sprite", (2, 4), 40, 10, 1, 11, 90, 13, 30,
        {"Fine Dust": (0.5, 2), "Sprite Dust": (0.4, 1), "Flint": (0.3, 1)}, ["kick_dust", "burrow"],
        area="dirt", desc="A lumpy earth sprite. Throws dirt in your eyes and ducks underground."),
    "Ember Sprite": _foe("Ember Sprite", (3, 5), 50, 14, 1, 11, 95, 9, 35,
        {"Ember Ash": (0.6, 2), "Sprite Dust": (0.3, 1), "Ember Glass": (0.03, 1)}, ["cinder_spit", "flare"], ["scorching"],
        area="ash; Ember Ridge vent",
        desc="A spark in a lizard's shape. Its touch can set you Burning."),
    # ---- Saltwind Coast (L3-5)
    "Sand Skitter": _foe("Sand Skitter", (3, 5), 55, 13, 3, 12, 95, 12, 35,
        {"Skitter Claw": (0.5, 2), "Sea Salt": (0.4, 3)}, ["sand_toss", "scuttle"],
        area="sand, dunes", desc="A quick sand lizard that kicks grit in your eyes and dodges."),
    "Tidepool Snapper": _foe("Tidepool Snapper", (3, 5), 85, 15, 5, 6, 90, 5, 40,
        {"Snapper Shell": (0.5, 1), "Kelp": (0.4, 2), "Pond Pearl": (0.1, 1)}, ["clamp_shut", "pinch"],
        res=10, area="tidepool", desc="A snapping turtle. Pulls into its shell; its bite ignores armor."),
    "Saltwind Hermit": _foe("Saltwind Hermit", (5, 5), 190, 20, 6, 6, 100, 5, 60,
        {"Hermit Conch": (1.0, 1), "Kelp": (1.0, 3), "Pond Pearl": (0.5, 1)},
        ["shell_bash", "clamp_shut", "brine_spray"], res=15, area="Saltwind Coast tidepool",
        starred=True, signature="Shell Fortress",
        desc="MINIBOSS. A crab the size of a cart, wearing a wreck."),
    # ---- Hollowroot Weald (L4-6)
    "Spore Puff": _foe("Spore Puff", (4, 6), 60, 14, 1, 7, 90, 6, 35,
        {"Puffcap Spores": (0.5, 1), "Spore Dust": (0.6, 2), "Cap Mushroom": (0.3, 1)}, ["spore_cloud", "burst"],
        area="mushroom", desc="Poisons you, then pops when it's nearly dead."),
    "Glade Wisp": _foe("Glade Wisp", (4, 6), 50, 13, 0, 13, 100, 15, 50,
        {"Wisp Light": (0.4, 1), "Glade Dew": (0.3, 1)}, ["drain_vigor", "flicker"],
        area="glade", desc="A lantern with an eye in it. Steals SP and is hard to pin down."),
    "Thicket Lurker": _foe("Thicket Lurker", (4, 6), 80, 17, 3, 9, 95, 8, 40,
        {"Lurker Hide": (0.5, 1), "Bramble Thorn": (0.4, 2)}, ["ambush", "rooting_vines"],
        area="thicket", desc="A thicket cat. Pounces from cover, then pins you down."),
    "Old Bramblehide": _foe("Old Bramblehide", (6, 6), 230, 21, 5, 5, 95, 4, 60,
        {"Bramble Heart": (1.0, 1), "Thorn Barb": (1.0, 3), "Heartwood": (0.3, 1)},
        ["thorn_armor", "root_slam", "rooting_vines"], area="Hollowroot Weald thicket",
        starred=True, signature="Thorn Armor",
        desc="MINIBOSS. An old thorned treant. Hitting it hurts; standing still hurts more."),
    # ---- Sunken Fen (L5-7)
    "Mire Toad": _foe("Mire Toad", (5, 7), 85, 16, 2, 7, 95, 7, 40,
        {"Toad Gland": (0.5, 1), "Muck Gland": (0.2, 1), "Muddle Residue": (0.5, 2)}, ["toxic_spittle", "croak"],
        area="bog; pond", desc="A spotted bog toad. Poison spit; croaks itself into a rage."),
    "Reed Stalker": _foe("Reed Stalker", (5, 7), 70, 15, 2, 12, 105, 12, 40,
        {"Stalker Quill": (0.5, 2), "Reed Fiber": (0.4, 2)}, ["quill_volley", "hide_in_reeds"],
        area="reeds", desc="A reed that walks. Fires quills from cover: many small hits."),
    "Mire Queen": _foe("Mire Queen", (7, 7), 260, 22, 4, 7, 100, 6, 70,
        {"Queen's Bile": (1.0, 1), "Muck Gland": (1.0, 2), "Swamp Lily": (0.5, 1)},
        ["toxic_bloom", "tidal_lash", "swallow"], area="Sunken Fen bog",
        starred=True, signature="Toxic Bloom",
        desc="MINIBOSS. A bloated bog frog. Poisons both of you and swallows to heal."),
    # ---- Windworn Highlands (L5-7)
    "Crag Hawk": _foe("Crag Hawk", (5, 7), 60, 18, 1, 14, 105, 14, 40,
        {"Hawk Feather": (0.6, 2)}, ["dive", "gale"],
        area="crag, heath", desc="Fast. Big dives that can miss, and winds that slow."),
    "Stone Warden": _foe("Stone Warden", (5, 7), 120, 16, 7, 4, 85, 3, 50,
        {"Warden Stone": (0.5, 1), "Raw Iron Ore": (0.3, 1), "Flint": (0.4, 2)}, ["harden", "quake"],
        res=10, area="stones", desc="An ancient armored beetle. Very tough; its stomp can stun."),
    "Windworn Roc": _foe("Windworn Roc", (7, 7), 220, 23, 3, 13, 110, 12, 70,
        {"Roc Plume": (1.0, 1), "Hawk Feather": (1.0, 3)},
        ["tailwind", "dive", "gale"], area="Windworn Highlands crag",
        starred=True, signature="Tailwind",
        desc="MINIBOSS. Gets faster and faster; speed bonuses pile up."),
    # ---- Ember Ridge (L7-9)
    "Obsidian Crawler": _foe("Obsidian Crawler", (7, 9), 110, 19, 6, 6, 95, 5, 45,
        {"Obsidian Shard": (0.5, 2), "Ember Glass": (0.05, 1)}, ["glass_shell", "shard_spray"],
        area="obsidian", desc="A glass-black ant. Shards that ignore armor; a glassy shell."),
    "Cinder Matron": _foe("Cinder Matron", (9, 9), 250, 23, 4, 9, 105, 8, 80,
        {"Matron Cinder": (1.0, 1), "Ember Glass": (0.5, 1), "Ember Shard": (1.0, 2)},
        ["firestorm", "flare", "rekindle"], ["scorching"], area="Ember Ridge vent",
        starred=True, signature="Firestorm",
        desc="MINIBOSS. A fire ant queen. Sets everything on fire; rekindles once when low."),
    # ---- Cinder Caldera (L9-11)
    "Magma Centipede": _foe("Magma Centipede", (9, 11), 150, 21, 6, 4, 90, 3, 50,
        {"Slag Lump": (0.6, 2), "Magma Core": (0.03, 1)}, ["molten_trail", "slag_armor"], ["scorching"], res=10,
        area="magma", desc="Armored segments, slow to turn; leaves you Burning."),
    "Vent Imp": _foe("Vent Imp", (9, 11), 90, 22, 2, 13, 110, 13, 50,
        {"Imp Horn": (0.5, 1), "Sulfur": (0.5, 2)}, ["hex", "sulfur_puff"],
        area="vent (Caldera)", desc="Weakens and saps you; quick."),
    "Caldera Drake": _foe("Caldera Drake", (11, 11), 280, 24, 6, 10, 110, 8, 90,
        {"Drake Scale": (1.0, 2), "Magma Core": (0.5, 1)},
        ["fire_breath", "wing_buffet", "enrage"], ["scorching"], res=20,
        area="Cinder Caldera magma", starred=True, signature="Fire Breath",
        desc="MINIBOSS. Breath that burns; enrages when hurt."),
}

SPRITE_KITS = {
    "Grass Sprite": ["rooting_vines"],
    "Flower Sprite": ["pollen_haze", "needle_volley"],
    "Muddle Sprite": ["toxic_spittle"],
    "Rock Sprite": ["harden", "quake"],
}

EXPANDED_ENEMIES["Mire Parasite"] = {
    "boss_portrait": "muckySwampBoss",
    "effect_colors": {
        "Rooted": "#91ddff",
        "Constriction": {"body": "#91ddff", "trail": "#62bcec"},
    },
    "level": (6, 6), "hp": 800, "sp": 80, "atk": 27, "defense": 0,
    "spd": 40, "accuracy": 93, "evasion": 5, "drops": {}, "starred": True,
    "kit": ["rooting_vines", "brandish", "constriction"],
    "traits": [], "attack_effect": "Long Blades",
    "desc": "A parasite rooted in the shallows.", "area": "Mucky Swamp",
}

ENEMIES = {**BASE_ENEMIES, **HUMANS, **EXPANDED_ENEMIES, GATE_BOSS: GATE_ENEMY}

# Default basic attack animation. Individual fighters may override it.
ATTACK_EFFECTS = {
    "Mire Parasite": "Long Blades",
    "Grass Sprite": "Slash",
    "Flower Sprite": "Projectile",
    "Rock Sprite": "Bludgeon",
    "Flower Overgrowth": "Long Blades",
    "Muddle Sprite": "Parabolic",
    "Seeker": "Slash",
    "Keeper": "Parabolic",
    "Bandit": "Slash",
    "Poacher": "Projectile",
    "Deserter": "Long Blades",
    "Hedge Mage": "Parabolic",
    "Bandit Chief": "Long Blades",
    "Thistle Bee": "Projectile",
    "Bark Sprite": "Bludgeon",
    "Dust Sprite": "Projectile",
    "Ember Sprite": "Parabolic",
    "Sand Skitter": "Slash",
    "Tidepool Snapper": "Bludgeon",
    "Saltwind Hermit": "Bludgeon",
    "Spore Puff": "Parabolic",
    "Glade Wisp": "Projectile",
    "Thicket Lurker": "Slash",
    "Old Bramblehide": "Long Blades",
    "Mire Toad": "Parabolic",
    "Reed Stalker": "Slash",
    "Mire Queen": "Parabolic",
    "Crag Hawk": "Slash",
    "Stone Warden": "Bludgeon",
    "Windworn Roc": "Long Blades",
    "Obsidian Crawler": "Slash",
    "Cinder Matron": "Projectile",
    "Magma Centipede": "Bludgeon",
    "Vent Imp": "Parabolic",
    "Caldera Drake": "Long Blades",
}
for _name, _entry in ENEMIES.items():
    _entry["attack_effect"] = ATTACK_EFFECTS[_name]
