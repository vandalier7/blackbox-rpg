"""Gathered materials and monster drops."""

RESOURCES = {
    "Wood": ("Material", "Common", "A chunky portion of a felled tree."),
    "Grass Essence": ("Material", "Trash", "A blade of grass.\nFaintly glows in the dark."),
    "Flower Essence": ("Material", "Trash", "A flower petal.\nPulsates with pink light."),
}

DROPS = {
    "Rock Essence": ("Material", "Common", "A pebble carrying a trace of magic."),
    "Lesser Golem Core": ("Material", "Uncommon", "A small, dense core of living stone."),
    "Muddle Residue": ("Material", "Common", "A thick brown sludge.\nIt smells kinda sweet?"),
    "Grass Sprite Bulb": ("Material", "Trash", "The bulb of a grass sprite."),
}

FINDS = {
    # PLACEHOLDER uncommon finds, so exploration has something to turn up
    "Glowing Moss": ("Material", "Uncommon", "PLACEHOLDER. Soft and faintly lit."),
    "Amber Resin": ("Material", "Uncommon", "PLACEHOLDER. Sticky, warm-colored sap."),
}

FUEL = {
    "Charcoal Lump": ("Material", "Uncommon", "PLACEHOLDER. Leftover from the fire."),
}

# name -> (class, rarity, description)
MATERIALS = {
    # new, placed in the existing patch kinds below
    "Ironbark": ("Material", "Uncommon", "Bark gone hard as a shield.\nRings when you knock on it."),
    "Heartwood": ("Material", "Rare", "The dark core of a very old tree.\nStill warm."),
    "Swamp Lily": ("Material", "Uncommon", "A pale flower that only opens\nunder muddy water."),
    "Dewsilk": ("Material", "Uncommon", "Threads of dew a spider left behind.\nCool and strong."),
    "Ember Shard": ("Material", "Uncommon", "A splinter of something that\nnever finished burning."),
    # enemy drops
    "Sprite Dust": ("Material", "Common", "What's left when a sprite gives up.\nSparkles a little."),
    "Thorn Barb": ("Material", "Uncommon", "A hooked thorn from an Overgrowth.\nIt wants to stick."),
    "Muck Gland": ("Material", "Uncommon", "A rubbery sac of muddle sludge.\nDon't squeeze it."),
    # shared with the areas thread's new patches
    "Bog Iron": ("Material", "Common", "Rusty lumps of iron from the bog.\nSoft, but it smelts."),
    "Raw Iron Ore": ("Material", "Uncommon", "Rock streaked with real iron."),
    "Reed Fiber": ("Material", "Common", "Long, tough reed strands.\nGood for binding."),
    "Spore Dust": ("Material", "Common", "Fine dust from a mushroom cap.\nMakes you sneeze."),
    "Cap Mushroom": ("Material", "Common", "A broad, meaty mushroom cap."),
    "Glade Dew": ("Material", "Uncommon", "Dew gathered at dawn in a glade.\nTastes like mint."),
    "Kelp": ("Material", "Common", "Slick, salty seaweed."),
    "Sea Salt": ("Material", "Trash", "A pinch of coarse salt."),
    "Ember Glass": ("Material", "Rare", "Glass made by a volcano.\nHot to look at."),
    "Obsidian Shard": ("Material", "Uncommon", "Black volcanic glass with an\nedge sharper than steel."),
    "Magma Core": ("Material", "Epic", "A fist of rock that is still molten\ninside its crust."),
    "Bramble Thorn": ("Material", "Common", "A long thorn from a bramble."),
    "Sulfur": ("Material", "Common", "Yellow crust. Smells like eggs."),
    "Flint": ("Material", "Common", "Strike it on steel for a spark."),
}

DROP_ITEMS = {   # PLACEHOLDER descriptions; same shape as game.ITEMS
    "Thistle Down": ("Material", "Trash", "Soft fluff with a hidden sting."),
    "Bark Chip": ("Material", "Common", "A curl of living bark. Still twitches."),
    "Fine Dust": ("Material", "Trash", "Dust so fine it gets in everything."),
    "Ember Ash": ("Material", "Common", "Grey ash that stays warm for days."),
    "Skitter Claw": ("Material", "Common", "A small, sharp crab claw."),
    "Snapper Shell": ("Material", "Common", "A thick, ridged shell."),
    "Hermit Conch": ("Material", "Uncommon", "The Saltwind Hermit's home. Hums in the wind."),
    "Puffcap Spores": ("Material", "Common", "Handle with care. Don't breathe in."),
    "Wisp Light": ("Material", "Uncommon", "A little light that won't go out."),
    "Lurker Hide": ("Material", "Common", "Mottled green hide, hard to see in leaves."),
    "Bramble Heart": ("Material", "Uncommon", "A knot of thorns around something warm."),
    "Toad Gland": ("Material", "Common", "Smells awful. Probably useful."),
    "Stalker Quill": ("Material", "Common", "A long hollow quill."),
    "Queen's Bile": ("Material", "Uncommon", "Green and glowing. Keep it corked."),
    "Hawk Feather": ("Material", "Common", "A stiff flight feather."),
    "Warden Stone": ("Material", "Common", "A carved stone still holding a little magic."),
    "Roc Plume": ("Material", "Uncommon", "A feather as long as Clest's arm."),
    "Matron Cinder": ("Material", "Uncommon", "A coal that never goes out."),
    "Slag Lump": ("Material", "Common", "Cooled rock from the slug's trail."),
    "Imp Horn": ("Material", "Common", "A small curled horn that smells of sulfur."),
    "Drake Scale": ("Material", "Uncommon", "A scale still warm from the caldera."),
}

COAST = {
    "Sea Salt": ("Material", "Common", "PLACEHOLDER. Coarse white crystals from the shore."),
    "Driftwood": ("Material", "Common", "PLACEHOLDER. Bleached, light, and still burns."),
    "Kelp": ("Material", "Common", "PLACEHOLDER. Slippery ribbons from the tidepools."),
}
WORLD = {
    "Cap Mushroom": ("Material", "Common", "PLACEHOLDER. A fat purple cap. Probably edible."),
    "Spore Dust": ("Material", "Common", "PLACEHOLDER. Makes you sneeze, and glows a little."),
    "Glade Dew": ("Material", "Uncommon", "PLACEHOLDER. Morning dew that never dries."),
    "Bramble Thorn": ("Material", "Common", "PLACEHOLDER. Long, hooked and very sharp."),
    "Peat": ("Material", "Common", "PLACEHOLDER. Cut bog earth. Burns slow and smoky."),
    "Bog Iron": ("Material", "Uncommon", "PLACEHOLDER. Rusty lumps from the fen bottom."),
    "Reed Fiber": ("Material", "Common", "PLACEHOLDER. Strong strands for rope and weaving."),
    "Heather Sprig": ("Material", "Common", "PLACEHOLDER. Purple, tough, smells of honey."),
    "Flint": ("Material", "Common", "PLACEHOLDER. Sparks when struck. Holds an edge."),
    "Raw Iron Ore": ("Material", "Uncommon", "PLACEHOLDER. Heavy red-brown rock."),
    "Rune Shard": ("Material", "Rare", "PLACEHOLDER. A chip off a standing stone. Hums."),
    "Obsidian Shard": ("Material", "Uncommon", "PLACEHOLDER. Volcanic glass, sharper than steel."),
    "Sulfur": ("Material", "Common", "PLACEHOLDER. Yellow crust. Smells awful."),
    "Ember Glass": ("Material", "Rare", "PLACEHOLDER. Glass that stays warm in your hand."),
    "Magma Core": ("Material", "Epic", "PLACEHOLDER. A fist of rock still glowing inside."),
}

# Every new Common sold for 1 copper and Uncommon for 5, while the Lotus
# costs 100 a day and new weapons 300-1400: bots in the new areas earned
# ~3 copper a day, never rented the Lotus after the first area and never
# bought a weapon. Prices now rise with the area the item comes from.
_T1, _T2, _T3 = 3, 5, 8          # Common, by area tier
MATERIAL_SELL = {
    # starting-area newcomers and tier 1 (Saltwind Coast, Hollowroot Weald)
    "Bark Chip": 2, "Sprite Dust": 2, "Flint": 2,
    "Skitter Claw": _T1, "Snapper Shell": _T1, "Kelp": _T1, "Driftwood": _T1,
    "Lurker Hide": _T1, "Puffcap Spores": _T1, "Spore Dust": _T1,
    "Cap Mushroom": _T1, "Bramble Thorn": _T1,
    "Glade Dew": 15, "Wisp Light": 15, "Thorn Barb": 15, "Amber Resin": 15,
    # tier 2 (Sunken Fen, Windworn Highlands)
    "Toad Gland": _T2, "Stalker Quill": _T2, "Reed Fiber": _T2, "Peat": _T2,
    "Bog Iron": _T2, "Hawk Feather": _T2, "Warden Stone": _T2,
    "Heather Sprig": _T2,
    "Muck Gland": 25, "Swamp Lily": 25, "Raw Iron Ore": 25,
    # tier 3 (Ember Ridge, Cinder Caldera)
    "Ember Ash": _T3, "Slag Lump": _T3, "Sulfur": _T3, "Imp Horn": _T3,
    "Obsidian Shard": 35, "Ember Shard": 35,
    # miniboss trophies (one per kill)
    "Hermit Conch": 60, "Bramble Heart": 80, "Queen's Bile": 100,
    "Roc Plume": 100, "Matron Cinder": 140, "Drake Scale": 150,
    # rares / epic
    "Heartwood": 60, "Rune Shard": 60, "Ember Glass": 80, "Magma Core": 250,
}
