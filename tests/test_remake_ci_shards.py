"""Cheap completeness checks for the CI split; never import the campaign suite."""
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / 'tools/ci/run_campaign_tests.py'
spec = importlib.util.spec_from_file_location('campaign_ci_shards', RUNNER)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class CampaignCiShardTests(unittest.TestCase):
    def test_explicit_scope_registry_covers_every_current_module(self):
        registry, checksum = runner.load_registry()
        self.assertEqual(set(registry['modules']),
                         {path.relative_to(ROOT).as_posix() for path in runner.discover_files()})
        self.assertEqual(len(checksum), 64)
        self.assertEqual(registry['modules']['tests/test_remake_march_save_compat.py']['tier'],
                         'compatibility')
        self.assertEqual(registry['modules']['tests/test_remake_march_core.py']['tier'], 'related')

    def test_calibration_inventory_changes_require_explicit_opt_in(self):
        with patch.object(sys, 'path', [str(RUNNER.parent), *sys.path]):
            import calibrate_campaign_shards as calibration

        def sample(number, times):
            return dict(run_id=number, campaign={
                name: [dict(module_ms=times)] for name in runner.BACKENDS})
        inputs = [sample(1, {'retired': 99, 'stable': 20}),
                  sample(2, {'stable': 16, 'new': 14}),
                  sample(3, {'stable': 24, 'new': 10, 'latest': 2})]
        with self.assertRaisesRegex(ValueError, 'inventory changed'):
            calibration.baseline(inputs)
        result = calibration.baseline(inputs, latest_inventory=True)
        for backend in runner.BACKENDS:
            self.assertEqual(result['backends'][backend], {'stable': 20, 'new': 12, 'latest': 2})

    def test_six_shards_cover_every_file_exactly_once(self):
        complete = runner.discover_files()
        self.assertTrue(complete)
        self.assertEqual(runner.SHARD_COUNT, 6)
        groups = runner.partition_files(complete)
        self.assertEqual(sorted(path for group in groups for path in group), sorted(complete))
        for index, group in enumerate(groups):
            self.assertEqual(group, complete[index::6])
            for other in groups[index + 1:]:
                self.assertFalse(set(group) & set(other))
        self.assertLessEqual(max(map(len, groups)) - min(map(len, groups)), 1)
        # Each former shard is split in two, retaining all its original files.
        for index in range(3):
            self.assertEqual(sorted(groups[index] + groups[index + 3]), complete[index::3])

    def test_weighted_partitions_cover_all_files_and_balance_two_waves(self):
        complete = runner.discover_files()
        for backend in runner.BACKENDS:
            durations = runner.load_durations(backend)
            new = runner.partition_files(complete, durations=durations)
            self.assertEqual(new, runner.partition_files(reversed(complete), durations=durations))
            self.assertEqual(sorted(path for group in new for path in group), complete)
            self.assertIn(max(durations, key=durations.get), new[0])
            unmeasured = ROOT / 'tests/test_remake_new_unmeasured.py'
            future = runner.partition_files([*complete, unmeasured], durations=durations)
            self.assertEqual(sum(unmeasured in group for group in future), 1)
        files = list(range(100))
        times = dict.fromkeys(files, 1)
        self.assertEqual([len(group) for group in runner.partition_files(files, durations=times)],
                         [20, 20, 20, 20, 12, 8])

    def test_checkout_inputs_follow_web_and_http_tests_when_weights_change(self):
        files = runner.discover_files()
        required = {ROOT / 'tests/test_remake_http_server.py', ROOT / 'tests/test_remake_web_build.py',
                    ROOT / 'tests/test_remake_portraits.py', ROOT / 'tests/test_remake_portrait_static.py',
                    ROOT / 'tests/test_remake_retainer_portraits.py', ROOT / 'tests/test_remake_default_scenario.py',
                    ROOT / 'tests/test_remake_terrain_art.py'}
        self.assertTrue(required.issubset(files))
        self.assertTrue(required.issubset(ROOT / path for path in runner.FULL_CHECKOUT))
        for promote in (False, True):
            with self.subTest(promote=promote):
                timings = {backend: runner.load_durations(backend) for backend in runner.BACKENDS}
                if promote:
                    for costs in timings.values():
                        for path in required:
                            costs[path] = 1 + max(costs.values())
                with patch.object(runner, 'load_durations', side_effect=timings.__getitem__):
                    lean = runner.lean_rule_shards()
                expected = []
                for backend, costs in timings.items():
                    for index, group in enumerate(runner.partition_files(files, durations=costs), 1):
                        if required.isdisjoint(group):
                            expected.append(f'{backend}-{index}')
                self.assertCountEqual(lean, expected)

    def test_asset_readers_share_one_checkout_without_losing_worker_units(self):
        files = runner.discover_files()
        readers = {ROOT / path for path in runner.FULL_CHECKOUT}
        for backend in runner.BACKENDS:
            for timings in (runner.load_durations(backend), {}):
                groups = runner.partition_files(reversed(files), durations=timings)
                full, = [group for group in groups if readers.intersection(group)]
                self.assertTrue(readers.issubset(full))
                self.assertCountEqual(runner.module_order(full, timings), full)
        # An unusually small inventory must still leave all six jobs nonempty.
        small = sorted(readers)[:runner.SHARD_COUNT]
        groups = runner.partition_files(small, durations={})
        self.assertCountEqual([f for group in groups for f in group], small)

    def test_export_checkout_retains_published_inputs_and_full_source_audit(self):
        workflow = (ROOT / '.github/workflows/web-checks.yml').read_text()
        web = workflow.split('  web-build:\n', 1)[1].split('  wasm-parity:\n', 1)[0]
        supply = workflow.split('  resupply-ui:\n', 1)[1].split('  gate:\n', 1)[0]
        for job, extra in ((web, []), (supply, ['!/game/assets/map-426/', '!/game/assets/map-detail/*.webp'])):
            patterns = job.split('sparse-checkout: |', 1)[1].split('      - uses:', 1)[0].split()
            self.assertIn('/game/', patterns)
            self.assertEqual([path for path in patterns if path.startswith('!')],
                             ['!/game/assets/portraits/white/', *extra])
        source = workflow.split('  source-and-browser:\n', 1)[1].split('  scoped-tests:\n', 1)[0]
        self.assertNotIn('sparse-checkout', source)
        self.assertIn('python game/build_portrait_manifest.py --check', source)

    def test_rule_checkout_patterns_only_exclude_bulk_media(self):
        workflow = (ROOT / '.github/workflows/web-checks.yml').read_text()
        rules = workflow.split('  campaign-rules:\n', 1)[1].split('  campaign-soak-replay:\n', 1)[0]
        self.assertIn('contains(fromJSON(needs.scope.outputs.lean_rule_shards', rules)
        self.assertIn("format('{0}-{1}', matrix.backend, matrix.shard)", rules)
        self.assertIn("&& env.RULE_PATHS || ''", rules)
        patterns = rules.split('RULE_PATHS: |', 1)[1].split('    steps:', 1)[0].split()
        self.assertEqual(patterns[0], '/*')
        self.assertIn('!/game/assets/portraits/white/', patterns)
        for item in patterns[1:]:
            self.assertRegex(item, r'^!/(?:game/assets/(?:map-426|loading/history|portraits/white)/|'
                                   r'game/assets/(?:map-detail|event-scenes)/\*\.webp|'
                                   r'art/(?:portraits|map-\*)/\*\*/\*\.png|'
                                   r'docs/verification/\*\*/\*\.(?:png|jpg|webp|gpkg))$')

    def test_partition_contract_rejects_changed_count_duplicates_and_empty_shards(self):
        complete = runner.discover_files()
        for count in (1, 3, 4, 5, 7):
            with self.assertRaisesRegex(ValueError, 'exactly 6'):
                runner.partition_files(complete, count)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            runner.partition_files(complete + complete[:1])
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            runner.partition_files(complete[:5])

    def test_list_only_cli_has_no_unlisted_or_duplicate_files(self):
        expected = [path.relative_to(ROOT).as_posix() for path in runner.discover_files()]
        for backend in ('python', 'rust'):
            records = []
            for index in range(1, 7):
                result = subprocess.run([sys.executable, '-B', str(RUNNER), '--shard', str(index),
                                         '--shards', '6', '--list-only'],
                                        cwd=ROOT, text=True, capture_output=True, check=True,
                                        env={**os.environ, 'MARCH_CORE_BACKEND': backend})
                record = json.loads(result.stdout)
                self.assertEqual((record['backend'], record['shard'], record['shards']), (backend, index, 6))
                self.assertEqual(record['file_count'], len(record['files']))
                records.extend(record['files'])
            self.assertEqual(sorted(records), expected)
            self.assertEqual(len(records), len(set(records)))

    def test_cli_and_workflow_enforce_the_same_six_shard_contract(self):
        result = subprocess.run([sys.executable, '-B', str(RUNNER), '--shard', '1',
                                 '--shards', '3', '--list-only'],
                                cwd=ROOT, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('exactly 6', result.stderr)
        workflow = (ROOT / '.github/workflows/web-checks.yml').read_text()
        rules = workflow.split('  campaign-rules:\n', 1)[1].split('  campaign-soak-replay:\n', 1)[0]
        entries = re.findall(r'^ +- \{backend: (\w+), shard: (\d+)\}$', rules, re.MULTILINE)
        expected = [
            (backend, str(shard))
            for backend in runner.BACKENDS
            for shard in range(1, runner.SHARD_COUNT + 1)
        ]
        self.assertCountEqual(entries, expected)
        self.assertCountEqual(entries[:10], [(b, str(s)) for b in runner.BACKENDS for s in range(1, 6)])
        self.assertCountEqual(entries[:8], [(b, str(s)) for b in runner.BACKENDS for s in range(1, 5)])
        replay = workflow.split('  campaign-soak-replay:\n', 1)[1].split('  campaign-soak:\n', 1)[0]
        self.assertIn('      max-parallel: 6\n', rules)
        self.assertIn("      max-parallel: ${{ needs.scope.outputs.independent == 'true' && 8 || 2 }}\n", replay)
        self.assertIn("github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/codex/ci-spot-independent' && !inputs.force_full && !inputs.publish", workflow)
        self.assertIn('if [ "$INDEPENDENT" = true ] && [ "$ALLOWED" != true ]; then exit 1; fi', workflow)
        self.assertIn("    if: always() && needs.scope.outputs.independent != 'true'", workflow.split('  gate:\n', 1)[1])
        self.assertIn("needs.scope.outputs.independent != 'true'", rules)
        self.assertEqual(entries[7], ('python', '4'))
        self.assertIn('--workers 2', rules)
        self.assertIn("fromJSON(needs.scope.outputs.mode == 'full' && '[1,2,3,4,5]' || '[1,2,3]')", workflow)
        self.assertIn('--shards 6', rules)
        self.assertIn('timeout-minutes: ${{ matrix.shard <= 4 && 30 || 20 }}', rules)

    def test_two_worker_cli_preserves_module_hooks_and_surfaces_failure(self):
        # Isolate this inexpensive fixture from the outer CI worker and inventory.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cli = root / 'tools/ci/run_campaign_tests.py'
            cli.parent.mkdir(parents=True)
            cli.write_bytes(RUNNER.read_bytes())
            tests = root / 'tests'
            tests.mkdir()
            modules = {}
            for i in range(12):
                path = tests / f'test_remake_stub_{i:02}.py'
                modules[path.relative_to(root).as_posix()] = dict(tier='full')
                path.write_text("import unittest\n"
                                "def load_tests(loader, tests, pattern):\n"
                                "    return unittest.TestSuite([unittest.FunctionTestCase(lambda: None)])\n")
            (cli.parent / 'test-groups.json').write_text(json.dumps(dict(
                schema='tk2-ci-python-groups-v1', modules=modules)))
            receipt = root / 'report.json'
            command = [sys.executable, '-B', str(cli), '--shard', '1', '--shards', '6',
                       '--workers', '2', '--timings', str(receipt)]
            for fail in (False, True):
                if fail:
                    (tests / 'test_remake_stub_00.py').write_text("raise ImportError('worker failure')\n")
                result = subprocess.run(command, cwd=root, text=True, capture_output=True,
                                        env={**os.environ, 'MARCH_CORE_BACKEND': 'auto'})
                self.assertEqual(result.returncode, int(fail), result.stderr)
                report = json.loads(receipt.read_text())
                self.assertEqual(report['passed'], not fail)
                self.assertEqual([w['cases'] for w in report['workers']], [1, 1])
                self.assertEqual([w['passed'] for w in report['workers']], [not fail, True])
                self.assertEqual(sorted(report['module_ms']), report['files'])
                self.assertEqual(sorted(f for w in report['workers'] for f in w['files']), report['files'])

    def test_only_timed_campaign_workers_apply_game_process_settings(self):
        files = [ROOT / 'tests' / f'test_remake_stub_{i}.py' for i in range(3)]
        with patch.object(runner, 'ProcessPoolExecutor') as pool, patch.object(runner, 'combine_modules'):
            runner.run_shard(files, 2, dict.fromkeys(files, 1))
            self.assertIs(pool.call_args.kwargs['initializer'], runner.configure_campaign_worker)
            self.assertEqual(pool.call_args.kwargs['max_workers'], 2)
        session = Mock()
        with patch.object(sys, 'path', sys.path.copy()), patch.dict(sys.modules, {'remake.session': session}):
            with patch.object(sys, 'argv', ['ci', '--shard', '1', '--shards', '6', '--list-only']), \
                    patch.object(sys, 'stdout', io.StringIO()):
                self.assertEqual(runner.main(), 0)
            session.configure_game_process.assert_not_called()
            runner.configure_campaign_worker()
            session.configure_game_process.assert_called_once_with()

    def test_full_shard_assigns_whole_modules_and_tracks_actual_workers(self):
        files = [ROOT / 'tests' / f'test_remake_stub_{i}.py' for i in range(4)]
        times = dict(zip(files, (2, 15, 10, 10)))
        ordered = runner.module_order(list(reversed(files)), times)
        self.assertEqual(ordered, [files[1], files[2], files[3], files[0]])
        keys = [path.relative_to(ROOT).as_posix() for path in ordered]
        reports = [(pid, dict(cases=index+1, passed=index != 2, module_ms={key: 12}))
                   for index, (pid, key) in enumerate(zip([8, 7, 7, 7], keys))]
        result = runner.combine_modules(ordered, reports)
        self.assertFalse(result['passed'])
        self.assertEqual(result['workers'], [
            dict(files=keys[:1], cases=1, passed=True),
            dict(files=keys[1:], cases=9, passed=False)])
        for bad in (reports[:-1], reports + reports[:1], reports[:3] + reports[:1],
                    list(reversed(reports)), [(1, r) for _, r in reports]):
            with self.assertRaises(ValueError):
                runner.combine_modules(ordered, bad)

    def test_loader_retains_standard_module_hooks_and_source_imports(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(sys, 'path', sys.path[:]):
            root = Path(directory)
            tests, source = root / 'tests', root / 'source'
            tests.mkdir(); source.mkdir()
            (source / 'ci_shard_source_marker.py').write_text('VALUE = 42\n')
            module = tests / 'test_remake_ci_loader_fixture.py'
            module.write_text('import unittest\nfrom ci_shard_source_marker import VALUE\n'
                              'class Example(unittest.TestCase):\n'
                              ' def test_marker(self): self.assertEqual(VALUE, 42)\n'
                              'def load_tests(loader, tests, pattern):\n'
                              ' return tests\n')
            try:
                timings = {}
                suite = runner.load_suite([module], tests, source, timings=timings)
                self.assertEqual(suite.countTestCases(), 1)
                result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
                self.assertTrue(result.wasSuccessful())
                self.assertGreater(timings['tests/test_remake_ci_loader_fixture.py'], 0)
            finally:
                sys.modules.pop('test_remake_ci_loader_fixture', None)
                sys.modules.pop('ci_shard_source_marker', None)


if __name__ == '__main__':
    unittest.main()
