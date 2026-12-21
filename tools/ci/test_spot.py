"""Pilot checks including real Playwright discovery, without starting a browser."""
import json
import os
import subprocess
import unittest
from unittest.mock import patch

import spot


class Pilot(unittest.TestCase):
    def test_rotation(self):
        plan = spot.selection(0)
        self.assertEqual(spot.selection(0), plan)
        self.assertIn('mainland225-07', plan['openings'])
        required = {'tests/test_remake_coastal_passage.py', 'tests/test_remake_events.py',
                    'tests/test_remake_march_save_compat.py', 'tests/test_remake_save_transfer.py'}
        for index in range(3):
            row = spot.selection(index)
            self.assertTrue(required.issubset(row['modules']))
            self.assertTrue({'dialogs-save', 'title-cover', 'quake-loss'}.issubset(row['browser']))
            self.assertIn('dong-zhuo-relocation', row['browser'])
            self.assertIn('tests/test_remake_civil_staff_campaign.py', row['modules'])
        frozen = spot.selection(929)
        self.assertEqual((len(frozen['openings']), len(frozen['browser']), len(frozen['modules'])), (7, 34, 63))
        with self.assertRaises(ValueError):
            spot.sample({'a', 'b'}, {'missing'}, 1, 0)
        with patch.object(spot.subprocess, 'check_output', return_value='changed'):
            with self.assertRaisesRegex(ValueError, 'Unreviewed'):
                spot.selection(1)

    def test_required_jobs_and_exact_coverage(self):
        from copy import deepcopy
        plan = spot.selection(929)
        identity = dict(head='a' * 40, run='42', attempt='1', schema='independent-v1')
        jobs = {k: dict(result='success') for k in spot.REQUIRED_JOBS}
        rows = {}
        for lane in spot.LANES:
            kind, shard = lane.split('-')
            if kind in spot.DEVICES:
                ids = plan['browser'][int(shard)-1::3]
                result = dict(ids=ids, failed=[], case_ms=dict.fromkeys(ids, 1))
            else:
                paths = [p.relative_to(spot.ROOT).as_posix() for p in spot.rules_bin(lane, plan)]
                result = dict(tests=len(paths), module_ms=dict.fromkeys(paths, 1))
            rows[lane] = dict(**identity, plan=plan, lane=lane, result=dict(**result, passed=True))
        def verify(records, states):
            return spot.verify(list(records.values()), plan, states, identity, 'b' * 64)
        self.assertEqual(set(verify(rows, jobs)['results']), set(spot.LANES))
        for case in ('missing', 'duplicate', 'other-attempt', 'ui-gap', 'rules-gap', 'failed', 'missing-join'):
            with self.subTest(case=case), self.assertRaises(ValueError):
                records, states = deepcopy(rows), deepcopy(jobs)
                if case == 'missing':
                    del records['touch-3']
                elif case == 'duplicate':
                    records['more'] = records['rust-1']
                elif case == 'other-attempt':
                    records['python-2']['attempt'] = '2'
                elif case == 'ui-gap':
                    records['touch-1']['result']['ids'].pop()
                elif case == 'rules-gap':
                    records['rust-2']['result']['module_ms'].popitem()
                elif case == 'failed':
                    states['source-and-browser']['result'] = 'failure'
                else:
                    del states['campaign-soak']
                verify(records, states)

    def test_playwright_discovery(self):
        spot.OUT.mkdir(exist_ok=True, parents=True)
        plan = spot.selection(int(os.getenv('GITHUB_RUN_NUMBER', 0)))
        known = json.loads((spot.ROOT / 'tools/browser-tests/cases.json').read_text())['cases']
        for project in ['desktop-chromium', 'touch-chromium']:
            ids = []
            for shard in '123':
                run = subprocess.run(['node', 'tools/ci/spot-browser.cjs', project, shard,
                                      '--list', '--reporter=list'], input=json.dumps(plan),
                                     text=True, capture_output=True, cwd=spot.ROOT,
                                     env=dict(os.environ, TK2_TEST_PLAN=str(spot.OUT / 'openings.json')))
                self.assertEqual(run.returncode, 0, run.stderr)
                actual = [row['id'] for line in run.stdout.splitlines() for row in known
                          if line.endswith(' › ' + row['title'])]
                self.assertCountEqual(actual, json.loads((spot.OUT / 'bin.json').read_text()))
                ids.extend(actual)
            self.assertCountEqual(ids, plan['browser'])


if __name__ == '__main__':
    unittest.main()
