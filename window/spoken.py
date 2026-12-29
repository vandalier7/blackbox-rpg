"""How the words of a cutscene look: which of them shake, wave or have a color.

WORDS: act -> line -> {words exactly as they are said: "shake", "wave", a color
of COLORS, or a motion and a color}. Only the first place in the line counts.
Words that aren't said (a line can depend on the game) are passed over.
By themselves: WORDS IN CAPITALS shake, [a skill] waves in gold, 5 copper and 1 silver have their color.
"""
import math
import re

from tui.censor import clean

COLORS = {
    "red": (244, 108, 92), "gold": (250, 206, 92), "yellow": (240, 232, 96), "green": (126, 212, 116),
    "blue": (112, 174, 248), "pink": (252, 146, 196), "silver": (164, 206, 250), "copper": (240, 156, 98),
    "brown": (212, 156, 102), "dim": (156, 152, 146),
}
MOTIONS = "shake", "wave"
ALWAYS = (                                   # (what, how)
    (re.compile(r"\b[A-Z]{2,}\b"), "shake"), (re.compile(r"\[[^\]]+\]"), "wave gold"),
    (re.compile(r"\b\d+ silver\b"), "silver"), (re.compile(r"\b\d+ copper\b"), "copper"),
)

DRAW = {                                     # (the same in both ways it can go)
    1: {"EVERYTHING": "shake gold"}, 4: {"best": "wave gold"}, 11: {"draw": "gold"},
}
WORDS = {
    # The Opening
    "boar": {1: {"Shithead": "shake red"}, 2: {"coins": "copper"}, 4: {"stuck in a boar": "brown"}, 5: {"boar": "brown"}, 6: {"Fast": "shake"},
             7: {"extremely rare male": "gold", "extremely rare female": "gold"}, 11: {"wrong": "red"}, 13: {"wrong": "shake red"},
             14: {"thank you": "wave pink"}, 15: {"What?": "shake"}, 16: {"Five copper": "copper"}, 18: {"Probably": "dim"},
             19: {"smokes": "wave dim"}},
    "wood": {1: {"cold": "blue", "wet": "wave blue"}},
    "camp": {0: {"forever": "wave"}, 1: {"wind": "wave blue"}, 5: {"Smoke": "wave dim"}, 6: {"Grass sprites": "green"}, 7: {"Sprites": "green"}},
    "bulbs": {0: {"Three": "gold"}, 1: {"Wow": "wave gold"}, 2: {"dirt": "brown", "regret": "wave blue"}, 3: {"saddest": "wave blue"},
              6: {"sick": "wave green"}},
    "burnt": {0: {"Toasted radish": "gold"}, 1: {"burnt": "red"}, 2: {"golden": "wave gold"}, 3: {"mushroom": "red"}, 4: {"different": "blue"},
              5: {"SAME": "shake red"}, 6: {"very": "dim"}},
    "dinner": {3: {"NOT": "shake red", "good": "gold"}, 5: {"dirt and regret": "brown"}, 9: {"didn't": "shake red"}},
    # The Bet
    "cakeish": {2: {"sweet": "wave pink"}, 3: {"Muddle residue": "brown", "cake": "wave pink"}, 4: {"sludge": "brown"}, 5: {"Muddle": "brown"},
                8: {"cake": "pink"}, 9: {"ish": "dim"}, 10: {"ish": "dim"}},
    "rivals": {1: {"Oh, hey!": "wave"}, 4: {"Him?": "shake"}, 12: {"prove it": "red", "better Keeper": "gold"}, 13: {"one silver": "silver"},
               14: {"YOU": "shake red"}, 15: {"dessert": "wave pink"}, 16: {"WHAT": "shake red"}, 17: {"mud cake": "pink"}, 18: {"MY": "shake red"},
               20: {"One silver": "silver", "Mud Cake": "brown"}, 21: {"odds": "gold"}},
    "draw": {**DRAW, 14: {"NEVER": "shake red"}, 15: {"quiet": "red"}, 19: {"Wow": "wave gold"}},
    "barely": {**DRAW, 12: {"won": "wave gold"}, 13: {"Barely": "red"}, 15: {"Barely": "gold"}, 19: {"Wow": "wave gold"}},
    "caramel": {1: {"Mud cake": "pink"}, 2: {"ish": "dim"}, 3: {"ish": "dim"}},
    "half": {0: {"sweet": "wave pink"}, 2: {"my dessert": "pink"}, 6: {"Half": "gold"}, 8: {"Half": "gold"}},
    # A Silver in Debt
    "no money": {4: {"Still?!": "shake red", "That's it?!": "shake red"}, 6: {"my life": "shake red"},
                 7: {"very": "wave"}, 10: {"stronger": "gold"}, 11: {"better weapon": "wave gold"}, 12: {"Lotus": "wave pink"},
                 13: {"YOU": "shake red"}, 14: {"Lotus": "pink"}, 15: {"remember?": "dim"}},
    "rent": {0: {"Lotus": "pink"}, 6: {"WHO": "shake red"},
             7: {"money": "silver", "soft heart": "wave pink"}},
    "a loan": {0: {"Welcome!": "wave gold"}, 1: {"silver": "silver"}, 5: {"constantly": "wave"}, 6: {"Seeker": "gold"}, 9: {"silver": "silver"},
               10: {"strangers": "red"}, 11: {"very grateful": "wave"}, 12: {"decent value": "copper"}, 13: {"silver": "silver"}, 14: {"regret": "red"},
               16: {"thank you": "wave pink"}, 17: {"right here": "shake red"}, 18: {"pay me back": "red"}},
    "consume": {4: {"Lotus": "pink", "consume": "wave gold"}, 5: {"WOOD": "shake brown"}, 6: {"Consume": "wave gold", "eat": "dim"},
                8: {"Lotus": "pink", "grow": "wave green", "hasn't consumed before": "gold"}, 9: {"wood": "brown", "all of that": "wave"},
                10: {"less": "dim", "nothing": "red"}, 11: {"different": "wave green"}, 12: {"Learning": "gold"}, 13: {"hit": "shake red"}},
    "grown": {0: {"grew": "wave green"}, 1: {"stronger": "gold"}, 3: {"something": "shake"}, 5: {"new": "wave gold", "Finally": "wave gold"},
              6: {"Brutality": "red", "Dexterity": "yellow"}, 7: {"Brutality": "shake red"},
              11: {"Brutality": "red", "Dexterity": "yellow", "Vitality": "green", "Tenacity": "blue"}, 15: {"Choose well": "gold"}},
    "a new move": {1: {"Lotus": "pink", "something new": "gold"}, 2: {"new move": "shake gold"}},
    "thanks": {2: {"real one": "wave gold"}, 4: {"Hehehe": "wave pink"}, 6: {"Lotus": "pink", "I get stronger": "gold"}, 8: {"EVERYTHING": "shake gold"},
               10: {"EVERYTHING": "shake red"}, 11: {"Wonderful": "dim"}, 14: {"Thanks": "pink"}, 15: {"thank you": "wave pink"}, 17: {"silver": "silver"}},
    # A Silver's Worth
    "owed": {0: {"silver": "silver"}, 2: {"don't owe people": "gold"}, 3: {"pearls": "wave blue"}, 4: {"Pearls?": "wave blue"},
             5: {"Small, cloudy": "blue", "pays well": "silver"}, 6: {"Lotus": "pink", "consume": "wave gold"}, 7: {"not": "shake red", "our rent": "silver"}},
    "no pearls": {0: {"squints": "dim"}, 1: {"pearls": "blue"}, 2: {"forage": "green"}, 4: {"whatever else": "wave green", "silver": "silver"},
                  5: {"Easy": "wave gold"}, 6: {"anything": "red"}, 7: {"Yet": "shake gold"}},
    "back already": {1: {"owe you": "silver"}, 2: {"All of it": "shake gold"}, 4: {"Fair": "gold"}},
    "square": {0: {"full silver": "silver", "square": "gold"}, 1: {"hate": "shake red"}, 3: {"exactly as broke": "wave copper"},
               4: {"first skill": "wave gold"}, 5: {"I do": "gold"}},
    # An Honest Living
    "a plan": {3: {"pays": "silver"}, 5: {"plan": "gold"}, 6: {"plan": "shake"}, 7: {"shocked": "red"}, 8: {"pleasantly surprised": "wave pink"}, 9: {"worse": "red"}},
    "the board": {1: {"Three silver": "wave silver"}, 3: {"Three silver": "wave silver"}, 5: {"Overgrown Flower Sprite": "pink", "Ley Vine": "green"},
                  6: {"star": "shake gold"}, 7: {"three silver": "wave silver"}, 9: {"good at careful": "wave gold"}, 11: {"getting there": "dim"}},
    "due a spell": {0: {"Careful": "red", "thorns": "green", "bleed": "shake red"}, 1: {"Great": "dim"}, 2: {"new spell": "wave blue"},
                    3: {"Lotus": "pink", "silver": "silver"}, 5: {"money to earn money": "silver"}, 7: {"Later": "wave dim"}, 8: {"eventually": "wave dim"}},
    "is that": {1: {"Is that": "shake"}, 2: {"Oh": "gold"}, 3: {"Lotus!": "shake pink"}, 5: {"Come on!": "gold"}},
    "anyone home": {1: {"No rent?": "wave gold"}, 2: {"inhabitants": "red"}, 6: {"No tracks. No ashes": "dim"}, 7: {"lucky": "wave gold"},
                    9: {"<Ward>": "wave blue", "thorns": "green"}, 10: {"hunt": "shake red"}, 11: {"Rock Sprites": "brown"}, 12: {"I'll lead": "gold"}},
    "not a rock": {1: {"Finally": "wave gold", "rock": "red"}},
    "ward": {1: {"<Ward>": "wave blue"}, 2: {"invincible": "shake gold"}, 4: {"Hard to hurt": "blue"}, 6: {"three silver": "silver"}},
    "a second": {0: {"enormous": "red", "thorns": "green"}, 2: {"three silver": "silver"}, 3: {"in a second": "wave"}, 5: {"thorns": "shake green"}},
    "high five": {0: {"HA!": "shake gold", "We did it!": "shake gold"}, 1: {"Phew": "wave", "actually": "gold"}, 3: {"Yeah!": "shake gold"},
                  4: {"Vine": "green"}, 5: {"Nice work": "pink"}, 6: {"compliment": "wave pink"}, 7: {"assessment": "gold"}, 8: {"Ley Vine": "green"}},
    "all the bread": {0: {"vine": "green"}, 1: {"Ley Vine": "green", "three silver coins": "silver"}, 2: {"Three silver": "wave silver"},
                      4: {"rich!": "shake gold"}, 5: {"Relatively": "dim"}, 6: {"All of it": "shake gold"}, 8: {"Most of it": "gold"}},
    # The East Road
    "one loaf": {1: {"taste like this": "wave gold"}, 3: {"good bread": "gold"}, 5: {"don't care": "shake red"}, 6: {"Looming Forest": "wave green"},
                   7: {"dark one": "dim"}, 8: {"Scared": "wave"}, 9: {"Please": "red"}, 10: {"sell for more": "silver"}, 11: {"my language": "wave gold"},
                 13: {"Not by": "red"}, 15: {"Bandits": "red", "toll gate": "wave"}, 17: {"Five silver": "silver", "goes up": "wave red"}, 19: {"Nobody": "dim"},
                 20: {"Five silver": "silver"}, 21: {"ten": "wave silver"}, 24: {"a notice": "gold"}, 25: {"closed": "red"},
                 27: {"without their boots": "wave brown", "swings hard": "shake red", "bleeding": "red"}, 28: {"No.": "red"},
                 30: {"stopped chewing": "wave"}, 31: {"bread": "gold"}, 32: {"boots": "brown"}, 33: {"later": "wave dim"}, 35: {"hit him": "red"}},
    "the toll": {1: {"Three": "red"}, 3: {"breathing": "wave"}, 5: {"the Seeker": "gold"}, 7: {"don't smile": "red"}, 8: {"smiling": "wave"}, 9: {"coins": "silver"},
                 10: {"Six silver": "silver"}, 11: {"five": "silver"}, 12: {"paid": "wave silver"}, 14: {"Seeker": "gold"}, 16: {"Twelve silver": "shake silver"},
                 18: {"Boots": "brown"}, 19: {"good ones": "wave brown"}, 21: {"nobody": "dim"}, 22: {"Here.": "red"}, 23: {"armed": "red"},
                 25: {"the Keeper": "blue"}, 26: {"Seven": "silver"}, 27: {"went up again": "wave red"}, 29: {"Can I?": "wave red"},
                 30: {"first swing": "red"}, 31: {"a lot of him": "wave red"}},
    "good boots": {0: {"goes down hard": "red"}, 3: {"right behind him": "gold"}, 6: {"the Keeper": "blue"}, 10: {"Boots.": "brown"}, 13: {"good ones": "wave brown"},
                   16: {"pushing": "shake"}, 18: {"close in": "wave green"}, 19: {"dark": "wave dim"}, 20: {"Scared": "wave"}, 21: {"Walk.": "red"}},
    # Into the Looming Forest
    "turn back": {1: {"Turn back": "red"}, 2: {"trees": "green"}, 3: {"eat the light": "wave dim", "lantern": "gold"}, 5: {"axe": "shake red"},
                  7: {"Blind?": "shake"}, 8: {"torch": "gold", "wood": "brown", "amber resin": "wave gold"}, 10: {"pay": "shake copper"},
                  12: {"for free": "copper"}, 13: {"Ha.": "shake", "I'll pay": "copper"}},
    "sticky": {1: {"here": "gold"}, 2: {"campfire": "red", "Lotus": "pink"}},
    "a torch": {3: {"Neat": "gold", "Mildly": "dim"}, 4: {"get paid": "wave copper"}},
    "fifty": {1: {"Not bad": "gold"}, 2: {"I found": "gold"}, 3: {"off her hands": "wave"}, 4: {"a minute": "red"}, 5: {"flicker orange": "wave copper"},
              6: {"my path": "gold"}, 7: {"fifty copper": "copper"}, 8: {"Fifty": "copper"}, 10: {"Not yet": "shake gold"},
              11: {"doesn't like visitors": "wave green"}, 12: {"Neither do I": "red"}},
    # Strangers on the Road
    "smoke": {0: {"smoke": "wave dim"}, 1: {"Fernhold": "gold"}, 2: {"trouble": "red"}, 3: {"Probably": "wave dim"}, 5: {"good influence": "wave gold"},
              6: {"Never came back": "red"}, 8: {"Hollis": "yellow"}, 9: {"pay": "wave copper"}, 10: {"always pay": "copper"}, 12: {"nice": "wave pink"},
              13: {"quiet": "dim"}},
    "fernhold": {0: {"roars": "shake red"}, 1: {"warm": "wave gold"}, 4: {"Smashed them open": "shake red"}, 5: {"Sprites": "green"}, 6: {"purses": "copper"},
                 7: {"People": "red"}, 8: {"paid": "copper"}, 9: {"still be around": "wave red"}},
    "the cart": {1: {"their time": "wave"}, 2: {"Boots": "brown", "fresh": "red"}, 5: {"snaps": "shake red"}, 6: {"kept walking": "red"}},
    "first hit": {0: {"satchel": "brown"}, 1: {"ME": "shake red"}, 3: {"two men breathe": "wave", "Him": "red", "the twig": "brown"}, 5: {"I will": "gold"},
                  6: {"that arm": "red"}, 7: {"fine": "wave"}, 8: {"won't hurt": "wave dim"}},
    "free fire": {1: {"ledgers": "gold"}, 2: {"Sixty copper": "copper"}, 3: {"Sixty": "copper"}, 7: {"won't be the last": "red"}, 8: {"the hearth's yours": "wave gold"},
                  9: {"Free fire": "wave gold"}, 10: {"bandits": "red", "listening": "wave"}, 11: {"glad": "pink"}},
    # Something in the Steel
    "a knife": {4: {"THINKING": "shake"}, 6: {"didn't hear him": "wave dim"}, 10: {"He'll come back": "wave red"}, 15: {"cut me": "red"}, 18: {"YOURS": "shake"},
                21: {"come get it": "shake red"}, 22: {"WANT": "shake"}, 29: {"fed": "wave gold"}, 30: {"Fed": "wave dim"},
                31: {"Enchanted": "wave gold"}, 32: {"so deep": "red"}, 35: {"For good": "gold"}, 36: {"LOOKING": "shake"}, 43: {"KNIVES": "shake"},
                47: {"FED": "shake gold"}, 49: {"mine": "gold"}, 51: {"it's his": "wave red"}, 55: {"MINE": "shake gold"}, 57: {"No!": "shake red"},
                59: {"been with me": "wave gold"}, 62: {"a good one": "gold"}, 63: {"Lotus": "pink"}, 68: {"different": "shake"}, 70: {"Please": "wave pink"},
                74: {"ASKING": "shake", "Nicely": "wave gold"}, 75: {"smoke in my face": "dim"}, 76: {"why": "wave"}, 78: {"against this": "wave"}},
    "an open slot": {4: {"MOSTLY": "shake"}, 9: {"black": "dim"}, 10: {"Golden": "gold"}, 12: {"open enchantment slot": "wave gold"}, 13: {"His knife": "red"},
                     14: {"for good": "gold"}, 16: {"lose the offering": "red"}, 18: {"forever": "wave gold"}, 21: {"guess": "shake"}, 22: {"YOU": "shake", "ME": "shake gold"}},
    "nothing": {0: {"something": "gold"}, 2: {"Don't sit down": "shake"}},
    "okay": {0: {"hums": "wave gold"}, 2: {"different": "wave gold"}, 4: {"dare": "shake red"}, 10: {"knife": "red"}},
    # A Child in the Mire
    "day off": {12: {"you'd stay": "wave pink"}, 13: {"Oh": "pink"}, 28: {"my Seeker's": "wave gold"}, 34: {"THAT": "shake"}, 42: {"a while": "wave gold"}, 45: {"higher": "gold"}},
    "one blanket": {2: {"Mhm": "wave dim"}, 5: {"asleep": "wave dim"}, 28: {"A miracle": "gold"}, 32: {"In a bit": "wave pink"}},
    "no request": {3: {"Mucky Swamp": "green", "He hasn't come back": "red"}, 5: {"Seven": "red"}, 7: {"money": "copper"}, 14: {"go without": "wave dim"},
                   17: {"We'll find him": "gold"}, 18: {"not in trouble": "wave", "home": "gold"}},
    "small feet": {5: {"One boot": "brown"}, 13: {"ate": "green"}, 15: {"Big ones": "green"}},
    "left boot": {4: {"falling apart": "brown"}, 14: {"not stopping": "red"}, 18: {"following him": "wave red"}, 23: {"not liking this": "wave"}},
    "ori": {3: {"Ori": "wave"}, 7: {"home": "gold"}, 13: {"his shoulder": "red"}, 16: {"hell": "shake"}, 17: {"Don't touch him": "red"}, 21: {"NOW": "shake red"}, 22: {"Shit": "shake red"}},
    "his coat": {1: {"seed": "wave"}, 6: {"cold": "wave dim"}, 18: {"the boot": "brown"}},
    "at the gate": {3: {"asleep": "wave"}, 5: {"No": "red"}, 14: {"I don't know": "wave dim"}, 16: {"Oh": "wave dim"}, 18: {"home": "wave dim"}},
    "the long road": {8: {"easy": "wave"}, 12: {"waiting": "wave dim"}, 23: {"go sit": "wave gold"}},
    "his little face": {1: {"moving under his skin": "wave red"}, 3: {"his little face": "wave dim"}},
    "a stake": {1: {"the sap": "gold"}, 4: {"stake": "gold"}, 5: {"amber resin": "wave gold"}},
    "again": {0: {"Again": "red"}},
    "didn't ask": {2: {"Didn't ask": "gold"}},
    "sit": {2: {"Sit": "gold"}},
    "a moment": {0: {"shaking": "shake"}},
    "almost": {2: {"KNOW": "shake red"}},
    "her hand": {3: {"fixing it": "gold"}},
}


def dressed(act, line, chars):
    """[(motion or None, color or None)], one for each letter of the line."""
    out = [(None, None)]*len(chars)
    spans = [(m.span(), how) for what, how in ALWAYS for m in what.finditer(chars)]
    for words, how in WORDS.get(act, {}).get(line, {}).items():
        words = clean(words)             # (as the line is)
        at = chars.find(words)
        if at >= 0:
            spans.append(((at, at+len(words)), how))
    for (a, b), how in spans:
        how = how.split()
        look = next((h for h in how if h in MOTIONS), None), next((COLORS[h] for h in how if h in COLORS), None)
        out[a:b] = [look]*(b-a)
    return out


def moved(motion, n, now, size):
    """How far letter n is from its place, in pixels of the screen: (x, y). size: a letter's width."""
    if motion == "wave":
        return 0, round(math.sin(now*6 - n*.75) * size*.22)
    if motion == "shake":
        step, far = int(now*20), max(1, round(size*.12))
        return ((step*7 + n*5) * 13 % 11 % 3 - 1)*far, ((step*5 + n*11) * 17 % 13 % 3 - 1)*far
    return 0, 0
