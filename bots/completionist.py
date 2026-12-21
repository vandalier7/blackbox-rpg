"""Completionist QA player: real progression, no grants, skips or teleports.

The controller reads the game's state to plan actions; gameplay is executed
through actual GameScreen actions, combat turns, shop callbacks and item APIs.
It is not a human-input fuzzer, and bounded runs report unreached targets.
"""
import argparse, collections, contextlib, inspect, json, os, random, sys, tempfile, time, traceback
from pathlib import Path
from unittest.mock import patch
from qa_runner import (G, combat, city, lotus, saving, rules, tui, humans, F, I, SQ, SV, S,
                       CATALOG, QA, Blocked, require, headless, mute)
import story, worldmap, skillweb, weapons
from testcontent import world as W

ROOT=Path(__file__).resolve().parents[1]
SIDES=worldmap.SIDES

class Limit(Exception): pass

class Completionist(QA):
    def __init__(self,args,seed):
        super().__init__(args); self.seed=seed; self.g=G.Game(seed=seed,weapon=args.weapon)
        self.gs=G.GameScreen(headless(),self.g); self.g._autosave=None; self.g._bag_overflow=None
        self.gs.refresh=mute; self.gs.play_convo=lambda title,c:self.g.quests.heard(title,c)
        self.gs.defeat_narration=mute; self.gs.defeat_arrival=mute
        self.actions=0; self.trace=[]; self.links=set(); self.explored=set(); self.visits=set(); self.bought_offers=set()
        self.used=set(); self.zero_xp=set(); self.fights=collections.Counter(); self.goals={}; self.city_layout=None
        self.active_items=set(); self.protected=set(); self.stock_locations=collections.defaultdict(set)
        self.rotations=set(); self.recipes_made=set(); self.quest_steps=set(); self.last_checkpoint=None
        self.battle_item_queue=None; self.started_at=time.monotonic()
    def state(self):
        g=self.g
        return {'spot':list(g.spot),'city':g.city,'city_pos':getattr(g,'city_pos',None),'copper':g.copper,'level':g.pine.level,'hp':g.clest.now('HP'),'xp':lotus.state(g)['xp'],'clock':g.clock.now(),'inventory':dict(g.bag.items),'quests':{q.id:[q.state,q.step] for q in g.quests.quests.values() if q.state!='locked'}}
    def safe_state(self):
        """Keep diagnostic failures from masking the exception being reported."""
        try:
            return self.state()
        except Exception as error:
            return {'snapshot_error': f'{type(error).__name__}: {error}'}
    def after(self):
        g=self.g; before={q.id:q.step for q in g.quests.quests.values()}
        if g.city: self.gs._defeat_arrival=None
        self.gs.check_quests()
        for q in g.quests.quests.values():
            for i in range(before[q.id],q.step): self.quest_steps.add(f'{q.id}/{i+1}')
        self.check(g)
        for name in g.bag.ever:
            self.natural[name].add('earned in campaign')
        if not g.city and g.world.here.explored>=1: self.explored.add(tuple(g.spot))
    def act(self,label,fn,*,check=True):
        if self.actions>=self.args.max_actions: raise Limit('action budget exhausted')
        self.actions+=1; old=self.state(); item_before=set(self.g.bag.ever)
        record={'action':self.actions,'label':label,'before':old}; self.trace.append(record)
        try:
            result=fn()
            if check: self.after()
            record['result']=result; record['after']=self.state()
            # Every action uses an isolated save; checkpoint periodically.
            if self.actions%self.args.checkpoint==0:
                saving.save(self.g); self.last_checkpoint=self.actions
            if self.actions%100==0: print(f'  seed {self.seed} action {self.actions}: {label}; Lv {self.g.pine.level}, {len(self.g.bag.ever)}/{len(CATALOG)} items',flush=True)
            return result
        except (Limit,Blocked): raise
        except Exception:
            record['traceback']=traceback.format_exc(); record['after']=self.safe_state(); raise
    def task(self,category,key,fn):
        # Do not let a budget interruption be mistaken for a gameplay bug.
        try:
            value=fn(); goal=f'{category}/{key}'; previous=self.goals.get(goal)
            self.goals[goal]={'status':'pass','detail':value}
            if previous and previous['status']=='fail':self.goals[goal]['prior_failure']=previous
            return True
        except Limit: raise
        except Blocked as e:
            self.goals[f'{category}/{key}']={'status':'blocked','detail':str(e)}
            if category=='campaign' or category=='earned progression':
                print(f'  BLOCKED {category}/{key}: {e}',flush=True)
            return False
        except Exception as e:
            self.goals[f'{category}/{key}']={'status':'fail','detail':f'{type(e).__name__}: {e}','traceback':traceback.format_exc(),'action':self.actions,'state':self.safe_state()}
            print(f'  BUG {category}/{key}: {type(e).__name__}: {e}',flush=True); return False
    def allowed(self,action):
        if not self.gs.allowed(action): raise Blocked(f'action locked: {action}')
    def choose_menu(self,selector):
        def run(menu,*a,**kw):
            opts=menu.options
            opt=selector(opts)
            if opt is None: return -1
            require(opt.enabled and callable(opt.fn),f'disabled option {opt.label}')
            return opt.fn()
        return patch.object(tui.Menu,'run',run)
    def select(self,name):
        return self.choose_menu(lambda opts:next((o for o in opts if getattr(o,'name',o.label)==name and o.enabled and callable(o.fn)),None))
    def travel(self,side):
        g=self.g; self.allowed('travel'); start=tuple(g.spot); target=g.world.neighbor(side)
        if target is None: raise Blocked('no path on that side')
        kind,val=target; permitted=g.mods.apply('travel.allowed',True,{'to':(start[0],*val) if kind=='patch' else val,'pond':getattr(g,'pond',None)})
        if not permitted: raise Blocked(f'travel gated: {val}')
        def go():
            def run_map(panel):
                try:
                    panel.pick=side; panel.on_travel(panel,kind,val)
                finally: panel.close()
            with patch.object(self.gs,'run_map',run_map): self.gs.travel()
        self.act(f'travel {start} {side} -> {val}',go)
        if kind=='patch' and not g.city and tuple(g.spot)==(start[0],*val) or kind=='exit' and (g.city==val or (not g.city and g.world.area.name==val)):
            self.links.add((start[0],start[1],start[2],side)); return True
        return False # defeat, interruption, or gate
    def local_path(self,area,start,goal):
        todo=collections.deque([(tuple(start),[])]); seen={tuple(start)}
        while todo:
            (x,y),path=todo.popleft()
            if (x,y)==tuple(goal): return path
            for side,(dx,dy) in SIDES.items():
                nxt=(x+dx,y+dy)
                if nxt not in seen and area.inside(*nxt): seen.add(nxt); todo.append((nxt,path+[side]))
        raise Blocked(f'no walkable path to {goal}')
    def area_path(self,goal):
        start=self.g.world.area.name; todo=collections.deque([(start,[])]); seen={start}
        while todo:
            name,path=todo.popleft()
            if name==goal:return path
            for dest in G.RULES[name].exits.values():
                if dest not in seen and dest in G.RULES:
                    if not self.g.mods.apply('travel.allowed',True,{'to':dest,'pond':getattr(self.g,'pond',None)}): continue
                    seen.add(dest); todo.append((dest,path+[dest]))
        raise Blocked(f'no unlocked route from {start} to {goal}')
    def walk_to(self,spot):
        g=self.g; name,x,y=spot
        for _ in range(self.args.attempts):
            if g.city: self.leave_city()
            if g.world.area.name!=name:
                path=self.area_path(name)
                if not path: continue
                dest=path[0]; a=g.world.area
                exitpt=next(((ex,ey,side) for (ex,ey,side),to in a.exits.items() if to==dest),None)
                if not exitpt: raise Blocked(f'exit missing to {dest}')
                ex,ey,side=exitpt
                for direction in self.local_path(a,(g.world.x,g.world.y),(ex,ey)):
                    if not self.travel(direction): break
                if not g.city and g.world.area is a and (g.world.x,g.world.y)==(ex,ey): self.travel(side)
                continue
            if tuple(g.spot)==tuple(spot):return
            for direction in self.local_path(g.world.area,(g.world.x,g.world.y),(x,y)):
                if not self.travel(direction): break
        raise Blocked(f'could not reach {spot} after retries')
    def enter_city(self,name):
        if self.g.city==name:return
        # Locate a gate, then traverse the real world to that gate.
        area_name=W.CITY_GATE_AREAS.get(name)
        if not area_name: area_name=next((n for n,r in G.RULES.items() if name in r.exits.values()),None)
        if not area_name: raise Blocked(f'no gate for {name}')
        area=self.g.world.get(area_name)
        x,y,side=next((x,y,s) for (x,y,s),to in area.exits.items() if to==name)
        self.walk_to((area_name,x,y)); self.travel(side)
        if self.g.city!=name: raise Blocked(f'could not enter {name}')
    def city_walk(self,key,shop_action=None):
        # Use the real city WALK/visit logic and service callbacks. Only
        # cursor navigation is accelerated: no time, fees or gates skipped.
        g=self.g; require(g.city,'city service outside city'); name=g.city
        spec=W.city_spec(name); previous=W.city_spec(W._installed.get('city_name','The City'))
        if W._installed.get('city_name')!=name:
            g.city_pos=W._translate_pos(getattr(g,'city_pos',None),previous,spec); W.use_city(name)
        point=next((p for p,ks in spec['layout'].items() if key in ks),None)
        if point is None: raise Blocked(f'{name} has no {key}')
        if key!='gate' and not g.mods.apply('city.place.allowed',True,{'place':key}): raise Blocked(f'city service locked: {key}')
        def visit():
            # Invoke the same place callbacks that GameScreen.walk_city passes
            # to city.run. city.steps_to calculates the normal walk cost.
            def drive(scr,game,**kw):
                steps=city.steps_to(game,point)
                if steps: game.spend(steps*city.STEP_MIN); game.city_pos=point
                if key=='gate': kw['on_leave'](); return
                # Wait using actual elapsed game time until the service opens.
                for _ in range(24):
                    if city.is_open(key,game.clock.now()): break
                    game.spend(60)
                if not city.is_open(key,game.clock.now()): raise Blocked(f'{key} never opened')
                self.visits.add((name,key))
                if kw['on_visit'](key): return
                if key=='guild' and S._guild_board(scr,game,key): return
                if key!='guild' and S._visit_place(scr,game,key): return
                if key in kw['places']: kw['places'][key](scr,game,key)
                else: city.shop_screen(scr,game,key,on_progress=kw.get('on_progress'))
            with patch.object(city,'run',drive):
                if shop_action:
                    with patch.object(tui.TabbedMenu,'run',shop_action): self.gs.walk_city()
                else: self.gs.walk_city()
        self.act(f'city {name}/{key}',visit)
    def leave_city(self):
        if self.g.city:self.city_walk('gate')
    def wilderness(self):
        if self.g.city:self.leave_city()
    def activity(self,kind,target=None):
        self.wilderness(); self.allowed(kind)
        if kind=='forage': self.allowed('forage.'+target.lower())
        self.act(f'{kind} {target or ""} at {self.g.spot}',lambda:self.gs.explore() if kind=='explore' else self.gs.activity({'hunt':'hunting','forage':'foraging'}[kind],kind,target))
    def camp(self):
        g=self.g; self.wilderness(); self.allowed('camp')
        if g.camped:return
        self.obtain('Wood',G.CAMP_WOOD)
        self.act('build camp',self.gs.camp)
        if not g.camped:raise Blocked('camp could not be built')
    def rest(self):
        if self.g.city:
            self.city_walk('inn',lambda m:self.invoke_offer(m,lambda tab,o:tab=='Rest')); return
        self.camp(); self.act('rest',self.gs.rest)
    def recover(self):
        g=self.g
        if not g.clest.alive: raise Blocked('party unresolved defeat')
        if g.clest.now('HP')<g.clest.most('HP')*.45 and self.gs.allowed('camp'):
            try:self.rest()
            except Blocked: pass
    def explore_patch(self):
        g=self.g; p=g.world.here; spot=tuple(g.spot)
        for _ in range(self.args.attempts):
            if p.explored>=1:self.explored.add(spot);return
            if g.city or tuple(g.spot)!=spot:self.walk_to(spot)
            self.recover(); self.activity('explore')
        raise Blocked(f'patch {p.explored:.1%}, not 100%')
    def invoke_offer(self,menu,predicate):
        for tab in menu.tabs:
            for opt in list(tab.options):
                if opt.enabled and callable(opt.fn) and predicate(tab.name,opt): return opt.fn()
        return -1
    def buy(self,key,item):
        g=self.g; before=g.bag.count(item)
        if not g.bag.room_for(item):self.make_space(item)
        self.city_walk(key,lambda m:self.invoke_offer(m,lambda tab,o:not tab.lower().startswith('sell') and getattr(o,'name',o.label)==item))
        if g.bag.count(item)<=before:raise Blocked(f'could not buy {item} (cost/stock/room)')
        self.bought.add(item); self.bought_offers.add((g.city,key,item))
    def sell(self,item):
        g=self.g
        if g.city is None: self.enter_city(g.last_city)
        before=g.bag.count(item)
        self.city_walk('trader',lambda m:self.invoke_offer(m,lambda tab,o:tab.lower().startswith('sell') and getattr(o,'real_item',None)==item or tab.lower().startswith('sell') and o.label.startswith(item+' x')))
        if g.bag.count(item)>=before:raise Blocked(f'trader would not buy {item}')
    def make_space(self,item):
        g=self.g
        if g.bag.room_for(item):return
        # Never discard protected quest ingredients. Ordinary discard is a
        # legitimate player action; do not manufacture bag capacity.
        candidates=[n for n in g.bag.items if n not in self.protected and G.ITEMS[n][0]!='Quest' and n!=item]
        if not candidates:raise Blocked('bag full with protected items')
        victim=min(candidates,key=lambda n:(n not in self.zero_xp,SV._price(n) or 0,n))
        self.act(f'discard {victim} for room',lambda:g.bag.take(victim,g.bag.count(victim)))
    def reachable(self):
        start=self.g.world.area.name; seen={start}; todo=[start]
        while todo:
            n=todo.pop(0)
            for dest in G.RULES[n].exits.values():
                if dest in G.RULES and dest not in seen and self.g.mods.apply('travel.allowed',True,{'to':dest,'pond':getattr(self.g,'pond',None)}): seen.add(dest); todo.append(dest)
        return sorted(seen,key=lambda n:(n!=start,n))
    def obtain(self,item,count=1):
        g=self.g
        if g.bag.count(item)>=count:return
        if item in self.active_items:raise Blocked(f'cyclic acquisition {item}')
        self.active_items.add(item); prior=set(self.protected); self.protected.add(item)
        try:
            if item in G.RECIPES or item in G.CRAFT_RECIPES or item in lotus.RUNE_RECIPES:
                while g.bag.count(item)<count:
                    self.make_recipe(item)
                return
            kind=G.ITEMS[item][0]; start=tuple(g.spot); candidates=[]
            for name in self.reachable():
                a=g.world.get(name)
                for x,y in a.cells():
                    p=a.patch(x,y)
                    if p.max_resources.get(item,0): candidates.append((name,x,y,'forage',kind,p.resources.get(item,0)))
                    for enemy in p.enemies:
                        if item in combat.ENEMIES.get(enemy,{}).get('drops',{}): candidates.append((name,x,y,'hunt',enemy,p.enemies[enemy]))
                    if p.star and not p.star_dead and item in combat.ENEMIES.get(p.star,{}).get('drops',{}): candidates.append((name,x,y,'hunt',p.star,1))
            # Prefer current patch, then the current area. Never move via a
            # debug teleport: each target is reached by normal map travel.
            candidates.sort(key=lambda c:(tuple(c[:3])!=start,c[0]!=start[0],-c[5],c[0],c[1],c[2]))
            if not self.gs.allowed('travel'): candidates=[c for c in candidates if tuple(c[:3])==start]
            for attempt in range(self.args.attempts):
                if g.bag.count(item)>=count:return
                if not candidates:break
                name,x,y,mode,target,_=candidates[attempt%len(candidates)]
                if not self.gs.allowed(mode):continue
                try:
                    self.walk_to((name,x,y)); self.make_space(item)
                    p=g.world.here
                    if mode=='hunt' and target!=p.star and (target not in g.met and p.explored<1): target='???'
                    if mode=='hunt' and target==p.star and not p.star_known:
                        self.activity('explore'); continue
                    self.activity(mode,target)
                except Blocked:continue
            if g.bag.count(item)>=count:return
            # Try actual fixed stock, including city-specific shops.
            for location,key,price in self.sellers(item):
                if not self.gs.allowed('travel') and g.city!=location:continue
                try:
                    self.enter_city(location)
                    while g.bag.count(item)<count:
                        self.ensure_money(price); self.buy(key,item)
                    return
                except Blocked:continue
            raise Blocked(f'earned {g.bag.count(item)}/{count} {item}; no successful source within retry budget')
        finally:
            self.active_items.remove(item);self.protected=prior
    def sellers(self,item):
        for name in G.CITIES:
            spec=W.city_spec(name)
            keys={k for ks in spec['layout'].values() for k in ks}
            for key in sorted(keys):
                for tab,rows in city.STOCK.get(key,{}).items():
                    if tab.lower().startswith('sell'):continue
                    for row in rows:
                        if row[0]==item and isinstance(row[1],(int,float)):yield name,key,row[1]
    def ensure_money(self,amount):
        g=self.g
        if g.copper>=amount:return
        destination=g.city or g.last_city
        name=destination if any('trader' in keys for keys in W.city_spec(destination)['layout'].values()) else 'The City'
        for _ in range(self.args.attempts):
            if g.copper>=amount:
                if g.city!=destination:self.enter_city(destination)
                return
            self.enter_city(name)
            candidates=[n for n in g.bag.items if n not in self.protected and n not in self.active_items and G.ITEMS[n][0] in ('Material','Valuable') and SV._price(n)]
            if candidates:
                item=max(candidates,key=lambda n:(SV._price(n),g.bag.count(n)))
                try:self.sell(item);continue
                except Blocked:pass
            self.leave_city()
            # No direct coin grants. Farm a sellable raw item and return.
            item='Pond Pearl' if 'Pond Pearl' not in self.active_items else 'Wood'
            try:self.obtain(item,1)
            except Blocked:
                if item!='Wood' and 'Wood' not in self.active_items:self.obtain('Wood',1)
                else:raise
        if g.copper<amount:raise Blocked(f'cannot afford {amount} copper (have {g.copper})')
        if g.city!=destination:self.enter_city(destination)
    def lotus_access(self,service):
        g=self.g
        if not g.mods.apply('lotus.service.allowed',True,{'service':service}):raise Blocked(f'Lotus service locked: {service}')
        if g.at_wild_lotus() and g.world.here.lotus_claimed:return
        if g.city and lotus.active(g):
            spec=W.city_spec(g.city)
            point=next((p for p,keys in spec['layout'].items() if 'lotus' in keys),None)
            if point is not None and tuple(getattr(g,'city_pos',None) or ())==tuple(point):return
            with patch.object(lotus,'run',mute):self.city_walk('lotus')
            return
        # Prefer a claimed wild Lotus if one has actually been unlocked.
        for name in self.reachable():
            a=g.world.get(name)
            for x,y in a.cells():
                if a.patch(x,y).lotus and a.patch(x,y).lotus_claimed:self.walk_to((name,x,y));return
        self.enter_city(g.last_city)
        if not lotus.active(g):self.ensure_money(lotus.price(g))
        with patch.object(lotus,'run',mute): self.city_walk('lotus')
        if not lotus.active(g):raise Blocked('could not rent Lotus')
    def consume(self,item):
        g=self.g; rarity=G.ITEMS[item][1]
        self.lotus_access('Consume'); self.obtain(item,1)
        # Obtaining a missing item may have left the Lotus.
        self.lotus_access('Consume')
        times=lotus.state(g)['consumed'].get(item,0); xp=lotus.xp_for(g,item,rarity,times)
        if xp<=0:self.zero_xp.add(item);return
        def eat():
            require(g.bag.take(item),'missing consume item'); gained,_=lotus.consume(g,item,rarity)
            require(abs(gained-xp)<1e-7,'consume XP differs from preview');g.spend(lotus.CONSUME['minutes'])
        self.act(f'consume {item} +{xp} XP',eat);self.used.add(('Lotus',item))
        if lotus.xp_for(g,item,rarity,lotus.state(g)['consumed'].get(item,0))<=0:self.zero_xp.add(item)
    def level_once(self):
        g=self.g; start=g.pine.level
        for _ in range(self.args.attempts):
            if g.pine.level>start:return
            options=[(lotus.xp_for(g,n,G.ITEMS[n][1],lotus.state(g)['consumed'].get(n,0)),n) for n in g.bag.items if n not in self.protected and lotus.consumable(n)]
            if not options or max(options)[0]<=0:
                # Gather naturally; early game may be short on diverse XP.
                for item in ('Wood','Grass Sprite Bulb','Muddle Residue','Pond Pearl','Bark Chip'):
                    if item in G.ITEMS and lotus.xp_for(g,item,G.ITEMS[item][1],lotus.state(g)['consumed'].get(item,0))>0:
                        try:self.obtain(item,1);break
                        except Blocked:continue
                else:raise Blocked('no available positive-XP materials')
            else:self.consume(max(options)[1])
        raise Blocked('did not level within retry budget')
    def train(self):
        g=self.g;self.lotus_access('Attributes')
        def allocate():
            while g.clest.points:
                attr=min(('BRU','VIT','DEX','TEN'),key=lambda n:g.clest.attrs[n]/({'BRU':3,'VIT':2,'DEX':1,'TEN':1}[n]))
                require(g.clest.add_point(attr),'point rejected')
        self.act('allocate earned attribute points',allocate)
    def learn_skill(self):
        g=self.g;self.lotus_access('Skills')
        def learn():
            tree=skillweb.game_tree(g.clest); choices=[k for k in tree.nodes if not tree.why_not_learn(k)]
            if not choices:raise Blocked('no learnable skill')
            key=next((k for k in ('bash','precise','guard','lunge') if k in choices),choices[0]);require(tree.learn(key),'skill refused')
            g.clest.active_skills=tree.learned-set(tree.roots);g.clest.equip(key)
        self.act('spend earned skill point',learn)
    def make_recipe(self,item):
        g=self.g; before=g.bag.count(item)
        if item in G.RECIPES: needs=G.RECIPES[item]['needs'];mode='cook'
        elif item in G.CRAFT_RECIPES: needs=G.CRAFT_RECIPES[item]['needs'];mode='craft'
        else: needs=lotus.RUNE_RECIPES[item];mode='fuse'
        old=set(self.protected);self.protected.update(needs)
        try:
            for part,n in needs.items():self.obtain(part,n)
            self.make_space(item)
            if mode=='fuse':
                self.lotus_access('Rune Crucible')
                self.act(f'fuse {item}',lambda:require(F.fuse_rune(g,item),'rune fusion failed'))
            else:
                self.camp()
                # Building the camp may itself use Wood; restore the recipe's
                # actual ingredient counts through normal gathering.
                for part,n in needs.items():
                    if g.bag.count(part)<n:self.obtain(part,n)
                if not g.camped:self.camp()
                if mode=='craft' and not g.crafting_unlocked():raise Blocked('crafting is locked')
                fn=self.gs.cook if mode=='cook' else self.gs.craft
                with self.select(item),patch.object(tui.NumberTicker,'run',lambda t:1):self.act(f'{mode} {item}',fn)
            require(g.bag.count(item)>before,f'{mode} did not deliver {item}');self.recipes_made.add(item)
        finally:self.protected=old
    def feed(self,item,who='Clest'):
        self.obtain(item,1);self.allowed('inventory');self.act(f'feed {who} {item}',lambda:require(self.g.feed(who,item),'feed failed'));self.used.add((who,item))
    def equip(self,item):
        self.obtain(item,1);self.act(f'equip {item}',lambda:require(I.equip_gear(self.g,item,G.EQUIP[item]),'equipment failed'));self.used.add(('equip',item))
    def develop(self,target):
        # Real progression only: use already earned, non-quest materials at
        # a permitted Lotus and spend points actually received from levels.
        g=self.g;prior=set(self.protected)
        self.protected.update(('Wood','Rock Essence','Lesser Golem Core','Ley Vine','Resin Torch','Ward Rune'))
        try:
            for _ in range(max(0,target-g.pine.level)):
                try:self.level_once()
                except Blocked:break
            if g.clest.points:
                try:self.train()
                except Blocked:pass
            while g.clest.skill_points>0:
                try:self.learn_skill()
                except Blocked:break
        finally:self.protected=prior
    def first_quest(self):
        g=self.g
        if not g.started:g.started=True;self.act('start opening',lambda:self.gs.start_quest(story.FIRST_QUEST))
        chain=('opening','bet','silver_debt','silver_worth','honest_living','east_road','looming','strangers')
        for qid in chain:
            q=g.quests[qid]
            if q.state=='done':continue
            if q.state!='active':raise Blocked(f'main quest {qid} not unlocked')
            for _ in range(self.args.attempts*4):
                if q.state=='done':break
                step=q.step;print(f'  quest {qid}/{step+1}: {q.now}',flush=True)
                self.main_step(qid,step)
                self.after()
            if q.state!='done':raise Blocked(f'quest stalled: {qid}/{q.step+1} {q.now}')
    def main_step(self,qid,step):
        g=self.g
        if qid=='opening':
            if step==0:self.obtain('Wood',G.CAMP_WOOD)
            elif step==1:self.camp()
            elif step==2:self.equip(g.starting_weapon)
            elif step==3:self.obtain('Grass Sprite Bulb',3)
            elif step==4:self.make_recipe('Toasted Radish')
            elif step==5:self.feed('Toasted Radish')
        elif qid=='bet':
            if step==0:self.walk_to(g.pond)
            elif step==1:self.activity('explore')
            elif step==2:self.make_recipe('Mud Cake')
            elif step==3:self.feed('Mud Cake')
        elif qid=='silver_debt':
            if step==0:self.enter_city('The City')
            elif step==1:self.city_walk('trader')
            elif step==2:
                with patch.object(lotus,'run',mute):self.city_walk('lotus')
            elif step==3:self.level_once()
            elif step==4:self.train()
            elif step==5:self.learn_skill()
        elif qid=='silver_worth':
            if step==0:self.walk_to(g.pond)
            elif step==1:
                if g.trader_debt:
                    self.enter_city('The City'); choices=[n for n in g.bag.items if G.ITEMS[n][0] in ('Material','Valuable') and SV._price(n)]
                    if choices:self.sell(max(choices,key=SV._price))
                    else:self.leave_city();self.obtain('Pond Pearl',1)
        elif qid=='honest_living':
            if step==0:self.enter_city('The City');self.city_walk('guild')
            elif step==1:
                with self.choose_menu(lambda opts:next((o for o in opts if o.enabled and 'Flower Overgrowth' in o.label),None)):self.city_walk('guild')
            elif step in (2,3,5):
                a=g.world.get('Lush Expanse');spot=next((a.name,x,y) for x,y in a.cells() if a.patch(x,y).lotus);self.walk_to(spot)
                if g.quests[qid].step==3:self.act('claim Lotus',self.gs.wild_lotus)
                elif g.quests[qid].step==5:
                    if not g.bag.count('Ward Rune'): self.make_recipe('Ward Rune')
                    self.act('learn Ward',lambda:require(g.learn_rune('Ward Rune'),'Ward not learned'))
                    self.act('equip Ward',lambda:require(g.pine.equip_spell('Ward'),'Ward not equipped'))
            elif step==4:
                if g.rock_quest_kills<4 or g.bag.count('Rock Essence')<3:self.obtain('Rock Essence',max(3,g.bag.count('Rock Essence')+1))
                else:self.obtain('Lesser Golem Core',1)
            elif step in (6,7):
                a=g.world.get('Lush Expanse');spot=next((a.name,x,y) for x,y in a.cells() if a.patch(x,y).star=='Flower Overgrowth');self.walk_to(spot)
                if step==6:self.activity('explore')
                else:
                    if g.pine.level<4:self.develop(4);self.walk_to(spot)
                    self.recover();self.activity('hunt','Flower Overgrowth')
            elif step==8:self.enter_city('The City');self.city_walk('guild')
        elif qid=='east_road':
            a=g.world.get(S.GATE_AREA);x,y=next((x,y) for (x,y,s),dest in a.exits.items() if dest==S.GATE_TO)
            if g.pine.level<5:self.develop(5)
            self.walk_to((a.name,x,y));self.recover();self.act('east road boss',lambda:S.gate_fight(self.gs))
        elif qid=='looming':
            if step==0:
                a=g.world.get('Looming Forest');self.walk_to((a.name,*a.entry_from('Lush Expanse')))
            elif step==1:self.obtain('Wood',story.TORCH_WOOD);self.obtain('Amber Resin',story.TORCH_RESIN)
            elif step==2:self.make_recipe('Resin Torch')
            elif step==3:self.walk_to(g.wren_spot)
        elif qid=='strangers':
            if step in (0,3):self.walk_to(story.fernhold(g))
            else:self.walk_to(story.place_cart(g));self.after()
        else:raise Blocked(f'no main objective controller for {qid}')
    def cover_world(self):
        g=self.g
        for name in self.reachable():
            a=g.world.get(name)
            if self.g.quests['silver_debt'].state=='done':
                band=G.AREA_LEVELS.get(name,(1,1))
                self.task('earned progression',name,lambda band=band:self.develop(max(2,band[0])))
            for x,y in list(a.cells()):
                spot=(name,x,y);key=f'{name}/{x},{y}'
                def explore():
                    self.walk_to(spot);self.explore_patch()
                self.task('100% exploration',key,explore)
                p=a.patch(x,y)
                # Every directed local link and each area/city exit, not just
                # one path between areas. Return via normal travel.
                for side,(dx,dy) in SIDES.items():
                    if not a.inside(x+dx,y+dy) and not a.exit_at(x,y,side):continue
                    if (*spot,side) in self.links:continue
                    def route():
                        self.walk_to(spot)
                        if not self.travel(side):raise Blocked('travel interrupted before arrival')
                    self.task('directed route',f'{key}/{side}',route)
                for kind in sorted({G.ITEMS[i][0] for i in p.max_resources}):
                    self.task('forage class',f'{key}/{kind}',lambda kind=kind:(self.walk_to(spot),self.activity('forage',kind)))
                if p.lotus and not p.lotus_claimed:self.task('wild Lotus',key,lambda:(self.walk_to(spot),self.act('claim wild Lotus',self.gs.wild_lotus)))
                if p.kind==humans.VILLAGE:
                    for service in SV.village_services(humans.VILLAGES.get(name,'The village')):
                        self.task('village service',f'{key}/{service}',lambda service=service:(self.walk_to(spot),self.visit_village(service)))
            hunts={}
            for x,y in a.cells():
                p=a.patch(x,y)
                for enemy in p.enemies:
                    if not humans.is_human(enemy): hunts.setdefault(enemy,(name,x,y))
                if p.star and not p.star_dead:hunts.setdefault(p.star,(name,x,y))
            for enemy,spot in sorted(hunts.items()):
                def hunt():
                    self.walk_to(spot);self.recover();before=self.fights[enemy]
                    for _ in range(self.args.attempts):
                        if self.fights[enemy]>before:return
                        if self.g.city or tuple(self.g.spot)!=spot:self.walk_to(spot)
                        self.activity('hunt',enemy)
                    raise Blocked('hunt rolled no encounter within retry budget')
                self.task('hunt',f'{name}/{enemy}',hunt)
    def visit_village(self,service):
        g=self.g
        if not g.at_village():raise Blocked('not at village')
        for _ in range(24):
            if city.is_open(service,g.clock.now()):break
            self.act('wait for village shop',lambda:g.spend(60))
        if not city.is_open(service,g.clock.now()):raise Blocked('village service closed')
        # Buy/use each affordable offered action, one callback at a time.
        def run(menu):
            for tab in menu.tabs:
                for opt in list(tab.options):
                    if opt.enabled and callable(opt.fn) and not tab.name.lower().startswith('sell'):
                        opt.fn()
            return -1
        with patch.object(tui.TabbedMenu,'run',run):self.act(f'visit village {service}',lambda:SV.open_place(self.gs.scr,g,service))
    def quest_side(self,qid):
        g=self.g;q=g.quests[qid];where=S.SIDE[qid]
        if not S.available(g,qid) and q.state=='locked':raise Blocked('giver has not unlocked')
        if q.state=='done':return
        if 'area' in where:
            area=g.world.get(where['area']);spot=S.spot_of(g,qid)
            if not spot:
                x,y=next(iter(area.cells()));self.walk_to((area.name,x,y));self.after();spot=S.spot_of(g,qid)
            if not spot:raise Blocked('giver not discovered yet')
            self.walk_to(spot)
            if where.get('rescue'):
                # Execute the actual rescue action from the generated menu.
                opts=self.gs.menu_options();opt=next((o for o in opts if o.enabled and callable(o.fn) and (where['giver'].name.lower() in o.label.lower() or 'rescue' in o.label.lower())),None)
                if not opt:raise Blocked('rescue option unavailable')
                self.act(f'rescue {qid}',opt.fn)
            elif q.state=='locked':self.act(f'talk to {qid}',lambda:self.gs.start_quest(qid))
        else:
            self.enter_city(where['city'])
            with self.choose_menu(lambda opts:next((o for o in opts if o.enabled and where.get('board','') and o.label==where['board']),None)):self.city_walk(where['place'])
        if q.state=='locked':raise Blocked('quest not accepted by giver')
        for _ in range(self.args.attempts):
            if q.state=='done':return
            step=q.current
            if step is None:raise Blocked('active quest without objective')
            if isinstance(step,S.HuntStep):
                a=g.world.get(step.area);sources=[(x,y) for x,y in a.cells() if step.enemy in a.patch(x,y).enemies]
                if not sources:raise Blocked(f'no spawn for {step.enemy}')
                self.walk_to((a.name,*sources[0]));self.recover();self.activity('hunt',step.enemy)
            elif isinstance(step,S.DeliverStep):
                for item,n in step.items.items():self.obtain(item,n)
                self.enter_city(step.city);self.city_walk(step.place)
            else:
                # Use authored objective metadata from the actual check's
                # closure to select normal actions. Never invoke Step.skip.
                c=inspect.getclosurevars(step.check).nonlocals
                if 'item' in c and 'n' in c:self.obtain(c['item'],c['n'])
                elif 'food' in c and 'n' in c:self.obtain(c['food'],c['n'])
                elif 'area' in c and 'kind' in c:
                    a=g.world.get(c['area']);xy=next((xy for xy in a.cells() if a.patch(*xy).kind==c['kind']),None)
                    if xy is None:raise Blocked('quest terrain not present')
                    self.walk_to((a.name,*xy))
                elif 'area' in c and 'boss' in c:
                    a=g.world.get(c['area']);xy=next((xy for xy in a.cells() if a.patch(*xy).star==c['boss']),None)
                    if xy is None:raise Blocked('quest boss not present')
                    self.walk_to((a.name,*xy));p=g.world.here
                    if not p.star_known:self.activity('explore')
                    else:self.activity('hunt',c['boss'])
                elif 'qid' in c and 'items' in c:
                    for item,n in c['items'].items():self.obtain(item,n)
                    spot=S.spot_of(g,qid)
                    if not spot:raise Blocked('return giver not present')
                    self.walk_to(spot)
                else:raise Blocked(f'no objective policy for {q.now}')
            self.after()
        raise Blocked(f'quest not finished: {q.now}')
    def cover_shops(self):
        for name in G.CITIES:
            def visit_city(): self.enter_city(name)
            if not self.task('city',name,visit_city):continue
            spec=W.city_spec(name);keys={k for ks in spec['layout'].values() for k in ks}-{ 'gate','guild','lotus' }
            for key in sorted(keys):
                offers=[]
                def capture(menu):
                    for tab in menu.tabs:
                        for opt in list(tab.options):
                            if opt.enabled and callable(opt.fn):
                                label=getattr(opt,'name',opt.label);price=getattr(opt,'price',0)
                                offers.append((tab.name,label,price))
                    return -1
                if not self.task('shop screen',f'{name}/{key}',lambda:self.city_walk(key,capture)):continue
                for tab,item,price in offers:
                    if tab.lower().startswith('sell'):continue
                    # Real menu callbacks; pay from money actually earned.
                    marker=f'{name}/{key}/{tab}/{item}'
                    def offer():
                        self.enter_city(name)
                        if isinstance(price,(float,int)) and price>0:self.ensure_money(price)
                        if item in CATALOG:
                            self.buyable.add(item);self.buy(key,item)
                        else:
                            chosen=[]
                            def select_offer(menu):
                                for t in menu.tabs:
                                    for o in t.options:
                                        if t.name==tab and getattr(o,'name',o.label)==item and o.enabled and callable(o.fn):
                                            chosen.append(item);return o.fn()
                                return -1
                            self.city_walk(key,select_offer)
                            if not chosen:raise Blocked('offer not available at visit')
                        return 'selected actual offer (effect requires case-specific assertions)'
                    self.task('shop offer',marker,offer)
    def cover_items(self):
        g=self.g
        for name,(kind,rarity,_) in CATALOG.items():
            # Acquiring items from actual sources is the coverage target.
            if name not in g.bag.ever:self.task('acquire',name,lambda:self.obtain(name,1))
            if lotus.consumable(name):
                def deplete():
                    for _ in range(self.args.max_consume):
                        if lotus.xp_for(g,name,rarity,lotus.state(g)['consumed'].get(name,0))<=0:self.zero_xp.add(name);return
                        self.consume(name)
                    raise Blocked('not yet zero XP')
                self.task('Lotus XP to zero',name,deplete)
            if kind=='Food' or name in G.FOODS:
                for who in ('Clest','Pine'):self.task('food use',f'{name}/{who}',lambda who=who:self.feed(name,who))
            if name in G.EQUIP:self.task('equipment',name,lambda:self.equip(name))
            if name in F.BAGS:
                def equip_bag():
                    self.obtain(name,1)
                    if len(F.bags_on(g))>=F.MAX_BAGS:raise Blocked('all bag slots occupied')
                    self.act(f'equip bag {name}',lambda:require(F.equip_bag(g,name),'bag equip failed'));self.used.add(('bag',name))
                self.task('bag',name,equip_bag)
            if name in F.OILS or name in F.REPELLENTS:
                def apply():
                    self.obtain(name,1);self.act(f'apply {name}',lambda:require((F.apply_oil(g,name) if name in F.OILS else F.light(g,name)),'item application failed'));self.used.add(('apply',name))
                self.task('use',name,apply)
            if kind=='Rune':
                def rune():
                    self.obtain(name,1);reason=F.can_learn_rune(g,name)
                    if reason:raise Blocked(reason)
                    self.act(f'learn rune {name}',lambda:require(F.learn_rune_item(g,name),'rune failed'));self.used.add(('rune',name))
                self.task('learn rune',name,rune)
            if name in combat.BATTLE_ITEMS:
                def battle_item():
                    self.obtain(name,1);before=g.bag.count(name);self.battle_item_queue=name
                    try:
                        self.wilderness();p=g.world.here
                        if not p.enemies:
                            a=g.world.area;xy=next((xy for xy in a.cells() if a.patch(*xy).enemies),None)
                            if not xy:raise Blocked('no enemy for item test')
                            self.walk_to((a.name,*xy))
                        for _ in range(self.args.attempts):
                            if g.bag.count(name)<before:return
                            self.activity('hunt','???')
                        raise Blocked('item not used in battle')
                    finally:self.battle_item_queue=None
                self.task('battle item use',name,battle_item)
            if name in G.RECIPES or name in G.CRAFT_RECIPES or name in lotus.RUNE_RECIPES:
                if name not in self.recipes_made:self.task('make recipe',name,lambda:self.make_recipe(name))
    def run(self):
        # Failure to advance the actual story is reported rather than silently
        # using a skip or unlocking the next area.
        self.task('campaign','main story',self.first_quest)
        for _ in range(self.args.passes):
            if any(self.g.quests[q].state!='done' for q in ('opening','bet','silver_debt','silver_worth','honest_living','east_road','looming','strangers')):
                self.task('campaign','main story',self.first_quest)
            self.task('campaign','world coverage',self.cover_world)
            for qid in S.SIDE:self.task('side quest',qid,lambda qid=qid:self.quest_side(qid))
            self.task('campaign','shop coverage',self.cover_shops)
            self.task('campaign','catalog and XP depletion',self.cover_items)
        self.task('save','roundtrip',self.verify_save)
    def verify_save(self):
        saving.save(self.g);h=saving.load();require(h.bag.items==self.g.bag.items and h.copper==self.g.copper and tuple(h.spot)==tuple(self.g.spot),'save roundtrip changed progress')
    def report(self):
        g=self.g;all_links=set();all_patches=set()
        for name,a in g.world.areas.items():
            for x,y in a.cells():
                all_patches.add((name,x,y))
                for side,(dx,dy) in SIDES.items():
                    if a.inside(x+dx,y+dy) or a.exit_at(x,y,side):all_links.add((name,x,y,side))
        eligible={n for n in CATALOG if lotus.consumable(n)}
        return {'seed':self.seed,'actions':self.actions,'seconds':round(time.monotonic()-self.started_at,2),'state':self.safe_state(),
                'goals':self.goals,'trace':self.trace,'items_earned':sorted(g.bag.ever),'items_missing':sorted(set(CATALOG)-g.bag.ever),
                'purchased':sorted(self.bought),'rotating_offer_pool_unbought':sorted(({n for n,(kind,rarity,_) in CATALOG.items() if kind in SV.EXOTIC_CLASSES and str(rarity).lower() in ('uncommon','rare')}|{n for n,(kind,_,_) in CATALOG.items() if kind=='Rune'})-self.bought),'purchased_offers':sorted(self.bought_offers),'buyable_seen':sorted(self.buyable),'unbought_seen':sorted(self.buyable-self.bought),
                'zero_xp':sorted(self.zero_xp),'positive_xp_remaining':sorted(eligible-self.zero_xp),'item_uses':sorted(self.used),
                'areas_unbuilt':sorted(set(G.RULES)-set(g.world.areas)),'fully_explored':sorted(self.explored),'patches_not_fully_explored':sorted(all_patches-self.explored),
                'directed_links_walked':sorted(self.links),'directed_links_unwalked':sorted(all_links-self.links),'city_places_visited':sorted(self.visits),
                'enemy_fights':dict(self.fights),'quests_done':sorted(q.id for q in g.quests.quests.values() if q.state=='done'),
                'quests_not_done':sorted(q.id for q in g.quests.quests.values() if q.state!='done'),'quest_steps':sorted(self.quest_steps),'recipes_made':sorted(self.recipes_made)}

class HeadlessBattle:
    """Drive the actual Battle issued by GameScreen.fight, preserving ambush,
    turn order, Pine AI, statuses, extra turns, loot and defeat handling.
    """
    controller=None
    def __init__(self,scr,gs,battle):self.b=battle;self.bot=self.controller
    def close(self):pass
    def run(self):
        b=self.b;bot=self.bot;b.say=mute;names=[getattr(e,'real_name',e.name) for e in getattr(b,'enemies',[b.enemy])]
        for name in names:bot.fights[name]+=1
        def choose():
            # Use only learned, equipped, affordable skills. No stat boosts or
            # health reset: all losses remain part of the campaign.
            if b.can_run and b.clest.now('HP')<=b.clest.most('HP')*.12:return combat.RUN
            for key in b.clest.equipped():
                if not b.skill_problem(key):b.pending_skill=key;return combat.SKILL
            return combat.ATTACK if b.can_attack() else combat.DEFEND
        def result():
            if b.result:return
            if not b.clest.alive:b.result='lose'
            elif not any(e.alive for e in getattr(b,'enemies',[b.enemy])):b.result='win'
            else:SQ.retarget(b)
        from bots.playtest import declare_round
        from testcontent import turnflow
        def pine_policy(b):
            item=bot.battle_item_queue
            if item and b.game.bag.count(item):
                return ('item',item,b.clest if SQ.item_for_ally(item) else b.enemy)
        def clest_policy():
            return choose(), "action"
        try:
            result()
            if b.opening=='ambush' and not b.result:
                b.play_turn(b.enemy);result()
            for _ in range(bot.args.rounds):
                if b.result:break
                bonus,b.extra=b.extra,None
                item=bot.battle_item_queue
                prior=b.game.bag.count(item) if item else 0
                picks=declare_round(b,{"pine":pine_policy},bonus,choose=clest_policy)
                turnflow.resolve(b,picks,bonus,result)
                if item and b.game.bag.count(item)<prior:
                    bot.used.add(('battle',item));bot.battle_item_queue=None
            require(b.result is not None,f'combat timed out against {names}')
            return b.result
        finally:b.finish()

def output(bot,args):
    report=bot.report();prefix=Path(args.report)
    if args.seeds>1:prefix=prefix.with_name(prefix.stem+f'_seed{bot.seed}'+prefix.suffix)
    prefix.parent.mkdir(parents=True,exist_ok=True)
    prefix.write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
    goals=collections.Counter(v['status'] for v in report['goals'].values())
    lines=[f'KEPTSOUGHT COMPLETIONIST QA seed {bot.seed}',f'Actions: {report["actions"]}; goals: {dict(goals)}',
           f'Items actually earned: {len(report["items_earned"])}/{len(CATALOG)}',f'Lotus materials at zero next XP: {len(report["zero_xp"])}',
           f'Patches actually explored to 100%: {len(report["fully_explored"])}; remaining generated: {len(report["patches_not_fully_explored"])}',
           f'Directed links actually traveled: {len(report["directed_links_walked"])}; remaining generated: {len(report["directed_links_unwalked"])}',
           f'Items bought: {len(report["purchased"])}; observed but unbought: {len(report["unbought_seen"])}',f'Quests naturally completed: {len(report["quests_done"])}; remaining: {len(report["quests_not_done"])}','', 'BLOCKED AND FAILED GOALS:']
    lines += [f'{key}: {v["status"]} - {v.get("detail")}' for key,v in report['goals'].items() if v['status']!='pass']
    for key in ('items_missing','positive_xp_remaining','areas_unbuilt','quests_not_done','unbought_seen','rotating_offer_pool_unbought'):
        lines += ['',key+':',', '.join(report[key]) or '(none)']
    lines+=['','No item, money, XP, combat strength, quest or location grants. Unreachable goals and unsupported policies are reported, not treated as completed. JSON contains every action trace and error traceback.']
    prefix.with_suffix('.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8');print('\n'.join(lines[:8]),flush=True);print(f'Reports: {prefix} and {prefix.with_suffix(".txt")}',flush=True)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seed',type=int,default=1);p.add_argument('--seeds',type=int,default=1)
    p.add_argument('--weapon',choices=G.STARTING_WEAPONS,default='Sword')
    p.add_argument('--max-actions',type=int,default=20000);p.add_argument('--attempts',type=int,default=30);p.add_argument('--max-consume',type=int,default=200);p.add_argument('--rounds',type=int,default=200);p.add_argument('--passes',type=int,default=2);p.add_argument('--checkpoint',type=int,default=100)
    p.add_argument('--report',default=str(ROOT/'bots'/'results'/'completionist_report.json'));args=p.parse_args()
    if min(args.seeds,args.max_actions,args.attempts,args.max_consume,args.rounds,args.passes,args.checkpoint)<1:p.error('limits must be positive')
    failed=False
    for seed in range(args.seed,args.seed+args.seeds):
        random.seed(seed);bot=Completionist(args,seed);HeadlessBattle.controller=bot
        print(f'Completionist seed {seed}, weapon {args.weapon}',flush=True)
        try:
            with tempfile.TemporaryDirectory(prefix='keptsought-completionist-') as tmp,contextlib.ExitStack() as stack:
                for attr,value in {'DIR':tmp,'RUN':os.path.join(tmp,'run.json'),'PROGRESS':os.path.join(tmp,'progress.json')}.items():stack.enter_context(patch.object(saving,attr,value))
                for name in ('sfx','notify','toast','report','wait'):stack.enter_context(patch.object(tui,name,mute))
                stack.enter_context(patch.object(tui,'confirm',lambda *a,**kw:True));stack.enter_context(patch.object(tui,'report_choice',lambda *a,**kw:True))
                stack.enter_context(patch.object(tui.Menu,'run',lambda m,*a,**kw:-1));stack.enter_context(patch.object(tui.TabbedMenu,'run',lambda m,*a,**kw:-1))
                stack.enter_context(patch.object(combat,'BattleScreen',HeadlessBattle))
                bot.run()
        except (Limit,KeyboardInterrupt) as e:print(f'Run stopped: {e or "interrupted"}; writing partial report',flush=True)
        except Exception as e:
            bot.goals['runner']={'status':'fail','detail':f'{type(e).__name__}: {e}','traceback':traceback.format_exc(),'state':bot.safe_state()}
        finally:
            report=output(bot,args);failed|=any(v['status']=='fail' for v in report['goals'].values())
    return int(failed)

if __name__=='__main__':raise SystemExit(main())
