"""Deadline, resource and save boundaries for the optional city repricing rule."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools/economy-balance'))
from v3081_observe import engine
from remake import grain_timing as rule
from remake.errors import GameError
from remake.transport_allocation import Candidate
from remake.transport_demands import Demand


class GrainTimingTests(unittest.TestCase):
    def setUp(self):
        d = Demand('shu','city','badong',4,90,800,400, installments=((90,400),),created=1)
        self.bid = Candidate(d,'local','badong','badong',(12,),'',0,0,400,400,400,0,0,0,1,400,gold=10)
        self.state = SimpleNamespace(turn=1,day=1,extension={rule.POOL:{}},
                                     cities={'badong':SimpleNamespace(id='badong',grain=201,gold=100)})
        self.forecast = SimpleNamespace(convoy_receipts=[dict(status='reliable',eta=3,net=150)],
                                        timeline=[(0,100,0)]*9)
        self.budget = dict(threatened=False,reserved_grain=0,wage_gold=20)
        self.plan = SimpleNamespace(cities={'badong':self.forecast},budgets={'badong':self.budget},
                                    commitments=SimpleNamespace(amount=lambda *args:5))

    def test_defers_only_once_then_requotes(self):
        row=self.bid
        def check(choices):
            return rule.defer(self.state,row,choices,self.plan,0,2,0)
        self.assertTrue(check([row]))
        self.assertFalse(check([]))  # A consumed market offer can no longer defer a current order.
        self.assertTrue(rule.due(self.state.extension[rule.POOL],row.demand,2))
        self.state.turn=2
        self.assertFalse(check([row]))

    def test_protects_last_departure_resources_and_earlier_receipts(self):
        b=self.bid
        def eligible(row=b,choices=None,books=1):
            return rule.fallback(self.state,row,[b] if choices is None else choices,self.plan,0,books,0)
        self.assertIsNotNone(eligible())
        for row in (replace(b,days=20),replace(b,conservative_arrival=80),
                    replace(b,demand=replace(b.demand,priority=1)),
                    replace(b,demand=replace(b.demand,installments=((30,80),)))):
            self.assertIsNone(eligible(row))
        self.assertIsNone(eligible(choices=[replace(b,net=399)]))
        self.assertIsNone(eligible(books=0))
        self.state.cities['badong'].grain=199
        self.assertIsNone(eligible())
        self.state.cities['badong'].grain=201
        self.budget['threatened']=True
        self.assertIsNone(eligible())
        self.budget['threatened']=False
        self.forecast.convoy_receipts[0]['status']='blocked'
        self.assertIsNone(eligible())

    def test_new_campaign_and_both_save_formats(self):
        settings=json.loads((ROOT/'docs/personnel-competition-v3075/opening.json').read_text())
        game=engine('227-02')
        game.command('new',dict(settings,seed=2026),0)
        self.assertNotIn(rule.FIELD,game.state.extension)
        self.assertNotIn(rule.POOL,game.state.extension)
        with self.assertRaises(GameError):
            game.command('new',dict(settings,seed=2026,transport_coordination_rules_version=30411,
                                    **{rule.FIELD:3083}),game.revision)
        game.command('new',dict(settings,seed=2026,**{rule.FIELD:3083}),game.revision)
        city=next(c for c in game.state.cities.values() if c.owner!='neutral')
        game.state.extension[rule.POOL][city.id]=[city.owner,1,1]
        for compact in (True,False):
            saved=game.export_save(compact=compact)
            restored=engine('227-02')
            restored.load_save(saved,0)
            self.assertEqual(restored.export_save(compact=compact),saved)
        for invalid in ([city.owner,1,2], [[],1,1], [city.owner,True,1]):
            game.state.extension[rule.POOL][city.id]=invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                rule.validate(game.state)
