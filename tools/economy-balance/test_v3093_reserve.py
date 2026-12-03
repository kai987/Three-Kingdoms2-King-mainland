"""Accounting regressions for the offline outward-reserve experiment."""

from collections import Counter
from types import SimpleNamespace
import unittest
import common
from v3093_custody import reconcile
from v3093_quote import placement


def grant(ident, grain, tick=1):
    return dict(
        event="grant", id=ident, city="rear", paid=grain, restore=False, tick=tick
    )


def movement(ident, action, tick, bag, **extra):
    return dict(
        event="move",
        unit_id=ident,
        action=action,
        clock=tick,
        tick=tick,
        bag=bag,
        **extra,
    )


class ReserveTest(unittest.TestCase):
    def test_visible_border_changes_placement(self):
        cities = {k: SimpleNamespace(owner="shu") for k in ("a", "b", "c", "d")}
        state = SimpleNamespace(cities=cities)
        row = dict(owner="shu", quote={"path": list(cities)})
        self.assertEqual(placement(state, row, "b"), ("early", 3))
        cities["c"].owner = "wu"
        self.assertEqual(placement(state, row, "b"), ("last", 2))
        self.assertIsNone(placement(state, row, "c"))

    def test_next_ordinary_issuance_is_not_a_second_reserve(self):
        events = [
            grant(1, 20),
            dict(grant(1, 20, 2), restore=True),
            dict(
                event="meal",
                unit_id=1,
                tick=2,
                remaining_rations=7,
                unit_status="outbound",
            ),
            movement(
                1, "city_received", 3, 7, city="goal", stored_grain=7, discarded_grain=0
            ),
        ]
        (lot,) = reconcile(events, 4)
        self.assertEqual(lot["original"], 20)
        self.assertEqual(lot["flows"]["destination_warehouse"], 7)
        self.assertEqual(lot["flows"]["meal_outbound"], 13)

    def test_pending_paid_stock_does_not_become_a_receipt(self):
        (lot,) = reconcile([grant(1, 5)], 10)
        self.assertEqual(lot["flows"], {"open_march": 5})
        self.assertEqual(lot["march_grain_days"], 50)

    def test_shared_battle_withdrawal_accounts_once(self):
        events = [grant(i, 5) for i in (1, 2)]
        events += [movement(i, "entered_battle", 2, 5, battle_id="b") for i in (1, 2)]
        events += [
            movement(3, "battle_return_departed", 3, 10, battle_id="b", owner="shu"),
            dict(
                event="battle",
                battle_id="b",
                attacker="shu",
                battle_schema="tk2-battle-supply-v2",
                attack_pool=dict(loaded=10, initial_credit=0, journal=[]),
                settlement=[
                    dict(side="attackers", grain=10, stored=0, lost=0, in_transit=10)
                ],
            ),
            dict(
                event="meal",
                unit_id=3,
                tick=4,
                remaining_rations=8,
                unit_status="returning",
            ),
            movement(
                3,
                "retreat_received",
                5,
                8,
                city="home",
                stored_grain=8,
                discarded_grain=0,
            ),
        ]
        total = Counter()
        for lot in reconcile(events, 6):
            self.assertEqual(sum(lot["flows"].values()), 5)
            total.update(lot["flows"])
        self.assertEqual((total["home_warehouse"], total["meal_returning"]), (8, 2))


if __name__ == "__main__":
    unittest.main()
