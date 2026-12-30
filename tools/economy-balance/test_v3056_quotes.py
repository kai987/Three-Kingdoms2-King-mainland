"""Validate captured historical slices and reject incomplete or misbound evidence."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from v3056_verify import hash_file, inflate, pass_receipt, quotient_proof

FIXTURES = Path(__file__).parent/'fixtures/v3056'
SHA256 = {
    'B1': '2c40cc550b7d31c5f04b6bdde343407884551c558467e8cf64f24410d1ed94ee',
    'B2': '680368c6cfd3990a70580c87797d57575162ce937c218267f18395e5403aff27',
}


class QuoteEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {}
        for arm, expected in SHA256.items():
            path = FIXTURES/f'{arm}-quotes.jsonl.gz'
            if hash_file(path)!=expected:
                raise ValueError(f'Historical fixture hash changed for {arm}')
            cls.rows[arm] = inflate(path)

    def test_both_observed_arms_reconcile_route_and_food(self):
        for arm, rows in self.rows.items():
            with self.subTest(arm=arm):
                proof = quotient_proof(rows,arm)
                self.assertEqual((proof['out_meal'],proof['back_meal'],proof['bag']),(70,68,152))
                self.assertEqual(proof['back']['start_in'],proof['out']['days'])
                self.assertEqual(proof['neighbor_net'],{16687:14648,16688:14649})
                for choice in proof['route_options']:
                    self.assertEqual(choice['origin'],'passed_batch')
                    self.assertEqual(choice['selected'],'land')
                    self.assertTrue(choice['modes']['fastest']['fastest_shortcut'])
                    self.assertEqual(choice['modes']['fastest']['danger'],'not_evaluated')
                    self.assertEqual(choice['modes']['river']['lookup'],'not_enumerated')

    def test_missing_core_inputs_and_wrong_parent_direction_offset_fee_fail(self):
        for arm, pristine in self.rows.items():
            for mutation in ('missing', 'parent', 'direction', 'offset', 'fee'):
                with self.subTest(arm=arm, mutation=mutation):
                    rows = deepcopy(pristine)
                    outbound,back = [row for row in rows if row['probe']=='season' and row['event']=='enter']
                    if mutation=='missing':
                        del back['start_in']
                    elif mutation=='parent':
                        back['parent'] = 1
                    elif mutation=='direction':
                        back['quote'] = outbound['quote']
                    elif mutation=='offset':
                        back['start_in'] = 0
                    else:
                        meal = next(row for row in rows if row['probe']=='seasonal_meals' and row['event']=='return')
                        meal['result'][-1] = 153
                    with self.assertRaises((KeyError,ValueError)):
                        quotient_proof(rows,arm)

    def test_incomplete_attempt_cannot_be_used_as_success(self):
        with TemporaryDirectory() as root:
            path = Path(root)
            (path/'quotes.jsonl.gz').write_bytes((FIXTURES/'B1-quotes.jsonl.gz').read_bytes())
            with self.assertRaisesRegex(ValueError,'incomplete'):
                pass_receipt(path,captured=True)
            (path/'sealed.json').write_text('{"completed":true}')
            (path/'failed.json').write_text('{"completed":false}')
            with self.assertRaisesRegex(ValueError,'mixed'):
                pass_receipt(path,captured=True)
