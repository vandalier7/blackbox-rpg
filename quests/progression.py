"""Story gates and commission actions shared by Game and the quest catalogue."""
import story
import worldmap


class QuestProgression:
    def persistent_enemy_statuses(self, enemy):
        from . import mire
        if enemy.name == mire.BOSS and mire.trapped(self):
            return mire.persistent_statuses(self)
        return {}

    def humans_unlocked(self):
        """Random human encounters start once the story's first human
        fight is done (quest "strangers")."""
        log = getattr(self, "quests", None)
        q = log.quests.get(story.HUMANS_QUEST) if log else None
        return q is not None and (q.state == "done" or (
            q.state == "active" and q.step > story.HUMANS_QUEST_STEP))

    def lotus_seen(self):
        area = self.world.get("Lush Expanse")
        return any(area.patch(*c).lotus and area.patch(*c).seen for c in area.cells())

    def lotus_claimed(self):
        area = self.world.get("Lush Expanse")
        return any(area.patch(*c).lotus and area.patch(*c).lotus_claimed for c in area.cells())

    def at_wild_lotus(self):
        return not self.city and self.world.here.lotus and self.world.here.seen

    def lotus_approach_locked(self):
        """The commission unlocks the eastern part of the tutorial area."""
        q = self.quests["honest_living"]
        return q.state != "done" and not (q.state == "active" and q.step >= 2)

    def lotus_approached(self):
        """Seeing a Lotus earlier is not enough to complete the approach."""
        if self.city or self.world.area.name != "Lush Expanse":
            return False
        a, x, y = self.world.area, self.world.x, self.world.y
        return any(a.patch(lx, ly).lotus and a.patch(lx, ly).seen and
                   max(abs(lx-x), abs(ly-y)) <= 1 for lx, ly in a.cells())

    def lotus_travel_allowed(self, to):
        """Block the Lotus's entire city-facing column (x = Lotus x - 1)
        and the land beyond until the commission. The city and pond must
        remain accessible. A legacy save inside may move toward the safe side.
        """
        if (not self.lotus_approach_locked() or self.world.area.name != "Lush Expanse"
                or not isinstance(to, (tuple, list)) or len(to) != 3
                or to[0] != "Lush Expanse"):
            return True
        a = self.world.area
        loti = [x for x, y in a.cells() if a.patch(x, y).lotus]
        if not loti:
            return True
        cutoff = min(loti) - 1
        # Do not seal an older or exceptional map's mandatory tutorial route.
        protected = [(x, y) for (x, y, _), dest in a.exits.items() if dest == "The City"]
        pond = getattr(self, "pond", None)
        if pond and pond[0] == a.name:
            protected.append(tuple(pond[1:]))
        if any(x >= cutoff for x, y in protected):
            return True
        target = (to[1], to[2])
        if target[0] < cutoff:
            return True
        here = (self.world.x, self.world.y)
        if here[0] < cutoff:
            return False
        # A saved position on the locked side can retreat even if terrain
        # holes mean its shortest route briefly moves sideways or east.
        from collections import deque
        dist = {(x, y): 0 for x, y in a.cells() if x < cutoff}
        queue = deque(dist)
        while queue:
            x, y = queue.popleft()
            for dx, dy in worldmap.SIDES.values():
                nxt = (x+dx, y+dy)
                if a.inside(*nxt) and nxt not in dist:
                    dist[nxt] = dist[x, y]+1
                    queue.append(nxt)
        return dist.get(target, float("inf")) < dist.get(here, float("inf"))

    def wild_lotus_allowed(self):
        silver = self.quests["silver_debt"]
        honest = self.quests["honest_living"]
        return silver.state != "active" and not self.lotus_approach_locked() and not (
            honest.state == "active" and honest.step <= 5 and self.world.area.name != "Lush Expanse")

    def claim_lotus(self):
        if not self.at_wild_lotus() or not self.wild_lotus_allowed() or self.world.here.lotus_inhabitant:
            return False
        self.world.here.lotus_claimed = True
        # The dialogue identifies Rock Sprites, allowing deliberate hunts immediately.
        self.met.add("Rock Sprite")
        for c in self.world.area.cells():
            patch = self.world.area.patch(*c)
            if "Rock Sprite" in patch.enemies:
                patch.known_enemies.add("Rock Sprite")
        return True

    def star_discovered(self):
        return any(p.star_known for a in self.world.areas.values() for row in a.grid for p in row if p.star == "Flower Overgrowth")

    def star_defeated(self):
        return any(p.star_dead for a in self.world.areas.values() for row in a.grid for p in row if p.star == "Flower Overgrowth")

    def rock_hunt_active(self):
        q = self.quests["honest_living"]
        return q.state == "active" and q.step == 4

    def can_hunt_star(self, patch):
        return patch.star and patch.star_known and not patch.star_dead and (
            patch.star != "Flower Overgrowth" or "Ward" in self.pine.spells)

    def accept_commission(self):
        q = self.quests["honest_living"]
        if self.city == "The City" and q.state == "active" and q.step == 1:
            self.honest_accepted = True
            return True
        return False

    def deliver_vine(self):
        q = self.quests["honest_living"]
        if self.city == "The City" and q.state == "active" and q.step == 8 and not self.honest_paid and self.bag.take("Ley Vine"):
            self.copper += story.HONEST_PAY
            self.honest_paid = True
            return True
        return False
