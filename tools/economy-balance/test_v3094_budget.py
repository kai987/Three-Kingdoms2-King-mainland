"""Boundary tests for the donor's two-instalment quote and receipt audit."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch
import common
from v3094_budget import protected_floor, price


class BudgetTest(unittest.TestCase):
    def test_later_receipt_cannot_pay_prior_meal(self):
        meals = [dict(due=300), dict(due=90)]
        self.assertEqual(protected_floor(meals, [dict(credit=400, period=2)]), 300)
        self.assertEqual(protected_floor(meals, [dict(credit=400, period=3)]), 390)

    def test_one_physical_delivery_is_applied_once(self):
        meals = [dict(due=100), dict(due=100)]
        self.assertEqual(protected_floor(meals, [dict(credit=30, period=1)]), 170)
        self.assertEqual(protected_floor(meals, [dict(credit=0, period=1)]), 200)

    def test_own_and_other_promises_and_bag_are_separate(self):
        def original(*args):
            return dict(
                amount=160,
                store=dict(
                    meal=50,
                    stock=290,
                    own_claim=30,
                    other_staging=65,
                    other_contracts=15,
                    above_promises=130,
                    normal_entitlement=30,
                ),
            )

        with (
            patch("v3094_budget.ordinary_quote", original),
            patch("v3094_budget.ledger", return_value={"required": 170}),
        ):
            s = SimpleNamespace(cities={"town": object()})
            result = price(None, s, None, "town", "early", 0, 0, two=True)
            self.assertEqual(result["amount"], 10)
            self.assertEqual(result["store"]["normal_entitlement"], 30)
            self.assertEqual(result["store"]["one_meal_free"], 130)

    def test_encumbered_stock_does_not_pay_a_second_time(self):
        with (
            patch(
                "v3094_budget.ordinary_quote",
                return_value=dict(
                    amount=5,
                    store=dict(
                        meal=10,
                        stock=80,
                        own_claim=25,
                        other_staging=25,
                        other_contracts=10,
                        above_promises=10,
                        normal_entitlement=25,
                    ),
                ),
            ),
            patch("v3094_budget.ledger", return_value={"required": 40}),
        ):
            q = price(
                None,
                SimpleNamespace(cities={"town": object()}),
                None,
                "town",
                "last",
                1,
                20,
                two=True,
            )
            self.assertEqual((q["amount"], q["store"]["normal_entitlement"]), (0, 5))


if __name__ == "__main__":
    unittest.main()
