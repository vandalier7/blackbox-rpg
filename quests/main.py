"""Main quests in story order."""
from . import mire
from .story import (
    STEEL_QUEST, STEEL_0, STEEL_END, steel_start, at_own_lotus, steel_lotus,
    steel_enchanted, steel_open, steel_finish,
    BET_COOKED, BET_EATEN, BET_START, CLEST, HOLLIS_PAY, HONEST_0, HONEST_1, HONEST_2,
    HONEST_3, HONEST_4, HONEST_5, HONEST_6, HONEST_7, HONEST_8, HONEST_9, HONEST_PAY,
    HUMANS_QUEST, LOOMING_0, LOOMING_1, LOOMING_2, LOOMING_3, LOOMING_4, OPENING,
    PEARL_REPAID, PEARL_START, PINE, POND_ONLY, Quest, QuestMod, SILVER_INSIDE,
    SILVER_LEVEL, SILVER_TRADER, STRANGERS_0, STRANGERS_2, STRANGERS_3, STRANGERS_4,
    SURE_BULBS, SURE_SPRITE, Step, TORCH, WOOD, WREN_PAY, at_cart, at_fernhold,
    beat_cart_bandit, bet_ending, bet_pond, block, first_skill_learned, honest_goal,
    honest_ingredients, honest_start, in_looming_forest, looming_gathered,
    looming_goal_gather, lotus_only, material_sales_complete, material_sales_goal,
    material_sales_start, met_wren, no_lotus, only, pay_for_satchel, pay_for_torch,
    place_cart, satchel_delivered, silver_arrival, silver_celebration, silver_finish,
    silver_loan, silver_pause, silver_rented, silver_skills, silver_start,
    silver_visit_start, spent_first_points, strangers_1, strangers_goal_cart,
    strangers_goal_village, torch_crafted, torch_delivered, tui, weapon_of
)
from .skips import (
    skip_to_own_lotus, skip_enchant,
    skip_beat_star, skip_bet, skip_bulbs, skip_camp, skip_claim_lotus, skip_commission,
    skip_cook_bulbs, skip_craft_torch, skip_deliver, skip_equip, skip_feed_mud_cake,
    skip_feed_radish, skip_find_lotus, skip_find_star, skip_give_torch, skip_guild,
    skip_ingredients, skip_mud_cake, skip_pine_level, skip_rent, skip_repay,
    skip_satchel, skip_to_cart, skip_to_city, skip_to_fernhold, skip_to_forest,
    skip_to_pond, skip_torch_materials, skip_trader, skip_ward, skip_wood
)

QUESTS = [
    Quest("opening", "Starting Out", OPENING, next="bet",
          desc="A new weapon, five copper, and nothing to eat.",
          mods=[SURE_SPRITE, SURE_BULBS, block("travel")],
          steps=[
              Step("Gather wood for a camp (Forage: Material).",
                   lambda g: g.bag.count("Wood") >= g.CAMP_WOOD, [
                       (PINE, "That's enough wood."),
                       (CLEST, "Half of it's damp. You press it. If it's "
                               "cold, it's wet."),
                       (PINE, "...Noted."),
                   ], mods=WOOD, skip=skip_wood),
              # (the camp step: everything but Build Camp is greyed out)
              Step("Set up camp.",
                   lambda g: bool(g.camps), [
                       (PINE, "Phew. That took forever."),
                       (CLEST, "Because you built it in the wind."),
                       (PINE, "You said you'd pick the spot."),
                       (CLEST, "I did. You moved it."),
                       (PINE, "...It looked better over there."),
                       "Smoke drifts straight into Pine's face. He coughs.",
                       (PINE, "Grass sprites out here grow bulbs. Go get us "
                              "some."),
                       (CLEST, "...Sprites. For dinner."),
                       (PINE, "Go. I'll mind the fire."),
                   ], mods=[only("camp")], skip=skip_camp),
              Step(lambda g: f"Equip the {weapon_of(g).lower()} (Status: Clest).",
                   lambda g: g.equipment["Clest"].get("Weapon") == weapon_of(g),
                   [
                       (PINE, "Looks good on you."),
                       (CLEST, "...It's balanced wrong."),
                       (PINE, "You've said."),
                   ], mods=[only("status", "status.clest")], skip=skip_equip),
              Step("Get 3 Grass Sprite Bulbs (Hunt).",
                   lambda g: g.bag.count("Grass Sprite Bulb") >= 3, [
                       (CLEST, "Three. Happy?"),
                       (PINE, "Wow. You actually got them."),
                       (CLEST, "Before you, I ate these raw. They taste like "
                               "dirt...\u00a5 and regret."),
                       (PINE, "That's the saddest review of a vegetable "
                              "I've ever heard."),
                       (CLEST, "It's accurate."),
                       (PINE, "Give me those. I'll make them taste like "
                              "something."),
                       (CLEST, "...If I get sick, I'm blaming you."),
                       (PINE, "You always blame me."),
                       (CLEST, "You're always there."),
                   ], mods=[only("hunt")], skip=skip_bulbs),
              Step("Cook the bulbs at camp.",
                   lambda g: g.cooked.get("Toasted Radish", 0) >= 1, [
                       (PINE, "Here. Toasted radish."),
                       (CLEST, "...That's a burnt bulb."),
                       (PINE, "It's golden. In places. Eat it, it's good "
                              "for you."),
                       (CLEST, "You said that about the mushroom. I was in "
                               "bed for a day."),
                       (PINE, "That was a different mushroom!"),
                       (CLEST, "It was the SAME mushroom!"),
                       (PINE, "...A very similar mushroom."),
                   ], mods=[only("camp")], skip=skip_cook_bulbs),
              Step("Feed Clest a Toasted Radish (Inventory).",
                   lambda g: g.ate("Clest", "Toasted Radish") > 0, [
                       "Reluctantly, she eats.",
                       (CLEST, "...It tastes like radish."),
                       (PINE, "Told you."),
                       (CLEST, "You did NOT tell me. You said it was called "
                               "radish. ...Fine. It's good."),
                       (PINE, "Say it again."),
                       (CLEST, "...It's better than dirt and regret."),
                       (PINE, "I'll take it."),
                       (CLEST, "...Hey. Cook me another one."),
                       (PINE, "You're welcome."),
                       (CLEST, "I didn't say thanks!"),
                       (PINE, "Mhm."),
                   ], mods=[only("inventory")], skip=skip_feed_radish),
          ]),
    # ------------------------------------------------ A Bet in the Lush Expanse
    Quest("bet", "The Bet", BET_START, next="silver_debt",
          desc="Mud cake, and a bet with Kroy and Mia.",
          steps=[
              Step("Travel to the pond next door.",
                   lambda g: (g.world.area.name, g.world.x, g.world.y)
                   == g.pond and not g.city,
                   bet_pond, on_done=lambda g: g.start_bet(),
                   mods=[POND_ONLY], skip=skip_to_pond),
              Step(lambda g: f"Discover {g.BET_GOAL} features about the "
                             f"Lush Expanse before 4 PM "
                             f"({len(g.features())}/{g.BET_GOAL}).",
                   lambda g: g.bet_over() and not g.city, bet_ending,
                   # 4 PM: both groups meet back at the pond
                   on_done=lambda g: g.finish_bet(), skip=skip_bet),
              Step("Gather some Muddle Residue, then cook it at camp.",
                   lambda g: g.cooked.get("Mud Cake", 0) > 0, BET_COOKED,
                   skip=skip_mud_cake),
              Step("Feed Clest the Mud Cake (Inventory).",
                   lambda g: g.ate("Clest", "Mud Cake") > 0, BET_EATEN,
                   skip=skip_feed_mud_cake),
          ]),
    Quest("silver_debt", "A Silver in Debt", tui.Conversation([]), next="silver_worth",
          desc="Borrow a silver and learn how to grow stronger together.",
          on_start=silver_start, on_finish=silver_finish,
          mods=[QuestMod("tutorial rental pause", "lotus.pause_on_rent",
                         fn=lambda value, ctx: True)],
          steps=[
              Step("Return to the City.", lambda g: g.city == "The City",
                   silver_arrival, mods=[no_lotus()], skip=skip_to_city),
              Step("Visit the Merchandise Trader to borrow 1 silver.",
                   lambda g: g.city_visits.get("trader", 0) > g.silver_trader_visits,
                   SILVER_TRADER, mods=[no_lotus()], on_start=silver_visit_start,
                   on_done=silver_loan, skip=skip_trader),
              Step("Rent a Lotus in the city.", silver_rented, SILVER_INSIDE,
                   on_start=silver_pause, mods=[lotus_only("Consume", "Leave")],
                   skip=skip_rent),
              Step("Consume materials until Pine reaches Level 2.",
                   lambda g: g.pine.level >= 2, SILVER_LEVEL,
                   mods=[lotus_only("Consume", "Leave")], skip=skip_pine_level),
              Step("Allocate Clest's first 3 attribute points (Lotus: Attributes).",
                   spent_first_points, silver_skills,
                   mods=[lotus_only("Attributes", "Leave")]),
              Step("Spend Clest's first Skill Point (Lotus: Skills).",
                   first_skill_learned, silver_celebration,
                   mods=[lotus_only("Skills", "Leave")]),
          ]),
    Quest("silver_worth", "A Silver's Worth", PEARL_START, next="honest_living",
          desc="Look for pearls and repay the trader's silver with goods.",
          steps=[
              Step("Travel to a pond to look for pearls.",
                   lambda g: not g.city and g.world.here.kind == "pond", [
                       "Clest crouches at the edge of the water and squints.",
                       (CLEST, "I don't see any pearls."),
                       (PINE, "They're not floating on top. We forage for "
                              "them."),
                       (CLEST, "...And if we don't find enough?"),
                       (PINE, "Then we sell whatever else we dig up. "
                              "Materials count too. We just need to cover "
                              "the silver."),
                       (CLEST, "Easy."),
                       (PINE, "You haven't found anything yet."),
                       (CLEST, "Yet."),
                   ], skip=skip_to_pond),
              Step(material_sales_goal, material_sales_complete, PEARL_REPAID,
                   on_start=material_sales_start, skip=skip_repay),
          ]),
    Quest("honest_living", "An Honest Living", tui.Conversation(HONEST_0),
          next="looming",
          desc="Claim a Wild Lotus, learn <Ward>, and hunt the Flower Overgrowth.",
          on_start=honest_start,
          steps=[
              Step("Visit the Guild Hall.", lambda g: g.city_visits.get("guild", 0) > g.honest_guild_visit, HONEST_1, skip=skip_guild),
              Step("Acquire the Flower Overgrowth commission.", lambda g: g.honest_accepted, HONEST_2, skip=skip_commission),
              Step("Go to the rocky patch to begin gathering materials.", lambda g: g.lotus_approached(), HONEST_3, skip=skip_find_lotus),
              Step("Claim the Wild Lotus in the rocky patch of Lush Expanse.", lambda g: g.lotus_claimed(), HONEST_4, skip=skip_claim_lotus),
              Step(honest_goal, honest_ingredients, HONEST_5, skip=skip_ingredients),
              Step("Fuse the Ward Rune at the claimed Lotus and learn <Ward>.", lambda g: "Ward" in g.pine.spells, HONEST_6, skip=skip_ward),
              Step("Discover the ★ Flower Overgrowth.", lambda g: g.star_discovered(), HONEST_7, skip=skip_find_star),
              Step("Hunt and defeat the ★ Flower Overgrowth.", lambda g: g.star_defeated(), HONEST_8, skip=skip_beat_star),
              Step("Deliver the Ley Vine to the Guild Hall.", lambda g: g.honest_paid, HONEST_9, skip=skip_deliver, reward_copper=HONEST_PAY),
          ]),
    Quest("looming", "Into the Looming Forest", tui.Conversation(LOOMING_0),
          next=HUMANS_QUEST,
          desc="Help a stranded woodcutter and learn to craft.",
          steps=[
              Step("Travel east through the Lush Expanse to the Looming Forest.",
                   in_looming_forest, LOOMING_1, on_done=met_wren,
                   skip=skip_to_forest),
              Step(looming_goal_gather, looming_gathered, LOOMING_2,
                   skip=skip_torch_materials),
              Step(f"Craft a {TORCH} at a camp or a Lotus (Camp or Lotus: Craft).",
                   torch_crafted, LOOMING_3, skip=skip_craft_torch,
                   on_start=lambda g: g.discover_recipes()),   # unlocks crafting
              Step(f"Bring the {TORCH} to Wren, where you met her at the "
                   "forest's edge.",
                   torch_delivered, LOOMING_4, on_done=pay_for_torch,
                   skip=skip_give_torch, reward_copper=WREN_PAY),
          ]),
    Quest(HUMANS_QUEST, "Strangers on the Road", tui.Conversation(STRANGERS_0),
          next=STEEL_QUEST,
          desc="Find the trader's lost cart, and whoever robbed it.",
          steps=[
              Step(strangers_goal_village, at_fernhold, strangers_1,
                   on_done=place_cart, skip=skip_to_fernhold),
              Step(strangers_goal_cart, at_cart, STRANGERS_2,
                   skip=skip_to_cart),
              Step("Fight off the bandit at the cart.",
                   lambda g: g.cart_bandit_beaten, STRANGERS_3,
                   skip=beat_cart_bandit),
              Step(f"Bring the satchel back to Hollis in Fernhold.",
                   satchel_delivered, STRANGERS_4, on_done=pay_for_satchel,
                   skip=skip_satchel, reward_copper=HOLLIS_PAY),
          ]),
    Quest(STEEL_QUEST, "Something in the Steel", tui.Conversation(STEEL_0),
          desc="A knife that cut too deep, and a weapon worth keeping.",
          on_start=steel_start, on_finish=steel_finish, next="mire",
          steps=[
              Step("Return to your Wild Lotus in the Lush Expanse.",
                   at_own_lotus, steel_lotus, skip=skip_to_own_lotus),
              Step("Enchant your weapon (Lotus: Enchant).",
                   steel_enchanted, STEEL_END, on_start=steel_open,
                   skip=skip_enchant),
          ]),
    mire.QUEST,
]

FIRST_QUEST = "opening"     # starts on a fresh game