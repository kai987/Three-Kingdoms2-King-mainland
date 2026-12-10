"""An attack comparison may reuse the physical quote while each wallet stays live."""
from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import patch

import test_remake_army_ration_budget as fixtures
from remake import army_ration_budget, grain_units, logistics_strategy, strategic_ai, winter_travel
from remake.campaign import digest
from remake.strategic_ai import StrategicAI


class AdjacentAttackForecastTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.ArmyRationBudget.setUpClass()

    def test_requotes_after_funds_roster_and_weather_changes_and_dispatch(self):
        def run(reference):
            game = fixtures.ArmyRationBudget().campaign(player='observer')
            state = game.state
            state.phase = 'ai'
            state.extension[logistics_strategy.FIELD] = logistics_strategy.CANDIDATE
            city,target = state.cities['danyang'],state.cities['hefei']
            city.grain,city.gold = 500_000,200_000
            for ident in city.roster.officer_ids:
                state.officers[ident].troops = 2400
            rows, ranked, budgets = [], [], []
            rng = state.rng.state,state.rng.draws
            with game._strategy_routes(), grain_units.using(state):
                def choose():
                    ai=StrategicAI(game,state)
                    # Compare on the same dated graph. Authoritative dispatch remains independent.
                    scope = patch.object(winter_travel,'candidate_quotes',
                                lambda *args:nullcontext()) if reference else nullcontext()
                    def choose_min(*args, **kwargs):
                        candidates = args[0]
                        if isinstance(candidates,list) and candidates and isinstance(candidates[0],dict) and 'survivors' in candidates[0] and 'provision' in candidates[0]:
                            ranked.append([(digest(row),kwargs['key'](row)) for row in candidates])
                        return min(*args,**kwargs)
                    war_budget=ai.war_budget
                    def observe_budget(*args):
                        result=war_budget(*args)
                        budgets.append(digest(result))
                        return result
                    with scope, patch.object(strategic_ai,'min',choose_min,create=True), patch.object(ai,'war_budget',observe_budget):
                        choice=ai.attack_option(city,target)
                    self.assertIsNone(winter_travel._quote_window.get())
                    rows.append(choice)
                    return choice
                with patch.object(army_ration_budget,'_quote_segment',wraps=army_ration_budget._quote_segment) as meter:
                    first=choose()
                    self.assertIsNotNone(first)
                    first_count=meter.call_count
                city.grain=0
                self.assertIsNone(choose())
                city.grain=500_000
                funds = city.gold
                city.gold = 0
                choose()
                city.gold = funds
                state.officers[first['officers'][0]].troops -= 600
                choose()
                for region in state.extension['winter_weather']['regions'].values():
                    region.update(depth=7,severity=2)
                last=choose()
                self.assertIsNotNone(last)
                self.assertEqual(rng,(state.rng.state,state.rng.draws))
                game._queue_march(state,city,target,last['officers'],'attack',last['mode'])
                self.assertTrue(ranked)
                self.assertTrue(budgets)
                return (rows,ranked,budgets,digest(game.to_dict(state))),first_count
        before=run(True)
        after=run(False)
        self.assertEqual(before[0],after[0])
        self.assertLess(after[1],before[1])
