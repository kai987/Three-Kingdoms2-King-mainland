"""Real order, cash/grain, proposal and non-random AI ranking checks."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import civil_staff, command_books, diplomatic_terms as prices, family_ai as ai, grain_rotation
from remake import grain_units, households as h, transport_capacity
from remake.campaign import Campaign, Catalog
from remake.errors import GameError


class Weddings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def setUp(self):
        self.g = Campaign(self.catalog)
        self.g.command('new', dict(seed=2026, faction='wei', households=True), 0)
        self.s = self.g.state
        self.c = self.s.cities['wei']

    def clerk(self):
        person = civil_staff.new_candidate(self.g,self.s,self.c.id)
        self.assertEqual(person['gender'], 'female')
        civil_staff.employ(self.g,self.s,self.c,person)
        return person['id']

    def test_preview_once_and_settle_one_order_on_close(self):
        key = self.clerk()
        s = self.s
        before = self.g.export_save()
        with patch.object(h,'_candidates',wraps=h._candidates) as scan:
            proposal, = ai.clerk_orders(self.g,s)
            scan.assert_called_once()
        self.assertEqual(proposal['reason'], 'ready')
        self.assertEqual(self.g.export_save(), before)
        books = command_books.remaining(s,'wei')
        gold = self.c.gold
        with patch.object(h,'_candidates',wraps=h._candidates) as scan:
            self.g.command('end_turn',{},self.g.revision)
            scan.assert_called_once()
        s = self.g.state
        self.assertEqual(s.extension[h.FIELD]['couples'][-1]['parents'],[520,key])
        self.assertEqual((command_books.remaining(s,'wei'),s.cities['wei'].gold),(books-1,gold-40))
        self.assertFalse(ai.clerk_orders(self.g,s))
        saved = self.g.export_save()
        self.g.load_save(saved,self.g.revision)
        self.assertEqual(saved,self.g.export_save())

    def test_seventeen_not_child_or_match_and_no_early_order(self):
        key = self.clerk()
        people = list(h._candidates(self.g,self.s,local=True))
        girl = next(p for p in people if p['key']==key)
        def plans():
            return ai.clerk_orders(self.g,self.s,candidates=people)
        girl['age'] = 16
        self.assertFalse(plans())
        girl['age'] = 17
        self.assertEqual(plans()[0]['woman'],girl['name'])
        for source in ['children','matches']:
            with patch.dict(self.s.extension[h.FIELD].setdefault(source,{}),{key:{}}):
                self.assertFalse(plans())

    def test_retry_after_shortfall_and_fresh_grain_quote(self):
        key = self.clerk()
        self.c.gold = self.c.grain = 0
        books = command_books.remaining(self.s,'wei')
        for _ in range(2):
            advice, = ai.clerk_orders(self.g,self.s,execute=True)
            self.assertEqual(advice['reason'],'funds')
            self.assertEqual(command_books.remaining(self.s,'wei'),books)
            self.assertNotIn(key,h._busy(self.s))
            self.s.day += 10
        self.c.grain = 50000
        advice, = ai.clerk_orders(self.g,self.s)
        self.assertTrue(advice['use_grain'])
        self.assertEqual(advice['reason'],'ready')
        ai.clerk_orders(self.g,self.s,execute=True)
        self.assertEqual(self.c.gold,0)
        self.assertEqual(self.c.grain,50000-prices.wedding_grain(40))
        self.assertIn(key,h._busy(self.s))

    def test_rank_and_fiscal_veto(self):
        def candidate(key,value,**fields):
            return dict(dict(key=key,city='wei',identity=key,age=24,owner='wei',wife=False,kin=[],parents=[],
                        surname=key,values=[value]*5,total=5*value,loyalty=70,female=False),**fields)
        woman = candidate('lady',62,female=True)
        single = candidate('single',70)
        married = candidate('second',95,wife=True,used=0,limit=1)
        low = candidate('third',69)
        values = sorted([low,married,single],key=lambda p: ai._domestic_rank(woman,p))
        self.assertEqual(values,[single,married,low])
        self.assertGreater(ai._forecast(married,woman),ai._forecast(single,woman))
        def selected(a,b,room=80):
            return ai._choice([a,b,woman],room,{'wei':500},'king')
        for better in (candidate('king',70),candidate('heir',70,heir=True),
                       candidate('loyal',70,loyalty=95),candidate('talent',96)):
            self.assertIs(selected(single,better)[0],better)
            self.assertIsNone(selected(single,better,room=0))
        self.assertEqual(ai.expected(50,50),85000)
        with patch.object(h,'_stats',return_value=[80]*5) as stats:
            real = [ai._rated(self.s,p,'test') for p in h._candidates(self.g,self.s,local=True)
                    if p['key'] in self.s.officers]
            ai._choice(real,100,{c:900 for c in self.s.cities},520)
            self.assertEqual(stats.call_count,len(real))

    def test_manual_grain_and_atomic_failure(self):
        c = self.c
        c.gold=39
        grain = c.grain
        order = dict(action='marry',city='wei',first=520,second=815)
        before = self.g.export_save()
        with patch.object(transport_capacity,'current_grain',return_value=0), self.assertRaises(GameError):
            self.g.command('strategy',order,self.g.revision)
        self.assertEqual(before,self.g.export_save())
        with patch.object(grain_rotation,'take',wraps=grain_rotation.take) as take:
            self.g.command('strategy',order,self.g.revision)
            take.assert_called_once()
        c = self.g.state.cities['wei']
        self.assertEqual((c.gold,c.grain),(39,grain-prices.wedding_grain(40)))

    def test_diplomacy_reserves_fee_once_per_local_stock(self):
        for scale in (1,10):
            with grain_units.using({'extension':{grain_units.FIELD:scale}}):
                amount = prices.wedding_grain(100)
                self.assertEqual(amount,500*scale)
                cities = {'a':dict(gold=99,grain=amount+100,treasure=0)}
                offer = dict(gold=99,grain=100,treasure=0,cities=[])
                self.assertEqual(prices.payment(cities,'a',offer,100),[('a','gold',99),('a','grain',100)])
                with self.assertRaises(GameError):
                    prices.payment(cities,'a',dict(offer,grain=101),100)
