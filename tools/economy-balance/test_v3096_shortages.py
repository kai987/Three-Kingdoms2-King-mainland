"""Receipt ordering, attribution bounds, and consecutive true shortfalls."""

import unittest
from types import SimpleNamespace
from common import ROOT
from v3096_results import streak, inventory_range
from v3096_review import next_gap


class ShortageTests(unittest.TestCase):
    def test_owner_change_breaks_streak(self):
        meals = [
            dict(city="a", owner=owner, event_turn=t, missing_grain=gap)
            for t, owner, gap in [
                (1, "x", 4),
                (2, "x", 1),
                (3, "y", 1),
                (4, "y", 0),
                (5, "y", 2),
            ]
        ]
        self.assertEqual(streak(meals), 2)

    def test_same_turn_receipt_cannot_pay_current_meal(self):
        state = SimpleNamespace(day=21, cities={"a": SimpleNamespace(grain=10)})
        plan = SimpleNamespace(
            budgets={"a": {"wage_grain": 8, "reserved_grain": 2}},
            cities={"a": SimpleNamespace(timeline=[(2, 31, 100)], wharf_receipts={})},
        )
        self.assertEqual(next_gap(state, plan, "a"), 13)
        plan.cities["a"].wharf_receipts = {1: 5}
        self.assertEqual(next_gap(state, plan, "a"), 8)

    def test_fungible_grain_cannot_be_double_attributed(self):
        def row(t, before, after, **details):
            return dict(
                event="wallet",
                turn=t,
                city="a",
                field="grain",
                before=before,
                after=after,
                details=details,
                service="test",
            )

        e = [row(2, 3, 13, direction="buy", grain=10), row(2, 13, 7), row(3, 7, 0)]
        a, b = inventory_range(e, "a", 2, 10)["uses"]
        self.assertEqual(
            (a["purchased_component_min"], a["purchased_component_max"]), (3, 6)
        )
        self.assertEqual(
            (b["purchased_component_min"], b["purchased_component_max"]), (4, 7)
        )
        self.assertEqual(b["purchased_left_max"], 0)


if __name__ == "__main__":
    unittest.main()
