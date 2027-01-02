"""Fiscal policies on a real campaign, plus isolated stock and payment boundaries."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (city_development, city_economy, city_revenue, command_books, food, food_trade,
                    grain_units, industry, public_granary, strategic_granary, taxation as tax)
from remake.errors import GameError
from remake.session import CampaignSession


class TaxStages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trial = json.loads((ROOT/'docs/verification/city-revenue/plan.json').read_text())
        cls.opts = json.loads((ROOT/trial['rules']).read_text()) | trial['options'] | trial['change'] | dict(faction='shu')
        cls.ss = CampaignSession([ROOT/'game/data/campaigns/234-02.json'], record_journal=False)
        cls.ss.command('new',dict(cls.opts,taxation=2),0)
        cls.opening = cls.ss.export_save(compact=True)

    def refresh(self):
        self.g = self.ss.game
        self.s = self.g.state
        self.c = self.s.cities['shujun']
        self.p = self.s.extension.get('taxation', {})
        self.rows = self.p.get('cities',{})
        self.town = industry.pool(self.s)['towns']['shujun']

    def setUp(self):
        self.ss.load_save(self.opening,self.ss.revision)
        self.refresh()

    def command(self, kind, data):
        try:
            return self.ss.command(kind,data,self.ss.revision)
        finally:
            self.refresh()

    def levy(self, scope='city', key='shujun', **p):
        return self.command('strategy', dict(action='levy',city=key,scope=scope,policy=dict(tax.NORMAL,**p)))

    def test_gate_legacy_stage_and_forged_inputs(self):
        for value in (True, 0, 6, '1'):
            with self.assertRaises(GameError):
                self.command('new',dict(self.opts,taxation=value))
        with self.assertRaises(GameError):
            self.command('new',dict(self.opts,food=2,taxation=1))
        self.command('new',self.opts)
        self.assertFalse(self.p)
        with self.assertRaises(GameError):
            self.levy(land=75)
        self.command('new',dict(self.opts,taxation=1))
        for invalid in (dict(land=125),dict(cloth=1),dict(relief=True),dict(land=False),
                        dict(household=80.5),dict(reserve=5),dict(relief=0)):
            with self.assertRaises(GameError):
                self.levy(**invalid)
        self.levy(land=0,household=75)
        self.post()
        r = self.rows['shujun']
        self.assertGreater(r['last']['rebate'],0)
        self.assertEqual(r['reserve'],0)

    def test_batch_one_book_noop_rejection_and_rolling_limit(self):
        before = command_books.remaining(self.s,'shu')
        self.levy('realm',land=75)
        self.assertEqual(command_books.remaining(self.s,'shu'),before-1)
        for key,c in self.s.cities.items():
            self.assertEqual(self.rows[key]['policy']['land'],75 if c.owner=='shu' else 100)
        for scope,rate in (('realm',75), ('bogus',100), ('city',125)):
            with self.assertRaises(GameError):
                self.levy(scope,land=rate)
        self.levy()
        self.levy(land=75)
        saved = self.ss.export_save(compact=True)
        with self.assertRaises(GameError):
            self.levy('realm')
        self.assertEqual(self.ss.export_save(compact=True),saved)
        self.assertEqual(command_books.remaining(self.s,'shu'),before-3)

    def test_district_excludes_other_cities_and_requires_membership(self):
        with self.assertRaises(GameError):
            self.levy('district',land=75)
        self.s.extension['strategy_council']['districts'] = {
            'shujun':dict(owner='shu',members=['shujun','hanzhong'])}
        tax.order(self.g,self.s,self.c,dict(action='levy',city='shujun',scope='district',
                                           policy=dict(tax.NORMAL,household=75)))
        self.assertEqual({k for k,r in self.rows.items() if r['policy']['household']==75},{'shujun','hanzhong'})

    def test_preview_pure_and_same_turn_silk_respects_pending_stock(self):
        before = industry.stock(self.town,'silk')
        city_revenue.produced(self.s,'shujun','silk')
        v = self.levy(land=75,household=75,cloth=1)
        entry = v['catalog']['city_development']['cities']['shujun']
        a = entry['assessment']
        self.assertEqual((a['area'],a['quota'],a['rebate'],a['base'],a['accepted']),(2197,2197,550,11619,11069))
        self.assertEqual((a['house'],a['due'],a['silk'],a['cash'],a['tax']),(128,96,1,69,3))
        self.assertEqual(entry['income']['gold'],69)
        self.assertEqual(v['catalog']['city_labor']['shujun']['jobs']['weavers'],50)
        saved = self.ss.export_save(compact=True)
        self.ss.view()
        self.ss.load_save(saved,self.ss.revision)
        self.refresh()
        self.assertEqual(saved,self.ss.export_save(compact=True))
        self.assertEqual((self.rows['shujun']['reserve'],industry.stock(self.town,'silk')),(0,before))
        self.assertEqual(tax.weave_jobs(self.s,'shujun',49),0)
        self.assertEqual(tax.weave_jobs(self.s,'shujun',50),50)
        with patch.object(industry,'incoming',return_value={('shujun','silk'):industry.LIMIT-before}):
            q = self.ss.view()['catalog']['city_development']['cities']['shujun']['assessment']
            self.assertEqual((q['silk'],q['cash']),(0,99))

    def post(self, incoming=11619, staff=0):
        self.s.month += 1
        index = tax.batch(self.g,self.s,posting=True)
        return tax.post(self.g,self.s,self.c,index,dict(gold=131,grain=incoming,reserves=0),
                        dict(households=128,tax=3),{},staff)

    def test_silk_post_and_grain_conservation(self):
        self.levy(land=75,household=75,cloth=2)
        before = self.c.grain
        stock = industry.stock(self.town,'silk')
        income = self.post(staff=100)
        r = self.rows['shujun']
        self.assertEqual((income['gold'],income['grain'],r['reserve']),(39,11069,550))
        self.assertEqual(self.c.grain-before+r['reserve'],11619)
        self.assertEqual(industry.stock(self.town,'silk'),stock+2)
        self.assertEqual(self.s.extension['city_revenue']['cities']['shujun']['current']['rural'],0)
        with self.assertRaises(ValueError):
            tax.post(self.g,self.s,self.c,tax.batch(self.g,self.s),income,{}, {},100)

    def test_percent_points_round_trip_and_post(self):
        for rate in range(126):
            self.assertTrue(tax.policy_valid(dict(tax.NORMAL,land=rate,household=rate,service=rate%9),5))
        for rate in (True, 17.5, -1, 126):
            self.assertFalse(tax.policy_valid(dict(tax.NORMAL,land=rate),2))
        view = self.levy(land=83,household=79)
        row = view['catalog']['city_development']['cities']['shujun']
        q,d = row['assessment'],row['levy_choices']
        self.assertEqual(len(d['household']),4)
        self.assertEqual(q['due'],q['house']*79//100)
        self.assertEqual(q['rebate'],q['quota']-q['quota']*83//100)
        saved = self.ss.export_save(compact=True)
        self.ss.load_save(saved,self.ss.revision)
        self.refresh()
        self.assertEqual(saved,self.ss.export_save(compact=True))
        self.s.month += 1
        index = tax.batch(self.g,self.s,posting=True)
        tax.post(self.g,self.s,self.c,index,dict(gold=q['house']+q['tax'],grain=q['base'],reserves=0),
                 dict(households=q['house'],tax=q['tax']),{},0)
        closed = self.rows['shujun']['last']
        for key in ('cash','accepted','rebate','due','land','household'):
            self.assertEqual(q[key],closed[key],key)

    def test_one_point_wartime_and_cooldown(self):
        self.levy(key='hanzhong',household=101)
        self.assertEqual(self.rows['hanzhong']['war'],3)
        with self.assertRaises(GameError):
            self.levy(key='hanzhong',household=102)

    def test_full_granary_private_food_and_estate_excluded(self):
        self.assertEqual(tax.terms(1000,500,700,200,75,0,1000),(100,25,0,0))
        self.assertEqual(tax.terms(1000,0,700,0,0,0,2000),(0,0,0,0))
        self.assertEqual(tax.terms(1000,500,0,0,125,0,1200),(500,0,125,0))
        self.assertEqual(tax.terms(1000,500,0,0,125,600,1001),(500,0,125,1))
        self.levy(land=0)
        self.c.grain += public_granary.room(self.g,self.s,self.c,public_granary.headquarters(self.g,self.s))
        before = self.c.grain
        self.post()
        self.assertEqual(self.c.grain,before)
        self.assertEqual(self.rows['shujun']['reserve'],0)
        self.assertEqual(self.s.extension[public_granary.POOL]['uncollected']['shujun'],11619)

    def test_disaster_remission_never_reduces_market_or_restores_lost_crop(self):
        self.levy(relief=True)
        index = tax.batch(self.g,self.s)
        for level,rates in [(1,(100,100)),(2,(75,100)),(3,(0,75))]:
            with patch.object(tax.disaster_costs,'district',return_value=dict(level=level)):
                q = tax.quote(self.g,self.s,self.c,index,6000,dict(households=128,tax=7),50,0)
                self.assertEqual((q['land'],q['household']),rates)
                self.assertEqual(q['cash'],q['due']+7)
                self.assertEqual(q['quota'],49)
                self.assertEqual(q['accepted']+q['rebate'],6000)

    def test_resident_shortfall_no_military_withdrawal(self):
        self.c.grain = 0
        r = self.rows['shujun']
        r['reserve'] = 30000
        f = self.s.extension['food']['cities']['shujun']
        f.update(herd=f['protected'],pending=[0,0],lots=[])
        food_trade.advance(self.g,self.s)
        self.s.day = 11
        city_economy.settle_turn_grain(self.g,self.s)
        meal = f['meal']
        self.assertEqual(r['aid'],1967)
        self.assertEqual((r['reserve'],meal['grain'],meal['missing']),(30000-1967,1967,meal['need']-1967))
        self.assertGreater(meal['missing'],0)
        self.assertEqual(self.c.grain,0)
        self.assertEqual(tax.help_residents(self.s,self.c,100,1967,1967),0)
        self.s.turn += 1
        food.validate(self.g,self.s)

    def test_front_only_war_ends_and_never_extends_when_changing_cloth(self):
        with self.assertRaises(GameError):
            self.levy('realm',household=125)
        self.levy(key='hanzhong',household=125)
        self.c = self.s.cities['hanzhong']
        r = self.rows['hanzhong']
        for n in (2,1,0):
            q = self.post()
            self.assertEqual((r['war'],q['gold']),(n,163))
            self.p['month'] += 1
            if n==2:
                tax.order(self.g,self.s,self.c,dict(city='hanzhong',action='levy',scope='city',
                                                    policy=dict(tax.NORMAL,household=125,cloth=1)))
                self.assertEqual(r['war'],2)
        self.assertEqual(r['policy']['household'],100)

    def test_war_loan_and_three_installments_no_bonus_on_principal(self):
        self.levy(key='hanzhong',land=125)
        self.c = self.s.cities['hanzhong']
        row = self.rows['hanzhong']
        row['reserve'] = 107
        before = self.c.grain
        with patch.object(city_economy,'garrison_grain',wraps=city_economy.garrison_grain) as count:
            income = self.post()
            self.assertEqual(income['grain'],11619)
            self.assertEqual(self.c.grain-before,11619+53)
            self.assertEqual(row['reserve'],54)
            self.assertEqual(row['debt']['principal'],53)
            self.assertEqual(row['war'],0)
            self.assertEqual(count.call_count,0)
            for n,due in enumerate((17,17,19),1):
                self.p['month'] += 1
                self.c.grain = 30000
                self.post(100)
                self.assertEqual(row['last']['paid'],due)
                self.assertEqual(self.c.grain,30100-due)
                self.assertEqual(count.call_count,n)
        self.assertEqual((row['reserve'],row['debt']),(107,{}))

    def test_debt_survives_capture_requires_acceptance_and_waits_for_surplus(self):
        self.c = self.s.cities['hanzhong']
        r = self.rows['hanzhong']
        r.update(reserve=88,policy=dict(tax.NORMAL,land=75),
                 debt=dict(issuer='shu',issued=self.p['month']-3,principal=58,paid=20,accepted=True))
        self.c.owner = 'wei'
        city_development.synchronize(self.g,self.s)
        new = self.rows['hanzhong']
        self.assertEqual((new['reserve'],new['policy']),(88,tax.NORMAL))
        d = new['debt']
        self.assertFalse(d['accepted'])
        self.assertEqual(tax.repayment(d,self.p['month'],1000),0)
        data = dict(action='accept_tax_debt',city='hanzhong')
        tax.order(self.g,self.s,self.c,data)
        with self.assertRaises(GameError):
            tax.order(self.g,self.s,self.c,data)
        self.assertEqual(tax.repayment(d,self.p['month'],1000),38)
        with self.assertRaises(GameError):
            tax.order(self.g,self.s,self.c,dict(action='levy',scope='city',city='hanzhong',
                                                policy=dict(tax.NORMAL,land=125)))
        self.c.grain = 0
        self.post(0)
        self.assertEqual((new['last']['paid'],d['paid'],new['reserve']),(0,20,88))
        self.assertEqual(tax.repayment(d,self.p['month']+5,1),1)

    def test_pledged_grain_not_available_for_repayment(self):
        row = self.rows['shujun']
        row['debt'] = dict(issuer='shu',issued=self.p['month']-4,principal=500,paid=7,accepted=True)
        strategic_granary.change_reserve(self.s,self.c,self.c.grain,'manual')
        before = self.c.grain
        self.post(0)
        self.assertEqual((row['last']['paid'],self.c.grain,row['debt']['paid']),(0,before,7))

    def test_quote_cache_scoped_to_one_view_and_next_action_reads_new_stock(self):
        with patch.object(tax,'quote',wraps=tax.quote) as quote, patch.object(tax,'batch',wraps=tax.batch) as batch:
            v = self.ss.view()
            self.assertEqual(batch.call_count,1)
            self.assertCountEqual([a.args[2].id for a in quote.call_args_list],
                                  [k for k,c in self.s.cities.items() if c.owner!='neutral'])
            a = v['catalog']['city_development']['cities']['shujun']['levy_choices']
            self.assertEqual(a['land']['75'],[11069,550,0,0])
            self.assertEqual((a['household']['75'],a['capacity']),(96,2))
            industry.change(self.town,'silk',industry.LIMIT-industry.stock(self.town,'silk'))
            v = self.ss.view()
            self.assertEqual(batch.call_count,2)
            self.assertEqual(v['catalog']['city_development']['cities']['shujun']['levy_choices']['capacity'],0)

    def test_real_damage_triggers_only_when_enabled_no_double_reduction(self):
        # Web openings enable residual damage pricing in addition to regional hits.
        self.command('new',dict(self.opts,taxation=2,disaster_cost_version=1))
        self.s.extension['facilities']['cities']['shujun']['damage'] = 24
        from remake import disaster_costs
        with patch.object(disaster_costs, '_district', wraps=disaster_costs._district) as price:
            before = self.ss.view()['catalog']['city_development']['cities']['shujun']['assessment']
            self.assertEqual(sum(c.args[2] == 'shujun' for c in price.call_args_list), 1)
        self.assertEqual((before['level'],before['land']),(3,100))
        after = self.levy(relief=True)['catalog']['city_development']['cities']['shujun']['assessment']
        self.assertEqual((after['level'],after['land'],after['household']),(3,0,75))
        self.assertEqual(before['base'],after['base'])
        self.assertEqual(after['rebate'],before['quota'])

    def test_real_month_once_in_player_and_observer_and_load_receipt(self):
        for human in (True,False):
            if human:
                self.levy(land=75,household=75,cloth=1)
            else:
                self.command('new',dict(self.opts,taxation=2,faction='observer'))
                self.rows['shujun']['policy'].update(land=75,household=75,cloth=1)
            with patch.object(tax,'post',wraps=tax.post) as post, patch.object(tax,'close',wraps=tax.close) as close:
                for n in (0,0,1):
                    if human:
                        with grain_units.using(self.s):
                            self.g._complete_turn(self.s)
                    else:
                        self.command('observe_turn',{})
                    self.assertEqual(close.call_count,n)
                    keys = [c.args[2].id for c in post.call_args_list]
                    self.assertCountEqual(keys,[k for k,c in self.s.cities.items() if n and c.owner!='neutral'])
            row = self.rows['shujun']
            q = row['last']
            self.assertGreater(q['rebate'],0)
            self.assertEqual(q['rebate'],row['reserve']+row['aid'])
            self.assertEqual(q['silk'],1)
            self.assertEqual(q['cash'],self.s.extension['city_revenue']['cities']['shujun']['previous']['gold'])
            tax.validate(self.g,self.s)
            with self.assertRaises(ValueError):
                tax.batch(self.g,self.s,posting=True)
            if not human:
                saved = self.ss.export_save(compact=True)
                self.ss.load_save(saved,self.ss.revision)
                self.assertEqual(saved,self.ss.export_save(compact=True))
                self.refresh()
                self.rows['shujun']['last']['cash'] += 1
                with self.assertRaises(ValueError):
                    tax.validate(self.g,self.s)


if __name__=='__main__':
    unittest.main()
