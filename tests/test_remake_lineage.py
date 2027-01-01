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

            self.assertEqual(len(rows()), 18)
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
        self.assertEqual(spouses('0526',21508),{'0459':False,'0101':True,'qiu':True})
        self.assertEqual(spouses('0526',22507),{'0101':False,'qiu':True})
        self.assertEqual(spouses('0952',21011),{'0565':False})
        self.assertEqual(spouses('0952',21206),{})
        self.assertEqual(spouses('0952',21508),{'mu':False})
        self.assertEqual(spouses('0902',20810),{})
        self.assertEqual(spouses('0902',21707),{'0558':False})
        self.assertEqual(spouses('0945',22107),{'0622':False})
        self.assertEqual(spouses('0945',23801),{'zhang':False})
        self.assertEqual(spouses('0553',23801),{'0841':True,'langya':True,'nanyang':True,'yuan':True})
        self.assertEqual(spouses('0553',25106),{'0779':False,'yuan':True})
        self.assertEqual(len(reg.DATED), len(reg.BY_PAIR))
        for date in sorted({d for u in reg.DATED for d in (u.start,u.end,u.primary) if d}):
            active = [u for u in reg.DATED if u.active(date)]
            self.assertEqual(len({u.wife for u in active}),len(active),date)
            primary = [u.husband for u in active if not u.secondary(date)]
            self.assertEqual(len(set(primary)),len(primary),date)


class OpeningBonds(unittest.TestCase):
    def campaign(self, stamp):
        from remake.session import CampaignSession
        session = CampaignSession([ROOT/'game/data/campaigns'/f'{stamp}.json'], record_journal=False)
        session.command('new', dict(faction='observer',seed=2026,households=True,opening_marriages=1,
                                    historical_women=True,officer_bonds=True), 0)
        return session

    def edge(self, session, x, y):
        from remake import officer_bonds as b, marriage_register as m
        state = session.game.state
        ids = {p.person_id:k for k,p in state.officers.items()}
        a,bk = ids[m._pid(x)],ids[m._pid(y)]
        self.assertEqual(b.score(state,a,bk), b.score(state,bk,a))
        return b.graph(state)['edges'][b.pair(a,bk)]

    def test_political_context_is_applied_at_opening_only(self):
        from remake import opening_bonds, officer_bonds
        with patch.object(opening_bonds,'seed',wraps=opening_bonds.seed) as seed:
            session = self.campaign('202-06')
            state = session.game.state
            self.assertEqual([self.edge(session,*pair)['value'] for pair in [(37,34),(37,29),(29,34)]],
                             [18,45,88])
            self.assertEqual(self.edge(session,521,526)['value'],95)
            self.assertEqual(self.edge(session,521,816)['value'],80)
            former = self.edge(session,521,'ding')
            self.assertEqual((former['kind'],former['value']),('former',5))
            self.assertNotIn(officer_bonds.pair(former['a'],former['b']),officer_bonds._married(state))
            officer_bonds.change(state,former['a'],former['b'],5,'visit')
            officer_bonds.register_kin(state)
            self.assertEqual(former['value'],10)
            saved=session.export_save(compact=True)
            session.load_save(saved,session.revision)
            self.assertEqual(self.edge(session,521,'ding')['value'],10)
            self.assertEqual(seed.call_count,1)

    def test_kin_and_named_disputes_by_scenario(self):
        for stamp, pairs in [
            ('190-01',[(987,736,86)]),('191-10',[(987,736,25),(35,32,25)]),
            ('196-06',[(521,'ding',80),(37,34,88)]),
            ('207-09',[(526,516,88),(929,946,35)]),
            ('219-07',[(521,501,90),(526,516,22),(952,959,92)]),
            ('249-01',[(542,571,10),(582,580,20),(553,542,45)])]:
            session=self.campaign(stamp)
            for first,second,value in pairs:
                with self.subTest(stamp=stamp,pair=(first,second)):
                    self.assertEqual(self.edge(session,first,second)['value'],value)

    def test_opening_display_keeps_ledger_ids(self):
        session = self.campaign('208-10')
        state = session.game.state
        state.player = state.officers[552].faction_id
        rows = households.view(session.game, state)['families']
        wives = [r for r in rows if r['parents'][0] == 552]
        self.assertEqual([r['opening_date'] for r in wives], [20101, 20101, 20401])
        for row in wives:
            self.assertEqual(row['parents'], state.extension['households']['couples'][row['pair']]['parents'])

    def test_shared_index_and_newborns(self):
        from remake import opening_bonds, officer_bonds as b
        opening_bonds.family_links.cache_clear()
        session=self.campaign('219-07')
        state=session.game.state
        book=state.extension['households']
        self.assertEqual(opening_bonds.family_links.cache_info().misses,1)
        index=next(i for i,c in enumerate(book['couples']) if c['parents']==[525,458])
        book['children'].update({'kid-a':dict(pair=index),'kid-b':dict(pair=index)})
        with patch.object(b, '_child_links', wraps=b._child_links) as join:
            b.register_kin(state, newborns=[])
            join.assert_not_called()
            b.register_kin(state, newborns=list(book['children']))
            join.assert_called_once()
        self.assertEqual(b.score(state,525,'kid-a'),95)
        self.assertEqual(b.score(state,520,'kid-a'),90)
        self.assertEqual(b.score(state,'kid-a','kid-b'),88)
        self.assertEqual(b.score(state,515,'kid-a'),82)
        self.assertEqual(opening_bonds.family_links.cache_info().misses,1)


class Register83(unittest.TestCase):
    def test_register_compatibility_and_one_pass(self):
        from remake import historical_women as h
        from remake.session import CampaignSession
        from remake.marriage_register import _pid
        session = CampaignSession([ROOT/'game/data/campaigns/225-07.json'],record_journal=False)
        with patch.object(h,'arrivals',wraps=h.arrivals) as query:
            session.command('new',dict(faction='observer',seed=22507,historical_women=True,
                            households=True,opening_marriages=1),0)
            self.assertEqual(query.call_count,1)
            game = session.game
            state = game.state
            ids = game.catalog.ids
            self.assertEqual([ids[_pid(key)] for key in h.ADDITION_KEYS],list(range(1272,1278)))
            self.assertNotIn(ids[_pid('donggui')],state.officers)
            self.assertEqual(state.officers[ids[_pid('zhou')]].faction_id,'wu')
            self.assertEqual(state.officers[ids[_pid('cai')]].faction_id,'wei')
            self.assertIn([ids[_pid(570)],ids[_pid('zhou')]],
                          [r['parents'] for r in state.extension['households']['couples']])
            self.assertEqual(h.arrivals(game.catalog,state),{})
            snap = session.export_save(compact=True)
            session.load_save(snap,session.revision)
            self.assertEqual(query.call_count,2)
            self.assertEqual(snap,session.export_save(compact=True))
        base = next(iter(session.catalogs.values()))
        original = session.surveyed_catalog(base)
        previous = h.apply(original,legacy=True)
        loaded = session._save_catalog(base,previous.sha256)
        self.assertEqual(previous.sha256,loaded.sha256)
        self.assertEqual(previous.ids,loaded.ids)
        self.assertNotIn(_pid('zhou'),loaded.ids)
        self.assertNotEqual(game.catalog.sha256,loaded.sha256)
        self.assertEqual(h.posting('donggui',196,6),('hedong','han'))
        self.assertEqual(h.posting('donggui',196,10),('yingchuan','han'))

    def test_active_preview_reuses_placement_and_preserves_garrisons(self):
        from remake import historical_women as ladies
        from remake.session import CampaignSession
        paths = [ROOT/'game/data/campaigns'/f'{stamp}.json' for stamp in ('184-02','225-07')]
        s = CampaignSession(paths, record_journal=False, preview_historical_women=True)
        with patch.object(ladies, 'apply', wraps=ladies.apply) as apply:
            city = s.preview_city('mainland184-02', 'henan')['city']
            s.preview_city('mainland184-02', 'wei')
            self.assertEqual(apply.call_count, 1)
            self.assertEqual([o['troops'] for o in city['officers']
                              if o['person_id']=='historical-lady-liu'], [0])
            s.preview_city('mainland225-07', 'wei')
            self.assertEqual(apply.call_count, 2)
        for row in s._scenario_previews():
            base = s.catalogs[row['id']]
            expanded = ladies.apply(base)
            resources, troops = base.opening_garrisons
            post_resources, post_troops = expanded.opening_garrisons
            self.assertEqual(resources, post_resources)
            self.assertEqual(troops, {p:post_troops[p] for p in troops})
            self.assertEqual(sum(troops.values()),sum(post_troops.values()))
            self.assertNotIn('historical-lady-liu',base.ids)
            s.command('new',dict(scenario=row['id'],faction='observer',seed=18402,
                                 historical_women=True),s.revision)
            from remake.session import faction_officer_counts
            self.assertEqual(row['faction_officers'],faction_officer_counts(s.game.catalog,s.game.state))

    def test_dated_wives_and_estimated_years(self):
        from remake import historical_women as h, marriage_register as m
        self.assertEqual(len(h.ADDITIONS),6)
        self.assertEqual({k for k,_,_,_,d,*_ in h.ADDITIONS if not d.endswith('?')},{'donggui'})
        self.assertTrue(all(row[3].endswith('?') for row in h.ADDITIONS))
        for key,start,end,side in [('zhou',22501,24105,False),('donggui',19701,20001,True),
                ('qiu',20601,22605,True),('yuan',20101,25205,True),('liu',17401,18801,True)]:
            u, = [u for u in m.DATED if u.wife == m._pid(key)]
            self.assertFalse(u.active(start-1))
            self.assertTrue(u.active(start))
            self.assertEqual(u.secondary(start),side)
            self.assertFalse(u.active(end))


if __name__ == '__main__':
    unittest.main()
