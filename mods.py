"""
mods.py - a modifier registry so skills, specs, gear, time of day etc. can
change any computed number without touching the formula that makes it.

Every formula passes its result through apply() under a key:

    gain = mods.apply("explore.coverage", 0.35, ctx)

and anything can hook into that key:

    mods.add("explore.coverage", add=0.05, source="skill:keen_eye")
    mods.add("explore.time", mul=0.8, source="spec:pathfinder")
    mods.add("encounter.chance", fn=lambda v, ctx: v * 1.5
             if ctx.get("night") else v, source="world:night")
    mods.remove_source("skill:keen_eye")      # skill unequipped

Order for one key: every `add` is summed onto the value, then every `mul`
multiplies it, then every `fn(value, ctx)` runs in the order added.
Values don't have to be numbers: an fn-only key can carry anything
(e.g. "combat.drops" passes a dict of item -> amount).
"""


class Modifier:
    def __init__(self, key, add=0.0, mul=1.0, fn=None, source=None):
        self.key = key
        self.add = add
        self.mul = mul
        self.fn = fn
        self.source = source


class Mods:
    def __init__(self):
        self.mods = []

    def add(self, key, add=0.0, mul=1.0, fn=None, source=None):
        m = Modifier(key, add, mul, fn, source)
        self.mods.append(m)
        return m

    def remove(self, modifier):
        if modifier in self.mods:
            self.mods.remove(modifier)

    def remove_source(self, source):
        self.mods = [m for m in self.mods if m.source != source]

    def apply(self, key, value, ctx=None):
        ctx = ctx or {}
        mine = [m for m in self.mods if m.key == key]
        adds = [m.add for m in mine if m.add]
        if adds:
            value += sum(adds)
        for m in mine:
            if m.mul != 1.0:
                value *= m.mul
        for m in mine:
            if m.fn:
                value = m.fn(value, ctx)
        return value

    def listing(self, key=None):
        """For debugging/status screens: [(key, source, add, mul)]."""
        return [(m.key, m.source, m.add, m.mul) for m in self.mods
                if key is None or m.key == key]
