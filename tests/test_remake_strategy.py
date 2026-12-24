"""Orders use real campaign transactions, including restores and stale revisions."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import command_books, strategy, route_network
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

    def test_port_and_revision(self):
        before=self.game.export_save()
        self.assertEqual(len(self.initial['catalog']['council']['ports']['jiangxia']),6)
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
