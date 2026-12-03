"""Replay-only population validation, including the integer meal boundary and legal purchase costs."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch
from common import ROOT
from v3095_policy import crossover, purchase, instrument, Decisions


class PopulationMealChecks(unittest.TestCase):
    def test_boundary_excludes_preexisting_shortfall_and_paid_growth(self):
        self.assertFalse(crossover(9, 10, 12))
        self.assertTrue(crossover(10, 10, 12))
        self.assertFalse(crossover(12, 10, 12))
        self.assertFalse(crossover(10, 10, 10))

    def test_market_reserves_both_books_and_development_gold(self):
        city = SimpleNamespace(id="a", owner="A", gold=50)
        quote = dict(town=1, available=80, high_due=84, books=1, gold_bound=18)
        tariff = dict(batch_grain=1000, rate=11, max_batches=1)
        with (
            patch("v3095_policy.facilities._trade_quote", return_value=tariff),
            patch("v3095_policy.dev._rules", return_value={"ai_gold_floor": 20}),
            patch("v3095_policy.grain_market.available", return_value=1200),
            patch("v3095_policy.strategic_granary.enabled", return_value=False),
            patch(
                "v3095_policy.faction_economy.pending",
                return_value=SimpleNamespace(amount=lambda *args: 2),
            ),
        ):
            result = purchase(None, None, city, 4, quote)
            self.assertEqual(
                (result["grain"], result["gold"], result["book_cost"]), (1000, 11, 2)
            )
            self.assertEqual(
                result["blocking"],
                ["command_books", "gold_after_protecting_development"],
            )
            quote["books"] = 2
            city.gold += 1
            self.assertEqual(purchase(None, None, city, 4, quote)["blocking"], [])
            tariff["max_batches"] = 0
            self.assertIn(
                "market_limit", purchase(None, None, city, 4, quote)["blocking"]
            )

    def test_pending_order_has_priority_only_at_next_turn_and_own_city(self):
        ai = Decisions("defer")
        ai.retry["a", "city"] = 4
        self.assertEqual(
            [ai.rank("a", "city", "population", t) for t in (4, 5)], [1, 0]
        )
        self.assertEqual(ai.rank("b", "city", "population", 5), 1)
        self.assertEqual(ai.rank("a", "city", "land", 5), 1)

    def test_controlled_chooser_stays_outside_runtime(self):
        select = instrument(Decisions("normal"))
        self.assertIn("offline development replay", select.__code__.co_filename)
        self.assertNotIn(
            "v3095_", (ROOT / "source/remake/city_development.py").read_text()
        )


if __name__ == "__main__":
    unittest.main()
