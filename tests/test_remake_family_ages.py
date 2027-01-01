"""Boundaries for family-only residents, commands and reproducible ages."""
from collections import Counter
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import civil_staff as staff, consort_limits, dated_events, households as h, operations, domestic
from remake.campaign import Campaign, Catalog
from remake.errors import GameError


class FamilyAges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def setUp(self):
        self.game = Campaign(self.catalog)
        self.game.command('new', dict(seed=2026, faction='wei', households=True), 0)
        self.refresh()

    def refresh(self):
        self.s = self.game.state
        self.pool = self.s.extension[h.FIELD]
        self.people = self.s.extension['civil_staff']
        self.city = self.s.cities['wei']

    def marry(self, first=520, second=815, **fields):
        self.game.command('strategy', dict(action='marry', city='wei', first=first, second=second,
                                           **fields), self.game.revision)
        self.refresh()

    def restore(self):
        saved = self.game.export_save()
        self.game.load_save(saved, self.game.revision)
        self.assertEqual(self.game.export_save(), saved)
        self.refresh()

    def child(self, months, girl=True):
        self.marry()
        now = staff.month_index(self.s)
        pair = self.pool['couples'][0]
        pair['start'] = now - months - 8
        n = self.people['next_id']
        while True:
            key = f'clerk-{n:06d}'
            if staff._seed(h._child_seed(self.s,key,520,815,now-months)) % 2 == girl:
                break
            n += 1
        self.people['next_id'] = n + 1
        self.pool['children'][key] = dict(pair=0, birth=now-months, art_version=h.art.EDITION,
            sibling=0, origin=pair['origin'].copy(), stats=[h._stats(self.s.officers[k]) for k in pair['parents']])
        self.restore()
        return key

    def advance(self, months):
        self.turns(months * 3)

    def turns(self, n):
        for _ in range(n):
            self.s.day += 10
            if self.s.day > 30:
                self.s.year, month = divmod(staff.month_index(self.s)+1,12)
                self.s.month = month + 1
                self.s.day = 1
            h.settle(self.game,self.s)
            h.settle(self.game,self.s)

    def choices(self):
        return {p['key']:p for p in h._candidates(self.game,self.s)}

    def test_clerks_old_dates_and_linear_weights(self):
        ages = Counter(staff.lifespan(n) for n in range(1081))
        self.assertEqual(ages, Counter({i:106-i for i in range(60,106)}))
        for city in self.people['cities'].values():
            person = city['candidate']
            if not person:
                continue
            self.assertIn(staff.age_at(person,person['offered_month']),range(15,21))
            old = dict(person)
            del old['life_version']
            before = staff.definition(old)
            self.assertIn(self.s.year-before.birth_year, range(20,36))
            self.assertIn(before.death_year-before.birth_year, range(60,76))
            city['candidate'] = old
            break
        self.restore()
        self.assertEqual(staff.definition(old),before)

    def test_pre_service_marriage_and_child_of_uncommissioned_mother(self):
        daughter = self.child(156)
        self.assertEqual(self.choices()[daughter]['age'],13)
        self.assertNotIn(daughter,self.city.roster.officer_ids)
        self.assertNotIn(daughter,self.people['people'])
        self.assertFalse(operations.fit(self.s,self.city,daughter))
        self.assertFalse(domestic._working(self.s,'wei',daughter))
        with self.assertRaises(GameError):
            self.game.command('strategy',dict(action='district',city='wei',members=['wei'],leader=daughter,
                               policy='guard',grain=0,reserve=0,objective=''),self.game.revision)
        seed = staff._seed
        with patch.object(staff,'_seed',side_effect=lambda k: 99 if k.startswith('family:') else seed(k)):
            self.marry(first=daughter,second=None)
        self.restore()
        pair = self.pool['couples'][1]
        husband = pair['parents'][0]
        self.assertEqual(pair['due'],[staff.month_index(self.s)+9, 1])
        self.assertGreaterEqual(h._age(self.game,self.s,husband),15)
        self.assertNotIn(daughter,self.s.officers)
        self.turns(27)
        self.assertEqual(len(self.pool['children']),1)
        self.turns(1)
        grandchild = list(self.pool['children'])[-1]
        self.assertEqual(h._age(self.game,self.s,grandchild),0)
        before = h._child_record(self.game,self.s,grandchild)
        self.turns(43)
        self.assertNotIn(daughter,self.s.officers)
        with patch.object(self.game,'_city_occupancy',wraps=self.game._city_occupancy) as occupancy:
            self.advance(1)
            self.assertLessEqual(occupancy.call_count,len(self.s.cities))
        self.assertEqual(self.city.roster.officer_ids.count(daughter),1)
        self.assertEqual(h._child_record(self.game,self.s,grandchild),before)
        self.assertEqual(staff.age_at(self.people['people'][daughter],staff.month_index(self.s)),15)
        h.validate(self.game,self.s)

    def test_service_month_and_male_minimum(self):
        son = self.child(179,False)
        self.assertNotIn(son,self.choices())
        self.advance(1)
        self.assertEqual(self.choices()[son]['age'],15)
        self.assertEqual(self.choices()[son]['limit'],6)
        self.assertIn(son,self.s.officers)
        self.assertEqual(staff.definition(self.people['people'][son]).service_year,self.s.year)

    def test_son_inherits_before_commission_and_without_an_active_marriage(self):
        son = self.child(179,False)
        dated_events._retire(self.game,self.s,self.s.officers[520].person_id)
        self.assertNotIn(son,self.choices())
        self.advance(1)
        candidate = self.choices()[son]
        self.assertEqual((candidate['limit'],candidate['inherited_limit']), (8,8))

    def test_female_minimum_and_rejected_attempt_is_atomic(self):
        key = self.child(155)
        self.assertNotIn(key,self.choices())
        before = self.game.export_save()
        with self.assertRaises(GameError):
            self.marry(first=key,second=None)
        self.assertEqual(self.game.export_save(),before)
        self.advance(1)
        self.assertIn(key,self.choices())

    def test_match_before_service_waits_for_15_and_stays_a_clerk(self):
        with patch.object(h,'_match_age',return_value=13):
            self.marry(second=None)
        self.restore()
        key = self.pool['couples'][0]['parents'][1]
        self.assertNotIn(key,self.s.officers)
        self.assertNotIn(key,self.choices())
        self.assertIn(key,h._busy(self.s))
        self.advance(23)
        self.assertNotIn(key,self.s.officers)
        self.advance(1)
        self.assertIn(key,self.s.officers)
        self.assertNotIn('birth_month',self.people['people'][key])
        self.assertNotIn(key,self.pool['children'])
        self.assertEqual(h._age(self.game,self.s,key),15)
        h.validate(self.game,self.s)
        staff.synchronize(self.game,self.s,checks=False)
        staff.validate(self.game,self.s)

    def test_random_spouses_use_local_clerk_stats_and_fixed_age_bands(self):
        seeds = range(256)
        self.assertEqual({h._match_age(n, True) for n in seeds}, {13, 14, 15})
        self.assertEqual({h._match_age(n, False) for n in seeds}, {15})
        for first, woman in ((520, True), (815, False)):
            self.setUp()
            city = self.choices()[first]['city']
            self.game.command('strategy', dict(action='marry', city=city, first=first, second=None),
                              self.game.revision)
            self.refresh()
            key, = self.pool['matches']
            match = h._match_record(self.game, self.s, key)
            self.assertEqual(match['gender'], 'female' if woman else 'male')
            self.assertIn(h._age(self.game, self.s, key), (13, 14, 15) if woman else (15,))
            ratings = h.view(self.game, self.s)['members'][key]['stats']
            self.assertEqual(ratings, [match['profile'][k] for k in h.STATS])
            if key not in self.s.officers:
                self.assertEqual(ratings, h.pending_cards(self.game, self.s)[key]['stats'])
            n = int(key[6:])
            self.people['next_id'] = n
            candidate = staff.new_candidate(self.game, self.s, city, [100 if woman else 0])
            self.assertEqual(candidate['profile'], match['profile'])
            self.assertEqual(match['profile']['leadership'], staff._leadership(self.s, n))

    def test_legacy_spouse_keeps_existing_birthday_and_gets_command_rating(self):
        with patch.object(h, '_match_age', return_value=38):
            self.marry(second=None)
        key, = self.pool['matches']
        person = self.people['people'][key]
        rating = person['profile'].pop('leadership')
        self.s.officers[key].profile = staff.officer_profile(person)
        saved = self.game.export_save()
        self.game.load_save(saved, self.game.revision)
        self.refresh()
        self.assertEqual(h._age(self.game, self.s, key), 38)
        self.assertEqual(self.people['people'][key]['profile']['leadership'], rating)
        self.restore()

    def test_role_limits_downgrade_and_no_implicit_secondary(self):
        self.marry()
        self.assertEqual(self.choices()[520]['limit'],8)
        with self.assertRaises(GameError):
            self.marry(second=None)
        with self.assertRaises(GameError):
            self.marry(second=508,secondary=True)  # Cao Xian
        self.marry(second=321,secondary=True)
        self.restore()
        self.assertEqual(self.choices()[520]['used'],1)
        self.assertNotIn(321,self.choices())
        self.assertNotIn(815,self.choices())
        with patch.dict(self.s.extension['leaders'],wei=321), patch.object(h.battle_command,'governor',return_value=None):
            self.assertNotIn(520,self.choices())
            h.validate(self.game,self.s)
        self.assertEqual(consort_limits.capacity(self.s, 1, {}), 1)
        self.assertEqual(consort_limits.capacity(self.s, 'clerk-000001', {}), 0)

    def test_quota_uses_present_office_once_per_query_not_per_person(self):
        # Yin Li is a regular serving officer in this opening. Change his posts
        # without advancing time and ensure none stack, even with a governorship.
        key = 13
        post = self.s.extension['domestic']['factions']['wei']
        with patch.object(h.battle_command, 'governor', return_value=None) as governors, \
                patch.object(consort_limits, 'allowances', wraps=consort_limits.allowances) as calls:
            self.assertEqual(self.choices()[key]['limit'], 1)
            self.assertEqual(calls.call_count, 1)
            self.assertEqual(governors.call_count, len(self.s.cities))
            post['specialists'] = {'farm':key, 'train':key}
            self.assertEqual(self.choices()[key]['limit'], 3)
            governors.return_value = key
            self.assertEqual(self.choices()[key]['limit'], 4)
            post['civil'] = key
            self.assertEqual(self.choices()[key]['limit'], 8)
            post['military'] = 520
            self.assertEqual(self.choices()[520]['limit'], 8)
            post['civil'] = None
            self.assertEqual(self.choices()[key]['limit'], 4)
            self.assertEqual(calls.call_count, 6)

    def test_experience_bands_and_maximum_over_office(self):
        from remake.officers import experience_tier
        key = 13
        officer = self.s.officers[key]
        for n, threshold in enumerate((1000, 2000, 3500, 5000, 7500, 10000, 15000), 1):
            for experience, expected in ((threshold - 1, n), (threshold, n + 1)):
                officer.experience, officer.tier = experience, experience_tier(experience)
                self.assertEqual(consort_limits.capacity(self.s,key,{}),expected)
                self.assertEqual(consort_limits.capacity(self.s,key,{key:4}),max(4,expected))
        officer.experience = 49999
        with patch.object(h.battle_command, 'governor', return_value=key):
            self.assertEqual(self.choices()[key]['limit'],8)
        self.s.extension['domestic']['factions']['wei']['specialists'] = {'train':key}
        self.assertEqual(self.choices()[key]['limit'],8)
        self.assertEqual(self.choices()[392]['limit'],8)
        self.assertEqual(self.choices()[214]['limit'],8)

    def test_royal_blood_sworn_sister_adopted_sons_and_grandchildren(self):
        s = self.s
        post = s.extension['domestic']['factions']['wei']
        self.assertEqual(consort_limits.allowances(self.game,s)[525], 6)
        self.assertEqual(consort_limits.allowances(self.game,s)[182], 6)  # Guan Ping
        # Same-turn social changes. A sworn sister's adopted son belongs in
        # the first generation. Her own sworn brother is not the ruler's.
        self.pool['social'] = {'edges':{
            '321|520':dict(kind='sworn',a=520,b=321),
            '13|321':dict(kind='adopt',a=321,b=13),
            '13|60':dict(kind='adopt',a=13,b=60),
            '60|90':dict(kind='adopt',a=60,b=90),
            '90|196':dict(kind='adopt',a=90,b=196),
            '307|321':dict(kind='sworn',a=321,b=307),
        }}
        def limit(k):
            return consort_limits.capacity(s,k,consort_limits.allowances(self.game,s))
        self.assertEqual([limit(k) for k in (13,60,90,196,307)], [6,4,2,1,1])
        post['military'] = 90
        self.assertEqual(limit(90), 8)
        self.pool['social']['edges'].pop('321|520')
        self.assertEqual(limit(13), 1)
        self.pool['social']['edges']['13|520'] = dict(kind='adopt',a=520,b=13)
        self.assertEqual(limit(13), 6)
        self.assertEqual(limit(60), 4)

    def test_recorded_adoption_survives_a_loyalty_exception(self):
        game, state = self.game, self.s
        father = state.officers[951].person_id  # Liu Bei
        son = state.officers[958].person_id     # Liu Feng
        original = h._kin(True, True)[0].get(son, set()).copy()
        self.assertEqual(consort_limits.allowances(game, state).get(958), 6)
        dated_events._retire(game, state, father)
        inherited = {}
        self.assertEqual(consort_limits.allowances(game, state, inherited=inherited)[958], 8)
        self.assertEqual(inherited[958], 8)
        self.assertEqual(h._kin(True, True)[0].get(son, set()), original)

    def test_named_collateral_lines_supply_generation_but_no_inheritance(self):
        game = Campaign(Catalog(ROOT/'game/data/campaigns/200-01.json'))
        game.command('new', dict(seed=2026, faction='wei', households=True), 0)
        state = game.state
        limits = consort_limits.allowances(game, state)
        # Ma Dai under Ma Teng, Zhang Yun and Liu Pan under Liu Biao.
        self.assertEqual([limits.get(k) for k in (765, 594, 950)], [6, 6, 6])
        dated_events._retire(game, state, state.officers[770].person_id)
        inherited = {}
        consort_limits.allowances(game, state, inherited=inherited)
        self.assertEqual(inherited[768], 8)   # Ma Chao
        self.assertNotIn(765, inherited)

    def test_collateral_labels_are_relative_to_the_current_ruler(self):
        state = self.s
        # Cao Xiu is in Cao Pi's generation. Cao Hong is in Cao Cao's.
        limits = consort_limits.allowances(self.game, state)
        self.assertEqual([limits.get(k) for k in (504, 510)], [6, 8])
        state.extension['leaders']['wei'] = 525
        with patch.object(h.battle_command, 'governor', return_value=None):
            post = state.extension['domestic']['factions']['wei']
            post.update(civil=None, military=None, specialists={})
            limits = consort_limits.allowances(self.game, state)
            self.assertEqual(limits.get(504), 8)
            self.assertEqual(limits.get(510), 6)
            for month, expected in ((3, 6), (4, None), (6, 6)):
                state.year, state.month = 226, month
                self.assertEqual(consort_limits.allowances(self.game, state).get(510), expected)

    def test_inheritance_captured_before_death_and_persists_in_save(self):
        game, state = self.game, self.s
        def cap(key):
            return consort_limits.capacity(state, key, consort_limits.allowances(game,state))
        self.assertEqual(cap(525),6)
        father = state.officers[520].person_id
        dated_events._retire(game,state,father)
        self.assertEqual(self.pool['consort_legacy'][father],8)
        self.assertEqual(cap(525),8)
        self.assertEqual(cap(515),8)
        game._reconcile_factions(state)
        self.restore()
        self.assertEqual(self.pool['consort_legacy'][father],8)
        self.pool['consort_legacy'][father] = 120
        with self.assertRaises(ValueError):
            h.validate(self.game,self.s)

    def test_emperor_sons_only_inherit_eight_across_a_death_batch(self):
        game = Campaign(Catalog(ROOT/'game/data/campaigns/221-07.json'))
        game.command('new',dict(seed=2026,faction='wei',households=True),0)
        state = game.state
        recorder = consort_limits.death_recorder(game,state)
        with patch.object(consort_limits,'allowances', wraps=consort_limits.allowances) as calls:
            self.assertEqual(calls.call_count,0)
            for k in (525,515):
                dated_events._retire(game,state,state.officers[k].person_id,recorder)
            self.assertEqual(calls.call_count,1)
        self.assertEqual(state.extension[h.FIELD]['consort_legacy'][state.officers[525].person_id],8)
        self.assertEqual(consort_limits.allowances(game,state)[500],8)

    def test_adopted_son_keeps_higher_personal_and_inherited_limits(self):
        s = self.s
        self.pool['social'] = {'edges':{'13|60':dict(kind='adopt',a=13,b=60)}}
        s.officers[13].experience = 5000
        child = s.officers[60]
        dated_events._retire(self.game,s,s.officers[13].person_id)
        limits = consort_limits.allowances(self.game,s)
        self.assertEqual(consort_limits.capacity(s,60,limits),5)
        child.experience = 15000
        self.assertEqual(consort_limits.capacity(s,60,limits),8)
        child.experience = 0
        self.assertEqual(consort_limits.allowances(self.game,s,used={60:7})[60],7)
        dated_events._retire(self.game,s,child.person_id)
        self.assertEqual(self.pool['consort_legacy'][child.person_id],5)

    def test_ceremonial_dress_and_pending_or_refused_accession_do_not_entitle_emperor(self):
        def limit():
            return consort_limits.allowances(self.game, self.s)[self.s.extension['leaders']['wei']]
        self.s.year, self.s.month = 217, 10
        self.assertEqual(limit(), 8)
        self.s.year, self.s.month = 220, 10
        self.assertEqual(limit(), 8)  # Cao Cao is still alive in this branch.
        self.s.extension['leaders']['wei'] = 525
        with patch.object(consort_limits.history_arc, 'view', return_value=[dict(kind='historical_arc_wei')]):
            self.assertEqual(limit(), 8)
        self.s.extension['historical_campaigns'] = {'historical_arc_wei':self.s.turn}
        with patch.object(consort_limits.history_arc, 'decisions', return_value={'historical_arc_wei':'diverge'}):
            self.assertEqual(limit(), 8)
        with patch.object(consort_limits.history_arc, 'decisions', return_value={'historical_arc_wei':'record'}):
            self.assertEqual(limit(), 120)

    def test_emperor_primary_is_separate_and_121st_consort_is_rejected(self):
        self.game = Campaign(Catalog(ROOT/'game/data/campaigns/221-07.json'))
        self.game.command('new', dict(seed=2026, faction='wei', households=True), 0)
        self.refresh()
        home = self.s.cities['henan']
        ruler = 525
        def man(**mode):
            return next((p for p in h._candidates(self.game, self.s, **mode) if p['key']==ruler), None)
        a = man(local=True)
        self.assertEqual(a['limit'], 120)
        def seek(secondary):
            match = h._seek(self.game, self.s, home, a)
            h._couple(self.game, self.s, a, match, 'seek', secondary)
        seek(False)
        for _ in range(119):
            seek(True)
        for row in (man(local=True), man(ai_owners={'wei'}), man()):
            self.assertEqual((row['wife'],row['used'],row['limit']), (True,119,120))
        payload = dict(action='marry', city='henan', first=ruler, second=None, secondary=True)
        self.game.command('strategy', payload, self.game.revision)
        self.refresh()
        self.restore()
        self.assertIsNone(man(local=True))
        self.assertIsNone(man(ai_owners={'wei'}))
        self.assertIsNone(man())
        summary = h.view(self.game,self.s)['members'][ruler]
        self.assertEqual((summary['used'],summary['limit']), (120,120))
        with self.assertRaises(GameError):
            self.game.command('strategy', payload, self.game.revision)
        self.assertEqual(len(self.pool['couples']), 121)
        with patch.dict(self.s.extension['leaders'], wei=662):
            h.validate(self.game, self.s)
            self.assertIsNone(man(local=True))
        home = self.s.cities['henan']
        seek(True)
        with self.assertRaises(ValueError):
            h.validate(self.game, self.s)

    def test_marquis_prince_and_accession_order(self):
        def current():
            return consort_limits.allowances(self.game, self.s)
        self.assertEqual(current()[146], 8)  # Guan Yu: sworn brother outranks marquis
        self.assertEqual(current()[662], 6)  # Zhang Liao
        self.s.year, self.s.month = 217, 7
        self.assertEqual(current()[515], 6)  # Cao Zhi, before the grant of a kingdom
        self.s.year, self.s.month = 222, 4
        self.s.extension['leaders']['wei'] = 525
        self.assertEqual(current()[515], 8)
        self.s.extension['leaders']['wei'] = 520
        self.assertEqual(current()[515], 6)

    def test_same_surname_and_direct_lines_only(self):
        def candidate(i, surname, woman, ancestors, parents):
            return dict(identity=i, surname=h._surname(surname).translate(h._VARIANTS),
                        female=woman,kin=ancestors,parents=parents)
        man = candidate('a','诸葛亮',False,['x','y'],['x'])
        self.assertFalse(h._compatible(man,candidate('b','諸葛',True,[],[])))
        self.assertFalse(h._compatible(man,candidate('y','張',True,[],[])))
        self.assertFalse(h._compatible(man,candidate('b','張',True,['x'],['x'])))
        self.assertTrue(h._compatible(man,candidate('b','張',True,['z','y'],['z'])))
        self.assertTrue(h._compatible(man,candidate('b','張',True,['z','x'],['z'])))

    def test_conception_month_boundaries_and_no_reroll(self):
        self.assertEqual([h.conception_rate(n) for n in (12,13,15,16,18,19,20,29,30,34,35,39,40,44,45,46)],
                         [0,225,225,225,225,225,225,225,175,175,125,125,50,50,15,15])
        calls, seed = [], staff._seed
        def draw(key):
            if key.startswith('family:'):
                calls.append(key)
                return 225 if len(calls)==1 else 224
            return seed(key)
        with patch.object(staff,'_seed',side_effect=draw), patch.object(h, '_miscarried', return_value=False):
            self.marry(second=321)
            self.assertNotIn('due',self.pool['couples'][0])
            self.advance(1)
            self.assertEqual(self.pool['couples'][0]['due'],[self.pool['month']+9, 1])
            self.advance(7)
            self.assertEqual(len(calls),2)
            self.assertFalse(self.pool['children'])
            self.advance(41)
            self.assertEqual(len(self.pool['children']),4)
            self.assertEqual(len(calls),6)
            self.assertEqual(len(set(calls)),6)
            h.validate(self.game,self.s)
        self.s.officers[321].alive = False
        self.advance(8)
        self.assertEqual(len(self.pool['children']),4)
        self.assertNotIn('due',self.pool['couples'][0])

    def test_delivery_and_recovery_at_each_ten_day_boundary(self):
        for phase in range(3):
            with self.subTest(phase=phase), patch.object(h, '_current_rate', return_value=1000) as attempt, \
                    patch.object(h, '_miscarried', return_value=False) as loss, \
                    patch.object(h, 'birth_count', return_value=2):
                self.setUp()
                self.turns(phase)
                choices = self.choices()
                h._couple(self.game, self.s, choices[520], choices[321], 'internal')
                start = staff._tick(self.s)
                row = self.pool['couples'][0]
                self.assertEqual(row['due'], list(divmod(start + 28, 3)))
                for invalid in ([row['due'][0], 3], [row['due'][0], True], [self.pool['month'] + 11, 0], []):
                    with patch.dict(row, due=invalid), self.assertRaises(ValueError):
                        h.validate(self.game, self.s)
                self.turns(27)
                self.assertFalse(self.pool['children'])
                loss.assert_called_once()
                self.turns(1)
                self.assertEqual(len(self.pool['children']), 2)
                for child in self.pool['children'].values():
                    self.assertEqual(child['birth'] * 3 + child['birth_phase'], start + 28)
                display = h.view(self.game, self.s)['families'][0]
                self.assertEqual(display['recovery_until'], divmod(start + 34, 3))
                self.turns(5)
                attempt.assert_called_once()
                self.assertNotIn('due', row)
                self.turns(1)
                self.assertEqual(attempt.call_count, 2)
                self.assertEqual(row['due'], list(divmod(start + 62, 3)))
                h.validate(self.game, self.s)
                with patch.dict(row, due=list(divmod(start + 61, 3))), self.assertRaises(ValueError):
                    h.validate(self.game, self.s)

    def test_legacy_active_pregnancy_after_old_birth_is_preserved(self):
        self.child(0)
        row = self.pool['couples'][0]
        row['due'] = self.pool['month'] + 8
        self.restore()
        with patch.object(h, '_miscarried', return_value=False):
            self.turns(28)
        self.assertGreaterEqual(len(self.pool['children']), 2)
        h.validate(self.game, self.s)

    def test_loss_midpoints_and_conception_age_even_over_45(self):
        ages = (12, 13, 15, 16, 18, 19, 20, 24, 25, 29, 30, 34, 35, 39, 40, 44, 45, 46, 70)
        expected = (0, 1580, 1580, 1100, 1100, 1100, 1100, 1100, 985, 985,
                    1300, 1300, 2085, 2085, 3320, 3320, 5525, 5525, 5525)
        self.assertEqual(tuple(map(h.loss_rate, ages)), expected)
        self.marry(second=321)
        row = self.pool['couples'][0]
        now = self.pool['month']
        row['due'] = [now + 9, 1]
        for years, risk in zip(ages[1:], expected[1:]):
            with patch.object(h, '_age_at', return_value=years) as age:
                with patch.object(staff, '_seed', return_value=risk-1):
                    self.assertTrue(h._miscarried(self.game, self.s, row))
                age.assert_called_once_with(self.game, self.s, 321, now)
                with patch.object(staff, '_seed', return_value=risk):
                    self.assertFalse(h._miscarried(self.game, self.s, row))

    def test_weighted_loss_windows_preserve_every_age_band(self):
        weights = (3143, 2843, 2025, 1074, 337, 142, 117, 93, 92, 46, 45, 45)
        h._loss_turn.cache_clear()
        self.addCleanup(h._loss_turn.cache_clear)
        with patch.object(staff, '_seed', side_effect=range(10002)) as draw:
            windows = Counter(h._loss_turn(i, 520, 321, 7500) for i in range(10002))
            self.assertEqual(windows, dict(enumerate(weights, 3)))
            self.assertEqual(h._loss_turn(10001, 520, 321, 7500), 14)
            self.assertEqual(draw.call_count, 10002)
        for age, _, risk in h.RATES:
            self.assertEqual(sum(h.loss_rate(age) * n for n in windows.values()), risk * 10002)

    def test_loss_is_settled_once_at_the_end_of_each_window(self):
        for turn in range(3, 15):
            with self.subTest(day=turn*10), patch.object(h, '_conceive'), \
                    patch.object(h, '_loss_turn', return_value=turn), \
                    patch.object(h, '_miscarried', return_value=True) as check:
                self.setUp()
                self.marry(second=321)
                row = self.pool['couples'][0]
                row['due'] = list(divmod(staff._tick(self.s) + 28, 3))
                self.turns(turn - 1)
                check.assert_not_called()
                self.assertIn('due', row)
                self.turns(1)
                self.assertNotIn('due', row)
                self.turns(28 - turn)
                check.assert_called_once()
                self.assertFalse(self.pool['children'])
                self.assertEqual(sum('流產' in line for line in self.s.log), 1)

    def test_older_mother_can_deliver_and_save(self):
        with patch.object(h, '_match_age', return_value=49), patch.object(h, '_conceive'):
            self.marry(second=None)
        row = self.pool['couples'][0]
        self.assertEqual(h._current_rate(self.game, self.s, row, self.pool['month']), 15)
        row['due'] = self.pool['month'] + 8
        self.restore()
        self.assertEqual(h.view(self.game, self.s)['families'][0]['loss_rate'], 5525)
        with patch.object(h, '_miscarried', return_value=False) as check:
            self.turns(28)
            check.assert_called_once()
        self.assertGreater(len(self.pool['children']), 0)
        h.validate(self.game, self.s)

    def test_save_rejects_bad_due_and_underage_service(self):
        key = self.child(180)
        self.pool['month']-=1
        h.settle(self.game,self.s)
        self.game.command('strategy',dict(city='wei',action='delegate',automatic=True,
                          personnel=True,military=True,development='balanced'),self.game.revision)
        self.restore()
        with patch.dict(self.pool['couples'][0],due=self.pool['month']+9),self.assertRaises(ValueError):
            h.validate(self.game,self.s)
        with patch.dict(self.people['people'][key],hired_month=self.pool['month']-1),self.assertRaises(ValueError):
            h.validate(self.game,self.s)


    def test_large_sibship_recycles_after_exhaustion(self):
        for region in h.art.REGIONS:
            for gender in ('male', 'female'):
                def face(i):
                    return h.art.descendant({region:1024},gender,123,set(),i)
                first = [face(i) for i in range(6)]
                self.assertEqual(len(set(first)),6)
                self.assertTrue(face(86))
                if region == 'plain':
                    self.assertIn(face(86), {face(i) for i in range(12)})

    def test_multiple_delivery_identity_spacing_and_save(self):
        seed = staff._seed
        def always(key):
            return 8 if key.startswith('family:') else seed(key)
        with patch.object(staff,'_seed',side_effect=always):
            self.marry(second=321)
        for size in [2,3,4,5]:
            with self.subTest(size=size), patch.object(h,'birth_count',return_value=size):
                self.pool['month'] -= 1
                row = self.pool['couples'][0]
                row['start'] = self.pool['month'] - 9
                row['due'] = [self.pool['month'] + 1, 0]
                h.settle(self.game,self.s)
                h.settle(self.game,self.s)
                self.restore()
                twins = h.view(self.game,self.s)['families'][0]['children']
                self.assertEqual(len(twins),size)
                self.assertEqual(len(set(t['name'] for t in twins)),size)
                self.assertEqual(len(set(t['key'] for t in twins)),size)
                self.assertEqual(sorted(t['order'] for t in twins),list(range(1,size+1)))
                self.assertTrue(all(t['multiple']==size and t['age']==0 and not t['serving'] for t in twins))
                self.assertEqual(len({tuple(t['stats']) for t in twins}),size)
                with patch.dict(self.pool['children'][twins[1]['key']],order=1), self.assertRaises(ValueError):
                    h.validate(self.game,self.s)
                self.pool['children'].pop(twins[-1]['key'])
                with self.assertRaises(ValueError):
                    h.validate(self.game,self.s)
                self.pool['children'].clear()

    def test_widow_waits_for_existing_pregnancy(self):
        self.marry(second=321)
        row = self.pool['couples'][0]
        row['due'] = self.pool['month']+8
        self.s.officers[520].alive = False
        second = self.choices()[321]
        husband = next(c for c in self.choices().values() if c['owner']=='wei' and h._compatible(c,second))
        h._couple(self.game,self.s,husband,second,'internal')
        self.assertNotIn('due', self.pool['couples'][-1])
        self.turns(28)
        self.assertEqual([k['pair'] for k in self.pool['children'].values()],[0])
        with patch.object(h, '_conceive') as attempt:
            self.turns(5)
            attempt.assert_not_called()
            self.turns(1)
            self.assertIn(self.pool['couples'][1], [c.args[2] for c in attempt.call_args_list])
        h.validate(self.game,self.s)

    def test_legacy_register_keeps_dates(self):
        self.marry()
        self.pool['version'] = 1
        del self.pool['couples'][0]['secondary']
        self.restore()
        self.assertEqual(self.pool['version'],1)
        self.marry(second=321,secondary=True)
        self.restore()
        self.assertEqual(len(self.pool['couples']),2)


class CalendarDelivery(unittest.TestCase):
    def test_loss_one_check_save_restore_and_next_cycle(self):
        from test_remake_civil_staff_campaign import CivilStaffCampaignTests, staff_catalog
        game = Campaign(staff_catalog())
        game.command('new', dict(faction='shu', households=True, officer_bonds=True, seed=88), 0)
        step = CivilStaffCampaignTests().step
        pool = lambda: game.state.extension[h.FIELD]
        with patch.object(h, '_conceive'):
            game.command('strategy', dict(action='marry',city='xiangyang',first=951,second=None), game.revision)
        pool()['couples'][0]['due'] = pool()['month'] + 8
        turn = h._loss_turn(game.state.seed, *pool()['couples'][0]['parents'], staff._tick(game.state))
        for _ in range(turn - 1):
            step(game)
        saved = game.export_save()
        for _ in range(2):
            h._loss_turn.cache_clear()
            game.load_save(saved, game.revision)
            with patch.object(h, '_miscarried', return_value=True) as check, \
                    patch.object(h, '_conceive') as try_again:
                step(game)
                h.settle(game, game.state)
                check.assert_called_once()
                try_again.assert_not_called()
                self.assertNotIn('due', pool()['couples'][0])
                self.assertNotIn('loyalty_due', pool()['couples'][0])
                self.assertFalse(pool()['children'])
                self.assertEqual(sum('流產' in line for line in game.state.log), 1)
                after = game.export_save()
                game.load_save(after, game.revision)
                for _ in range(3):
                    step(game)
                try_again.assert_called_once()
                check.assert_called_once()

    def test_real_turn_twins_over_new_year(self):
        from test_remake_civil_staff_campaign import CivilStaffCampaignTests, staff_catalog
        game = Campaign(staff_catalog())
        game.command('new',dict(faction='shu',households=True,seed=373),0)
        game.command('strategy',dict(action='marry',city='xiangyang',first=439,second=None),game.revision)
        pool = lambda: game.state.extension[h.FIELD]
        self.assertEqual(pool()['couples'][0]['due'],[pool()['month']+9, 1])
        step = CivilStaffCampaignTests().step
        for turn in range(1,29):
            step(game)
            if turn in (7,23,24,27,28):
                before = game.export_save()
                game.load_save(before,game.revision)
                self.assertEqual(game.export_save(),before)
            self.assertEqual(len(pool()['children']),0 if turn<28 else 2)
        self.assertEqual([c['order'] for c in pool()['children'].values()],[1,2])
        self.assertTrue(all(k not in game.state.officers for k in pool()['children']))


if __name__ == '__main__':
    unittest.main()
