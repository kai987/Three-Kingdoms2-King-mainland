"""A previously removed meal cannot invalidate military, salary or still-unpaid food obligations."""

import unittest
from types import SimpleNamespace as NS
from common import ROOT
from v3099_run import no_longer_needed


class LossReview(unittest.TestCase):
    def classify(
        self, *, kind="city", gold=0, deadline=440, created=36, gap=0, wages=6, held=0
    ):
        d = NS(
            kind=kind,
            gold=gold,
            created=created,
            original_deadline=deadline,
            target="wudu",
        )
        c = NS(demand=d, channel="ordinary")
        s = NS(cities={"wudu": NS(grain=500)})
        plan = NS(commitments=NS(amount=lambda city, resource: held))
        return no_longer_needed(
            s,
            c,
            dict(turn=39, removed=[440]),
            [dict(missing=gap, wages=6, wage_paid=wages)],
            plan,
        )

    def test_exact_covered_old_deadline(self):
        self.assertEqual(self.classify(), "obsolete_unpaid_order")
        self.assertEqual(self.classify(deadline=450), "no_matching_old_meal")
        self.assertEqual(self.classify(created=40), "no_matching_old_meal")

    def test_meals_wages_and_resource_commitments(self):
        for args in (dict(gap=1), dict(wages=5)):
            self.assertEqual(self.classify(**args), "outstanding_meal_or_payroll")
        self.assertEqual(self.classify(held=501), "unfunded_commitment")

    def test_keep_other_purposes(self):
        for args in (dict(kind="march"), dict(kind="defence"), dict(gold=1)):
            self.assertEqual(self.classify(**args), "other_purpose")


if __name__ == "__main__":
    unittest.main()
