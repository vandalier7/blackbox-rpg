"""Arrow Rain. A single upward shot, followed by independent live-time drops."""
import math

import pygame

from . import attacks, poses, wield

INTERVAL = .5
# Degrees to either side of vertical, in firing order.
ANGLES = (9, -6, 12, -10)
FLIGHT = attacks.FAST / attacks.SPEED


def brace(p):
    poses.lowbow(p, 0, -12, 19, 11)
    return "dip", 0, 0


def raise_bow(p):
    poses.lowbow(p, 0, 76, 17, -2)
    return 1, 0, 0


def aim(p):
    # Flex both tips down around the raised fist. Keep the draw hand
    # just clear of her cheek and the shaft on the line of the launch.
    wield.quiver(p, -5, 6)
    bow = p.front
    attacks.bowstring(bow, (9, 1), (13, 7), (20, 4))
    for x, y in ((9,1), (10,0), (10,-1), (11,-2), (12,-2), (13,-3),
                 (14,-3), (15,-3), (16,-3), (17,-3), (18,-2), (19,-1),
                 (19,0), (20,1), (20,2), (20,3), (20,4)):
        bow[x,y] = "h"
    for pos in ((11,-1), (12,-1), (13,-2), (14,-2), (17,-2), (18,-1), (18,0), (19,1)):
        bow[pos] = "k"
    bow[12,-2] = bow[19,0] = "g"
    for j in range(17):
        bow[13+round(j*.3), 7-j] = "l" if j > 13 else "h"
    wield.rows(bow, 17, -10, ".l.", "lll")
    wield.grip(p, 15, -3)
    wield.grip(p, 12, 7)
    return "low", 0, 0


def release(p):
    wield.quiver(p, -5, 5)
    poses.bowat(p.front, 16, -4, 76)
    wield.grip(p, 16, -4)
    wield.grip(p, 8, 13)
    return 0, 0, 0


def launch(o, x, y, t, target):
    n = min(3, int(t/.04))
    for j in range((0, 4, 14, 24)[n], (12, 24, 34, 34)[n]):
        width = 3 if n < 2 and j > 3 else 1
        i = x+16+round(.3*j)
        o.fill(attacks.BLUE, (i-width//2, y-4-j, width, 1))
        o.set_at((i, y-4-j), attacks.WHITE)


POSES = (brace, raise_bow, aim, release)


def steps(skill, normal, tilt):
    sweep = attacks.trail((28, 13), (19, -11), -1, 4, (9, 9), .04, .09, .04)
    return (attacks.Step("prepare", brace, .10),
            attacks.Step("prepare", raise_bow, .10, fx=(attacks.Effect(sweep, .15),)),
            attacks.Step("prepare", aim, .24, fx=(attacks.Effect(poses.glint(18, -9), .26),)),
            attacks.Step("hit", release, .16, fx=(attacks.Effect(launch, .16),)))


def picture(up, n, px, left):
    return attacks.scaled("cast", POSES[n], "Bow", px, left)


class Rain:
    def __init__(self, now, flight):
        self.start = now
        self.flight = flight
        self.index = 0
        self.target = self.position = None

    def pick(self, candidates, now, rng):
        if not candidates:
            return None
        marked = max(candidates, key=lambda m: m.marked_until)
        if marked.marked_until > now:
            return marked
        if self.target in candidates:
            return self.target
        return rng.choice(candidates)

    def draw(self, d, x0, y0, px, now):
        if self.position is None:
            return
        x, y, angle, due = self.position
        age = (now-due)*attacks.SPEED+attacks.FAST
        if not 0 <= age < attacks.FAST+attacks.STUCK:
            return
        # Use the actual Deadeye arrow, including its short embedded shaft.
        dx = round(144*math.tan(math.radians(angle)))
        layer = pygame.Surface((112, 212), pygame.SRCALPHA)
        self.flight(layer, 44-dx, 0, age, (12+dx, 160))
        box = layer.get_bounding_rect()
        if box.width:
            d.blit(pygame.transform.scale_by(layer.subsurface(box), px),
                   (x0+round((x+box.x-56)*px), y0+round((y+box.y-167)*px)))
