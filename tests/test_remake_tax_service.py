"""Labor and census checks. Fixtures use the actual campaign catalogs."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake import (city_revenue, command_books, food, grain_units, industry,
                    mining, specialists, strategy, tax_service as service, taxation as tax, workforce)
from remake.errors import GameError
from remake.session import CampaignSession


class TaxService(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
        cls.opts = json.loads((ROOT/plan['rules']).read_text()) | plan['options']
        cls.ss = CampaignSession([ROOT/'game/data/campaigns/234-02.json'],record_journal=False)
        cls.ss.command('new',dict(cls.opts,faction='shu',taxation=5),0)
        cls.opening = cls.ss.export_save(compact=True)

    def refresh(self):
        self.game = self.ss.game
        self.state = self.game.state
        self.city = self.state.cities['shujun']
        self.ledger = self.state.extension['taxation']
        self.row = self.ledger['cities']['shujun']
        self.h = service.residents(self.state,'shujun')
        self.ind = industry.pool(self.state)

    def setUp(self):
        self.ss.load_save(self.opening,self.ss.revision)
        self.refresh()

    def issue(self, action, **args):
        try:
            self.ss.command('strategy',dict(action=action,city='shujun',**args),self.ss.revision)
        finally:
            self.refresh()

    def test_same_turn_fresh_capacity_reads_and_one_book(self):
        def free():
            return workforce.view(self.state)['shujun']['free']
        self.issue('levy',scope='city',policy=dict(tax.NORMAL,service=0))
        cash = self.city.gold
        n = command_books.remaining(self.state,'shu')
        before = free()
        self.issue('repair_district',workers=600)
        self.assertEqual(free(),before-600)
        with self.assertRaises(GameError):
            self.issue('repair_district',workers=200)
        self.assertEqual(command_books.remaining(self.state,'shu'),n-1)
        self.ss.view()
        self.assertEqual((self.city.gold,self.row['project']['left']),(cash,3))
        with patch.object(workforce,'index',wraps=workforce.index) as index:
            for _ in range(2):
                industry.tick(self.game,self.state,self.state.extension[strategy.KEY],None)
            self.assertEqual(index.call_count,1)
        self.assertEqual((self.city.gold,self.row['project']['left']),(cash-12,2))
        self.assertEqual((self.row['shift']['days'],self.row['shift']['hired']),(0,600))

    def test_cancel_frees_people_without_refunding_a_completed_shift(self):
        self.issue('repair_district',workers=200)
        used = workforce.view(self.state)['shujun']['free']
        self.issue('cancel_repair')
        self.assertEqual(workforce.view(self.state)['shujun']['free'],used+200)
        self.assertFalse(self.row['project'])
        with self.assertRaises(GameError):
            self.issue('cancel_repair')

    def test_early_stages_reject_later_commands(self):
        self.ss.command('new',dict(self.opts,faction='shu',taxation=3),self.ss.revision)
        self.refresh()
        for key,arg in [('census',{}),('edict',dict(event='salt',adopt=True)),
                        ('levy',dict(scope='city',policy=dict(tax.NORMAL,service=True)))]:
            with self.assertRaises(GameError):
                self.issue(key,**arg)
        self.assertNotIn('hidden',self.row)
        self.assertNotIn('edicts',self.row)

    def test_forecasts_follow_hebei_owner_and_window(self):
        self.state.year,self.state.month = 204,9
        city = self.state.cities['wei']
        city.owner = 'wei'
        row = tax.register(self.state,city)
        row['edicts'] = dict(hebei='adopted')
        draft = {}
        q = tax.quote(self.game,self.state,city,tax.batch(self.game,self.state),30000,
                      dict(households=120,tax=1),0,0,draft=draft)
        self.assertEqual((q['land'],q['rebate']),(0,q['quota']))
        self.assertEqual([cap[0] for cap in draft['limits']],[0,0])
        city.owner = 'wu'
        tax.register(self.state,city)
        q = tax.quote(self.game,self.state,city,tax.batch(self.game,self.state),30000,
                      dict(households=120,tax=1),0,0)
        self.assertEqual(q['land'],100)

    def test_dated_founding_registers_town_before_first_staff_allocation(self):
        # No prior workshop or registered mine can be based in an unopened town.
        self.ind['towns'].pop('shujun')
        for key in mining.districts(frozenset(self.state.cities)).get('shujun',()):
            del self.ind['mining'][key]
        self.state.month += 1
        with patch.object(industry,'synchronize',wraps=industry.synchronize) as register:
            rates,batch = food.start_month(self.game,self.state)
            self.assertEqual(register.call_count,1)
            self.assertEqual(workforce.allocate(self.state,self.ind,'shujun',batch)['population'],self.h['population'])
            with self.assertRaises(ValueError):
                food.start_month(self.game,self.state)
            self.assertEqual(register.call_count,1)

    def test_transport_priority_shortfall_and_repayment(self):
        row = self.row
        row['policy']['service'] = 0
        row['project'] = dict(workers=200,left=3)
        crew = dict(population=10000,jobs=dict(porters=48,carriers=1,drovers=2,sailors=100,civic=200),sites={})
        self.city.gold = 0
        service.shift(self.state,self.city,row,crew)
        s = row['shift']
        self.assertEqual((s['transport'],s['hired'],s['short'],row['unpaid']),(51,51,200,2))
        self.assertEqual(row['project']['left'],3)
        with self.assertRaises(ValueError):
            service.shift(self.state,self.city,row,crew)
        self.state.turn += 1
        self.city.gold = 800
        service.shift(self.state,self.city,row,crew)
        self.assertEqual((row['unpaid'],row['shift']['wages'],self.city.gold),(0,8,792))
        self.assertEqual(row['project']['left'],2)

    def test_mine_does_not_advance_without_food_or_after_payroll(self):
        site,mine = next((k,m) for k,m in self.ind['mining'].items()
                         if m['city'] in self.state.cities and self.state.cities[m['city']].owner!='neutral')
        key = mine['city']
        c = self.state.cities[key]
        row = self.ledger['cities'][key]
        row['policy']['service'] = 0
        mine.update(left=3,level=0,running=True)
        plan = mining.project(site,0)
        for grain,gold,left,wage in ((500,500,3,0),(5000,0,3,0),(5000,10000,2,(plan['workers']+49)//50)):
            c.grain,c.gold = grain,gold
            a = dict(population=100000,jobs={},sites={site:True})
            service.shift(self.state,c,row,a)
            mining.progress(self.state,self.ind,{key:a})
            self.assertEqual((mine['left'],gold-c.gold),(left,wage))
            self.state.turn += 1

    def test_hidden_tax_cash_and_crop_conservation(self):
        self.row['hidden'] = self.h['population']//5
        self.row['policy'].update(land=75,household=75)
        self.state.month += 1
        index = tax.batch(self.game,self.state,posting=True)
        before = self.city.grain
        tax.post(self.game,self.state,self.city,index,dict(grain=11619,gold=131),
                 dict(households=128,tax=3),{},0)
        q = self.row['last']
        self.assertEqual(q['quota']+q['outside'],2197)
        self.assertEqual(q['quota'],2197*4//5)
        self.assertEqual(q['cash'],128*75*4//500+3)
        self.assertEqual(self.city.grain-before+q['outside']+self.row['reserve'],11619)
        self.assertEqual(q['rebate'],self.row['reserve'])

    def test_three_heavy_months_do_not_kill_people_or_double_penalize(self):
        row = self.row
        pop = self.h['population']
        start = self.h['governance']
        for i in range(3):
            row.update(days=pop*3//2,last=dict(land=100,household=125),hungry=int(i==2))
            self.ledger['month'] += 1
            service.close_turn(self.state,True)
            self.assertEqual(start-self.h['governance'],int(i>=1))
            self.assertEqual(row['hidden'],0 if i<2 else pop//200)
        self.assertEqual(self.h['population'],pop)
        self.assertEqual(tax.limits(row,True,0,False),(100,100))
        row.update(days=0,last={},debt={'accepted':True})
        service.close_turn(self.state,True)
        self.assertEqual(row['restored'],0)
        row['debt'] = {}
        service.close_turn(self.state,True)
        self.assertEqual(row['restored'],(pop-pop//200)//400)
        self.assertEqual(len(row['history']),3)
        self.assertEqual(self.h['population'],pop)

    def test_census_requires_staff_is_paid_and_deferred(self):
        self.row['hidden'] = 5000
        pop = self.h['population']
        before = self.city.gold
        with patch.object(specialists,'available',return_value=set()):
            with self.assertRaises(GameError):
                service.order(self.game,self.state,self.city,self.row,dict(action='census',city='shujun'))
        eligible = list(specialists.available(self.game,self.state,self.city.owner))
        actor,clerk = [i for i in self.city.roster.officer_ids if i in eligible][:2]
        with patch.object(specialists,'assigned',return_value=actor),patch.dict(
                self.state.extension['civil_staff']['people'],{clerk:dict(working=True)}):
            service.order(self.game,self.state,self.city,self.row,dict(action='census',city='shujun'))
        self.assertEqual((self.row['hidden'],self.h['population'],self.city.gold),(5000,pop,before-20))
        service.close_turn(self.state,False)
        self.assertEqual(self.row['hidden'],5000)
        service.close_turn(self.state,True)
        self.assertEqual(self.row['hidden'],5000-pop//100-(pop-5000)//400)
        self.assertEqual(self.h['population'],pop)
        self.assertFalse(self.row['census'])

    def test_ownership_change_preserves_population_not_pending_orders(self):
        self.row.update(hidden=150,days=230,unpaid=9,census=True,project=dict(left=1,workers=200))
        self.city.owner = 'wu'
        r = tax.register(self.state,self.city)
        self.assertEqual((r['hidden'],r['days'],r['unpaid']),(150,230,9))
        self.assertEqual((r['project'],r['census'],r['policy']['service']),({},False,2))
        self.assertFalse(service.eligible_event(self.state,self.city,'salt'))

    def test_history_cash_does_not_create_goods_or_income(self):
        self.assertEqual(self.row['edicts'],{'salt':'open'})
        self.issue('edict',event='salt',adopt=True)
        with self.assertRaises(GameError):
            self.issue('edict',event='salt',adopt=True)
        self.assertEqual(self.row['policy']['service'],0)
        before = self.city.gold
        sale = dict(source='shujun',seller='shu',buyer='wu')
        city_revenue.delivered(self.state,sale,12,1)
        self.assertEqual(self.row['sales'],0)
        city_revenue.delivered(self.state,dict(sale,cargo=[dict(good='brocade')]),40,1)
        service.shift(self.state,self.city,self.row,dict(population=10000,jobs={'carriers':125},sites={}))
        self.assertEqual((self.city.gold,self.row['sales'],self.row['grant']),(before-3,37,3))

    def test_historical_windows_and_once_only(self):
        for key,(seat,owner,start,end,title) in service.EDICTS.items():
            c = self.state.cities[seat]
            c.owner = owner
            self.state.year,self.state.month = start
            row = tax.register(self.state,c)
            row['edicts'].clear()
            service.events(None,self.state)
            self.assertEqual(row['edicts'][key],'open')
            service.decide(self.state,c,row,key,False)
            service.events(None,self.state)
            self.assertEqual(row['edicts'][key],'declined')
            self.state.year = end[0]+1
            self.assertFalse(service.eligible_event(self.state,c,key))

    def test_planning_uses_one_index_and_does_not_repeat(self):
        self.state.player = 'observer'
        self.state.day = 21
        self.row['last']['level'] = 3
        self.row['edicts'].clear()
        with patch.object(tax.city_economy,'garrison_grain',wraps=tax.city_economy.garrison_grain) as scan:
            service.plan(self.game,self.state)
            service.plan(self.game,self.state)
            self.assertEqual(scan.call_count,1)
        self.assertTrue(self.row['policy']['relief'])

    def test_one_rollover_in_human_and_observer_and_reject_tamper(self):
        for human in (True,False):
            if not human:
                self.ss.command('new',dict(self.opts,taxation=5),self.ss.revision)
                self.refresh()
            self.row['edicts']['salt'] = 'declined'
            self.row['project'] = dict(workers=600,left=3)
            with patch.object(service,'close_turn',wraps=service.close_turn) as closed:
                for i in range(3):
                    if human:
                        with grain_units.using(self.state):
                            self.game._complete_turn(self.state)
                    else:
                        self.ss.command('observe_turn',{},self.ss.revision)
                        self.refresh()
                    self.assertEqual(closed.call_count,i+1)
                    self.assertEqual(len(self.row['history']),int(i==2))
                    self.assertEqual(self.row['project'].get('left',0),2-i)
            self.assertGreaterEqual(self.row['history'][0]['days'],18000)
            tax.validate(self.game,self.state)
            if not human:
                saved = self.ss.export_save(compact=True)
                self.ss.load_save(saved,self.ss.revision)
                self.refresh()
                self.assertEqual(saved,self.ss.export_save(compact=True))
            self.row['shift']['days'] += 10
            with self.assertRaises(ValueError):
                tax.validate(self.game,self.state)


if __name__=='__main__':
    unittest.main()
