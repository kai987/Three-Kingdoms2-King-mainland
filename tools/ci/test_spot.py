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
        self.assertEqual(len(plan['openings']), 6)
        required = {'tests/test_remake_coastal_passage.py', 'tests/test_remake_events.py',
                    'tests/test_remake_march_save_compat.py', 'tests/test_remake_save_transfer.py'}
        for index in range(3):
            row = spot.selection(index)
            self.assertTrue(required.issubset(row['modules']))
            self.assertTrue({'dialogs-save', 'title-cover', 'quake-loss'}.issubset(row['browser']))
        self.assertEqual(len({pair for n in range(3) for pair in spot.selection(n)['replays']}), 6)
        with self.assertRaises(ValueError):
            spot.sample({'a', 'b'}, {'missing'}, 1, 0)
        with patch.object(spot.subprocess, 'check_output', return_value='changed'):
            with self.assertRaisesRegex(ValueError, 'Unreviewed'):
                spot.selection(1)

    def test_playwright_discovery(self):
        spot.OUT.mkdir(exist_ok=True, parents=True)
        plan = spot.selection(int(os.getenv('GITHUB_RUN_NUMBER', 0)))
        known = json.loads((spot.ROOT / 'tools/browser-tests/cases.json').read_text())['cases']
        for project in ['desktop-chromium', 'touch-chromium']:
            ids = []
            for shard in '12':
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
