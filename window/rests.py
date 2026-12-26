"""How Clest carries a weapon she isn't using, and how it gets into her hands.

RESTS: class -> shape(p), as in wield.py: sheathed, slung or shouldered. Her
own two hands are free, as in her picture.
DRAWS, STOWS: class -> the Steps between that and the way she stands in a
battle (wield.LOOKS), as in attacks.py: reach, swing, settle."""
from . import attacks as A
from . import poses, wield
from .attacks import Effect, Step
from .wield import axehead, greatblade, grip, longblade, pike, rows, thinblade, warhammer


def small(to, x, y, way):
    """One of two short sheaths: way 1 leans right, -1 left."""
    art = (".4....", "434...", ".kh...", "..kh..", "...kg.")
    for j, row in enumerate(art):
        for i, key in enumerate(row):
            if key != ".":
                to[x+way*(i-1), y+j] = key


# ---------------------------------------------------------------- at rest
def sword_rest(p):
    """Sheathed at her waist: only the hilt shows, its guard against her."""
    rows(p.front, 10, 10, "....g", "g..h.", ".gh..", "..g..")


def twins_rest(p):
    """Sheathed, one at each hip."""
    small(p.back, 13, 9, 1)
    small(p.front, 3, 9, -1)


def great_rest(p):
    """Across her back, the hilt over her shoulder."""
    greatblade(p.back, 16, 0, 222, 23)


def axe_rest(p):
    """Across her back, the head over her far shoulder, the blade half behind her."""
    axehead(p.back, 7, 9, 135, 1, 8)


def spear_rest(p):
    """Across her back."""
    pike(p.back, 7, 8, 55, 12, 9)


def bow_rest(p):
    """On her back, mostly hidden."""
    poses.bowat(p.back, 0, 6, 160)


def hammer_rest(p):
    """Across her back, the head over her shoulder."""
    warhammer(p.back, 8, 8, 48, 9, 16)


RESTS = {"Sword": sword_rest, "Dual Blades": twins_rest, "Greatsword": great_rest, "Axe": axe_rest,
         "Spear": spear_rest, "Bow": bow_rest, "Hammer": hammer_rest}


# ---------------------------------------------------------------- on the way
def sword_reach(p):
    sword_rest(p)
    grip(p, 13, 11); grip(p, 3, 12)
    return "dip", 0, 0


def sword_out(p):
    """Up and out of it in one cut."""
    longblade(p.back, 18, 4, 38)
    grip(p, 17, 3); grip(p, 3, 11)
    return 2, 1, 0


def twins_reach(p):
    """Arms crossed, a hand on each hilt."""
    twins_rest(p)
    grip(p, 12, 8); grip(p, 3, 8)
    return "dip", 0, 0


def twins_out(p):
    thinblade(p.back, 17, 5, "up")
    poses.leftup(p.front, -1, 5)
    return 0, 0, 1


def great_reach(p):
    """Both hands up at the hilt, knees bent."""
    great_rest(p)
    grip(p, 16, -1); grip(p, 14, 2)
    return "dip", 0, 0


def great_lift(p):
    """She leans into it, and it comes up off her back."""
    greatblade(p.back, 18, 0, 207, 23)
    grip(p, 17, -1); grip(p, 15, 1)
    return "low", 0, 0


def great_level(p):
    """The hilt comes forward and down, the blade turns level behind her."""
    greatblade(p.back, 19, 6, 181, 24)
    grip(p, 18, 5); grip(p, 15, 5)
    return 1, 1, 0


def great_drop(p):
    """Its weight lands on her shoulder and pushes her down."""
    greatblade(p.back, 15, 13, 151, 25)
    grip(p, 14, 12); grip(p, 17, 13)
    return "dip", 0, 0


def axe_reach(p):
    axe_rest(p)
    grip(p, 12, 13); grip(p, -1, 4)
    return "dip", 0, 0


def axe_out(p):
    """Off her back and down in front of her."""
    axehead(p.back, 17, 9, -8)
    grip(p, 16, 8); grip(p, 13, 9)
    return 3, 2, 0


def spear_reach(p):
    spear_rest(p)
    grip(p, 13, 0); grip(p, 2, 12)
    return "dip", 0, 0


def bow_reach(p):
    bow_rest(p)
    grip(p, -1, 6); grip(p, 14, 12)
    return "dip", 0, 0


def bow_out(p):
    """Over her head and round to the front."""
    poses.bowat(p.back, 14, -5, 80)
    wield.quiver(p, -3, 4)
    grip(p, 13, -6); grip(p, 3, 11)
    return 0, 0, 0


def hammer_reach(p):
    """Both hands on the shaft, knees bent."""
    hammer_rest(p)
    grip(p, 13, 3); grip(p, 1, 13)
    return "dip", 0, 0


def hammer_lift(p):
    """All of her against it, until it comes off her back."""
    warhammer(p.back, 15, 4, 72, 5, 16)
    grip(p, 14, 3); grip(p, 14, 6)
    return "low", 0, 0


def hammer_wind(p):
    """Swung up and far back over her head, all of her leaning after it."""
    warhammer(p.back, 7, -2, 146, 5, 17)
    grip(p, 6, -3); grip(p, 9, -1)
    return "low", -2, 0


def hammer_thud(p):
    """Over and down: its head lands on the ground before her."""
    warhammer(p.back, 18, 8, -9)
    grip(p, 17, 7); grip(p, 14, 8)
    return "dip", 2, 0


def hammer_heave(p):
    """Up again, slowly."""
    warhammer(p.back, 17, 9, 48)
    grip(p, 16, 8); grip(p, 15, 11)
    return "low", 0, 0


def settled(kind):
    """Knees bent, in the stance of a battle."""
    def pose(p):
        wield.LOOKS[kind][0](p)
        for spots in (p.back, p.front, p.over):
            moved = {(x, y+1): key for (x, y), key in spots.items()}
            spots.clear()
            spots.update(moved)
        if kind != "Dual Blades":
            grip(p, 3, 12)
        return "dip", 0, 0
    return pose


def arc(*how, **more):
    return (Effect(A.trail(*how, **more), .18),)


SETTLE = {kind: settled(kind) for kind in RESTS}
DRAWS = {
    "Sword": (Step("prepare", sword_reach, .16), Step("swing", sword_out, .14, fx=arc((19, 14), (30, -5), -1, 6, (15, 7))),
              Step("recover", SETTLE["Sword"], .12)),
    "Dual Blades": (Step("prepare", twins_reach, .14), Step("swing", twins_out, .14, fx=arc((18, 13), (21, 1), -1, 3.5, (12, 7)) + arc((-3, 13), (-5, 1), 1, 3.5, (4, 7))),
                    Step("recover", SETTLE["Dual Blades"], .12)),
    "Greatsword": (Step("prepare", great_reach, .22), Step("raise", great_lift, .2), Step("raise", great_level, .14),
                   Step("recover", great_drop, .22), Step("recover", SETTLE["Greatsword"], .16)),
    "Axe": (Step("prepare", axe_reach, .2), Step("swing", axe_out, .18, fx=arc((-3, -5), (34, 14), 1, 7, (13, 8))),
            Step("recover", SETTLE["Axe"], .16)),
    "Spear": (Step("prepare", spear_reach, .16), Step("raise", poses.spear_over, .5, fx=(Effect(poses.rotor(.5+A.EARLY, 2, 0), .5),)),
              Step("recover", SETTLE["Spear"], .13)),
    "Bow": (Step("prepare", bow_reach, .15), Step("swing", bow_out, .15, fx=arc((-9, 8), (18, -11), 1, 4, (8, 4))),
            Step("recover", SETTLE["Bow"], .12)),
    "Hammer": (Step("prepare", hammer_reach, .24), Step("raise", hammer_lift, .24),
               Step("raise", hammer_wind, .34, fx=arc((20, -11), (-9, -11), -1, 6, (9, 4))),
               Step("swing", hammer_thud, .38, fx=(Effect(A.trail((-9, -11), (35, 13), 1, 12, (13, 6)), .2),
                                                   poses.late(poses.quaking(33, 1.5), .04, .26))),
               Step("raise", hammer_heave, .24), Step("recover", SETTLE["Hammer"], .2)),
}
SKIPPED = (axe_out, hammer_wind, hammer_thud, poses.spear_over)     # only on the way out: nothing slams or spins when she puts it away
STOWS = {kind: tuple(Step("prepare", s.pose, s.long*.8) for s in reversed(steps) if s.pose not in SKIPPED)
         for kind, steps in DRAWS.items()}
