"""Opposing ratings, starter armor, shops, and old-save compatibility."""
import io
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

import armor
import attributes
import city
import combat
import game
import saving
import tui
import weapons


class ArmorTests(unittest.TestCase):
    def setUp(self):
        self.g = game.Game(seed=5)
        self.c = self.g.clest
        self.e = combat.make_enemy("Flower Sprite", self.g.rng)
        self.b = combat.Battle(self.g, self.e)

    def test_ratings_are_opposing_and_speed_independent(self):
        self.assertEqual(self.c.accuracy_rating, 100)
        self.assertEqual(self.c.evasion, 10)
        self.assertAlmostEqual(self.b.hit_chance(self.c, self.e), .88)
        self.assertAlmostEqual(self.b.hit_chance(self.e, self.c), 100/110)
        self.e.spd = 999
        self.assertAlmostEqual(self.b.hit_chance(self.e, self.c), 100/110)
        self.c.attrs["DEX"] = 20
        self.assertEqual(self.c.evasion, 10)
        self.assertEqual(self.c.accuracy_rating, 100)
        self.assertAlmostEqual(weapons.hit_probability(100, 50), 2/3)
        self.assertEqual(weapons.hit_probability(100, 0), 1)
        self.assertEqual(weapons.hit_probability(0, 0), 0)

    def test_armor_totals_and_unstackable(self):
        self.assertEqual(len(armor.ARMOR), 11)
        for kind, expected in (
            ("Leather", (3.5, 7, 90, 18)),
            ("Chain", (4.5, 11.5, 82, 11)),
            ("Metal", (7, 9, 70, 10)),
        ):
            self.g.equipment["Clest"] = {a.slot: n for n,a in armor.ARMOR.items()
                                         if a.kind == kind}
            for actual,want in zip((self.c.defense,self.c.resistance,self.c.spd,self.c.evasion),expected):
                self.assertAlmostEqual(actual,want)
        for name,piece in armor.ARMOR.items():
            self.assertEqual(game.EQUIP[name],piece.slot)
            self.assertEqual(self.g.bag.stack_limit(name),1)
            self.assertEqual(game.ITEMS[name][1],"Common")
        self.g.equipment["Clest"] = {"Headgear":"Leather Cap", "Chestplate":"Iron Breastplate",
                                    "Leg Plates":"Chain Leggings", "Boots":"Leather Boots"}
        self.assertAlmostEqual(self.c.defense,5.3)
        self.assertAlmostEqual(self.c.evasion,15)

    def test_shop_purchase_and_full_bag(self):
        g=self.g
        g.copper=300
        g.bag.capacity=8   # full-bag rule, at the old size
        scr=tui.Screen(out=io.StringIO())
        scr.size=Mock(return_value=(120,40))
        bought=[]
        def buy(menu):
            self.assertEqual(sum(len(t.options) for t in menu.tabs),11)
            cap=next(o for t in menu.tabs for o in t.options if o.name=="Leather Cap")
            self.assertIn("EVA +2",cap.details)
            cap.fn()
            bought.append(cap.name)
            g.bag.add("Wood",60)
            cap.fn()
        with patch.object(tui.TabbedMenu,"run",buy),patch.object(tui,"toast"):
            city.shop_screen(scr,g,"armorsmith")
        self.assertEqual(g.copper,270)
        self.assertEqual(g.bag.count(bought[0]),1)
        self.assertEqual(g.bag.used_slots,8)

    def test_shop_item_previews_use_native_cells(self):
        for size in ((80,24),(120,40),(166,42)):
            scr=tui.Screen(out=io.StringIO())
            scr.size=Mock(return_value=size)
            keys=iter(("down","down","right","esc"))
            names=iter(("Leather Cap","Chain Coif","Iron Helm","Leather Vest"))
            def read():
                name=next(names)
                panel=next(p for p in scr.layers if getattr(p,"title",None)=="Info")
                expected=game.GameScreen._item_cells(name)
                self.assertEqual((len(expected[0]),len(expected)),(16,8))
                composed=scr._compose(*size)
                x=panel.x+1+(panel.iw-16)//2
                y=panel.y+1
                for r,row in enumerate(expected):
                    for c,cell in enumerate(row):
                        if cell is not None:
                            self.assertEqual(composed[y+r][x+c][0],cell[0])
                            self.assertEqual(composed[y+r][x+c][1][0],cell[1][0])
                contents=["".join(c[0] for c in row[panel.x+1:panel.x+1+panel.iw])
                          for row in composed[y:y+panel.ih]]
                self.assertTrue(any(line.strip()==name for line in contents[8:10]), contents)
                for stat in ("DEF","RES","SPD","EVA","Price"):
                    self.assertTrue(any(line.strip().startswith(stat) for line in contents), contents)
                return next(keys)
            with patch("tui.menus.read_key",side_effect=read):
                city.shop_screen(scr,self.g,"armorsmith")

    def test_shop_currency_and_live_stats(self):
        import lotus
        self.assertEqual(lotus.money(300), "3 silver")
        self.assertEqual(lotus.money(10123), "1 gold 1 silver 23 copper")
        self.assertEqual(lotus.money(10123, compact=True), "1g 1s 23c")
        self.c.attrs["DEX"] = 25
        self.assertIn("ATK 37.2", city._stats_line("Dual Blades", self.c))
        scr=tui.Screen(out=io.StringIO())
        scr.size=Mock(return_value=(80,24))
        self.g.main_quest_info=lambda: ("Main Quest", "A Bet in the Lush Expanse\nReveal the pond and search for pearls.")
        def read():
            panel=next(p for p in scr.layers if p.title=="Info")
            rows=["".join(c[0] for c in row[panel.x+1:panel.x+panel.w-1])
                  for row in scr._compose(80,24)[panel.y+1:panel.y+panel.h-1]]
            for label in ("DEF","RES","SPD","EVA","Price"):
                self.assertTrue(any(row.startswith(label) for row in rows), rows)
            self.assertTrue(any("Main Quest" in row for row in rows), rows)
            return "esc"
        with patch("tui.menus.read_key",side_effect=read):
            city.shop_screen(scr,self.g,"armorsmith")

    def test_retired_chain_boots_refund_legacy_saves(self):
        self.assertNotIn("Chain Boots",game.ITEMS)
        self.assertNotIn("Chain Boots",game.EQUIP)
        self.assertNotIn("Chain Boots",armor.ARMOR)
        self.assertEqual([name for name,_,_ in city.STOCK["armorsmith"]["Boots"]],
                         ["Leather Boots","Iron Sabatons"])
        self.g.bag.items["Chain Boots"]=2
        self.g.bag.ever.add("Chain Boots")
        self.g.equipment["Clest"]["Boots"]="Chain Boots"
        copper=self.g.copper
        with tempfile.TemporaryDirectory() as d, patch.multiple(saving,DIR=d,RUN=d+"/run.json",PROGRESS=d+"/progress.json"):
            saving.save(self.g)
            loaded=saving.load()
            self.assertNotIn("Chain Boots",loaded.bag.items)
            self.assertNotIn("Chain Boots",loaded.bag.ever)
            self.assertNotIn("Boots",loaded.equipment["Clest"])
            self.assertEqual(loaded.copper,copper+105)
            saving.save(loaded)
            self.assertEqual(saving.load().copper,copper+105)

    def test_legacy_evasion_migrates_and_gear_persists(self):
        self.g.equipment["Clest"]["Boots"]="Leather Boots"
        with tempfile.TemporaryDirectory() as d, patch.multiple(saving,DIR=d,RUN=d+"/run.json",PROGRESS=d+"/progress.json"):
            saving.save(self.g)
            with open(saving.PROGRESS,encoding="utf-8") as f:
                data=json.load(f)
            for key in ("clest", "pine"):
                data[key].pop("_speed_version")
            data["clest"]["speed_threshold"] = 8
            data["pine"]["spd"] = 8
            data["clest"]["evasion"]=0
            data["pine"].pop("accuracy_rating",None)
            with open(saving.PROGRESS,"w",encoding="utf-8") as f:
                json.dump(data,f)
            loaded=saving.load()
            self.assertEqual(loaded.clest.evasion,13)
            self.assertEqual(loaded.pine.accuracy_rating,90)
            self.assertEqual((loaded.clest.speed_threshold, loaded.pine.spd), (80, 80))
            saving.save(loaded)
            again = saving.load()
            self.assertEqual((again.clest.speed_threshold, again.pine.spd), (80, 80))

    def test_all_starter_armor_icons_resolve(self):
        import pixelart
        from pathlib import Path
        scr=tui.Screen(out=io.StringIO())
        scr.size=Mock(return_value=(120,40))
        gs=game.GameScreen(scr,self.g)
        suffix={"Headgear":"Headgear","Chestplate":"Chestplate",
                "Leg Plates":"Legging","Boots":"Boots"}
        for name, item in armor.ARMOR.items():
            path=Path(game.__file__).parent/"images"/"items"/(
                f"generic{item.kind}{suffix[item.slot]}.png")
            image=pixelart.load_animation(str(path)).frames[0]
            self.assertEqual((image.width,image.height),(16,16))
            self.assertTrue(any(px[3]==0 for row in image.pixels for px in row))
            cells=gs._item_cells(name)
            self.assertIsNotNone(cells,name)
            self.assertEqual((len(cells[0]),len(cells)),(16,8))

    def test_material_colors_and_item_rarity(self):
        for size in ((80,24),(120,40),(166,42)):
            scr=tui.Screen(out=io.StringIO())
            scr.size=Mock(return_value=size)
            panel=tui.Panel(scr,2,2,42,8)
            panel.write(0,"Leather / Chain / Metal")
            panel.write(1,"Iron Helm")
            panel.write(2,"Leather Cap")
            panel.write(3,"Chain Coif")
            def colors_at(label, time):
                with patch("tui.core.time.monotonic",return_value=time):
                    composed=scr._compose(*size)
                for row in composed:
                    chars="".join(c[0] for c in row)
                    if label in chars:
                        at=chars.index(label)
                        return [c[1][0] for c in row[at:at+len(label)]]
                self.fail(f"{label} was not rendered")
            self.assertEqual(set(colors_at("Leather",0)),{"#c69a6a"})
            chain=colors_at("Chain",0)
            self.assertEqual(chain[:4],["#bcbcbc","#858585"]*2)
            first=colors_at("Metal",0)
            second=colors_at("Metal",0.7)
            self.assertNotEqual(first,second)
            self.assertEqual(first[0],"#ffffff")
            self.assertEqual(second[0],"#a5a5a5")
            # All current armor is Common, so use its normal rarity color
            # throughout the item name, not the material's text effect.
            for name in ("Iron Helm","Leather Cap","Chain Coif"):
                self.assertEqual(set(colors_at(name,0)),{None})
            self.assertTrue(panel._pulse_cells)
            with patch("tui.core.time.monotonic",return_value=1.0),patch.object(scr,"render") as render:
                scr.tick()
                render.assert_called_once()
            panel.close()

    def test_rating_previews_composed(self):
        for size in ((80,24),(120,40),(166,42)):
            scr=tui.Screen(out=io.StringIO());scr.size=Mock(return_value=size)
            gs=game.GameScreen(scr,self.g)
            def read():
                lines=["".join(cell[0] for cell in row) for row in scr._compose(*size)]
                self.assertTrue(any("ACC" in line and "105" in line for line in lines))
                self.assertTrue(any("EVA" in line and "10" in line for line in lines))
                return "esc"
            with patch("tui.menus.read_key",side_effect=read):
                attributes.spend_screen(scr,self.g)
            with patch.object(tui,"read_key",side_effect=read):
                gs.member_window(self.c,"yellow")


if __name__=="__main__":
    unittest.main()
