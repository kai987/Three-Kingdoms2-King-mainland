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


class MarriageLineage(unittest.TestCase):
    def test_marriage_rules_match_the_reviewed_genealogy(self):
        compiler = runpy.run_path(str(ROOT / 'tools/kin45/generate.py'))
        self.assertEqual(compiler['render'](), compiler['OUTPUT'].read_text(encoding='utf-8'))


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



class OpeningMarriages(unittest.TestCase):
    def start(self, year='208-10', *, enabled=True):
        from remake.session import CampaignSession
        s = CampaignSession([ROOT / f'game/data/campaigns/{year}.json'], record_journal=False)
        options = dict(faction='wei', seed=18402, historical_women=True, households=True, officer_bonds=True)
        if enabled:
            options['opening_marriages'] = 1
        s.command('new', options, 0)
        return s

    def test_chibi_once_and_only_actual_changes_afterwards(self):
        from remake import historical_campaigns as history
        with patch.object(households, 'seed_opening', wraps=households.seed_opening) as seed:
            s = self.start()

            def rows():
                return s.game.state.extension['households']['couples']

            def pair(woman):
                return next(i for i,r in enumerate(rows()) if r['parents'] == [520,woman])

            self.assertEqual(len(rows()), 16)
            self.assertEqual({b: r['secondary'] for r in rows() for a,b in [r['parents']] if a==520},
                             {815:False,163:True,749:True})
            self.assertNotIn(564, households._busy(s.game.state))  # Sun–Liu is still in the future.
            self.assertNotIn(100, households._busy(s.game.state))  # Guo has not joined Cao Pi.
            with patch.object(history,'_alliance_active',return_value=True):
                self.assertEqual(history._marriage_transfer(s.game, s.game.state), ())
            self.assertEqual(s.game.state.officers[564].faction_id,'wu')
            for op,woman in [('separate',815),('promote',163),('dismiss',749)]:
                s.command('strategy',dict(city='wei',action='family_change',op=op,pair=pair(woman)),s.revision)
            save = s.export_save(compact=True)
            s.load_save(save,s.revision)
            self.assertEqual(save,s.export_save(compact=True))
            self.assertEqual([r['parents'] for r in rows() if r['parents'][0]==520 and 'ended' not in r],[[520,163]])
            self.assertFalse(rows()[pair(163)]['secondary'])
            self.assertEqual(seed.call_count,1)

    def test_legacy_save_and_no_extra_wedding_cost(self):
        s = self.start(enabled=False)
        save = s.export_save(compact=True)
        t = self.start()
        self.assertEqual(s.game.state.rng, t.game.state.rng)
        self.assertEqual(s.game.state.cities, t.game.state.cities)
        self.assertEqual(s.game.state.officers, t.game.state.officers)
        t.load_save(save,t.revision)
        self.assertEqual(t.export_save(compact=True),save)
        self.assertEqual(t.game.state.extension['households']['couples'],[])

    def test_authenticate_opening_rows(self):
        from copy import deepcopy
        s = self.start()
        for change in (dict(secondary=False),dict(start=1),dict(parents=[520,321]),dict(assigned=True)):
            state = deepcopy(s.game.state)
            row = next(r for r in state.extension['households']['couples'] if r['parents']==[520,163])
            row.update(change)
            with self.assertRaises(ValueError):
                households.validate(s.game,state)

    def test_historical_boundaries(self):
        from remake import marriage_register as reg
        def spouses(man,date):
            return {u.wife.split('-')[-1]:u.secondary(date) for u in reg.DATED
                    if u.husband.endswith(man) and u.active(date)}
        self.assertEqual(spouses('0521',19606),{'ding':False,'0816':True,'0164':True})
        self.assertEqual(spouses('0521',19707),{'0816':False,'0164':True})
        self.assertEqual(spouses('0521',20001),{'0816':False,'0164':True,'0750':True})
        self.assertEqual(spouses('0526',20407),{})
        self.assertEqual(spouses('0029',20408),{})
        self.assertEqual(spouses('0526',21508),{'0459':False,'0101':True})
        self.assertEqual(spouses('0526',22507),{'0101':False})
        self.assertEqual(spouses('0952',21011),{'0565':False})
        self.assertEqual(spouses('0952',21206),{})
        self.assertEqual(spouses('0952',21508),{'mu':False})
        self.assertEqual(spouses('0902',20810),{})
        self.assertEqual(spouses('0902',21707),{'0558':False})
        self.assertEqual(spouses('0945',22107),{'0622':False})
        self.assertEqual(spouses('0945',23801),{'zhang':False})
        self.assertEqual(spouses('0553',23801),{'0841':True,'langya':True,'nanyang':True})
        self.assertEqual(spouses('0553',25106),{'0779':False})
        self.assertEqual(len(reg.DATED), len(reg.BY_PAIR))
        for date in sorted({d for u in reg.DATED for d in (u.start,u.end,u.primary) if d}):
            active = [u for u in reg.DATED if u.active(date)]
            self.assertEqual(len({u.wife for u in active}),len(active),date)
            primary = [u.husband for u in active if not u.secondary(date)]
            self.assertEqual(len(set(primary)),len(primary),date)


if __name__ == '__main__':
    unittest.main()
