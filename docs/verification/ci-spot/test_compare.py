"""Alter in-memory copies of the paired evidence to test rejection and misses."""
from copy import deepcopy
import gzip
import json
import unittest

from compare import HERE, RUN, compare


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(gzip.decompress((HERE / f'{RUN}.json.gz').read_bytes()))

    def test_unpaired_or_incomplete_is_never_a_pass(self):
        for change in ('head', 'attempt', 'missing', 'duplicate', 'clock', 'skipped', 'step', 'bin', 'rules', 'seed'):
            with self.subTest(change=change), self.assertRaises(ValueError):
                record = deepcopy(self.record)
                rows = {r['lane']: r for r in record['receipts']}
                jobs = {j['name']: j for j in record['run']['jobs']}
                if change in ('head', 'attempt'):
                    rows['rust'][change] = 'wrong'
                elif change == 'missing':
                    record['receipts'].pop()
                elif change == 'duplicate':
                    record['receipts'].append(rows['rust'])
                elif change == 'clock':
                    jobs['verify / scope']['completedAt'] = '2000-01-01T00:00:00Z'
                elif change == 'skipped':
                    jobs['verify / source-and-browser']['conclusion'] = 'cancelled'
                elif change == 'step':
                    jobs['verify / spot-trial (python)']['steps'] = []
                elif change == 'bin':
                    rows['desktop-1']['result']['ids'].pop()
                elif change == 'rules':
                    rows['rust']['result']['module_ms'].popitem()
                else:
                    rows['replay-1']['result']['seed'] = -1
                compare(record)

    def test_control_only_and_shared_failures(self):
        for job, miss in [('campaign-soak', True), ('source-and-browser', False)]:
            record = deepcopy(self.record)
            run = record['run']
            run['conclusion'] = 'failure'
            for j in run['jobs']:
                if j['name'] in ('verify / gate', 'verify / ' + job):
                    j['conclusion'] = 'failure'
            result = compare(record)
            self.assertFalse(result['comparable_green'])
            self.assertEqual(result['full_red_sample_green'], miss)


if __name__ == '__main__':
    unittest.main()
