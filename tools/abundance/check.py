"""Exercise the trial thresholds on the real campaign settlement function."""
from pathlib import Path
from unittest.mock import patch
import sys
import unittest

from remake import city_economy, facilities, fiscal, payroll, strategic_granary
import test_remake_reserves as reference

assert Path(fiscal.__file__).resolve().is_relative_to(Path('build/abundance/base').resolve())
assert reference.fiscal is fiscal


class Capacity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        reference.Reserves.setUpClass()
        cls.fixture = reference.Reserves()

    def test_extra_spending_only_above_two_years(self):
        f = self.fixture
        f.setUp()
        s,c = f.s,f.c
        c.gold=2000
        cases=[(11999,0),(12000,0),(12100,1),(17999,15),(24000,15),
               (25599,15),(25600,16),(26000,20),(55000,20)]
        with patch.object(city_economy,'garrison_grain',return_value={c.id:200}), \
                patch.object(city_economy,'civilian_grain',return_value=700), \
                patch.object(payroll,'monthly_due',return_value=dict(gold=100,grain=100)), \
                patch.object(facilities,'market_rate',return_value=10), \
                patch.object(facilities,'_rule',return_value=1000), \
                patch.object(f.game,'_known_routes',return_value=[]):
            for amount,expected in cases:
                with self.subTest(amount=amount), patch.object(strategic_granary,'available',return_value=amount):
                    fiscal.in_kind(f.game,s)
                    self.assertEqual(f.r['settlement']['issued'],expected)
                    self.assertEqual(f.r['stipend'].get('grain',0),expected*100)
                    self.assertEqual(c.gold,2000)
            f.r['hungry']=1
            with patch.object(strategic_granary,'available',return_value=80000):
                fiscal.in_kind(f.game,s)
                self.assertFalse(f.r['stipend'])


if __name__=='__main__':
    unittest.main(verbosity=2)
