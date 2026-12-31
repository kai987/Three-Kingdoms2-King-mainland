"""Family decisions spend real orders and see this turn's updated budget."""
from collections import Counter
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import civil_staff, command_books, domestic, equipment, family_ai, households as h, operations, payroll
from remake.campaign import Campaign, Catalog


class FamilyAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def setUp(self):
        self.game = Campaign(self.catalog)
        self.game.command('new', dict(faction='shu', households=True, seed=2026), 0)
        self.state = self.game.state
        self.pool = self.state.extension[h.FIELD]
        self.state.day = 21

    def due(self, owner):
        self.state.month = civil_staff._seed(f'wedding:{self.state.seed}:{owner}') % 12 + 1

    def planned(self, owner):
        return [p for p in self.pool['couples'] if p['owner'] == owner]

    def test_internal_one_scan_one_charge_and_no_player(self):
        s = self.state
        self.due('wei')
        gold = {k:c.gold for k,c in s.cities.items()}
        before = command_books.remaining(s,'wei')
        with patch.object(h,'_candidates', wraps=h._candidates) as scan, \
                patch.object(h,'_locations', wraps=h._locations) as locations:
            family_ai.review(self.game,s)
        scan.assert_called_once()
        locations.assert_called_once()
        self.assertNotIn(s.player,scan.call_args.kwargs['ai_owners'])
        row, = self.planned('wei')
        self.assertEqual(row['kind'],'internal')
        self.assertFalse(row['secondary'])
        self.assertEqual(gold[row['home']]-s.cities[row['home']].gold,40)
        self.assertEqual(command_books.remaining(s,'wei'),before-1)
        self.assertTrue(all(s.officers[k].faction_id == 'wei' for k in row['parents']))
        self.assertTrue(set(row['parents']) <= h._busy(s))
        self.assertFalse(self.planned(s.player))

    @patch.object(h, "_match_age", lambda seed, woman: 15)  # Exercise immediate commissioning.
    def test_cash_eligibility_book_and_seat_are_live(self):
        s = self.state
        self.due('liu_zhang')
        holdings = [c for c in s.cities.values() if c.owner=='liu_zhang']
        book = s.extension['command_books']['factions']['liu_zhang']
        for c in holdings:
            c.gold = 0
        family_ai.review(self.game,s)
        self.assertFalse(self.planned('liu_zhang'))
        for c in holdings:
            c.gold = 3000
        with patch.object(self.game,'_city_occupancy',return_value=self.catalog.rules.city_officer_capacity):
            family_ai.review(self.game,s)
        self.assertFalse(self.planned('liu_zhang'))
        book['used'] = book['total']-1
        family_ai.review(self.game,s)
        self.assertFalse(self.planned('liu_zhang'))
        book['used'] = 0
        s.extension['payroll'] = dict(shortfalls={'1':dict(owner='liu_zhang')})
        family_ai.review(self.game,s)
        self.assertFalse(self.planned('liu_zhang'))
        del s.extension['payroll']
        family_ai.review(self.game,s)
        row, = self.planned('liu_zhang')
        self.assertEqual(row['kind'],'seek')
        self.assertEqual(s.cities[row['home']].gold,2880)
        self.assertEqual(book['used'],1)
        key, = [k for k in row['parents'] if k in self.pool['matches']]
        self.assertIn(key,s.cities[row['home']].roster.officer_ids)
        self.assertEqual(payroll.wage_pair(s.officers[key]),(5,10))

    @patch.object(h, "_match_age", lambda seed, woman: 15)  # Exercise immediate commissioning.
    def test_new_match_keeps_same_turn_armor_after_sync(self):
        s = self.state
        self.due('liu_zhang')
        for city in s.cities.values():
            if city.owner=='liu_zhang':
                city.gold = 3000
        with patch.object(equipment, '_initial', wraps=equipment._initial) as init:
            family_ai.review(self.game,s)
            row, = self.planned('liu_zhang')
            key, = [k for k in row['parents'] if k in self.pool['matches']]
            target = s.officers[key]
            self.assertIn(key, s.extension['equipment']['initialized'])
            armor = 2 if target.armor_id != 2 else 1
            prior = equipment._give(s, target, 'armor', armor, 'purchase')
            equipment.register(self.game, s, target)
            equipment.synchronize(self.game, s)
            self.assertEqual(sum(c.args[1] is target for c in init.call_args_list), 1)
        self.assertEqual(target.armor_id, armor)
        self.assertEqual(s.extension['equipment']['reserves'][key]['armor'], [prior])
        equipment.validate(self.game, s)

    def test_concubine_needs_primary_and_legal_capacity(self):
        s = self.state
        self.due('wei')
        family_ai.review(self.game,s)
        primary, = self.planned('wei')
        husband = primary['parents'][0]
        def men():
            return [p for p in h._candidates(self.game,s,ai_owners={'wei'}) if p['key']==husband]
        man, = men()
        self.assertTrue(man['wife'])
        self.assertEqual(man['used'],0)
        self.assertGreaterEqual(man['limit'],1)
        with patch.object(h,'_candidates',return_value=[man]):
            family_ai.review(self.game,s)
        second = self.planned('wei')[-1]
        self.assertTrue(second['secondary'])
        self.assertEqual(second['parents'][0],husband)
        self.assertNotEqual(second['parents'][1],primary['parents'][1])
        self.assertTrue(not men() or men()[0]['used']==1)
        self.assertEqual(len(h._busy(s)), 2*len(self.pool['couples'])-1)

    @patch.object(h, "_match_age", lambda seed, woman: 15)  # Exercise immediate commissioning.
    def test_future_wages_still_reserved_after_commission(self):
        s = self.state
        city = s.cities['baxi']
        self.due('liu_zhang')
        cities = [c for c in s.cities.values() if c.owner == city.owner]
        before, _ = family_ai._budget(self.game,s,cities)
        family_ai.review(self.game,s)
        pending, families = family_ai._reserves(self.game,s,{city.owner})
        after, _ = family_ai._budget(self.game,s,cities)
        self.assertEqual(families[city.owner],1)
        self.assertGreater(pending[city.owner],0)
        self.assertLess(after,before)
        self.assertLess(after-pending[city.owner],after)
        # A new dependent is visible immediately, with no extra payroll yet.
        pair, = self.planned(city.owner)
        now = civil_staff.month_index(s)
        h._deliver(self.game,s,self.pool['couples'].index(pair),pair,now,Counter())
        updated, _ = family_ai._reserves(self.game,s,{city.owner})
        self.assertEqual(updated[city.owner]-pending[city.owner],len(self.pool['children']))
        self.assertEqual(after,family_ai._budget(self.game,s,cities)[0])

    @patch.object(h, "_match_age", lambda seed, woman: 15)  # Exercise immediate commissioning.
    def test_sole_commander_not_lost_to_automatic_civil_appointment(self):
        s = self.state
        self.due('liu_zhang')
        family_ai.review(self.game,s)
        pair, = self.planned('liu_zhang')
        clerk, = [k for k in pair['parents'] if isinstance(k,str)]
        general = 826
        post = domestic._new_faction()
        residents = {clerk,general}
        s.extension[operations.FIELD] = dict(stage=23)
        with patch.object(operations,'command_id',wraps=operations.command_id) as eligible:
            domestic._appoint(s,'liu_zhang',post,residents,set())
        self.assertEqual(eligible.call_count,2)
        self.assertEqual((post['civil'],post['military']),(clerk,general))
        # Manual choice wins. No clerk receives military powers. A new
        # availability check also sees the same turn's absences immediately.
        post.update(civil=general,manual_offices=['civil'])
        domestic._appoint(s,'liu_zhang',post,residents,set())
        self.assertEqual((post['civil'],post['military']),(general,None))
        post['manual_offices'] = []
        domestic._appoint(s,'liu_zhang',post,residents,{general})
        self.assertEqual((post['civil'],post['military']),(clerk,None))

    def test_pending_match_has_no_office_or_payroll_slot(self):
        self.due('liu_zhang')
        with patch.object(h, '_match_age', return_value=14):
            family_ai.review(self.game, self.state)
        pair, = self.planned('liu_zhang')
        key, = [k for k in pair['parents'] if k in self.pool['matches']]
        self.assertNotIn(key, self.state.officers)
        self.assertNotIn(key, self.state.cities[pair['home']].roster.officer_ids)
        self.assertEqual(h._age(self.game, self.state, key), 14)
        self.assertIn('leadership', h._pending(self.game, self.state, key)['profile'])

    def test_no_calendar_or_disabled_trial_noop(self):
        self.state.day = 11
        family_ai.review(self.game,self.state)
        self.assertFalse(self.pool['couples'])
        self.state.day = 21
        del self.state.extension[h.FIELD]
        with patch.object(h,'_candidates') as scan:
            family_ai.review(self.game,self.state)
        scan.assert_not_called()

    def test_player_and_observer_go_through_one_queue_opening_each_month(self):
        from test_remake_civil_staff_campaign import staff_catalog, CivilStaffCampaignTests
        for faction in ('shu','observer'):
            game = Campaign(staff_catalog())
            game.command('new',dict(faction=faction,households=True,seed=88),0)
            with patch.object(family_ai,'review',wraps=family_ai.review) as review:
                for i in range(6):
                    if faction == 'observer':
                        game.command('observe_turn',{},game.revision)
                    else:
                        CivilStaffCampaignTests().step(game)
                    self.assertEqual(review.call_count,(i+1)//3)
            saved = game.export_save()
            game.load_save(saved,game.revision)
            self.assertEqual(saved,game.export_save())


class GarrisonPressure(unittest.TestCase):
    def setUp(self):
        from test_remake_operations import start
        self.game = start(23, '208-10', 'observer').game
        self.state = s = self.game.state
        s.phase = 'ai'
        self.city = c = s.cities['wei']
        for town in s.cities.values():
            if town.owner == c.owner and town.id != c.id:
                while town.roster.officer_ids and len(c.roster.officer_ids) < 85:
                    c.roster.officer_ids.append(town.roster.officer_ids.pop())
        self.assertEqual(len(c.roster.officer_ids), 85)

    def test_transfer_is_paid_once_and_arrives_by_ordinary_route(self):
        from remake import ai_garrison
        s, g, c = self.state, self.game, self.city
        books = command_books.remaining(s, c.owner)
        initial = c.grain
        with patch.object(g, '_neighbors', wraps=g._neighbors) as neighbors:
            ai_garrison.relieve(g, s)
            ai_garrison.relieve(g, s)
            neighbors.assert_called_once_with(c.id, s)
        march, = s.extension['travel']['marches']
        self.assertEqual(march['kind'], 'transfer')
        self.assertEqual(march['source'], c.id)
        self.assertIn(march['target'], g._neighbors(c.id, s))
        dest = s.cities[march['target']]
        self.assertEqual(dest.owner, c.owner)
        self.assertLessEqual(len(dest.roster.officer_ids) + len(march['officers']), 50)
        self.assertGreater(march['arrival_turn'], s.turn)
        self.assertTrue(0 < len(march['officers']) <= 10)
        self.assertNotIn(s.extension['leaders'][c.owner], march['officers'])
        self.assertTrue(set(march['officers']) <= set(c.roster.officer_ids))
        self.assertTrue(set(march['officers']).isdisjoint(dest.roster.officer_ids))
        self.assertLess(c.grain, initial)
        self.assertEqual(books - command_books.remaining(s, c.owner), 1)

    def test_disabled_player_no_food_and_previous_action(self):
        from remake import ai_garrison
        s, g, c = self.state, self.game, self.city
        books = command_books.remaining(s, c.owner)
        with patch.object(ai_garrison, '_dispatch', wraps=ai_garrison._dispatch) as dispatch:
            with patch.dict(s.extension[operations.FIELD], stage=22):
                ai_garrison.relieve(g, s)
            with patch.object(s, 'player', c.owner):
                ai_garrison.relieve(g, s)
            with patch.dict(s.extension):
                del s.extension[h.FIELD]
                ai_garrison.relieve(g, s)
            general = c.roster.officer_ids.pop()
            ai_garrison.relieve(g, s)
            dispatch.assert_not_called()
            c.grain = 0
            with patch.dict(s.extension, payroll={'shortfalls':{str(c.roster.officer_ids[0]):{}}}):
                ai_garrison.relieve(g, s)
            dispatch.assert_called_once()
            self.assertFalse(s.extension['travel']['marches'])
            self.assertEqual(command_books.remaining(s, c.owner), books)
            c.roster.officer_ids.append(general)
            c.grain = 30000
            ai_garrison.relieve(g, s)
            self.assertEqual(dispatch.call_count, 2)
            self.assertEqual(len(s.extension['travel']['marches']), 1)
