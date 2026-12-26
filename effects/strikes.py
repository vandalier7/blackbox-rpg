"""What an attack does to the sprite it hits: the light it throws while it
flies in, and the mark it leaves. One look per attack style."""

import math
from .body import Body, NIGHT, mix, smooth

GLOW = 5                         # how far a strike lights up the sprite


class Mark:
    def __init__(self, view, attacker, target, style, palette):
        self.view, self.style, self.palette = view, style, palette
        self.body = Body(view, target) if view._cells(target) else None
        self.scar = set()                        # where the blade went, on the body's grid
        self.near = 0.
        self.way = 1 if view._centre(attacker)[0] <= view._centre(target)[0] else -1

    def approach(self, skin, pixels, strength=1.):
        """The strike lights the side it is on; the rest falls into shadow."""
        body = self.body
        if body is None:
            return
        spots = {(x-body.x, y-body.y) for x, y in pixels}
        if self.style in ("Slash", "Long Blades", "Constriction"):
            self.scar |= {(x-body.x, y-body.y) for (x, y), role in pixels.items()
                          if role in ("highlight", "body")}
        away = body.away(spots, GLOW)
        self.near = max(0., min(1., self.near+(.2 if away else -.2)))
        if self.near:
            for spot in body.pixels:
                step = away.get(spot, GLOW+1)
                body.mix(spot, NIGHT, .5*self.near*strength*step/(GLOW+1))
                body.mix(spot, self.palette["body"], .6*strength*(1-step/(GLOW+1)))
        body.show(skin)

    def hit(self, skin, layer, t, contact, crit, dx=0):
        """One frame of the mark. t runs 0..1; dx is the recoil."""
        body = self.body
        if body is None:
            return
        body.layer = layer
        spot = (contact[0]-body.x, contact[1]-body.y) if contact else (
            round(body.middle), round((body.top+body.bottom)/2))
        fade = 1-smooth((t-.45)/.55)
        body.x += dx                             # the sprite is knocked aside
        MARKS[self.style](self, body, t, fade, spot, crit)
        if t < .25:                              # the flash, hottest where it landed
            heat = 1-t/.25
            size = .8 if crit else .55
            for x, y in body.pixels:
                far = math.hypot(x-spot[0], y-spot[1])/max(body.wide, body.tall)
                body.mix((x, y), NIGHT, .6*heat*min(1, far/size))
                body.mix((x, y), self.palette["highlight"], heat*max(0, 1-(far/size)**1.5))
        body.show(skin)
        body.x -= dx

    # ---- one per kind of attack
    def cut(self, body, t, fade, spot, crit):
        """The line of the blade stays open and glowing."""
        scar = self.scar
        if self.style == "Constriction":         # only where the coils were tight
            scar = {(x, y) for x, y in scar if (x, y) in body.pixels
                    and any(abs(y-body.top-body.tall*high) < 1.6 for high in (.46, .78))}
        if crit:                                 # crossed by a second one
            scar = scar | {(round(2*spot[0]-x), y) for x, y in scar}
        away = body.away(scar, 7)
        close = .5+2.5*smooth(t)                 # it narrows as it closes
        for p in body.pixels:
            step = away.get(p, 8)
            body.mix(p, NIGHT, .7*fade*min(1, step/6))
            body.mix(p, self.palette["body"], .85*fade*max(0, 1-step/3.5))
        shut = body.away(set(body.pixels)-scar, 6)
        beyond = 3 if self.style == "Long Blades" else 0
        for x, y in scar:
            if (x, y) in body.pixels:
                if shut.get((x, y), 7) >= min(close, 2)-.5 or t < .4:
                    body.mix((x, y), self.palette["highlight" if t < .45 else "body"], fade)
                    if t < .55:
                        body.paint(x, y, self.palette["highlight" if t < .3 else "body"])
            elif beyond and t < .4 and -beyond <= x-body.left <= body.wide+beyond \
                    and body.top-beyond <= y <= body.bottom+beyond:
                body.paint(x, y, self.palette["trail"])      # light leaks out of both ends

    def smash(self, body, t, fade, spot, crit):
        """A shock wave runs from the dent and leaves cracks behind it."""
        reach = math.hypot(body.wide, body.tall)*1.05
        front = reach*smooth(t/.7)
        cracks = 7 if crit else 5
        for x, y in body.pixels:
            far, angle = math.hypot(x-spot[0], y-spot[1]), math.atan2(y-spot[1], x-spot[0])
            if far < front:
                body.mix((x, y), NIGHT, .55*fade)
                turn = (angle/math.tau*cracks*2+.16*math.sin(far*1.3)+.25) % 1
                if abs(turn-.5)*math.tau*far/(cracks*2) < .55 and far < reach*.62:
                    body.mix((x, y), self.palette["highlight" if t < .45 else "body"], fade)
            if abs(far-front) < 2.2:
                body.mix((x, y), self.palette["highlight"], .85*fade*(1-abs(far-front)/2.2))
        if t < .7:                               # the same wave in the air around it
            tone = self.palette["body" if t < .35 else "trail"]
            for i in range(round(front*8)):
                a = i*math.tau/max(1, round(front*8))
                x, y = round(spot[0]+math.cos(a)*front), round(spot[1]+math.sin(a)*front)
                if (x, y) not in body.pixels and y <= body.bottom+1 and \
                        body.left-5 <= x <= body.right+5 and y >= body.top-5:
                    body.paint(x, y, tone)

    def stab(self, body, t, fade, spot, crit):
        """Straight through: a bright channel, and a spike out of the far side."""
        vx, vy = (self.way, 0) if self.style == "Projectile" else (self.way*.707, .707)
        reach = max(body.wide, body.tall)
        front = reach*smooth(t/.35)
        wide = .6 if crit else .42
        end = 0
        for x, y in body.pixels:
            dx, dy = x-spot[0], y-spot[1]
            along, across = dx*vx+dy*vy, abs(dx*vy-dy*vx)
            if across < 1:
                end = max(end, along)
            body.mix((x, y), NIGHT, .68*fade*min(1, across/5))
            if 0 <= along < front and across < 1+along*wide:
                body.mix((x, y), self.palette["body"], .8*fade*(1-.5*across/(1+along*wide)))
            if across < 1.3 and abs(along) < front:
                body.mix((x, y), self.palette["highlight"], .95*fade*(1-t*.5))
        length = reach*(.75 if crit else .5)*math.sin(math.pi*min(1, t*1.25)**.6)
        spike = {}
        for i in range(round(length*2)):
            along = end+i/2
            half = (3 if crit else 2)*(1-i/2/max(1, length))
            for k in range(-round(half*2), round(half*2)+1):
                p = round(spot[0]+vx*along-vy*k/2), round(spot[1]+vy*along+vx*k/2)
                if p not in body.pixels and (abs(k)/2 < .6 or p not in spike):
                    spike[p] = "highlight" if abs(k)/2 < .6 and i < length else "body"
        for p, role in spike.items():
            body.paint(*p, self.palette[role])

    def burst(self, body, t, fade, spot, crit):
        """The orb breaks and its light washes over the sprite, edges last."""
        reach = math.hypot(body.wide, body.tall)*.62
        front = reach*1.3*smooth(t/.55)
        for x, y in body.pixels:
            far = math.hypot(x-spot[0], y-spot[1])
            if far > front:
                body.mix((x, y), NIGHT, .6*fade)
                continue
            body.mix((x, y), self.palette["trail"], .72*fade)
            wave = math.sin(far*1.1-t*13)
            if wave > .35:
                body.mix((x, y), self.palette["body"], .8*fade*wave)
            if front-far < 2:
                body.mix((x, y), self.palette["highlight"], .9*fade)
        body.layer.opacity = fade
        rim = {(x+dx, y+dy) for x, y in body.outline
               for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}-set(body.pixels)
        if crit:
            rim |= {(x+dx, y+dy) for x, y in rim
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}-set(body.pixels)
        for x, y in rim:
            far = math.hypot(x-spot[0], y-spot[1])
            if far < front:
                body.paint(x, y, self.palette["highlight" if front-far < 3 else "body"])


MARKS = {"Slash": Mark.cut, "Long Blades": Mark.cut, "Constriction": Mark.cut,
         "Bludgeon": Mark.smash, "Projectile": Mark.stab, "Pierce": Mark.stab,
         "Parabolic": Mark.burst}
