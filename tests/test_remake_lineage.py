"""The family dossier is a pure query, including before a child can serve."""
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import households
from remake.browser_runtime import BrowserRuntime
from remake.errors import GameError


class Lineage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = ROOT / 'tools/family-ages/fixture.py'
        cls.session, cls.child = runpy.run_path(str(fixture))['prepare']()

    def test_birth_cards_and_revision(self):
        s = self.session
        snap = s.export_save(compact=True)
        with patch.object(households, 'pending_cards', wraps=households.pending_cards) as query:
            s.game.view()
            self.assertEqual(query.call_count, 0)
            with self.assertRaises(GameError):
                s.lineage(str(s.revision - 1))
            self.assertEqual(query.call_count, 0)
            with patch.object(households, '_child_record', wraps=households._child_record) as child:
                reply = s.lineage(str(s.revision))
            self.assertEqual(query.call_count, 1)
            self.assertEqual(child.call_count, 3)
        self.assertEqual(reply['revision'], s.revision)
        cards = reply['people']
        self.assertEqual(len(cards), 3)
        self.assertEqual(cards[self.child]['age'], 13)
        self.assertEqual(len(set(p['name'] for p in cards.values())), 3)
        for key, p in cards.items():
            expected = households._child_record(s.game, s.game.state, key)
            self.assertEqual(p['name'], expected['name'])
            self.assertEqual(p['portrait'], expected['portrait'])
            self.assertEqual(p['stats'], [expected['profile'][a] for a in households.STATS])
            self.assertEqual(set(p), {'name', 'age', 'portrait', 'stats', 'alive', 'gender'})
        self.assertEqual(snap, s.export_save(compact=True))

    def test_routes_and_family_changes(self):
        s = self.session
        snap = s.export_save(compact=True)
        runtime = BrowserRuntime.__new__(BrowserRuntime)
        runtime.session = s
        def read():
            return runtime._dispatch(f'/api/lineage?revision={s.revision}', 'GET', None)['people']
        for suffix in ('', '?revision=-1', '?revision=0&revision=0', '?revision=0&id=1'):
            with self.assertRaises(GameError):
                runtime._dispatch('/api/lineage' + suffix, 'GET', None)
        expected = read()
        try:
            s.command('strategy', dict(city='wei', action='family_change', pair=0, op='separate'), s.revision)
            self.assertEqual(read(), expected)
            s.command('strategy', dict(city='wei', action='marry', first=520, second=None), s.revision)
            book = s.game.state.extension[households.FIELD]
            self.assertEqual(len(book['couples']), 2)
            self.assertEqual(book['children'][self.child]['pair'], 0)
            self.assertEqual(book['couples'][0]['ended']['reason'], 'separate')
            self.assertEqual(read()[self.child], expected[self.child])
        finally:
            s.load_save(snap, s.revision)
        self.assertEqual(read(), expected)


if __name__ == '__main__':
    unittest.main()
