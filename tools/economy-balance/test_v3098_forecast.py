"""Protect the timing distinction between regular cargo, immediate receipts, protected stock and wages."""

import unittest
from types import SimpleNamespace
from common import ROOT
from v3098_forecast import project


class ForecastTest(unittest.TestCase):
    def project(self, stock, days, time, wharf=None, held=0, wage=0):
        s = SimpleNamespace(
            day=days, turn=34, cities={"x": SimpleNamespace(grain=stock)}
        )
        p = SimpleNamespace(
            budgets={"x": dict(wage_grain=wage, reserved_grain=held)},
            cities={"x": SimpleNamespace(timeline=time, wharf_receipts=wharf or {})},
        )
        return project(s, p, "x")

    def test_warehouse_delivery_is_after_both_meal_and_payroll(self):
        r = self.project(13, 21, [(2, 21, 60), (0, 58, 0)], held=3, wage=10)
        self.assertEqual(
            (r[0]["meal"], r[0]["paid"], r[0]["wage_paid"], r[0]["closing"]),
            (11, 11, 1, 60),
        )
        self.assertEqual(
            (r[1]["meal_turn"], r[1]["paid"], r[1]["closing"]), (35, 58, 2)
        )

    def test_wharf_can_pay_before_meal_ordinary_cargo_cannot(self):
        late = self.project(0, 1, [(0, 64, 64)])[0]
        on_time = self.project(0, 1, [(0, 64, 0)], {1: 64})[0]
        self.assertEqual((late["missing"], on_time["missing"]), (64, 0))

    def test_earlier_unpaid_grain_is_not_future_inventory_or_debt(self):
        r = self.project(5, 11, [(0, 10, 2), (1, 8, 0)], held=4, wage=4)
        self.assertEqual(
            [(x["missing"], x["wage_paid"], x["closing"]) for x in r],
            [(9, 0, 2), (1, 0, 0)],
        )


if __name__ == "__main__":
    unittest.main()
