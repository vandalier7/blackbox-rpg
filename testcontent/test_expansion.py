import json
import os
import tempfile
import unittest
from collections import deque
from itertools import combinations
from unittest.mock import patch

import testing as T
import saving
from testcontent import world as W, worldfit as F


class ExpansionTests(unittest.TestCase):
    def test_city_distances_and_settlements(self):
        graph = {n: set(r.exits.values()) for n, r in T.RULES.items()}
        graph.update({n: {a} for n, a in W.CITY_GATE_AREAS.items()})
        for a,b in combinations(W.CITY_GATE_AREAS, 2):
            queue, seen = deque([(a,0)]), {a}
            while queue:
                n,d = queue.popleft()
                if n == b:
                    self.assertIn(d-1, range(6,9), (a,b,d-1))
                    break
                for v in graph[n] - seen:
                    seen.add(v)
                    queue.append((v,d+1))
            else:
                self.fail((a,b))
        for seed in range(20):
            g = T.Game(seed=seed)
            F.generate_all(g.world)
            villages, lotuses, occupied = set(), set(), set()
            for n,a in g.world.areas.items():
                cells = F.cells_of(g.world,n)
                self.assertFalse(cells & occupied, (seed,n))
                occupied |= cells
                if any(a.patch(*c).kind == "village" for c in a.cells()):
                    villages.add(n)
                if any(a.patch(*c).lotus for c in a.cells()):
                    lotuses.add(n)
            for city, (_,_,_,tiles) in F.cities(g.world).items():
                self.assertFalse(set(tiles) & occupied, (seed, city))
                occupied |= set(tiles)
            self.assertEqual(villages, W.VILLAGE_AREAS)
            self.assertEqual(lotuses, W.LOTUS_AREAS)
            self.assertEqual(len(villages)*5, len(graph.keys()-W.CITY_GATE_AREAS.keys())*2)
            self.assertEqual(len(lotuses)*5, len(T.RULES))

    def test_legacy_layout_migrates_once_and_keeps_early_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, progress = os.path.join(tmp,"run.json"), os.path.join(tmp,"progress.json")
            with patch.object(saving,"DIR",tmp), patch.object(saving,"RUN",run), patch.object(saving,"PROGRESS",progress):
                g = T.Game(seed=5)
                F.generate_all(g.world)
                for n in W.PROTECTED_AREAS:
                    a = g.world.areas[n]
                    a.patch(*a.cells()[0]).explored = .36
                old = g.world.areas["Saltwind Coast"]
                old.patch(*old.cells()[0]).explored = .79
                g.go_to_patch(old.name,*old.cells()[0])
                g.copper = 1234
                saving.save(g)
                with open(run,encoding="utf-8") as fp: config=json.load(fp)
                config["world"].pop("layout_version")
                with open(run,"w",encoding="utf-8") as fp: json.dump(config,fp)
                early = {n:g.world.areas[n].progress() for n in W.PROTECTED_AREAS}
                g2 = saving.load()
                self.assertEqual(g2.copper,1234)
                self.assertEqual(g2.spot[0],old.name)
                self.assertTrue(g2.world.area.inside(*g2.spot[1:]))
                self.assertFalse(any(p.explored == .79 for row in g2.world.area.grid for p in row))
                self.assertEqual({n:g2.world.areas[n].progress() for n in W.PROTECTED_AREAS},early)
                g2.world.here.explored = .57
                saving.save(g2)
                g3 = saving.load()
                self.assertEqual(g3.world.here.explored,.57)
                self.assertEqual(g3.world.layout_version,W.LAYOUT_VERSION)

    def test_remote_city_gate_is_generated_for_quest_skip(self):
        g = T.Game(seed=8)
        g.go_to_city("Reedhollow")
        self.assertEqual(g.city,"Reedhollow")
        self.assertEqual(g.spot[0], W.CITY_GATE_AREAS["Reedhollow"])
        self.assertIn("Reedhollow",g.world.area.exits.values())
