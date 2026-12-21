"""Coverage-driven, fixture-assisted QA. No balance measurements or live saves.
Run: python bots/qa_runner.py --seed 1 --seeds 1
"""
import argparse, collections, contextlib, io, json, math, os, random, sys, tempfile, time, traceback
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import game as G
import combat, city, lotus, saving, tui, humans, enchanting, rules
from testcontent import fatten as F, inventory as I, squads as SQ, services as SV
from testcontent import sidequests as S, worldfit
from playtest import fight, full_heal
CATALOG = dict(G.ITEMS)
PHASES = ('quests','world','shops','items','recipes','battle','save')

class Blocked(Exception): pass

def require(ok, message):
    if not ok: raise AssertionError(message)

def mute(*a, **kw): pass

def headless(size=(120,40)):
    s=tui.Screen(out=io.StringIO()); s.size=lambda:size; s.render=mute
    return s

class QA:
    def __init__(self,args):
        self.args=args; self.seed=args.seed; self.rows=[]; self.start=time.monotonic()
        self.natural=collections.defaultdict(set); self.fixtures=set(); self.bought=set(); self.buyable=set()
        self.recent=collections.deque(maxlen=12)
    def fresh(self,ready=True):
        g=G.Game(seed=self.seed); g._autosave=None; g._bag_overflow=None
        if ready:
            g.bag.capacity=10000; g.copper=10000000; g.started=True
        return g
    def supply(self,g,item,count=1):
        if g.bag.count(item)<count:
            n=count-g.bag.count(item)
            require(g.bag.add(item,n)==n,f'fixture failed to supply {item}')
            self.fixtures.add(item)
    def acquired(self,g,before,source):
        for name,n in g.bag.items.items():
            if n>before.get(name,0): self.natural[name].add(source)
    def check(self,g):
        require(g.copper>=0,'negative money')
        require(g.bag.used_slots<=g.bag.capacity,'bag exceeds capacity')
        for name,n in g.bag.items.items():
            require(name in G.ITEMS and isinstance(n,int) and n>0,f'invalid inventory: {name}={n}')
        for who in (g.clest,g.pine):
            for stat,(v,cap) in who.stats.items():
                require(math.isfinite(v) and math.isfinite(cap) and 0<=v<=cap,f'{who.name} {stat}: {v}/{cap}')
        for slots in g.equipment.values():
            for name in slots.values(): require(name in G.ITEMS,f'unknown equipment {name}')
        require(g.world.area.inside(g.world.x,g.world.y),f'invalid position {g.spot}')
        require(0<=lotus.state(g)['xp']<lotus.xp_to_next(g.pine.level)+1e-7,'XP outside current level')
    def case(self,category,key,fn,g=None):
        key=str(key); self.recent.append(f'{category}: {key}'); started=time.monotonic()
        r={'seed':self.seed,'category':category,'case':key}
        try:
            detail=fn()
            if g is not None: self.check(g)
            r.update(status='pass',detail=detail)
        except Blocked as e: r.update(status='blocked',detail=str(e))
        except Exception as e:
            r.update(status='fail',detail=f'{type(e).__name__}: {e}',traceback=traceback.format_exc(),recent=list(self.recent))
            if g is not None: r['state']={'spot':str(g.spot),'city':g.city,'money':g.copper,'pine_level':g.pine.level,'clock':g.clock.now(),'bag':dict(g.bag.items)}
            print(f'  FAIL {category}/{key}: {r["detail"]}',flush=True)
        r['seconds']=round(time.monotonic()-started,4); self.rows.append(r)
        return r['status']=='pass'
    def screen(self,g,size=(120,40)):
        gs=G.GameScreen(headless(size),g); g._autosave=None; g._bag_overflow=None; gs.refresh=mute
        return gs
    def strong(self,g):
        # Explicit fixture to reach deep game paths, not a balance claim.
        for attr in g.clest.attrs: g.clest.attrs[attr]=80
        g.clest.refresh(fill=True); full_heal(g)
    def unlock_crafting(self,g): g.quests[G.CRAFT_QUEST].state='done'
    def quests(self):
        g=self.fresh(); order=[]; qid='opening'
        while qid and qid in g.quests.quests and qid not in order:
            order.append(qid); qid=g.quests[qid].next
        order += [q for q in g.quests.quests if q not in order]
        for qid in order:
            q=g.quests[qid]
            def progress():
                if q.state=='locked': g.quests.start(qid,g)
                if q.state=='done': return 'already complete'
                # Exercise authored debug skips; not a claim that ordinary
                # quest objectives were completed via player input.
                before=dict(g.bag.items); g.quests.skip(qid,g)
                require(q.state=='done' and q.step==len(q.steps),'quest skip failed to finish')
                self.fixtures.update(n for n in g.bag.items if g.bag.count(n)>before.get(n,0))
                return f'{len(q.steps)} steps via authored skip path'
            self.case('quest debug progression',qid,progress,g)
        return g
    def combat_action(self,g,name,can_run=True,**kw):
        self.strong(g); band=kw.get('levels') or G.AREA_LEVELS.get(g.world.area.name)
        names=SQ.pick_pack(g,name,band); pack=SQ.make_pack(g,names,band)
        stats=fight(g,pack,max_rounds=self.args.rounds,can_run=can_run)
        result,b=stats['result'],stats['battle']; require(result!='timeout',f'battle timeout: {names}')
        drops={}
        if result=='win':
            drops=b.roll_drops(); before=dict(g.bag.items); g.register_victory(name,drops); self.acquired(g,before,'battle drops')
        elif result=='lose': g.recover_defeat()
        return result,drops
    def world(self):
        g=self.fresh(); self.strong(g); gs=self.screen(g); worldfit.generate_all(g.world)
        gs.fight=lambda name,**kw:self.combat_action(g,name,**kw)
        for area_name in G.RULES:
            area=g.world.get(area_name); print(f'  world {area_name}: {len(list(area.cells()))} patches',flush=True)
            for (x,y,side),dest in sorted(area.exits.items()):
                def link():
                    require(area.inside(x,y) and area.exit_at(x,y,side)==dest,'invalid exit')
                    require(dest in G.RULES or dest in G.CITIES,f'unknown destination {dest}')
                    if dest in G.RULES: require(area_name in g.world.get(dest).exits.values(),'no reciprocal exit')
                self.case('map links',f'{area_name}/{x},{y}/{side}',link,g)
            hunts={}
            for x,y in area.cells():
                p=area.patch(x,y); key=f'{area_name}/{x},{y}/{p.kind}'
                def explore():
                    g.go_to_patch(area_name,x,y); require(p.seen,'arrival did not reveal patch')
                    n=0
                    while p.explored<1 and n<self.args.max_explores:
                        g.go_to_patch(area_name,x,y); before=dict(g.bag.items); gs.explore(); self.acquired(g,before,'exploration'); n+=1
                    require(0<=p.explored<=1,'bad exploration progress')
                    if p.explored<1: raise Blocked(f'{p.explored:.1%} after {n} actions')
                    G.describe_patch(g,area,x,y,styled=True)
                    return f'100% after {n} actions'
                self.case('patch exploration',key,explore,g)
                for kind in sorted({G.ITEMS[n][0] for n in p.max_resources}):
                    def forage():
                        g.go_to_patch(area_name,x,y); before=dict(g.bag.items); gs.activity('foraging','forage',kind); self.acquired(g,before,'foraging')
                    self.case('forage',f'{key}/{kind}',forage,g)
                for name in p.enemies:
                    if not humans.is_human(name): hunts.setdefault(name,(x,y))
                if p.star: hunts.setdefault(p.star,(x,y))
                if p.lotus:
                    def claim():
                        g.go_to_patch(area_name,x,y); claimed=g.claim_lotus()
                        require(claimed or p.lotus_inhabitant or p.lotus_claimed,'unoccupied Lotus cannot be claimed')
                    self.case('wild lotus',key,claim,g)
                if p.kind==humans.VILLAGE:
                    self.case('village services',key,lambda:SV.village_services(humans.VILLAGES.get(area_name,'The village')),g)
            for name,(x,y) in sorted(hunts.items()):
                def hunt():
                    g.go_to_patch(area_name,x,y); p=g.world.here
                    if p.star==name and p.star_dead: return 'already defeated'
                    if name=='Flower Overgrowth' and 'Ward' not in g.pine.spells:
                        g.pine.spells.append('Ward')
                        g.pine.equip_spell('Ward')
                    before=dict(g.bag.items); gs.activity('hunting','hunt',name); self.acquired(g,before,'hunt')
                self.case('hunt',f'{area_name}/{name}',hunt,g)
            coords=next(((x,y) for x,y in area.cells() if area.patch(x,y).kind!=humans.VILLAGE),None)
            if coords:
                def camp():
                    g.go_to_patch(area_name,*coords); self.supply(g,'Wood',G.CAMP_WOOD+2)
                    if not g.camped: require(g.build_camp(),'camp failed')
                    require(g.extend_camp(1),'camp extension failed'); gs.rest(); g.spend(24*60)
                    require(not g.camped,'expired camp still active')
                self.case('camp/rest',area_name,camp,g)
        return g
    def shops(self):
        g=self.fresh(); worldfit.generate_all(g.world); self.unlock_crafting(g); self.screen(g)
        for item in ('Raw Iron Ore','Rune Shard','Kelp','Driftwood','Pond Pearl','Wood'):
            if item in G.ITEMS: self.supply(g,item,10)
        seen=set()
        def visit(key):
            def choose(menu):
                for tab in menu.tabs:
                    for opt in list(tab.options):
                        if not opt.enabled or not callable(opt.fn): continue
                        name=getattr(opt,'name',opt.label); marker=f'{key}/{tab.name}/{name}'
                        if marker in seen: continue
                        seen.add(marker)
                        buy=(name in CATALOG and not tab.name.lower().startswith('sell') and (key not in SV.SERVICE_KEYS or tab.name in ('Buy','Fuel and fibre','Metal','Carved runes','Charms')))
                        if buy: self.buyable.add(name)
                        def invoke():
                            before=dict(g.bag.items); funds=g.copper; opt.fn()
                            if buy:
                                require(g.bag.count(name)==before.get(name,0)+1,'purchase did not deliver item')
                                require(g.copper<funds,'purchase did not deduct money'); self.bought.add(name)
                            self.acquired(g,before,'purchase' if buy else 'service')
                            return {'money_delta':g.copper-funds}
                        self.case('shop offer',marker,invoke,g)
                return -1
            with patch.object(tui.TabbedMenu,'run',choose),patch.object(tui.Menu,'run',lambda m:-1):
                city.shop_screen(headless(),g,key)
        for key in sorted(set(city.STOCK)|set(SV.SERVICE_KEYS)):
            if key in city.PLACES and key not in ('guild','lotus','gate'):
                self.case('shop screen',key,lambda:visit(key),g)
        for day in range(self.args.rotation_days):
            g.spend(24*60)
            for key in ('exotic','runewright'):
                if key in city.PLACES: self.case('rotating shop',f'{key}/day {day+1}',lambda:visit(key),g)
        return g
    def items(self):
        g=self.fresh(); self.unlock_crafting(g)
        for name,(kind,rarity,desc) in CATALOG.items():
            def acquire():
                self.supply(g,name,2); require(g.bag.take(name),'bag removal failed'); require(name in g.bag.ever,'acquisition not remembered')
            self.case('catalog inventory',name,acquire,g)
            if lotus.consumable(name):
                def eat():
                    n=0; total=0
                    while lotus.xp_for(g,name,rarity,lotus.state(g)['consumed'].get(name,0))>0:
                        if n>=self.args.max_consume: raise Blocked(f'XP still positive after {n} uses')
                        self.supply(g,name); times=lotus.state(g)['consumed'].get(name,0)
                        expected=lotus.xp_for(g,name,rarity,times); require(g.bag.take(name),'item not removed')
                        gained,levels=lotus.consume(g,name,rarity)
                        require(abs(gained-expected)<1e-7,'XP differs from preview'); require(lotus.state(g)['consumed'][name]==times+1,'consume history wrong')
                        total+=gained; n+=1; g.spend(lotus.CONSUME['minutes'])
                    return {'uses':n,'xp':round(total,2),'next_xp':0}
                self.case('lotus to zero XP',name,eat,g)
            if kind=='Food' or name in G.FOODS:
                for who in (g.clest,g.pine):
                    def feed():
                        self.supply(g,name); before=g.bag.count(name)
                        require(g.feed(who.name,name),'food use rejected'); require(g.bag.count(name)==before-1,'wrong food count'); g.spend(10)
                    self.case('feed',f'{name}/{who.name}',feed,g)
            if name in G.EQUIP:
                def equip():
                    self.supply(g,name); require(I.equip_gear(g,name,G.EQUIP[name]),'equip failed'); require(g.equipment['Clest'][G.EQUIP[name]]==name,'wrong equipment')
                self.case('equip',name,equip,g)
            if name in F.BAGS:
                def bag():
                    h=self.fresh(); self.supply(h,name); require(F.equip_bag(h,name),'bag equip failed')
                    require(name in F.bags_on(h),'equipped bag missing'); require(I.change_bag(h,0,None),'unequip failed'); self.check(h)
                self.case('bag equip/unequip',name,bag)
            if name in F.OILS or name in F.REPELLENTS:
                def apply():
                    self.supply(g,name); before=g.bag.count(name); result=F.apply_oil(g,name) if name in F.OILS else F.light(g,name)
                    require(result and g.bag.count(name)==before-1,'item application failed')
                self.case('oil/repellent',name,apply,g)
            if kind=='Rune':
                def rune():
                    h=self.fresh(); self.supply(h,name,3)
                    for rank in range(3):
                        reason=F.can_learn_rune(h,name)
                        if reason:
                            if rank==0: raise Blocked(reason)
                            break
                        require(F.learn_rune_item(h,name),'rune use failed')
                    self.check(h); return F.can_learn_rune(h,name)
                self.case('learn rune',name,rune)
            if name in combat.BATTLE_ITEMS:
                def use_battle():
                    h=self.fresh(); self.supply(h,name); b=combat.Battle(h,combat.make_enemy('Bark Sprite',h.rng)); b.say=mute
                    for who in (h.clest,h.pine):
                        for stat,v in who.stats.items(): v[0]=max(1,v[1]//2)
                    before=h.bag.count(name); SQ.item_on(b,name,h.clest if SQ.item_for_ally(name) else b.enemy)
                    require(h.bag.count(name)==before-1,'battle item not consumed'); b.finish(); self.check(h)
                self.case('battle item',name,use_battle)
            if name in combat.BATTLE_ITEMS and SQ.item_for_ally(name):
                for who in (g.clest,g.pine):
                    def recover():
                        self.supply(g,name)
                        for v in who.stats.values(): v[0]=max(1,v[1]//2)
                        if not I.recoveries(name,who): raise Blocked('not applicable to these stats')
                        before=g.bag.count(name); require(I.recover(g,name,who),'recovery failed'); require(g.bag.count(name)==before-1,'recovery item not consumed')
                    self.case('inventory recovery',f'{name}/{who.name}',recover,g)
            if kind!='Quest':
                def sell():
                    self.supply(g,name); price=SV._price(name)
                    if not price: raise Blocked('not sellable')
                    before=g.bag.count(name); require(g.sell_to_trader(name,price),'sale rejected'); require(g.bag.count(name)==before-1,'sale did not remove item')
                self.case('sell to trader',name,sell,g)
        def full_bag():
            h=self.fresh(False); h.bag.capacity=h.bag.used_slots; require(h.bag.add('Health Potion')==0,'full bag accepted unstackable item')
        self.case('inventory boundary','full bag',full_bag)
        return g
    def recipes(self):
        g=self.fresh(); self.unlock_crafting(g); gs=self.screen(g)
        g.go_to_patch('Lush Expanse',*next(iter(g.world.get('Lush Expanse').cells())))
        self.supply(g,'Wood',G.CAMP_WOOD+10)
        if not g.camped: g.build_camp()
        for name,recipe in G.RECIPES.items():
            def cook():
                for item,n in recipe['needs'].items(): self.supply(g,item,n)
                if not g.camped: self.supply(g,'Wood',G.CAMP_WOOD); g.build_camp()
                if g.camp_remaining()<recipe.get('minutes',30)*60: self.supply(g,'Wood',10); g.extend_camp(10)
                g.discover_recipes(False); before=dict(g.bag.items); chosen=[]
                def select(menu):
                    for opt in menu.options:
                        if getattr(opt,'name','')==name and opt.enabled: chosen.append(name); opt.fn(); break
                    return -1
                with patch.object(tui.Menu,'run',select),patch.object(tui.NumberTicker,'run',lambda t:1): gs.cook()
                require(chosen,'recipe not in menu'); require(g.bag.count(name)==before.get(name,0)+1,'cooked food missing'); self.acquired(g,before,'cooking')
            self.case('cook recipe',name,cook,g)
        for name,recipe in G.CRAFT_RECIPES.items():
            def craft():
                for item,n in recipe['needs'].items(): self.supply(g,item,n)
                g.discover_recipes(False); before=dict(g.bag.items)
                require(g.craft(name,1)==1,'craft returned no item'); require(g.bag.count(name)==before.get(name,0)+1,'crafted item missing')
                for i,n in recipe['needs'].items(): require(g.bag.count(i)==before.get(i,0)-n,f'wrong ingredient cost: {i}')
                self.acquired(g,before,'crafting')
            self.case('craft recipe',name,craft,g)
        for name,needs in lotus.RUNE_RECIPES.items():
            def fuse():
                for item,n in needs.items(): self.supply(g,item,n)
                before=dict(g.bag.items); require(F.fuse_rune(g,name),'fusion rejected'); require(g.bag.count(name)==before.get(name,0)+1,'fused rune missing'); self.acquired(g,before,'rune fusion')
            self.case('fuse rune',name,fuse,g)
        for name,(kind,_,_) in CATALOG.items():
            if kind!='Material': continue
            def enchant():
                h=self.fresh(); self.supply(h,'Sword'); self.supply(h,name); require(enchanting.enchant(h,'Sword',name,h.rng),'enchant failed'); self.check(h)
            self.case('enchant material',name,enchant)
        return g
    def battle(self):
        for weapon in G.STARTING_WEAPONS:
            def startup():
                h=G.Game(seed=self.seed,weapon=weapon); require(h.bag.count(weapon)>0,'chosen starting weapon missing'); self.check(h)
            self.case('starting weapon',weapon,startup)
        for name in sorted(combat.ENEMIES):
            def encounter():
                h=self.fresh(); self.strong(h); names=[name]+list(SQ.ADDS.get(name,()))[:2]
                pack=SQ.make_pack(h,names,None); st=fight(h,pack,max_rounds=self.args.rounds)
                require(st['result']!='timeout','combat stalled')
                if st['result']=='win':
                    before=dict(h.bag.items); h.register_victory(name,st['battle'].roll_drops()); self.acquired(h,before,'enemy drops')
                elif st['result']=='lose': h.recover_defeat()
                self.check(h); return st['result']
            self.case('enemy encounter',name,encounter)
        for count in (1,2,3):
            for size in ((80,24),(120,40),(166,42)):
                def render():
                    h=self.fresh(); gs=self.screen(h,size); group=SQ.make_pack(h,['Bark Sprite','Dust Sprite','Thistle Bee'][:count],(2,4)); b=combat.Battle(h,group); b.say=mute
                    view=combat.BattleScreen(gs.scr,gs,b)
                    try:
                        view.draw(); cells=gs.scr._compose(*size); require(len(cells)==size[1] and all(len(r)==size[0] for r in cells),'invalid screen dimensions')
                    finally: view.close(); b.finish()
                self.case('battle render',f'{count} enemies/{size[0]}x{size[1]}',render)
        def defeat():
            h=self.fresh(); h.clest.stats['HP'][0]=0; h.recover_defeat(); require(h.city==h.last_city and h.clest.alive and h.pine.alive,'defeat recovery failed'); self.check(h)
        self.case('combat branch','defeat recovery',defeat)
    def save(self,g):
        def roundtrip():
            before=(g.copper,dict(g.bag.items),g.pine.level,tuple(g.spot),lotus.state(g)['xp'])
            saving.save(g); h=saving.load(); after=(h.copper,dict(h.bag.items),h.pine.level,tuple(h.spot),lotus.state(h)['xp'])
            require(before==after,'save/load changed inventory, money, position or XP'); self.check(h)
        self.case('save roundtrip','current checkpoint',roundtrip,g)
    def report(self):
        totals=collections.Counter(r['status'] for r in self.rows); coverage={}
        for r in self.rows:
            category=r['category']; counts=coverage.setdefault(category,{'pass':0,'fail':0,'blocked':0}); counts[r['status']]+=1
        return {'seconds':round(time.monotonic()-self.start,2),'totals':dict(totals),'coverage':coverage,'catalog_items':len(CATALOG),
                'acquired_by_actions':{n:sorted(v) for n,v in sorted(self.natural.items())},'not_acquired_by_actions':sorted(set(CATALOG)-set(self.natural)),
                'fixture_items':sorted(self.fixtures),'buyable_seen':sorted(self.buyable),'bought':sorted(self.bought),'buyable_not_bought':sorted(self.buyable-self.bought),'cases':self.rows}

def write_report(runner,args):
    report=runner.report(); output=Path(args.report).resolve(); output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
    lines=['KEPTSOUGHT QA COVERAGE REPORT',f'Cases: {report["totals"]}',f'Catalog: {report["catalog_items"]} items; obtained by actions: {len(report["acquired_by_actions"])}; fixture items: {len(report["fixture_items"])}',f'Bought {len(report["bought"])}/{len(report["buyable_seen"])} distinct observed buyable items','','Coverage:']
    lines += [f'  {k}: {v["pass"]} passed, {v["fail"]} failed, {v["blocked"]} blocked' for k,v in sorted(report['coverage'].items())]
    lines += ['', 'Failures and blockers:']+[f'  [{r["status"].upper()}] seed {r["seed"]} {r["category"]}/{r["case"]}: {r.get("detail")}' for r in report['cases'] if r['status']!='pass']
    lines += ['', 'Catalog not obtained by gameplay actions:', ', '.join(report['not_acquired_by_actions']) or '(none)', '', 'Coverage is bounded by seeds and limits. Quests use debug skips; fixtures supply resources, money and combat strength. Not every possible player input sequence is covered.']
    output.with_suffix('.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8'); print('\n'.join(lines[:5]),flush=True); print(f'Reports: {output} and {output.with_suffix(".txt")}',flush=True)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--seed',type=int,default=1); p.add_argument('--seeds',type=int,default=1)
    p.add_argument('--only',nargs='+',choices=PHASES,default=list(PHASES)); p.add_argument('--max-explores',type=int,default=40); p.add_argument('--max-consume',type=int,default=200); p.add_argument('--rotation-days',type=int,default=56); p.add_argument('--rounds',type=int,default=100); p.add_argument('--report',default=str(ROOT/'bots'/'results'/'qa_report.json'))
    args=p.parse_args()
    if min(args.seeds,args.max_explores,args.max_consume,args.rounds)<1 or args.rotation_days<0: p.error('limits must be positive (rotation days can be zero)')
    runner=QA(args)
    try:
        with tempfile.TemporaryDirectory(prefix='keptsought-qa-') as tmp, contextlib.ExitStack() as stack:
            for attr,value in {'DIR':tmp,'RUN':os.path.join(tmp,'run.json'),'PROGRESS':os.path.join(tmp,'progress.json')}.items(): stack.enter_context(patch.object(saving,attr,value))
            for name in ('sfx','notify','toast','report','wait'): stack.enter_context(patch.object(tui,name,mute))
            stack.enter_context(patch.object(tui,'report_choice',lambda *a,**kw:True)); stack.enter_context(patch.object(tui,'confirm',lambda *a,**kw:False))
            for seed in range(args.seed,args.seed+args.seeds):
                runner.seed=seed; random.seed(seed); last=runner.fresh()
                for phase in args.only:
                    print(f'QA seed {seed}: {phase}',flush=True)
                    if phase=='save': runner.save(last); continue
                    def run_phase():
                        nonlocal last
                        result=getattr(runner,phase)()
                        if result is not None: last=result
                    runner.case('phase',phase,run_phase)
    except KeyboardInterrupt: print('Interrupted: writing partial report.',flush=True)
    finally: report=write_report(runner,args)
    return 1 if report['totals'].get('fail') else 0

if __name__=='__main__': raise SystemExit(main())
