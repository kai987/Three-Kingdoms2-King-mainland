"""Households and delegation. Transactions, independent draws and calendar guards."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (civil_staff as staff, command_books, diplomacy, family_portraits as art,
                    households as h, strategy, strategy_districts as districts, succession)
from remake.campaign import Campaign, Catalog
from remake.errors import GameError


class Households(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def start(self, owner='shu', enabled=True):
        self.game = Campaign(self.catalog)
        opts = dict(households=True) if enabled else {}
        self.game.command('new',dict(seed=2026, faction=owner, **opts),0)
        return self.game.state

    def order(self, action='marry', city='jiangxia', **fields):
        self.game.command('strategy',dict(action=action, city=city, **fields),self.game.revision)
        return self.game.state

    def restore(self):
        saved = self.game.export_save()
        self.game.load_save(saved, self.game.revision)
        return self.game.state

    def test_old_save_enables_without_reroll_and_duplicate_is_atomic(self):
        state = self.start(enabled=False)
        before = deepcopy(state.extension['civil_staff'])
        self.assertNotIn(h.FIELD, state.extension)
        state = self.order('family_enable')
        self.assertEqual(before,state.extension['civil_staff'])
        gold = state.cities['jiangxia'].gold
        books = command_books.remaining(state,'shu')
        with patch.object(h,'_candidates',wraps=h._candidates) as scan:
            state = self.order(first=439,second=248)
            self.assertEqual(scan.call_count,1)
        self.assertEqual(gold-40,state.cities['jiangxia'].gold)
        self.assertEqual(books-1,command_books.remaining(state,'shu'))
        saved = self.game.export_save()
        with self.assertRaises(GameError):
            self.order(first=439,second=None)
        self.assertEqual(saved,self.game.export_save())
        self.assertEqual([439,248],self.restore().extension[h.FIELD]['couples'][0]['parents'])

    def test_foreign_and_local_spouse_and_kin(self):
        state = self.start()
        with self.assertRaises(GameError):
            self.order(first=792,second=791)  # Mi siblings
        diplomacy._change_relation(state,'shu','wu',100)
        candidates = list(h._candidates(self.game,state))
        partner = next(p for p in candidates if p['owner']=='wu' and p['female'])
        gold = state.cities['jiangxia'].gold
        score = diplomacy.relation(state,'shu','wu')
        offer = dict(direction='receive', gold=800, grain=5000, equipment='', city='')
        with self.assertRaises(GameError):
            self.order(first=439,second=partner['key'],offer=offer)
        state = self.order(first=951,second=partner['key'],offer=offer)
        self.assertEqual('shu',state.officers[partner['key']].faction_id)
        self.assertEqual(min(diplomacy.maximum(state),score+5),diplomacy.relation(state,'shu','wu'))
        self.assertEqual(gold-900,state.cities['jiangxia'].gold)
        state = self.order(first=248,second=None)
        key = state.extension[h.FIELD]['couples'][1]['parents'][0]
        self.assertFalse(h.female(state,state.officers[key]))
        self.assertEqual(gold-1020,state.cities['jiangxia'].gold)
        self.assertIn(key,self.restore().cities['jiangxia'].roster.officer_ids)

    def test_birth_receipts_use_one_settlement_and_snapshot_all_names(self):
        self.start()
        self.order(first=439, second=248)
        with patch.object(h, '_match_age', return_value=14):
            state = self.order(first=951, second=None)
        pool = state.extension[h.FIELD]
        match, = pool['matches'].values()
        match['start'] -= 12
        match['birth'] -= 12
        pool['month'] -= 1
        for pair in pool['couples']:
            pair['start'] -= 12
            pair['due'] = [pool['month'] + 1, 0]
        with patch.object(h, 'birth_count', side_effect=[2, 1]) as count, \
                patch.object(h, '_homes', wraps=h._homes) as homes:
            h.settle(self.game, state)
            h.settle(self.game, state)
            self.assertEqual(count.call_count, 2)
            homes.assert_called_once()
        births = [e for e in state.extension['events']['items'] if e['kind'] == 'child_birth']
        self.assertEqual([len(e['details']['children']) for e in births], [2, 1])
        for i, event in enumerate(births):
            self.assertEqual((event['turn'], event['day'], event['factions']), (state.turn, 1, ['shu']))
            father, mother = pool['couples'][i]['parents']
            self.assertEqual(event['details'], dict(father=h._name(self.game, state, father),
                mother=h._name(self.game, state, mother),
                children=[h._name(self.game, state, k) for k,r in pool['children'].items() if r['pair']==i]))
        with patch.object(h, 'birth_count', return_value=2):
            restored = self.restore()
            h.settle(self.game, restored)
            self.assertEqual([e for e in restored.extension['events']['items'] if e['kind']=='child_birth'], births)
            restored.extension['events']['items'][-1]['details']['children'] = []
            with self.assertRaises(ValueError):
                self.game.validate(restored)

    def test_foreign_birth_does_not_interrupt_player(self):
        self.start()
        state = self.order(first=439, second=248)
        pool = state.extension[h.FIELD]
        pool['couples'][0]['due'] = [pool['month'], 1]
        state.day, state.player = 11, 'wei'
        h.settle(self.game, state)
        self.assertTrue(pool['children'])
        self.assertFalse(any(e['kind']=='child_birth' for e in state.extension['events']['items']))

    @patch.object(h, "_miscarried", lambda *args: False)  # Isolate successful deliveries.
    def test_birth_respects_age_spacing_and_death_without_cap(self):
        self.start()
        state = self.order(first=439,second=248)
        family = state.extension[h.FIELD]
        family['couples'][0]['due'] = family['month'] + 8
        size = len(state.officers)
        seed = staff._seed
        draws = []
        def hit(key):
            if key.startswith('family:'):
                draws.append(key)
                return 1
            return seed(key)
        with patch.object(staff,'_seed',side_effect=hit), patch.object(self.game,'_city_occupancy',return_value=999):
            for turn in range(1,208):
                state.day += 10
                if state.day > 30:
                    state.year,month = divmod(family['month']+1,12)
                    state.month = month+1
                    state.day = 1
                h.settle(self.game,state)
                h.settle(self.game,state)
                self.assertEqual(len(family['children']),(turn + 6) // 34)
        self.assertEqual(len(draws),6)
        self.assertTrue(all(h._child_record(self.game,state,k)['name'].startswith('诸葛') for k in family['children']))
        self.assertEqual(size,len(state.officers))
        h.validate(self.game,state)
        family['children'].clear()
        state.officers[439].alive = False
        family['month'] -= 1
        with patch.object(staff,'_seed',side_effect=hit):
            h.settle(self.game,state)
        self.assertEqual(len(draws),6)
        self.assertNotIn(248,h._busy(state))

    def test_adult_keeps_identity_waits_for_seat_and_can_inherit(self):
        self.start('wei')
        state = self.order(city='wei',first=520,second=815)
        pool = state.extension[h.FIELD]
        # Inject a pre-opening birth, then use the real enlistment and save path.
        pool['month'] -= 1
        pool['couples'][0]['start'] -= 226
        pool['couples'][0]['due'] = [pool['month'] + 1, 0]
        with patch.object(h,'_age',return_value=30), patch.object(staff,'_seed',return_value=1):
            h.settle(self.game,state)
        key = next(iter(pool['children']))
        pool['children'][key]['birth'] -= 216
        expected = h._child_record(self.game,state,key)
        pool['month'] -= 1
        with patch.object(self.game,'_city_occupancy',return_value=999):
            h.settle(self.game,state)
        self.assertNotIn(key,state.officers)
        pool['month'] -= 1
        pool['couples'][0]['home'] = 'jiangxia'
        h.settle(self.game,state)
        self.assertEqual({key:0},succession.family_priorities(state,520,[key]))
        self.assertEqual('wei',state.officers[key].faction_id)
        self.assertNotIn(key,state.cities['jiangxia'].roster.officer_ids)
        self.order('delegate',city='wei',automatic=True,military=True,personnel=True,development='balanced')
        state = self.restore()
        self.assertEqual(expected,h._child_record(self.game,state,key))
        self.assertEqual(expected['profile']['leadership'],h._stats(state.officers[key])[0])
        person = state.extension['civil_staff']['people'][key]
        self.assertEqual(expected['profile']['leadership'],staff.runtime_view(state,person)['profile']['leadership'])
        state.extension[h.FIELD]['children'][key]['stats'][0][0] = 1000
        with self.assertRaises(ValueError):
            h.validate(self.game,state)

    def test_delegation_one_project_per_turn_and_respects_floor(self):
        self.start()
        opts = dict(automatic=True,military=True,personnel=True,development='balanced')
        state = self.order('delegate',**opts)
        pool = state.extension[strategy.KEY]
        before = command_books.remaining(state,'shu')
        with patch.object(self.game,'_march_ids',wraps=self.game._march_ids) as scan:
            districts.advance(self.game,state,pool,human=True)
            self.assertEqual(scan.call_count,1)
        districts.advance(self.game,state,pool,human=True)
        self.assertEqual(before-1, command_books.remaining(state,'shu'))
        self.assertEqual(1,len(pool['reports']))
        self.assertFalse(pool.get('districts'))
        state.turn += 1
        state.extension['domestic']['factions']['shu']['policy']['gold_floor'] = 99999
        districts.advance(self.game,state,pool,human=True)
        self.assertEqual(1,len(pool['reports']))

    def test_one_gender_snapshot_per_offer_batch(self):
        with patch.object(h,'female_rate',wraps=h.female_rate) as scan:
            state = self.start()
        self.assertEqual(scan.call_count,1)
        candidates = [r['candidate'] for r in state.extension['civil_staff']['cities'].values() if r['candidate']]
        self.assertGreater(len(candidates),1)
        self.assertEqual({r['female_rate'] for r in candidates},{70})

    def test_every_three_and_four_style_pair_and_same_style_regional_fallbacks(self):
        from itertools import combinations
        for n, minimum, maximum in [(3,217,256), (4,257,286)]:
            used=set()
            for styles in combinations(art._PALETTE,n):
                areas=[art.REGIONS[art._STYLES.index(s)] for s in styles]
                parents=[{a:512,b:512} for a,b in (areas[:2],areas[-2:])]
                weights=art.merge(*parents)
                self.assertEqual(len(weights),n)
                self.assertEqual(sum(weights.values()),1024)
                for gender in ['male','female']:
                    face=art.descendant(weights,gender,1,set())
                    self.assertEqual(face,art.descendant(art.merge(*parents[::-1]),gender,1,set()))
                    self.assertNotIn(face,used)
                    self.assertNotEqual(face,art.descendant(weights,gender,1,{face}))
                    self.assertNotEqual(face,art.descendant(weights,gender,1,set(),1))
                    used.add(face)
            self.assertEqual(used,set(art.KEYS[minimum-1:maximum]))
        # Different places that share the Han costume style still receive
        # separate three- and four-origin portraits.
        for areas in [('plain','shu','jiangdong','south'), ('steppe','plain','shu','tarim')]:
            faces=[art.descendant(dict(zip(areas,w)),'female',1,set())
                   for w in ((512,512),(512,256,256),(256,256,256,256))]
            self.assertEqual(len(set(faces)),3)
            self.assertTrue(all(face in art.KEYS[96:] for face in faces))
        many={k:64 for k in art.REGIONS}
        self.assertIn(art.descendant(many,'male',0,set()),art.KEYS[256:286])

    def test_two_origin_direction_and_variation(self):
        from itertools import combinations
        for a,b in combinations(art._PALETTE,2):
            first,second=(art.REGIONS[art._STYLES.index(k)] for k in (a,b))
            for gender in ['male','female']:
                def face(n,roll=0,sibling=0):
                    return art.descendant({first:n,second:1024-n},gender,roll,set(),sibling)
                self.assertEqual(len({face(512),face(512,1),face(768),face(256),face(896),face(128)}),6)
                self.assertNotEqual(face(512),face(512,0,1))
                self.assertNotEqual(face(768),face(768,0,1))
                self.assertEqual(face(512,0),face(512,1,1))

    def test_newborn_and_legacy_art_survive_enlistment_and_restore(self):
        for version in (1,2,3,4):
            self.start('wei')
            state=self.order(city='wei',first=520,second=815)
            family=state.extension[h.FIELD]
            family['month']-=1
            couple=family['couples'][0]
            couple['start']-=226
            couple['due']=[family['month']+1, 0]
            couple['origin']=dict(plain=256,steppe=256,india=256,persia=256)
            with patch.object(h,'_age',return_value=30), patch.object(staff,'_seed',return_value=1):
                h.settle(self.game,state)
            key,child=next(iter(family['children'].items()))
            self.assertEqual(child['art_version'],4)
            child['birth']-=216
            if version==1:
                del child['art_version']
            elif version < 4:
                child['art_version']=version
            record=h._child_record(self.game,state,key)
            self.assertIn(record['portrait'],art.KEYS[:96] if version==1 else art.KEYS[256:286])
            family['month']-=1
            h.settle(self.game,state)
            self.assertIn(key,state.officers)
            self.order("delegate",city="wei",automatic=True,military=True,personnel=True,development="balanced")
            restored=self.restore()
            self.assertEqual(h._child_record(self.game,restored,key),record)
            self.assertEqual(restored.extension['civil_staff']['people'][key]['portrait'],record['portrait'])
            restored.extension[h.FIELD]['children'][key]['art_version']=True
            with self.assertRaises(ValueError):
                h.validate(self.game,restored)

    def test_new_faces_gender_and_stats(self):
        state = self.start()
        self.assertEqual(70,h.female_rate(state))
        self.assertEqual(len(h.WOMEN - h.historical_women.IDS),55)
        self.assertEqual(len(h.WOMEN),79)
        self.assertTrue({'san14-candidate-0318','historical-goguryeo-queen-u','world-yamatai-chief'} <= h.WOMEN)
        state.turn = 37
        self.assertEqual(75,h.female_rate(state))
        with patch.object(h,'female',return_value=True):
            self.assertEqual(25,h.female_rate(state))
        self.assertTrue(set(art.local_staff.NAMES)<=art._LOOKUP.keys())
        for name in art.KEYS:
            self.assertTrue((ROOT/'game/assets/frontier'/f'{name}.webp').is_file())
        mixed = art.merge({'plain':1024},{'persia':1024})
        self.assertEqual(mixed,{'plain':512,'persia':512})
        back = art.merge({'plain':1024},mixed)
        self.assertEqual(back,{'plain':768,'persia':256})
        for gender in ['female','male']:
            self.assertNotEqual(art.descendant(mixed,gender,1,set()),art.descendant(back,gender,1,set()))
        from itertools import combinations
        self.assertEqual(len(art._PAIRS),16)
        used = set()
        for a,b in combinations(sorted(set(art._STYLES)),2):
            first,second = (art.REGIONS[art._STYLES.index(k)] for k in (a,b))
            for share in (512,768):
                for gender in ('female','male'):
                    portrait = art.descendant({first:share,second:1024-share},gender,0,set())
                    self.assertNotIn(portrait,used)
                    self.assertIn(portrait,art.KEYS[32:])
                    used.add(portrait)
        self.assertEqual(len(used),60)
        for x,y,low in [(95,50,700),(95,95,900),(50,50,0)]:
            rolls = [h.abilities(i,[[x]*5,[y]*5])['intellect'] for i in range(1000)]
            self.assertGreaterEqual(sum(x>=80 for x in rolls),low)
            if low==0:
                self.assertLess(max(rolls),80)


if __name__ == '__main__':
    unittest.main()
