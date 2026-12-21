"""Diplomatic proposal work is shared only while the board is unchanged."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'source'))
import test_remake_diplomacy as fixtures
from remake import diplomacy, diplomacy_ai, historical_campaigns, strategic_ai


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
