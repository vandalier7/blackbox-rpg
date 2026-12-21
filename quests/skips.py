"""Main quest skip handlers."""
from .story import (
    HONEST_PAY, SATCHEL, TORCH, TORCH_RESIN, TORCH_WOOD, fernhold, in_looming_forest,
    met_wren, place_cart, weapon_of
)

# ================================================= skipping
# Each Step's skip=fn(g) does what the player would have done for it, so a
# skipped quest leaves the game as a played one would (quests.QuestLog.skip).
# Choices stay the player's: attribute and Skill Points are left unspent.
# Things a step makes and a later step uses up (wood for the camp, bulbs
# for cooking, the rune for <Ward>) are made and used up the same way.

def _have(g, item, n):
    """Make sure the bag holds n of item (as if gathered)."""
    short = n - g.bag.count(item)
    if short > 0:
        g.bag.add(item, short, force=True)


def _cook(g, food, n=1):
    """Cook n of a food at camp, using up its ingredients."""
    import game as gm
    for _ in range(n):
        for item, k in gm.RECIPES[food]["needs"].items():
            _have(g, item, k)
            g.bag.take(item, k)
        g.bag.add(food, 1, force=True)
        g.cooked[food] = g.cooked.get(food, 0) + 1


def _feed(g, who, food):
    _have(g, food, 1)
    g.feed(who, food)


def skip_wood(g):
    _have(g, "Wood", g.CAMP_WOOD)


def skip_camp(g):
    skip_wood(g)
    if g.city:
        g.go_to_patch(*g.last_city_exit)
    g.build_camp()


def skip_equip(g):
    weapon = weapon_of(g)
    gear = g.equipment["Clest"]
    if gear.get("Weapon") == weapon:
        return
    _have(g, weapon, 1)
    g.bag.take(weapon)
    if gear.get("Weapon"):
        g.bag.add(gear["Weapon"], force=True)
    gear["Weapon"] = weapon


def skip_bulbs(g):
    g.met.add("Grass Sprite")
    g.event("encounter", enemy="Grass Sprite")
    _have(g, "Grass Sprite Bulb", 3)


def skip_cook_bulbs(g):
    # all three bulbs ("three slightly charred green chunks")
    _cook(g, "Toasted Radish", max(1, min(3, g.bag.count("Grass Sprite Bulb"))))


def skip_feed_radish(g):
    _feed(g, "Clest", "Toasted Radish")


def skip_to_pond(g):
    g.go_to_patch(*g.pond)


def skip_bet(g):
    """Wait at the pond until 4 PM, when the bet ends."""
    if g.bet and g.clock.now() < g.bet["end"]:
        g.spend((g.bet["end"] - g.clock.now()) / 60)
    if g.city:
        g.go_to_patch(*g.pond)


def skip_mud_cake(g):
    _cook(g, "Mud Cake")


def skip_feed_mud_cake(g):
    _feed(g, "Clest", "Mud Cake")


def skip_to_city(g):
    g.go_to_city("The City")


def skip_trader(g):
    skip_to_city(g)
    g.city_visits["trader"] = g.city_visits.get("trader", 0) + 1


def skip_rent(g):
    """Pay the tutorial rent (the rental waits until the tutorial ends)."""
    import lotus
    skip_to_city(g)
    if not lotus.active(g):
        g.copper -= lotus.price(g)
        s = lotus.state(g)
        s["until"] = max(s["until"], g.clock.now()) + lotus.duration(g) * 60
        if g.mods.apply("lotus.pause_on_rent", False, {}):
            lotus.pause_rental(g)
    s = lotus.state(g)
    s["visits"] = s.get("visits", 0) + 1


def skip_pine_level(g):
    import lotus
    while g.pine.level < 2:
        lotus.grant_xp(g, lotus.xp_to_next(g.pine.level) - lotus.state(g)["xp"])


def skip_repay(g):
    """Sell the trader a silver's worth of goods."""
    skip_to_city(g)
    owed = g.trader_debt
    g.debts["Merchandise Trader"] = 0
    g.trader_material_sales += owed
    g.city_visits["trader"] = g.city_visits.get("trader", 0) + 1


def skip_guild(g):
    skip_to_city(g)
    g.city_visits["guild"] = g.city_visits.get("guild", 0) + 1


def skip_commission(g):
    skip_to_city(g)
    g.honest_accepted = True


def _wild_lotus(g):
    area = g.world.get("Lush Expanse")
    for x, y in area.cells():
        if area.patch(x, y).lotus:
            return area.name, x, y
    return None


def skip_find_lotus(g):
    spot = _wild_lotus(g)
    if spot:
        g.go_to_patch(*spot)
        g.world.here.seen = True


def skip_claim_lotus(g):
    skip_find_lotus(g)
    here = g.world.here
    if here.lotus_inhabitant:              # beaten, as in the real claim
        g.met.add(here.lotus_inhabitant)
        here.lotus_inhabitant = None
    g.claim_lotus()


def skip_ingredients(g):
    g.met.add("Rock Sprite")
    g.rock_quest_kills = max(g.rock_quest_kills, 4)
    _have(g, "Rock Essence", 3)
    _have(g, "Lesser Golem Core", 1)


def skip_ward(g):
    """Fuse the Ward Rune at the claimed Lotus, then teach Pine <Ward>."""
    import lotus
    skip_claim_lotus(g)
    if not g.bag.count("Ward Rune"):
        for item, n in lotus.RUNE_RECIPES["Ward Rune"].items():
            _have(g, item, n)
            g.bag.take(item, n)
        g.bag.add("Ward Rune", force=True)
    if not g.learn_rune("Ward Rune") and "Ward" not in g.pine.spells:
        g.bag.take("Ward Rune")
        g.pine.spells.append("Ward")


def _star(g):
    for area in g.world.areas.values():
        for x, y in area.cells():
            p = area.patch(x, y)
            if p.star == "Flower Overgrowth":
                return area, x, y, p
    return None


def skip_find_star(g):
    found = _star(g)
    if found:
        area, x, y, p = found
        g.go_to_patch(area.name, x, y)
        p.seen = p.star_known = True


def skip_beat_star(g):
    """Win the fight: the star dies and drops what it always drops."""
    import combat
    skip_find_star(g)
    found = _star(g)
    if found:
        found[3].star_dead = True
    g.met.add("Flower Overgrowth")
    drops = combat.ENEMIES.get("Flower Overgrowth", {}).get("drops", {})
    for item, (chance, n) in drops.items():
        if chance >= 1.0:
            g.bag.add(item, n, force=True)
    _have(g, "Ley Vine", 1)


def skip_deliver(g):
    import lotus
    skip_to_city(g)
    g.city_visits["guild"] = g.city_visits.get("guild", 0) + 1
    _have(g, "Ley Vine", 1)
    g.bag.take("Ley Vine")
    g.copper += HONEST_PAY
    g.honest_paid = True


def skip_to_forest(g):
    """Walk in from the Lush Expanse, as the road there does."""
    if in_looming_forest(g):
        return
    forest = g.world.get("Looming Forest")
    g.go_to_patch(forest.name, *forest.entry_from("Lush Expanse"))


def skip_torch_materials(g):
    _have(g, "Wood", TORCH_WOOD)
    _have(g, "Amber Resin", TORCH_RESIN)


def skip_craft_torch(g):
    skip_torch_materials(g)
    g.discover_recipes(notify=False)
    g.craft(TORCH)


def skip_give_torch(g):
    if g.wren_spot is None:
        skip_to_forest(g)
        met_wren(g)
    g.go_to_patch(*g.wren_spot)
    if not g.wren_paid:
        _have(g, TORCH, 1)


def skip_to_fernhold(g):
    g.go_to_patch(*fernhold(g))


def skip_to_cart(g):
    g.go_to_patch(*place_cart(g))


def skip_satchel(g):
    g.go_to_patch(*fernhold(g))
    if not g.satchel_returned:
        _have(g, SATCHEL, 1)


def skip_to_own_lotus(g):
    g.go_to_patch(*_wild_lotus(g))
    g.world.here.lotus_claimed = True


def skip_enchant(g):
    g.enchant_count += 1
