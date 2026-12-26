"""City shop focus and selected label styling."""
import io
import unittest
from unittest.mock import Mock, patch
import city
import game
import tui


class CityFocusTests(unittest.TestCase):
    def test_return_from_multi_shop_retains_icon_selection(self):
        for size in ((80,24),(120,40),(166,42)):
            g=game.Game(seed=5)
            g.city_pos=(3,0)
            scr=tui.Screen(out=io.StringIO())
            scr.size=Mock(return_value=size)
            keys=iter(("enter","right","enter","left","enter","esc","esc"))
            visits=[]
            snapshots=[]
            def read():
                cells=scr._compose(*size)
                snapshots.append(cells)
                return next(keys)
            def visit(screen,game,key,**kwargs):
                visits.append(key)
            with patch.object(tui,"read_key",side_effect=read),patch.object(city,"shop_screen",side_effect=visit),\
                    patch.dict(city.LAYOUT,{(3,0):["weaponsmith","armorsmith"]}):
                city.run(scr,g)
            self.assertEqual(visits,["armorsmith","weaponsmith"])
            for snapshot,label in ((snapshots[2],"Armorsmith"),(snapshots[3],"Armorsmith"),
                                   (snapshots[4],"Weaponsmith"),(snapshots[5],"Weaponsmith")):
                selected=False
                for row in snapshot:
                    text="".join(c[0] for c in row)
                    if label in text:
                        x=text.index(label)
                        if all(c[1][:2]==("black","yellow") for c in row[x:x+len(label)]):
                            selected=True
                self.assertTrue(selected,(size,label))

    def test_single_shop_returns_to_map(self):
        g=game.Game(seed=5)
        g.city_pos=(5,0)
        scr=tui.Screen(out=io.StringIO())
        scr.size=Mock(return_value=(120,40))
        with patch.object(tui,"read_key",side_effect=["enter","esc"]),patch.object(city,"shop_screen") as visit:
            city.run(scr,g)
        self.assertEqual(visit.call_count,1)


if __name__=="__main__":
    unittest.main()
