"""Orders use real campaign transactions, including restores and stale revisions."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import command_books, strategy, route_network, military_map
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError


class Council(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def setUp(self):
        self.start('shu')

    def start(self, owner):
        self.game = Campaign(self.catalog)
        self.initial = self.game.command('new', dict(seed=2026, faction=owner), 0)

    @property
    def pool(self):
        return self.game.state.extension[strategy.KEY]

    def overview(self):
        return military_map.snapshot(self.game,self.game.state,self.game.revision)['council']

    def order(self, action, city='jiangxia', **args):
        return self.game.command('strategy', dict(action=action,city=city,**args), self.game.revision)

    def resume(self):
        save = self.game.export_save(compact=True)
        expected = self.game.export_save()
        self.game = Campaign(self.catalog)
        self.game.load_save(save, 0)
        self.assertEqual(self.game.export_save(),expected)

    def advance(self):
        for kind in ('end_turn','ai','arrivals'):
            if kind=='end_turn' or self.game.state.phase==kind:
                self.game.command(kind, {'turn':self.game.state.turn} if kind=='ai' else {}, self.game.revision)

    def fleet(self):
        self.order('build',captain=999,hull='tower')
        self.order('sail',mission='blockade',route='nanjun:jiangxia:river')

    def test_one_way_water_and_shared_monthly_routes(self):
        self.order('build',captain=999,hull='tower')
        self.order('workshop')
        state=self.game.state
        before=self.game.export_save()
        river=dict(strategy.lanes(self.game,state)['nanjun:jiangxia:river'],one_way=True)
        with patch.object(self.game,'_known_routes',return_value=[river]):
            self.assertNotIn('jiangxia',self.overview()['ports'])
            with self.assertRaises(GameError):
                self.order('sail',mission='blockade',route=river['id'])
        self.assertEqual(before,self.game.export_save())
        state.day=21
        with patch.object(self.game,'_known_routes',wraps=self.game._known_routes) as roads:
            strategy.settle(self.game,state)
            self.assertEqual(roads.call_count,1)
            self.assertEqual(self.pool['works']['jiangxia']['stock'],1)

    def test_port_and_revision(self):
        before=self.game.export_save()
        self.assertEqual(len(self.overview()['ports']['jiangxia']),6)
        with self.assertRaises(GameError):
            self.order('build',captain=999,hull='ocean')
        self.assertEqual(self.game.export_save(),before)
        self.fleet()
        expected=self.game.export_save()
        with self.assertRaises(GameError):
            self.game.command('strategy',dict(action='stand_down',city='jiangxia'),self.game.revision-1)
        self.game.view()
        self.assertEqual(self.game.export_save(),expected)
        self.resume()
        self.assertEqual(self.pool['fleets']['jiangxia']['mission'],'blockade')
        self.advance()
        self.assertEqual(self.pool['settled'],1)
        self.resume()

    def test_survey_patrol_counterorders_once_and_restore(self):
        from remake import naval_battle
        self.game.command('new', dict(seed=2026, faction='shu', battle_rules_version=536), self.game.revision)
        self.fleet()
        self.order('maneuver', formation='linked', order='volley')
        state = self.game.state
        strategy.plan(self.game, state)
        guard = self.pool['fleets']['nanjun']
        self.assertEqual(guard['mission'], 'patrol')
        self.assertIn(guard['formation'], naval_battle.FORMATIONS)
        self.assertIn(guard['order'], naval_battle.ORDERS)
        self.pool['fleets']['jiangxia']['remaining'] = 1
        with patch.object(naval_battle, 'resolve', wraps=naval_battle.resolve) as resolve:
            strategy.settle(self.game, state)
            report = deepcopy(self.pool['water_battles'])
            self.assertEqual(len(report), 1)
            self.assertGreater(report[0]['dealt'], 0)
            self.resume()
            strategy.settle(self.game, self.game.state)
            self.assertEqual(resolve.call_count, 1)
            self.assertEqual(self.pool['water_battles'], report)

    def test_blockade_and_recall(self):
        self.fleet()
        state=self.game.state
        self.pool['fleets']['jiangxia']['remaining']=1
        with patch.object(self.game,'_known_routes',wraps=self.game._known_routes) as lanes:
            strategy.settle(self.game,state)
            saved=self.game.export_save()
            strategy.settle(self.game,state)
            self.assertEqual(self.game.export_save(),saved)
            self.assertEqual(lanes.call_count,1)
        self.assertIn('nanjun:jiangxia:river',route_network.denied(self.game,state,'wei'))
        self.assertNotIn('nanjun:jiangxia:river',strategy.closures(state,'shu'))
        self.order('stand_down')
        self.assertFalse(strategy.closures(self.game.state,'wei'))

    def test_cancel_interruption_and_capture(self):
        self.fleet()
        with patch.object(self.game,'_known_routes',return_value=[]):
            strategy.settle(self.game,self.game.state)
        self.assertEqual(self.pool['reports'][-1]['kind'],'returned')
        self.game.state.cities['jiangxia'].owner='wei'
        strategy.navy(self.game,self.game.state,self.pool)
        self.assertFalse(self.pool['fleets'])

    def test_foreign_command_and_bad_save(self):
        with self.assertRaises(GameError):
            self.order('build','nanjun',captain=999,hull='barge')
        self.fleet()
        bad=self.game.export_save()
        bad['state']['extension'][strategy.KEY]['fleets']['jiangxia']['hp']=200
        del bad['checksum']
        bad['checksum']=digest(bad)
        with self.assertRaises(GameError):
            self.game.load_save(bad,self.game.revision)

    def district(self,policy='guard',grain=5000):
        self.order('district',leader=999,members=['jiangxia'],policy=policy,
                   reserve=15000,grain=grain,objective='nanjun' if policy=='attack' else '')

    def test_district_guard_and_limit(self):
        self.district()
        self.resume()
        def strength():
            c=self.game.state.cities['jiangxia']
            return c.reserves+sum(self.game.state.officers[i].troops for i in c.roster.officer_ids)
        saved = strength()
        before = command_books.remaining(self.game.state,'shu')
        self.game.command('end_turn',{},self.game.revision)
        self.assertEqual(strength(),saved+100)
        self.assertEqual(command_books.remaining(self.game.state,'shu'),before-1)
        self.assertEqual(self.pool['reports'][-1]['kind'],'guard')
        self.resume()

    def test_district_floor_and_disband(self):
        self.district(grain=999999)
        with self.assertRaises(GameError):
            self.order('district',leader=999,members=['jiangxia','nanjun'],policy='guard',
                       reserve=500,grain=0,objective='')
        self.order('disband')
        self.assertFalse(self.pool['districts'])
        self.district(grain=999999)
        before=command_books.remaining(self.game.state,'shu')
        self.game.command('end_turn',{},self.game.revision)
        self.assertEqual(command_books.remaining(self.game.state,'shu'),before)
        self.assertEqual(self.pool['reports'][-1]['kind'],'deferred')

    def test_district_farm(self):
        self.district('farm')
        self.game.command('end_turn',{},self.game.revision)
        self.assertEqual(self.pool['reports'][-1]['kind'],'farm')
        self.resume()

    def joint(self,turns=1):
        self.game=Campaign(Catalog(ROOT/'game/data/campaigns/207-09.json'))
        v=self.game.command('new',dict(faction='liu_biao',seed=2026),0)
        self.assertIn(['nanyang','yiyang'],self.overview()['joint']['xiangyang'])
        self.order('agree','xiangyang',actor=999,base='yiyang',target='nanyang',turns=turns,grant=100)

    def test_joint_arrivals_and_replay(self):
        self.joint()
        self.game.command('end_turn',{},self.game.revision)
        self.game.command('ai',dict(turn=1),self.game.revision)
        marches=[r for r in self.game.state.extension['travel']['marches'] if r['target']=='nanyang']
        self.assertEqual({r['source'] for r in marches},{'xiangyang','yiyang'})
        self.assertEqual([r['arrival_turn'] for r in marches],[2,2])
        self.assertFalse(self.pool['pacts'])
        self.assertEqual([r['amount'] for r in self.pool['reports'] if r['kind']=='ally_sent'],[100])
        before=self.game.export_save()
        self.game.command('ai',dict(turn=1),self.game.revision)
        self.assertEqual(before,self.game.export_save())
        clone=Campaign(self.game.catalog)
        clone.load_save(before,0)
        self.assertEqual(before,clone.export_save())
        clone.command('arrivals',{},clone.revision)
        self.assertEqual(set(clone.state.battle['extended']['coalition']['sources'].values()),{'xiangyang','yiyang'})

    def test_joint_change_and_capture(self):
        self.joint(3)
        self.order('postpone','xiangyang')
        self.assertEqual(self.pool['pacts']['liu_biao']['due'],5)
        self.order('cancel','xiangyang')
        self.assertFalse(self.pool['pacts'])
        self.joint()
        self.game.state.cities['nanyang'].owner='neutral'
        from remake.strategy_alliance import advance
        advance(self.game,self.game.state,None)
        self.assertFalse(self.pool['pacts'])
        self.assertFalse(self.game.state.extension['travel']['marches'])

    def test_history_preview_and_consequences(self):
        self.game=Campaign(Catalog(ROOT/'game/data/campaigns/184-02.json'))
        self.game.command('new',dict(faction='yellow_turban',seed=2026),0)
        save=self.game.export_save()
        with patch.object(self.game,'_known_routes',wraps=self.game._known_routes) as roads:
            data=self.overview()
            self.assertEqual(roads.call_count,1)
        chapters={item['kind'] for item in data['chapters']}
        self.assertEqual(len(data['chapters']),59)
        self.assertIn('historical_arc_xiyu', chapters)
        self.assertTrue(chapters.isdisjoint({'historical_arc_'+key for key in
                                          ('southrevolt','southescort','southcourt','pallava')}))
        self.assertEqual(self.game.export_save(),save)
        kind='historical_arc_scarves'
        self.game.command('history_choice',dict(kind=kind,branch='diverge'),self.game.revision)
        row=next(r for r in self.overview()['chapters'] if r['kind']==kind)
        self.assertTrue(row['follow'])
        self.order('follow','pingyuan',chapter=kind,goal='restore')
        with self.assertRaises(GameError):
            self.order('follow','pingyuan',chapter=kind,goal='hold')
        clone=Campaign(self.game.catalog)
        clone.load_save(self.game.export_save(),0)
        state=clone.state
        pool=state.extension[strategy.KEY]
        before=state.extension['city_development']['cities']['pingyuan']['industry']
        for n in (1,2,3,3):
            state.turn=n
            strategy.settle(clone,state)
        self.assertEqual(pool['tasks'][kind]['phase'],'complete')
        self.assertEqual(state.extension['city_development']['cities']['pingyuan']['industry'],before+8)

    def test_sponsored_recruitment_uses_actual_book(self):
        before=command_books.remaining(self.game.state,'shu')
        self.order('recommend',actor=655,candidate=243)
        self.assertEqual(command_books.remaining(self.game.state,'shu'),before-1)
        with self.assertRaises(GameError):
            self.order('recommend',actor=655,candidate=259)
        self.resume()

    def test_market_uses_current_graph_and_respects_revoked_access(self):
        self.start('wei')
        with patch.object(self.game,'_directional_neighbors',wraps=self.game._directional_neighbors) as graph:
            with patch.object(route_network,'denied',return_value=frozenset()):
                self.assertIn(['hejian',18],self.overview()['economy']['fanyang']['markets'])
                self.assertEqual(graph.call_count,1)
            ids={r['id'] for r in self.game._known_routes(self.game.state)
                 if {r['from'],r['to']}=={'fanyang','hejian'}}
            with patch.object(route_network,'denied',return_value=ids):
                self.assertNotIn(['hejian',18],self.overview()['economy']['fanyang']['markets'])
                self.assertEqual(graph.call_count,3)

    def trade(self):
        self.start('wei')
        self.order('workshop','fanyang')
        self.order('trade','fanyang',target='hejian')

    def test_workshop_settles_month_once(self):
        self.trade()
        self.resume()
        s=self.game.state
        src,dst=s.cities['fanyang'],s.cities['hejian']
        before=src.gold,dst.gold,src.grain
        s.day=21
        strategy.settle(self.game,s)
        strategy.settle(self.game,s)
        self.assertEqual((src.gold,dst.gold,src.grain),(before[0]+18,before[1]-18,before[2]-100))
        self.assertEqual(self.pool['works']['fanyang']['stock'],0)
        self.assertEqual([r['kind'] for r in self.pool['reports']],['sold','purchased_industry'])

    def test_trade_blocked_and_no_duplicate_debit(self):
        self.trade()
        s=self.game.state
        s.day=21
        before=deepcopy(s.cities)
        with patch.object(self.game,'_known_routes',return_value=[]) as graph:
            strategy.settle(self.game,s)
            self.assertEqual(graph.call_count,1)
        self.assertEqual(self.pool['reports'][-1]['kind'],'closed')
        self.assertEqual(before,s.cities)

    def test_migration_conservation_and_rejection(self):
        self.start('wei')
        def population():
            rows=self.game.state.extension['city_development']['cities']
            return [rows[k]['population'] for k in ('fanyang','hejian')]
        a,b=population()
        self.order('migrate','fanyang',target='hejian',amount=500)
        self.assertEqual(population(),[a-500,b+500])
        save=self.game.export_save()
        for target,n in [('jiangxia',100),('hejian',-100),('hejian',True)]:
            with self.assertRaises(GameError):
                self.order('migrate','fanyang',target=target,amount=n)
        self.assertEqual(save,self.game.export_save())
        self.resume()
