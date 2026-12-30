"""Run only against the isolated, repaired cash-sale candidate."""
from remake import local_finance, city_revenue, industry
from test_remake_relief35 import ReliefTests
from unittest import TestCase


class EmergencySale(TestCase):
    @classmethod
    def setUpClass(cls):
        ReliefTests.setUpClass.__func__(cls)
    setUp = ReliefTests.setUp

    def test_reserves_demand_and_prior_grant_cannot_be_spent_twice(self):
        a,s = self.a,self.s
        town = industry.pool(s)['towns'][a.id]
        town['stock'] = dict(tea=1,silk=1,timber=1)
        town['exports'] = {'silk':dict(reserve=1,limit=1,profit=0,partner=None)}
        total = max(100,self.bills[a.id]['gold'])
        wage = {a.id:dict(gold=total,grain=0)}
        row = self.rows[a.id]
        row['settlement']['covered'] = 1
        price = city_revenue.PRICES['tea']
        a.gold = total - price
        def sale():
            local_finance.emergency_stock(s,self.rows,wage)
        sale()
        self.assertEqual(town['stock']['tea'],1)
        a.gold -= 1
        sale()
        sale()
        self.assertEqual(a.gold, total-1)
        self.assertEqual(town['stock'].get('tea',0),0)
        self.assertEqual((town['stock']['silk'],town['stock']['timber']),(1,1))
        self.assertEqual(row['flow']['raised'],price)
        market = s.extension[city_revenue.FIELD]['cities'][a.id]
        market['used'] = city_revenue.capacity(s,a.id)
        town['stock']['tea'] = 1
        a.gold = 0
        sale()
        self.assertEqual(town['stock']['tea'],1)

if __name__ == '__main__':
    import unittest
    unittest.main(defaultTest='EmergencySale')
