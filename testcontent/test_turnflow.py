import io
import unittest
from unittest.mock import patch

import game
import combat
import tui
from testcontent import squads, turnflow


def fixture(size=(120, 40)):
    g = game.Game(seed=23)
    e = squads.make_pack(g, ["Grass Sprite", "Grass Sprite"], (1, 1))
    b = combat.Battle(g, e)
    b.say = lambda *args: None
    return g, b


class TurnFlow(unittest.TestCase):
    def test_stun_denies_both_boosted_actions_and_ticks_once(self):
        _, b = fixture()
        for actor, method in [(b.clest, "clest_act"), (b.enemy, "enemy_turn")]:
            b.order_of_turns = lambda: [actor]
            b.end_round = lambda: None
            picks = []
            start = b.clest.now("SP")
            if actor is b.clest:
                for cost in (3, 5):
                    pick = turnflow.Declaration(actor, combat.ATTACK)
                    pick.sp = cost
                    actor.change("SP", -cost)
                    picks.append(pick)
            b.statuses.add("Stunned", actor, 1)
            with patch.object(b, method) as act, patch.object(b, "end_turn", wraps=b.end_turn) as tick:
                turnflow.resolve(b, picks, bonus=actor)
                act.assert_not_called()
                tick.assert_called_once_with(actor)
            self.assertFalse(b.statuses.has(actor, "Stunned"))
            self.assertEqual(b.clest.now("SP"), start)

    def test_battle_cheats(self):
        for size, outcome in [((80, 24), "win"), ((120, 40), "run"), ((166, 42), "win")]:
            g, b = fixture()
            b.can_run = False
            scr = tui.Screen(out=io.StringIO())
            scr.size = lambda: size
            view = combat.BattleScreen(scr, game.GameScreen(scr, g), b)
            for ally in (b.clest, b.pine):
                ally.change("HP", -10)
            keys = iter(["f1", "esc", "f1", "down", "down", "enter",
                         "1", "f1"] + (["down"] if outcome == "run" else []) + ["enter"])
            def read():
                key = next(keys)
                if key == "esc":
                    frame = scr._compose(*size)
                    self.assertIn("Fill Every Bar", "".join(c[0] for row in frame for c in row))
                return key
            with patch.object(tui.menus, "read_key", read), patch.object(tui, "sfx"), patch.object(view, "say"):
                self.assertEqual(turnflow.run(view), outcome)
            for ally in (b.clest, b.pine):
                self.assertEqual(ally.now("HP"), ally.most("HP"))
            self.assertTrue(all(e.alive == (outcome == "run") for e in b.enemies))
            view.close()

    def test_the_fill_cheat_fills_every_bar_and_wakes_the_menu(self):
        for actor, stat, submenu in (("clest", "SP", False), ("pine", "MP", False), ("pine", "MP", True)):
            g, b = fixture()
            scr = tui.Screen(out=io.StringIO())
            view = combat.BattleScreen(scr, game.GameScreen(scr, g), b)
            for who, power in ((b.clest, "SP"), (b.pine, "MP")):
                who.change("HP", -10)
                who.change(power, -who.most(power))
            who = getattr(b, actor)
            if submenu:                      # (enough for one spell, so the list opens)
                b.pine.change("MP", min(turnflow.spell_cost(b, n) for n in b.pine.equipped_spells()))
            seen = []
            keys = iter((["1"] if submenu else []) + ["f1", "down", "down", "enter", "esc"])
            real = turnflow.DeclarationMenu

            def menu(*args, **kwargs):
                made = real(*args, **kwargs)
                seen.append((made.title, made.options[0].enabled))
                return made
            with patch.object(tui.menus, "read_key", lambda: next(keys)), patch.object(tui, "sfx"), \
                    patch.object(turnflow, "DeclarationMenu", menu):
                self.assertIsNone(turnflow.choose(view, who, []))
            for ally, power in ((b.clest, "SP"), (b.pine, "MP")):
                for bar in ("HP", power):
                    self.assertEqual(ally.now(bar), ally.most(bar))
            self.assertEqual(seen[0][1], submenu)
            self.assertTrue(seen[-1][1])
            self.assertEqual(len(seen), 3 if submenu else 2)
            view.close()

    def test_the_speed_cheat_gives_her_two_actions_every_round(self):
        g, b = fixture()
        for e in b.enemies:                  # (they would win the race every time)
            e.spd = b.clest.spd + 500
        scr = tui.Screen(out=io.StringIO())
        view = combat.BattleScreen(scr, game.GameScreen(scr, g), b)
        bonuses, cards = [], []

        def pick(view, actor, previous):
            if actor is b.pine:
                return turnflow.Declaration(actor, ("wait",))
            if not bonuses and len(previous) == 1:
                keys = iter(["down", "down", "down", "enter"])
                with patch.object(tui.menus, "read_key", lambda: next(keys)):
                    turnflow.battle_cheats(view)         # switched on in the middle of the first round
            return turnflow.Declaration(actor, combat.DEFEND)

        def resolve(b, picks, bonus, after):
            bonuses.append((bonus, sum(d.actor is b.clest for d in picks)))
            if len(bonuses) == 3:
                b.result = "win"
            else:
                b.extra = b.enemies[0]
        with patch.object(turnflow, "choose", pick), patch.object(turnflow, "resolve", resolve), \
                patch.object(tui, "sfx"), patch.object(view, "say"), \
                patch.object(b, "announce_extra", cards.append):
            turnflow.run(view)
        self.assertEqual(bonuses, [(b.clest, 2)]*3)
        self.assertEqual(cards, [b.clest]*2)
        self.assertTrue(g.speed_cheat)
        view.close()

    def test_two_clest_actions_are_adjacent_and_one_round_tick(self):
        g,b = fixture()
        seen = []
        b.order_of_turns = lambda: [b.pine, b.clest, *b.enemies]
        b.play_turn = lambda actor, choose=None: seen.append(actor)
        b.end_round = lambda: seen.append("tick")
        picks = [turnflow.Declaration(b.pine, ("wait",)),
                 turnflow.Declaration(b.clest, combat.DEFEND),
                 turnflow.Declaration(b.clest, combat.DEFEND)]
        turnflow.resolve(b,picks,b.clest)
        self.assertEqual(seen, [b.pine,b.clest,b.clest,*b.enemies,"tick"])

    def test_enemy_bonus_is_adjacent_and_no_pine_bonus(self):
        _,b = fixture()
        seen=[]
        b.order_of_turns=lambda:[b.enemies[0],b.pine,b.clest,b.enemies[1]]
        b.play_turn=lambda actor,choose=None:seen.append(actor)
        b.end_round=lambda:seen.append("tick")
        picks=[turnflow.Declaration(b.pine,("wait",)),turnflow.Declaration(b.clest,combat.DEFEND)]
        turnflow.resolve(b,picks,b.enemies[0])
        self.assertEqual(seen,[b.enemies[0],b.enemies[0],b.pine,b.clest,b.enemies[1],"tick"])

    def test_dead_target_misses_and_prepaid_sp_is_not_charged_twice(self):
        _,b=fixture()
        first,second=b.enemies
        first.stats["HP"][0]=0
        before=second.now("HP")
        start=b.clest.now("SP")
        logs=[]
        b.say=lambda msg,*args:logs.append(msg)
        d=turnflow.price(b,turnflow.Declaration(b.clest,combat.ATTACK,first))
        b.clest.change("SP",-d.sp)
        b.order_of_turns=lambda:[b.clest]
        b.end_round=lambda:None
        turnflow.resolve(b,[d])
        self.assertEqual(b.clest.now("SP"),start-d.sp)
        self.assertEqual(second.now("HP"),before)
        self.assertTrue(any("misses" in m for m in logs))

    def test_fastest_enemy_counter_does_not_depend_on_pack_size(self):
        _,b=fixture()
        a,c=b.enemies
        a.spd=c.spd=b.clest.spd+60
        b.advance_speed()
        self.assertEqual(b.enemy_speed_counter,60)
        a.stats["HP"][0]=0
        b.advance_speed()
        self.assertIs(b.extra,c)

    def test_regenerate_and_spotlight_at_all_sizes(self):
        self.assertEqual(combat.SPELLS["Regenerate"]["mp"],6)
        for size in ((80,24),(120,40),(166,42)):
            with self.subTest(size=size):
                g,b=fixture()
                scr=tui.Screen(out=io.StringIO())
                scr.size=lambda:size
                gs=game.GameScreen(scr,g)
                view=combat.BattleScreen(scr,gs,b)
                frames=[]
                old=scr.render
                def render():
                    frames.append(scr._compose(*size))
                with patch.object(view,"playout_wait"),patch.object(scr,"render",render),patch.object(tui,"sfx"):
                    turnflow.speed_notice(view,b.clest)
                    turnflow.speed_notice(view,b.enemies[0])
                self.assertTrue(frames)
                self.assertTrue(all(len(row)==size[0] for frame in frames for row in frame))
                view.close()

    def test_esc_refunds_declared_sp_before_next_pick(self):
        from types import SimpleNamespace
        _, b = fixture()
        start = b.clest.now("SP")
        b.extra = b.clest
        view = SimpleNamespace(b=b, say=lambda *a:None, draw=lambda:None,
                               check_result=lambda:None)
        calls=[]
        def choose(view, actor, picks):
            calls.append((actor,b.clest.now("SP")))
            if len(calls)==1:
                return turnflow.Declaration(b.pine,("wait",))
            if len(calls)==2:
                return turnflow.Declaration(b.clest,combat.ATTACK,b.target,sp=4)
            if len(calls)==3:
                return None
            if len(calls)==4:
                return turnflow.Declaration(b.clest,combat.DEFEND)
            return turnflow.Declaration(b.clest,combat.ATTACK,b.target,sp=3)
        def resolve(b,picks,bonus,after):
            self.assertEqual(b.clest.now("SP"),start-3)
            self.assertEqual([d.choice for d in picks],[("wait",),combat.DEFEND,combat.ATTACK])
            b.result="win"
        with patch.object(turnflow,"choose",choose),patch.object(turnflow,"resolve",resolve):
            self.assertEqual(turnflow.run(view),"win")
        self.assertEqual([sp for _,sp in calls],[start,start,start-4,start,start])

    def test_unavailable_lists_stay_closed(self):
        from . import ui
        for size in ((80, 24), (120, 40), (166, 42)):
            g, b = fixture()
            g.bag.items.clear()
            b.pine.spells = b.pine.spell_loadout = ["Ward"]
            b.pine.stats["MP"][0] = 0
            b.clest.active_skills.add("roar")
            b.clest.loadout = ["roar"]
            b.cooldowns["roar"] = 2
            scr = tui.Screen(out=io.StringIO())
            scr.size = lambda: size
            view = combat.BattleScreen(scr, game.GameScreen(scr, g), b)
            self.addCleanup(view.close)
            for actor, reason in ((b.pine, "Not enough MP"), (b.clest, "Ready in 2")):
                keys = iter(["1", "enter", "esc"])
                def read():
                    key = next(keys)
                    menu = ui._stack[-1]
                    if key != "1":
                        self.assertFalse(menu.selected.enabled)
                        self.assertIn(reason, menu.selected.desc)
                        frame = scr._compose(*size)
                        self.assertTrue(any(reason in "".join(c[0] for c in row) for row in frame))
                    if actor is b.pine:
                        self.assertFalse(menu.options[1].enabled)
                    return key
                with patch.object(tui.menus, "read_key", read), patch.object(tui, "sfx"):
                    self.assertIsNone(turnflow.choose(view, actor, []))

    def test_spell_shortcut_opens_selection_without_declaring(self):
        g,b=fixture()
        g.pine.spells=["Regenerate","Ward"]
        g.pine.spell_loadout = list(g.pine.spells)
        scr=tui.Screen(out=io.StringIO())
        scr.size=lambda:(120,40)
        gs=game.GameScreen(scr,g)
        view=combat.BattleScreen(scr,gs,b)
        keys=iter(["2","esc","esc"])
        with patch.object(tui.menus,"read_key",lambda:next(keys)),patch.object(tui,"sfx"):
            self.assertIsNone(turnflow.choose(view,b.pine,[]))
        self.assertEqual(b.pine.now("MP"),b.pine.most("MP"))
        view.close()

    def test_skill_shortcut_opens_numbered_menu_without_focusing_hud(self):
        g,b=fixture()
        b.clest.active_skills.update(["slam","roar"])
        b.clest.loadout=["slam","roar"]
        scr=tui.Screen(out=io.StringIO())
        scr.size=lambda:(120,40)
        gs=game.GameScreen(scr,g)
        view=combat.BattleScreen(scr,gs,b)
        keys=iter(["2","enter"])
        def confirm():
            key=next(keys)
            self.assertFalse(view.skills.focused)
            if key=="enter":
                from . import ui
                submenu=ui._stack[-1]
                self.assertEqual(submenu.index,1)
                self.assertEqual(submenu.options[1].label,"2 Roar")
            return key
        with patch.object(tui.menus,"read_key",confirm),patch.object(tui,"sfx"):
            pick=turnflow.choose(view,b.clest,[])
        self.assertEqual(pick.skill,"roar")
        self.assertEqual(b.clest.now("SP"),b.clest.most("SP"))
        view.close()

    def test_lotus_boundary_and_commission_unlock(self):
        for seed in range(1, 11):
            g=game.Game(seed=seed)
            a=g.world.area
            lx,ly=next((x,y) for x,y in a.cells() if a.patch(x,y).lotus)
            boundary=lx-1
            self.assertTrue(g.lotus_travel_allowed(g.pond))
            for x,y in a.cells():
                self.assertEqual(g.lotus_travel_allowed((a.name,x,y)), x<boundary)
            self.assertFalse(g.mods.apply("travel.allowed",True,{"to":(a.name,lx,ly)}))
            q=g.quests["honest_living"]
            q.state="active"; q.step=1
            self.assertFalse(g.lotus_travel_allowed((a.name,lx,ly)))
            q.step=2
            self.assertTrue(g.lotus_travel_allowed((a.name,lx,ly)))
            a.patch(lx,ly).seen=True
            self.assertFalse(g.lotus_approached())
            g.go_to_patch(a.name,lx,ly)
            self.assertTrue(g.lotus_approached())

    def test_main_cursor_memory_is_independent_for_each_actor(self):
        g,b=fixture()
        scr=tui.Screen(out=io.StringIO())
        scr.size=lambda:(120,40)
        view=combat.BattleScreen(scr,game.GameScreen(scr,g),b)
        keys=iter(["down","down","enter", "down","down","enter", "enter", "enter"])
        with patch.object(tui.menus,"read_key",lambda:next(keys)),patch.object(tui,"sfx"):
            self.assertEqual(turnflow.choose(view,b.pine,[]).choice,("wait",))
            self.assertEqual(turnflow.choose(view,b.clest,[]).choice,combat.DEFEND)
            self.assertEqual(turnflow.choose(view,b.pine,[]).choice,("wait",))
            self.assertEqual(turnflow.choose(view,b.clest,[]).choice,combat.DEFEND)
        self.assertEqual(view._command_memory,{"Pine":"Wait","Clest":"Defend"})
        view.close()

    def test_target_memories_are_separate_and_ignore_cancellation(self):
        g,b=fixture()
        scr=tui.Screen(out=io.StringIO())
        scr.size=lambda:(120,40)
        view=combat.BattleScreen(scr,game.GameScreen(scr,g),b)
        first,second=b.enemies
        keys=iter(["right","enter", "right","enter", "right","right","enter",
                   "left","esc", "enter", "enter", "enter"])
        with patch.object(tui.menus,"read_key",lambda:next(keys)),patch.object(tui,"sfx"):
            self.assertIs(view.pick_sprite("allies","Ward"),b.pine)
            self.assertIs(view.pick_sprite("enemies","Attack"),second)
            self.assertIs(view.pick_sprite("all","Mixed"),first)
            self.assertIsNone(view.pick_sprite("allies","Ward"))
            self.assertIs(view.pick_sprite("allies","Regenerate"),b.pine)
            self.assertIs(view.pick_sprite("enemies","Bash"),second)
            self.assertIs(view.pick_sprite("all","Mixed"),first)
            second.stats["HP"][0]=0
            self.assertIs(view.pick_sprite("enemies","Attack"),first)
        self.assertEqual(view._target_memory,{"allies":b.pine,"enemies":first,"all":first})
        view.close()

    def test_confirmed_pine_target_clears_focus_before_menu_returns(self):
        g,b=fixture()
        b.pine.spells=["Ward"]
        b.pine.spell_loadout = list(b.pine.spells)
        scr=tui.Screen(out=io.StringIO())
        scr.size=lambda:(120,40)
        view=combat.BattleScreen(scr,game.GameScreen(scr,g),b)
        frames=[]
        real_draw=view.draw
        def draw():
            real_draw()
            frames.append((getattr(view,"_choosing",None),getattr(view,"_selecting",None)))
        keys=iter(["1","enter","enter"])
        with patch.object(view,"draw",draw),patch.object(tui.menus,"read_key",lambda:next(keys)),patch.object(tui,"sfx"):
            pick=turnflow.choose(view,b.pine,[])
        self.assertEqual(pick.choice,("spell","Ward"))
        selected=next(i for i,(_,target) in enumerate(frames) if target is b.clest)
        self.assertTrue(all(actor is None for actor,target in frames[selected+1:] if target is None))
        self.assertEqual(frames[-1],(None,None))
        view.close()

    def test_confirmed_target_does_not_restore_declaration_menus(self):
        from testcontent import ui
        for keys, committed in ((["1","enter","enter"], True),
                                (["1","enter","esc","esc","esc"], False)):
            with self.subTest(committed=committed):
                g,b=fixture()
                b.pine.spells=["Ward"]
                b.pine.spell_loadout = list(b.pine.spells)
                scr=tui.Screen(out=io.StringIO())
                scr.size=lambda:(120,40)
                view=combat.BattleScreen(scr,game.GameScreen(scr,g),b)
                frames=[]
                real_render=scr.render
                def render(*a,**kw):
                    menus=tuple(m.title for m in ui._stack
                                if getattr(m,"view",None) is view and m.visible)
                    frames.append((getattr(view,"_selecting",None),menus))
                    return real_render(*a,**kw)
                inputs=iter(keys)
                try:
                    with patch.object(scr,"render",render),patch.object(tui.menus,"read_key",lambda:next(inputs)),patch.object(tui,"sfx"):
                        pick=turnflow.choose(view,b.pine,[])
                    self.assertEqual(pick is not None,committed)
                    i=next(i for i,(target,_) in enumerate(frames) if target is b.clest)
                    self.assertTrue(any(menus for _,menus in frames[:i]))
                    self.assertFalse(frames[i][1])
                    restored=[menus for target,menus in frames[i+1:] if target is None and menus]
                    if committed:
                        self.assertFalse(restored)
                    else:
                        self.assertTrue(any(any("Spell" in title for title in menus) for menus in restored))
                finally:
                    view.close()

    def test_number_seeks_spell_and_enter_confirms(self):
        _,b=fixture()
        g=b.game
        g.pine.spells=["Regenerate","Ward"]
        g.pine.spell_loadout = list(g.pine.spells)
        scr=tui.Screen(out=io.StringIO())
        scr.size=lambda:(120,40)
        gs=game.GameScreen(scr,g)
        view=combat.BattleScreen(scr,gs,b)
        keys=iter(["2","enter","enter"])
        with patch.object(tui.menus,"read_key",lambda:next(keys)),patch.object(tui,"sfx"):
            pick=turnflow.choose(view,b.pine,[])
        self.assertEqual(pick.choice,("spell","Ward"))
        self.assertEqual(b.pine.now("MP"),b.pine.most("MP"))
        view.close()

if __name__=="__main__":
    unittest.main()
