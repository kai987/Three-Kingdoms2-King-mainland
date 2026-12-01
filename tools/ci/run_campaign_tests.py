#!/usr/bin/env python3
"""Run every campaign unittest file once across deterministic CI shards.

The CI backends use reviewed module timings. Missing timings affect scheduling
only; every selected module is loaded by the standard unittest loader.
--list-only reads filenames without importing campaign modules or running tests.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import unittest

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / 'tests'
SOURCE = ROOT / 'source'
REGISTRY = ROOT / 'tools/ci/test-groups.json'
DURATIONS = ROOT / 'tools/ci/campaign-durations.json'
GROUPS = frozenset(('boot', 'audio', 'map', 'scenarios', 'people', 'economy', 'logistics', 'battle', 'cloud', 'save', 'portraits',
                    'event-scenes'))
TIERS = frozenset(('global', 'related', 'compatibility', 'full'))
SHARD_COUNT = 6
BACKENDS = ('python', 'rust')
UNMEASURED_MS = 60_000


def discover_files(directory=TESTS):
    directory = Path(directory)
    return sorted(directory.rglob('test_remake_*.py'),
                  key=lambda path: path.relative_to(directory).as_posix())


def load_registry(path=REGISTRY, tests=TESTS, root=ROOT):
    """Closed explicit inventory: new/stale files fail before any test import."""
    raw = Path(path).read_bytes()
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate Python test registry key: ' + key)
            result[key] = value
        return result
    document = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(document, dict) or document.get('schema') != 'tk2-ci-python-groups-v1' or not isinstance(document.get('modules'), dict):
        raise ValueError('Invalid Python test registry')
    modules = document['modules']
    for name, row in modules.items():
        relative = Path(name)
        if (not isinstance(name, str) or relative.is_absolute() or '..' in relative.parts
                or not name.startswith('tests/') or not relative.name.startswith('test_remake_')
                or relative.suffix != '.py' or not isinstance(row, dict)
                or row.get('tier') not in TIERS):
            raise ValueError(f'Invalid registered Python module: {name}')
        groups = row.get('groups', [])
        if (not isinstance(groups, list) or any(not isinstance(group, str) for group in groups)
                or len(groups) != len(set(groups))
                or not set(groups) <= GROUPS or row['tier'] == 'related' and not groups):
            raise ValueError(f'Invalid Python groups: {name}')
        identities = row.get('scenario_ids', [])
        if not isinstance(identities, list) or any(not isinstance(value, str) for value in identities):
            raise ValueError(f'Invalid Python scenario selection: {name}')
    actual = {path.relative_to(root).as_posix() for path in discover_files(tests)}
    if actual != set(modules):
        unregistered = sorted(actual - set(modules))
        missing = sorted(set(modules) - actual)
        raise ValueError(f'Python test inventory differs: unregistered={unregistered}; missing={missing}')
    return document, hashlib.sha256(raw).hexdigest()


def select_shard(files, shard, shards):
    if shards < 1 or not 1 <= shard <= shards:
        raise ValueError('Require --shards >= 1 and 1 <= --shard <= --shards')
    return list(files)[shard - 1::shards]


def load_durations(backend, path=DURATIONS):
    value = json.loads(Path(path).read_text())
    if (not isinstance(value, dict) or value.get('schema') != 'tk2-campaign-module-durations-v1'
            or set(value.get('backends', {})) != set(BACKENDS)):
        raise ValueError('Invalid campaign module timings')
    timings = value['backends'][backend]
    if not isinstance(timings, dict) or not timings or any(
            type(ms) is not int or not 0 < ms <= 40 * 60_000 for ms in timings.values()):
        raise ValueError('Campaign module timings must be positive bounded milliseconds')
    return {ROOT / path: ms for path, ms in timings.items()}


def partition_modules(files, shards, *, durations=None, weights=None):
    """Validate a closed partition before any test module is imported."""
    complete = list(files)
    if len(complete) != len(set(complete)):
        raise ValueError('Duplicate campaign test file in the shard inventory')
    if durations is None:
        groups = [select_shard(complete, index, shards) for index in range(1, shards + 1)]
    else:
        weights = weights or (1,) * shards
        groups, totals = [[] for _ in range(shards)], [0] * shards
        for path in sorted(complete, key=lambda path: (-durations.get(path, UNMEASURED_MS), path)):
            index = min(range(shards), key=lambda i: (totals[i] / weights[i], len(groups[i]), i))
            groups[index].append(path)
            totals[index] += durations.get(path, UNMEASURED_MS)
        for group in groups:
            group.sort()
    flattened = [filename for group in groups for filename in group]
    if any(not group for group in groups) or len(flattened) != len(complete) or set(flattened) != set(complete):
        raise ValueError('Campaign shards must be nonempty and cover every registered file exactly once')
    return groups


def partition_files(files, shards=SHARD_COUNT, *, durations=None):
    if shards != SHARD_COUNT:
        raise ValueError(f'Full CI requires exactly {SHARD_COUNT} campaign shards per backend')
    # Five jobs per backend start first. Shard 5 hands its slot to shard 6.
    return partition_modules(files, shards, durations=durations, weights=(2, 2, 2, 2, 1, 1))


class TimedModule(unittest.TestSuite):
    def __init__(self, tests, path, timings):
        super().__init__([tests])
        self.path = path
        self.timings = timings

    def run(self, result, debug=False):
        start = perf_counter()
        try:
            return super().run(result, debug)
        finally:
            self.timings[self.path] = max(1, round((perf_counter() - start) * 1000))


def load_suite(files, tests=TESTS, source=SOURCE, *, timings=None):
    # Match unittest discovery's importable tests directory and retain the repo
    # root for test-time helpers. Individual existing modules may prepend source.
    for directory in (source, ROOT, tests):
        identity = str(Path(directory).resolve())
        if identity in sys.path:
            sys.path.remove(identity)
        sys.path.insert(0, identity)
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for filename in files:
        relative = Path(filename).relative_to(tests).with_suffix('')
        module = '.'.join(relative.parts)
        # Handles module load_tests hooks and import errors in the same way as
        # unittest discovery; import failures remain failing tests, never skips.
        selected = loader.loadTestsFromName(module)
        if timings is None:
            suite.addTests(selected)
        else:
            suite.addTest(TimedModule(selected, f'tests/{filename.relative_to(tests).as_posix()}', timings))
    return suite


def run_worker(root, worker, args, directory):
    report = directory / f'worker-{worker}.json'
    log = directory / f'worker-{worker}.log'
    command = [sys.executable, '-B', 'tools/ci/run_campaign_tests.py',
               '--shard', str(args.shard), '--shards', str(args.shards),
               '--worker', str(worker), '--timings', str(report)]
    start = perf_counter()
    with log.open('w') as stream:
        result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
    return result.returncode, round((perf_counter() - start) * 1000), report, log


def run_pair(args, summary, groups):
    """Run both suites to completion and publish only their verified, disjoint timings."""
    args.timings.unlink(missing_ok=True)
    roots = (ROOT, args.peer_checkout.resolve())
    if roots[0] == roots[1] or not (roots[1] / 'tools/ci/run_campaign_tests.py').is_file():
        raise ValueError('A separate campaign checkout is required')
    timings, workers = {}, []
    passed = True
    with TemporaryDirectory() as scratch, ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_worker, root, worker, args, Path(scratch))
                   for worker, root in enumerate(roots, 1)]
        for worker, (group, future) in enumerate(zip(groups, futures), 1):
            code, elapsed, report, log = future.result()
            print(f'::group::Campaign worker {worker}', flush=True)
            with log.open() as stream:
                for line in stream:
                    print(line, end='')
            print('::endgroup::', flush=True)
            if not report.is_file():
                raise ValueError(f'Campaign worker {worker} did not report timings (exit {code})')
            row = json.loads(report.read_text())
            expected = {p.relative_to(ROOT).as_posix() for p in group}
            measured = row['module_ms']
            if (row['worker'] != worker or row['files'] != sorted(expected)
                    or any(row[k] != summary[k] for k in ('backend', 'shard', 'shards', 'registry_sha256'))
                    or set(measured) != expected or any(type(ms) is not int or ms < 1 for ms in measured.values())):
                raise ValueError(f'Campaign worker {worker} reported inconsistent coverage')
            timings.update(measured)
            workers.append(dict(worker=worker, elapsed_ms=elapsed, files=row['files']))
            passed = passed and code == 0 and row['passed'] is True
    args.timings.parent.mkdir(parents=True, exist_ok=True)
    args.timings.write_text(json.dumps(dict(summary, passed=passed, workers=workers,
                                            module_ms=timings), sort_keys=True) + '\n')
    return 0 if passed else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shard', required=True, type=int)
    parser.add_argument('--shards', required=True, type=int)
    parser.add_argument('--list-only', action='store_true')
    parser.add_argument('--registry', type=Path, default=REGISTRY)
    parser.add_argument('--timings', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--peer-checkout', type=Path, help='Run two workers in separate checkouts')
    mode.add_argument('--worker', type=int, choices=(1, 2), help='Run one half of a full CI shard')
    args = parser.parse_args(argv)
    files = discover_files()
    backend = os.environ.get('MARCH_CORE_BACKEND', 'auto')
    try:
        _, registry_sha256 = load_registry(args.registry)
        durations = load_durations(backend) if backend in BACKENDS else None
        groups = partition_files(files, args.shards, durations=durations)
        select_shard([], args.shard, args.shards)
        selected = groups[args.shard - 1]
        if args.peer_checkout or args.worker:
            if durations is None or args.registry != REGISTRY:
                raise ValueError('Campaign workers require a named backend and the checkout registry')
            worker_groups = partition_modules(selected, 2, durations=durations)
            if args.worker:
                selected = worker_groups[args.worker - 1]
    except ValueError as error:
        parser.error(str(error))
    if not selected:
        parser.error('This shard has no campaign test files; refusing an empty test run')
    summary = dict(backend=backend,
                   shard=args.shard, shards=args.shards,
                   file_count=len(selected), all_file_count=len(files), registry_sha256=registry_sha256,
                   files=[path.relative_to(ROOT).as_posix() for path in selected])
    if durations is not None:
        summary['estimated_ms'] = sum(durations.get(path, UNMEASURED_MS) for path in selected)
    if args.worker:
        summary['worker'] = args.worker
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True), flush=True)
    if args.list_only:
        return 0
    if args.peer_checkout:
        if not args.timings:
            parser.error('--peer-checkout requires --timings')
        return run_pair(args, summary, worker_groups)
    timings = {} if args.timings else None
    suite = load_suite(selected, timings=timings)
    print(f'Campaign shard {args.shard}/{args.shards}: '
          f'{len(selected)} files, {suite.countTestCases()} cases', flush=True)
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(suite)
    if args.timings:
        args.timings.parent.mkdir(parents=True, exist_ok=True)
        args.timings.write_text(json.dumps(dict(summary, passed=result.wasSuccessful(),
                                                module_ms=timings), sort_keys=True) + '\n')
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
