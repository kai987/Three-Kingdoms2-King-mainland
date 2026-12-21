"""Fault checks on copies of the real sample and full reports. No CI reruns."""
from copy import deepcopy
import unittest

from compare import compare, load


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids = (50726069843, 50728526745)
        cls.original = tuple(map(load, cls.ids))

    def test_original(self):
        result = compare(*self.original, *self.ids)
        self.assertIsNone(result['miss_rate'])
        self.assertEqual(result['order'], 'sample-first')
        self.assertEqual(result['sample']['ready_from_first_job_s'], 527)

    def test_reject_mismatched_evidence(self):
        for defect in ('missing replay', 'duplicate job', 'wrong attempt', 'different build',
                       'different final state', 'incomplete browser', 'failed job', 'full retry', 'overlap'):
            sample, full = deepcopy(self.original)
            with self.subTest(defect=defect):
                if defect == 'missing replay':
                    sample['merged']['cases'].pop()
                elif defect == 'duplicate job':
                    full['run']['jobs'].append(full['run']['jobs'][0])
                elif defect == 'wrong attempt':
                    sample['python-1']['attempt'] = '2'
                elif defect == 'different build':
                    full['verified-candidate']['content_sha256'] = '1' * 64
                elif defect == 'different final state':
                    sample['merged']['cases'][-1]['result']['final_save_sha256'] = '2' * 64
                elif defect == 'incomplete browser':
                    sample['touch-1']['result']['ids'].pop()
                elif defect == 'failed job':
                    next(j for j in full['run']['jobs'] if j['name'] == 'verify / gate')['conclusion'] = 'failure'
                elif defect == 'full retry':
                    full['desktop-chromium-shard-4']['cases'][0]['attempts'][0]['retry'] = 1
                elif defect == 'overlap':
                    full['run']['createdAt'] = sample['run']['createdAt']
                with self.assertRaises(ValueError):
                    compare(sample, full, *self.ids)


if __name__ == '__main__':
    unittest.main()
