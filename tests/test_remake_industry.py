"""Real 208 map. Check committed orders and isolated ten-day boundary conditions."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake import (diplomacy, command_books, dynamic_diplomacy, industry as ind,
                    industry_ai, merchandise as trade, shipyards, strategy as st)
from remake.errors import GameError
from remake.session import CampaignSession


class ProductAtlas(unittest.TestCase):
    def test_static_traits_once_per_catalog_and_world(self):
        session=CampaignSession([ROOT/'game/data/campaigns/184-02.json'],record_journal=False)
        base=session.game.catalog
        with patch.object(ind,'region',wraps=ind.region) as lookup:
            core=base.local_products
            self.assertIs(base.local_products, core)
            self.assertEqual(lookup.call_count,len(base.map_cities))
            self.assertNotIn('zhouhu',core)
            world=session.world_catalog(base)
            full=world.local_products
            self.assertIs(world.local_products,full)
            self.assertEqual(lookup.call_count,len(core)+len(full))
            self.assertTrue(full['zhouhu']['oxen'])
            self.assertTrue(full['jiaozhi']['pony'])
            self.assertIn('salt',full['shujun']['raw'])
            self.assertEqual(full['wuwei']['horses'],3)
            self.assertEqual(full['henan']['product'],'tools')
            self.assertIn('iron',full['henan']['raw'])
            self.assertTrue(full['wujun']['shipwright'])
            self.assertEqual(core['henan'],full['henan'])


class Industry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rules=json.loads((ROOT/'docs/verification/map-567/rules.json').read_text())
        cls.ss=CampaignSession([ROOT/'game/data/campaigns/208-10.json'],record_journal=False)
        cls.ss.command('new',dict(rules,full_world=True,agriculture=5,cattle_freight=True,
                                  faction='shu',seed=2026),0)
        cls.legacy=cls.ss.export_save(compact=True)
        cls.ss.command('strategy',dict(city='jiangxia',action='industry',op='enable',stage=7),cls.ss.revision)
        cls.full=cls.ss.export_save(compact=True)

    def setUp(self):
        self.load(self.full)

    def load(self,save):
        self.ss.load_save(save,self.ss.revision)
        self.g=self.ss.game
        self.refresh()

    def refresh(self):
        self.s=self.g.state
        self.c=self.s.cities['jiangxia']
        self.p=ind.pool(self.s)
        if self.p:
            self.council=self.s.extension[st.KEY]
            self.r=self.p['towns'][self.c.id]

    def order(self,op,**kw):
        self.g.command('strategy',dict(city='jiangxia',action='industry',op=op,**kw),self.g.revision)
        self.refresh()

    def reload(self):
        save=self.ss.export_save(compact=True)
        self.load(save)
        self.assertEqual(self.ss.export_save(compact=True),save)

    def quotes(self,g='timber',direction='buy'):
        return trade.inquiry(self.g,self.s,self.c.id,g,1,direction)

    def step(self):
        ind.tick(self.g,self.s,self.council,None)
        self.s.turn+=1

    def test_upgrade_once_and_reload_each_stage(self):
        self.load(self.legacy)
        self.assertIsNone(self.p)
        for stage in range(3,8):
            self.order('enable',stage=stage)
            self.reload()
            self.assertEqual(self.p['stage'],stage)
            self.assertEqual(ind.stock(self.r,'timber'),3 if stage>=4 else 0)
            with self.assertRaises(GameError):
                self.order('enable',stage=stage)
        with self.assertRaises(GameError):
            self.g.command('strategy',dict(city=self.c.id,action='workshop'),self.g.revision)

    def test_ranch_and_actual_cavalry(self):
        c=self.s.cities['wuwei']
        r=self.p['towns'][c.id]
        before=c.gold,c.grain
        with patch.object(command_books,'spend') as paid:
            ind.ranch(self.s,c,self.p,r,'raise',3)
            self.assertEqual((before[0]-c.gold,before[1]-c.grain),(108,150))
            with self.assertRaises(GameError):
                ind.ranch(self.s,c,self.p,r,'raise',1)
            ind.issue(self.s,c,self.p,r,'horses',3)
            ind.ranch(self.s,c,self.p,r,'breed',2)
            self.assertEqual(paid.call_count,3)
        self.s.year+=1
        self.s.month-=1
        ind.synchronize(self.s,self.council)
        self.assertEqual(r['mature'],0)
        self.s.month+=1
        for _ in range(2):
            ind.synchronize(self.s,self.council)
        self.assertEqual((r['mature'],r['raised']),(2,0))
        battle=dict(id=9,source=c.id,target='jiangxia',attackers=[dict(id=1)],defenders=[dict(id=2)])
        row=dict(actor=1,target=2,mode='siege',units=[dict(side='attackers',troops=150,kind='cavalry')])
        for _ in range(2):
            ind.arm_battle(self.s,battle,row)
        self.assertEqual(r['consumed'],{'horses':3})
        self.assertEqual(ind.equipped_damage(self.s,1,2,'cavalry','infantry',100),110)
        self.assertEqual(ind.equipped_damage(self.s,1,2,'infantry','infantry',100),100)

    def test_workshop_clock_and_technology(self):
        self.r.update(master=self.c.roster.officer_ids[0],level=3)
        ind.change(self.r,'iron',1)
        for g,year in [('woodox',231),('horsecart',234),('catapult',200)]:
            for offset in (-1,0):
                self.s.year=year+offset
                b=ind.blueprint(self.g,self.s,self.p,self.c,self.r,g,set())
                self.assertEqual(b['ready'],offset==0)
                self.assertFalse(b['known'])
        self.assertFalse(ind.blueprint(self.g,self.s,self.p,self.c,self.r,'vine',set())['allowed'])
        self.s.year=208
        self.order('craft',good='tools')
        self.assertEqual(self.r['stock'],{'timber':2})
        self.reload()
        self.step()
        self.s.turn-=1
        with patch.object(trade,'advance') as advance:
            self.step()
            advance.assert_not_called()
        self.assertEqual(self.r['works'][0]['left'],10)
        self.step()
        self.assertEqual(ind.stock(self.r,'tools'),1)
        self.assertEqual(self.r['consumed'],dict(iron=1,timber=1))

    def test_quotation_reuse_fresh_check_and_failure_rollback(self):
        initial=self.ss.export_save(compact=True)
        with patch.object(self.g,'_known_routes',wraps=self.g._known_routes) as scan:
            q=next(q for q in self.quotes() if q['source']=='wuchang' and not q['payment'])
            self.assertEqual(scan.call_count,1)
        self.assertEqual(initial,self.ss.export_save(compact=True))
        with self.assertRaises(GameError):
            self.order('buy',bid=dict(q,cash=0),aid='',escort=False)
        self.assertEqual(initial,self.ss.export_save(compact=True))
        self.order('buy',bid=q,aid='',escort=False)
        self.reload()
        self.assertEqual(ind.stock(self.r,'timber'),3)
        self.assertEqual(self.p['towns']['wuchang']['used']['timber'],1)
        self.p['towns']['wuchang']['stock'].pop('timber')
        with self.assertRaises(GameError):
            self.order('buy',bid=q,aid='',escort=False)
        self.assertEqual(len(self.p['orders']),1)
        self.assertNotIn('wuchang',[q['source'] for q in self.quotes()])

    def test_swap_waits_for_both_cargoes(self):
        q=next(q for q in self.quotes() if q['payment']=='grain' and q['source']=='poyang'
               and q['cargo'][0]['days']<40<q['cargo'][1]['days'])
        buyer,seller=self.c,self.s.cities[q['source']]
        money=buyer.gold,seller.gold,seller.grain
        trade.dispatch(self.s,self.p,q,True)
        self.assertEqual(buyer.gold,money[0]-q['fee']-q['cash']-5)
        with patch.object(dynamic_diplomacy,'record_trade') as event:
            for _ in range(4):
                self.step()
            self.assertEqual((seller.gold,seller.grain,ind.stock(self.r,'timber')),(*money[1:],3))
            self.assertEqual(self.p['orders'][0]['cargo'][0]['node'],buyer.id)
            self.step()
            self.step()
            event.assert_called_once()
        self.assertEqual((seller.gold,seller.grain),(money[1]+q['cash'],money[2]+100*q['units']))
        self.assertEqual((ind.stock(self.r,'timber'),self.p['carrier']),(4,q['fee']+5))
        self.assertEqual(len(self.p['archive']),1)

    def test_recall_and_lost_city(self):
        q=next(q for q in self.quotes() if q['source']=='wuchang' and not q['payment'])
        before=self.c.gold
        trade.dispatch(self.s,self.p,q)
        self.s.cities['wuchang'].owner='wei'
        self.step()
        self.step()
        self.assertEqual(self.p['orders'][0]['reason'],'ownership')
        trade.execute(self.g,self.s,self.p,self.c,dict(city=self.c.id,action='industry',op='recall',id=1))
        self.step()
        self.assertTrue(self.p['archive'][0]['returned'])
        self.assertEqual(self.c.gold,before)
        self.assertEqual(ind.stock(self.r,'timber'),3)
        self.assertEqual(ind.stock(self.p['towns']['wuchang'],'timber'),2)

    def test_ship_export_directed_water_and_payment(self):
        ind.change(self.r,'barge',1)
        self.assertEqual(self.quotes('barge','sell'),[])
        self.order('policy',good='barge',partner='wu',limit=1,reserve=0,profit=0)
        q=next(q for q in self.quotes('barge','sell') if q['target']=='wuchang')
        self.assertTrue(all(step['mode']=='river' for step in q['cargo'][0]['legs']))
        gold=self.c.gold
        self.order('sell',bid=q,aid='',escort=False)
        self.reload()
        self.assertEqual((self.c.gold,ind.stock(self.r,'barge')),(gold,0))
        for _ in range(4):
            self.step()
        self.assertEqual(ind.stock(self.p['towns']['wuchang'],'barge'),1)
        self.assertEqual(self.c.gold,gold+q['cash'])
        self.assertFalse(self.council['fleets'])

    def test_two_fleets_one_engagement_and_retirement(self):
        self.r['yard']=3
        plan=shipyards.plans(self.s,self.p,self.c.id,{'river'},{})
        self.assertEqual(plan['fighter']['days'],40)
        self.assertNotIn('ocean',plan)
        ind.change(self.r,'fighter',2)
        reserves=self.c.reserves
        ids=self.c.roster.officer_ids[:2]
        for actor in ids:
            self.order('ship',task='commission',hull='fighter',actor=actor)
        self.reload()
        self.assertEqual(self.c.reserves,reserves-40)
        a,b=self.council['fleets']
        def task(key,op,**data):
            shipyards.execute(self.g,self.s,self.council,self.p,self.c,
                              dict(city=self.c.id,action='industry',op='ship',fleet=key,task=op,**data))
        task(a,'seal')
        task(a,'seal')
        route=next(v for v in st.lanes(self.g,self.s).values() if st.other(v,self.c.id)=='changsha')
        with patch.object(command_books,'spend'),patch.object(st,'hostile',return_value=True):
            for key in (a,b):
                task(key,'sail',mission='blockade',route=route['id'])
                self.council['fleets'][key]['remaining']=1
            with patch.object(shipyards,'engagement',wraps=shipyards.engagement) as battle:
                shipyards.navy(self.g,self.s,self.council,[route])
                battle.assert_called_once()
            for key in (a,b):
                task(key,'return')
                task(key,'repair')
            task(a,'store')
            task(b,'scrap')
        self.assertEqual(self.c.reserves,reserves)
        self.assertEqual(ind.stock(self.r,'fighter'),1)
        self.assertFalse(self.council['fleets'])

    def test_ai_guard_and_currency_schedule(self):
        for owner,year,mode in [('wei',221,'grain_silk'),('wei',227,'wuzhu'),('shu',215,'hundred'),
                                ('wu',236,'five_hundred'),('wu',238,'thousand'),('wu',246,'repeal')]:
            self.assertEqual(trade.currency(owner,year*100+10,True,True),mode)
            self.assertEqual(trade.currency(owner,year*100+10,True,False),'gold')
        self.assertEqual(trade.currency('shu',22001,False,True),'gold')
        self.s.day=21
        with patch.object(self.g,'_march_ids',wraps=self.g._march_ids) as absent:
            industry_ai.plan(self.g,self.s,self.council)
            snap=deepcopy(self.p)
            calls=absent.call_count
            industry_ai.plan(self.g,self.s,self.council)
            self.assertEqual(calls,absent.call_count)
            self.assertGreater(calls,0)
            self.assertEqual(self.p,snap)
        self.assertEqual(self.r['spent'],0)
        self.assertTrue(any(r['spent'] for r in self.p['towns'].values()))

    def test_worker_direction_and_stale_rejection(self):
        from remake.browser_runtime import BrowserRuntime
        runtime=BrowserRuntime.__new__(BrowserRuntime)
        runtime.session=self.ss
        query='/api/industry?city=jiangxia&good=timber&count=1&direction=buy&revision='+str(self.ss.revision)
        before=self.ss.export_save(compact=True)
        result=runtime._dispatch(query,'GET',None)
        self.assertTrue(result['offers'])
        for suffix in ('&direction=sell','&bogus=1'):
            with self.assertRaises(GameError):
                runtime._dispatch(query+suffix,'GET',None)
        for broken in (query.replace('=buy','=bad'),query.replace('=1&direction','=0&direction')):
            with self.assertRaises(GameError):
                runtime._dispatch(broken,'GET',None)
        self.assertEqual(before,self.ss.export_save(compact=True))
        self.ss.command('strategy',dict(city=self.c.id,action='industry',op='upgrade'),self.ss.revision)
        with self.assertRaises(GameError):
            runtime._dispatch(query,'GET',None)

    def test_legacy_ship_and_works_preserve_existing_assets(self):
        self.load(self.legacy)
        cap=self.c.roster.officer_ids[0]
        self.g.command('strategy',dict(city=self.c.id,action='build',captain=cap,hull='fighter'),self.g.revision)
        self.refresh()
        council=self.s.extension[st.KEY]
        council['fleets'][self.c.id]['hp']=60
        council['works']={self.c.id:dict(level=2,owner=self.c.owner,stock=11,target='',buyer='')}
        self.order('enable',stage=5)
        self.reload()
        self.assertNotIn('works',self.council)
        self.assertEqual((self.r['level'],ind.stock(self.r,'timber')),(2,12))
        f=self.council['fleets'][self.c.id]
        self.assertEqual((f['hp'],f['captain'],f['crew'],f['base']),(60,cap,0,self.c.id))
        self.assertEqual(self.r['yard'],2)

    def test_real_ship_construction_and_capture_records_crew_loss_only_once(self):
        before=self.c.gold
        self.order('ship',task='build',hull='scout')
        self.assertEqual(self.c.gold,before-52)
        self.assertEqual(ind.stock(self.r,'timber'),2)
        self.assertEqual(ind.stock(self.r,'scout'),0)
        self.reload()
        self.step()
        self.assertEqual(ind.stock(self.r,'scout'),0)
        self.step()
        self.assertEqual(ind.stock(self.r,'scout'),1)
        with patch.object(command_books,'spend'):
            shipyards.commission(self.s,self.council,self.p,self.c,'scout',self.c.roster.officer_ids[0],set())
        old=self.s.soldiers['lost']
        self.c.owner='wei'
        for _ in range(2):
            ind.synchronize(self.s,self.council)
        self.assertEqual(self.s.soldiers['lost'],old+shipyards.CREW)
        self.assertEqual(self.p['losses'],{'scout':1})

    def test_friendly_ai_excess_ship_requires_berth_and_local_guard(self):
        c=self.s.cities['wuchang']
        r=self.p['towns'][c.id]
        r['yard']=2
        ind.change(r,'fighter',2)
        self.assertFalse(self.quotes('fighter'))
        ind.change(r,'barge',1)
        c.reserves+=120
        with patch.object(command_books,'spend'):
            shipyards.commission(self.s,self.council,self.p,c,'barge',c.roster.officer_ids[0],set())
        q=next(v for v in self.quotes('fighter') if v['source']==c.id)
        self.assertEqual({x['mode'] for x in q['cargo'][0]['legs']},{'river'})
        trade.dispatch(self.s,self.p,q)
        self.assertFalse(self.quotes('fighter'))
        for _ in range(5):
            self.step()
        self.assertEqual(ind.stock(self.r,'fighter'),1)
        self.assertEqual(len(self.council['fleets']),1)

    def test_explicit_shortage_and_authorized_automatic_purchase(self):
        self.s.day=21
        self.c.gold=3000
        self.c.grain=30000
        self.r['auto']=True
        src=self.p['towns']['wuchang']
        ind.change(src,'horses',2)
        before=self.c.gold
        industry_ai.plan(self.g,self.s,self.council)
        orders=[q for q in self.p['orders'] if q['target']==self.c.id]
        self.assertEqual(len(orders),1)
        self.assertEqual(orders[0]['cargo'][0]['good'],'horses')
        self.assertEqual(ind.stock(self.r,'horses'),0)
        self.assertLess(self.c.gold,before)
        self.assertEqual(src['used']['horses'],1)
        self.assertEqual(ind.stock(src,'horses')+src['arms'].get('horses',0),1)
        for _ in range(3):
            self.step()
        self.assertEqual(ind.stock(self.r,'horses'),1)

    def test_hold_until_original_city_is_recovered(self):
        city=self.s.cities['wuchang']
        city.owner='wei'
        trade.put(self.s,self.p,'wu',city.id,'timber',1)
        self.step()
        self.assertEqual(self.p['unclaimed'],{'wu|wuchang|timber':1})
        city.owner='wu'
        self.step()
        self.step()
        self.assertEqual(self.p['unclaimed'],{})
        self.assertEqual(ind.stock(self.p['towns'][city.id],'timber'),4)

    def test_guard_machines_and_no_free_goods_for_controlled_ports(self):
        options=self.quotes()
        q=next(v for v in options if len(v['cargo'][0]['legs'])>1 and not v['payment']
               and v['fee']>=3 and any(a['mode']=='land' for a in v['cargo'][0]['legs']))
        ind.change(self.r,'pack',1)
        before=self.c.gold
        trade.dispatch(self.s,self.p,q,False,'pack')
        self.assertEqual(self.c.gold,before-q['cash']-q['fee']+min(q['fee']//3,10))
        self.assertEqual(self.r['consumed']['pack'],1)
        self.step()
        order=self.p['orders'][0]
        self.assertEqual((order['reason'],order['cargo'][0]['elapsed']),('guard',0))
        self.step()
        self.assertEqual(order['cargo'][0]['elapsed'],10)
