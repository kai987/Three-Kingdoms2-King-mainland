"""Check the alternative sale policy outside the production engine."""

import unittest
from unittest.mock import patch

import sale_trial
import test_remake_civic
from remake import command_books, logistics, treasures


class EmergencySale(unittest.TestCase):
    setUpClass = classmethod(test_remake_civic.CivicTrial.setUpClass.__func__)
    setUp = test_remake_civic.CivicTrial.setUp

    def test_relief_sale_consumes_local_inventory_and_one_action_only_after_an_actual_gap(self):
        sales = []
        city, s = self.c, self.s
        owner = city.owner
        mounts = {owner: [city]}
        city.gold = 0
        key = str(city.roster.officer_ids[0])
        arrears = {key: dict(owner=owner, gold_paid=5, gold=5)}
        books = command_books.remaining(s, owner)
        stock = treasures.count(s, city.id)
        self.assertGreater(stock, 0)
        sale_trial._sell_for_payroll(self.g, s, mounts, arrears, sales)
        self.assertEqual(city.gold, 0)
        arrears[key]["gold_paid"] = 3
        with patch.object(logistics, "supply_shortages", return_value=(0, 0)):
            sale_trial._sell_for_payroll(self.g, s, mounts, arrears, sales)
        self.assertEqual(city.gold, 0)
        s.player = owner
        sale_trial._sell_for_payroll(self.g, s, mounts, arrears, sales)
        self.assertEqual(city.gold, 0)
        s.player = "observer"
        sale_trial._sell_for_payroll(self.g, s, mounts, arrears, sales)
        self.assertEqual(city.gold, treasures.RULES["sell_gold_per_treasure"])
        self.assertEqual(treasures.count(s, city.id), stock - 1)
        self.assertEqual(len(self.x["officer_actions"]), 1)
        self.assertEqual(command_books.remaining(s, owner), books - 1)
        self.assertEqual(self.x["treasury"]["ledger"]["sold"], 1)
        self.assertEqual(sales, [[s.turn, owner, city.id, city.gold]])


if __name__ == "__main__":
    unittest.main()
