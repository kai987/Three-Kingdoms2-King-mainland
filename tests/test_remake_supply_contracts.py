"""Run on full economy snapshots. Never substitute an invented price or a fake order."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from test_remake_granary_resilience import open_session
from remake import command_books, industry, merchandise, supply_contracts
from remake.errors import GameError


class MonthlySupply(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ss = open_session(faction='shu')
        cls.base = cls.ss.export_save(compact=True)

    def setUp(self):
        self.ss.load_save(self.base, self.ss.revision)
        self.g = self.ss.game
        self.refresh()
        self.bid = next(q for q in merchandise.inquiry(self.g,self.s,'shujun','grain',1)
                        if q['source']=='guanghan')

    def refresh(self):
        self.s = self.g.state
        self.p = industry.pool(self.s)

    def order(self, op='buy', city='shujun', **kwargs):
        self.ss.command('strategy', dict(action='industry', city=city, op=op, **kwargs), self.ss.revision)
        self.refresh()

    def sign(self, months=3):
        self.order(bid=self.bid, months=months, escort=False, aid='')

    def test_calendar_and_reload(self):
        self.assertNotIn('contracts', self.p)
        self.sign()
        save = self.ss.export_save(compact=True)
        self.ss.load_save(save, self.ss.revision)
        self.g = self.ss.game
        self.refresh()
        row = self.p['contracts'][0]
        with patch.object(merchandise,'dispatch', wraps=merchandise.dispatch) as issue:
            for step in range(1,10):
                self.g._complete_turn(self.s)
                supply_contracts.advance(self.g,self.s)
                self.assertEqual(issue.call_count,min(2,step//3))
                self.assertEqual(row['left'],max(0,2-step//3))
                if step in (3,6):
                    self.assertEqual(self.p['orders'][-1]['start'],self.s.turn)
                    self.assertTrue(any(o['kind']=='strategy' for o in self.s.extension['command_books']['factions']['shu']['orders']))
        self.assertEqual(row['missed'],0)

    def test_contract_constraints_and_cancellation(self):
        for months in (False,1,2,3.0,13,'3'):
            with self.assertRaises(GameError):
                self.sign(months)
        self.assertEqual(self.ss.export_save(compact=True),self.base)
        self.sign(12)
        pending = deepcopy(self.p['orders'])
        row = self.p['contracts'][0]
        with self.assertRaises(GameError):
            supply_contracts.cancel(self.p,'wu',row['id'])
        self.order(op='cancel_supply',id=row['id'])
        self.assertFalse(self.p['contracts'])
        self.assertEqual(pending,self.p['orders'])

    def test_export_to_foreign_city(self):
        offer = next(q for q in merchandise.inquiry(self.g,self.s,'badong','silk',1,'sell') if q['target']=='nanjun')
        self.order('sell','badong',bid=offer,months=6,escort=False,aid='')
        row = self.p['contracts'][0]
        self.assertTrue(row['sale'])
        self.assertEqual(row['buyer'],'wu')
        self.assertEqual(row['cash'],offer['cash'])
        self.assertEqual(row['left'],5)
        self.s.cities['nanjun'].owner = 'wei'
        self.s.turn += 3
        supply_contracts.advance(self.g,self.s)
        self.assertEqual((row['left'],row['reason']),(0,'ownership'))

    def test_skips_and_one_receipt(self):
        self.sign(12)
        row = self.p['contracts'][0]
        old = self.s.cities['shujun'].gold
        for reason in ('books','market','funds','price'):
            self.s.turn = row['next']
            self.s.cities['shujun'].gold = 0 if reason=='funds' else old
            if reason=='price':
                row['fee']=0
            with patch.object(command_books,'can_spend',return_value=reason!='books'), \
                 patch.object(merchandise,'quotes',return_value=[] if reason=='market' else [self.bid]) as quotes:
                supply_contracts.advance(self.g,self.s)
                supply_contracts.advance(self.g,self.s)
            self.assertEqual(quotes.call_count,int(reason!='books'))
            self.assertEqual(row['reason'],reason)
            self.assertEqual(self.s.cities['shujun'].gold,0 if reason=='funds' else old)
            self.assertEqual(len(self.p['orders']),1)
        self.assertEqual(row['missed'],4)
