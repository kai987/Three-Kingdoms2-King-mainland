"""Diplomatic proposal work is shared only while the board is unchanged."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'source'))
import test_remake_diplomacy as fixtures
from remake import diplomacy, diplomacy_ai, historical_campaigns, strategic_ai, grain_units, command_books


def opening():
    game = fixtures.ObserverDiplomacyTests().start()
    diplomacy._pool(game.state)['version'] = diplomacy.CURRENT
    return game


class CouncilTests(unittest.TestCase):
    def test_once_per_board_and_equivalent_to_individual_options(self):
        game = opening()
        state = game.state
        ai = strategic_ai.StrategicAI(game, state)
        expected = {owner: diplomacy.command_options(game, state, owner)
                    for owner in ('shu','wu','wei')}
        before = game.export_save()
        with (patch.object(historical_campaigns, '_priority_event',
                           wraps=historical_campaigns._priority_event) as priority,
              patch.object(diplomacy, 'faction_power', wraps=diplomacy.faction_power) as power,
              patch.object(diplomacy_ai, '_frontiers', wraps=diplomacy_ai._frontiers) as borders):
            board = diplomacy_ai.Council(ai)
            for owner in expected:
                self.assertEqual(diplomacy.command_options(game, state, owner, council=board),
                                 expected[owner])
                self.assertIn(owner, board.sorted_cities)
                diplomacy_ai.orders(ai, owner, council=board)
            self.assertEqual((priority.call_count, power.call_count, borders.call_count), (1,3,1))
        self.assertEqual(game.export_save(), before)

    def test_same_turn_success_refreshes_next_decision(self):
        game = opening()
        state = game.state
        state.phase = 'ai'
        checked = []
        def propose(ai, owner, *, council):
            checked.append((owner,council))
            if len(checked)==1:
                target = next(other for other in sorted(council.holdings) if other!=owner)
                city = next(c for c in council.holdings[owner] if c.roster.officer_ids)
                return [dict(action='alliance', target=target, city=city.id,
                             envoy=city.roster.officer_ids[0], duration=12)]
            return []
        with patch.object(diplomacy_ai,'orders',side_effect=propose):
            strategic_ai._open_ai_queue(game,state)
        self.assertEqual(len(checked),3)
        self.assertIsNot(checked[0][1], checked[1][1])
        self.assertIs(checked[1][1], checked[2][1])
        self.assertTrue(diplomacy.allied(state,checked[0][0],checked[1][0]))

    def test_one_receiver_capacity_read_per_city_and_resource(self):
        game = opening()
        state = game.state
        donors = diplomacy.command_options(game,state,'shu')['cities']
        receivers = diplomacy._holdings(state,'wu')
        self.assertGreater(len(donors),1)
        with patch.object(diplomacy,'gift_space',wraps=diplomacy.gift_space) as room:
            quote = diplomacy_ai._gift(state,donors,receivers,50,70,game=game)
            self.assertIsNotNone(quote)
            self.assertEqual(room.call_count,len(receivers)*len(diplomacy_ai.GIFT_RESERVE))


class DiplomaticDecisions(unittest.TestCase):
    def crisis(self):
        game = opening()
        state = game.state
        for other in ('wei','wu'):
            diplomacy._change_relation(state,'shu',other,-20)
        state.cities['nanyang'].reserves = 30000
        state.cities['nanjun'].reserves = 20000
        for city in diplomacy._holdings(state,'shu'):
            city.grain = 0
            city.gold = 200
        state.cities['jiangxia'].gold = 800
        state.cities['jiangxia'].grain = 1000
        self.enterContext(grain_units.using(state))
        return game

    def proposals(self, game, side='shu'):
        return diplomacy_ai.orders(strategic_ai.StrategicAI(game, game.state), side)

    def test_truce_funded_outside_starving_city_and_strongest_rival_first(self):
        game = self.crisis()
        state = game.state
        state.cities['xiangyang'].gold = 2000
        state.cities['nanjun'].reserves = 40000
        before = game.export_save()
        proposals = self.proposals(game)
        self.assertEqual(before,game.export_save())
        self.assertEqual([(p['action'],p['target'],p['city']) for p in proposals],
                         [('truce','wu','jiangxia'),('truce','wei','jiangxia')])
        state.phase = 'ai'
        books = command_books.remaining(state,'shu')
        diplomacy.execute(game,state,proposals[0],'shu')
        self.assertEqual(state.cities['jiangxia'].gold,500)
        self.assertEqual(state.cities['xiangyang'].gold,2000)
        self.assertEqual(state.cities['nanjun'].gold,2300)
        self.assertEqual(command_books.remaining(state,'shu'),books-1)
        self.assertTrue(historical_campaigns.attack_blocked(state,'shu','wu'))
        self.assertFalse(self.proposals(game))

    def test_payment_and_receiver_limits_and_protected_front(self):
        from remake import facilities
        game = self.crisis()
        state = game.state
        state.cities['nanyang'].gold = facilities.LIMIT-299
        self.assertEqual(self.proposals(game)[0]['target'],'wu')
        state.cities['nanyang'].gold -= 1
        self.assertEqual(self.proposals(game)[0]['target'],'wei')
        with patch.object(historical_campaigns,'priority_fronts',return_value={'wei':{'xiangyang'}}):
            self.assertFalse(any(p['target']=='wei' for p in self.proposals(game)))
        state.cities['jiangxia'].gold -= 1
        self.assertFalse(any(p['action']=='truce' for p in self.proposals(game)))

    def test_pending_goodwill_is_directional_and_completion_unlocks_new_proposals(self):
        from remake import diplomacy_envoys, command_books
        game = opening()
        state = game.state
        self.enterContext(grain_units.using(state))
        state.phase = 'ai'
        order = self.proposals(game,'wu')[0]
        self.assertEqual((order['action'],order['target']),('goodwill','wei'))
        diplomacy.execute(game,state,order,'wu')
        # Isolate a new order budget with the first envoy still away.
        command_books.initialize(game,state)
        def gifts(owner):
            return [p['target'] for p in self.proposals(game,owner) if p['action']=='goodwill']
        self.assertNotIn('wei',gifts('wu'))
        self.assertIn('wu',gifts('wei'))
        self.assertEqual(len(diplomacy_envoys._missions(state)),1)
        with patch.object(diplomacy_envoys,'_missions',return_value={}):
            self.assertIn('wei',gifts('wu'))

    def test_no_duplicate_gifts_over_four_real_turns_including_cold_load(self):
        from remake import diplomacy_envoys
        from remake.session import CampaignSession
        path = Path(__file__).resolve().parents[1]/'game/data/campaigns/208-10.json'
        session = CampaignSession([path],record_journal=False)
        session.command('new',dict(faction='observer',full_world=True,seed=2026),0)
        for turn in range(1,5):
            session.command('observe_turn',{},session.revision)
            missions = diplomacy_envoys._missions(session.game.state)
            self.assertEqual(len(missions),len({(r['owner'],r['target']) for r in missions.values()}))
            if turn==1:
                self.assertTrue(missions)
                save = session.export_save(compact=True)
                session = CampaignSession([path],record_journal=False)
                session.load_save(save,0)
                self.assertEqual(save,session.export_save(compact=True))
