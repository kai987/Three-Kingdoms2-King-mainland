"""The selective CI gate cannot turn skipped or altered checks into a release."""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ci_gate', ROOT / 'tools/ci/gate.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
with patch.object(sys, 'path', [str(ROOT / 'tools/ci'), *sys.path]):
    import dispatch_route
    import pr_reuse
    import verified_web
HEAD = 'a' * 40


def plan(mode='scoped', **changes):
    full, docs = mode == 'full', mode == 'docs'
    value = dict(schema='tk2-test-plan-v1', head=HEAD, base='b' * 40,
                 mode=mode, full=full, docs_only=docs, web=not docs,
                 native=full, rules=full, soak=full, resupply=full,
                 publish=not docs, groups=sorted(gate.GROUPS) if full else
                 [] if docs else ['boot', 'audio', 'save', 'cloud'], scenario_ids=[],
                 python_groups=['all'] if full else [] if docs else ['global'])
    value.update(changes)
    return value


def outcomes(value):
    return {'scope': {'result': 'success'}, **{name: {'result': 'success' if required else 'skipped'}
            for name, required in gate.required_jobs(value).items()}}


class ScopeGateTests(unittest.TestCase):
    def test_full_scoped_and_docs_have_explicit_required_jobs(self):
        for mode in ('full', 'scoped', 'docs'):
            value = plan(mode)
            gate.validate_plan(value, HEAD)
            gate.verify_jobs(value, outcomes(value))
        expected = gate.required_jobs(plan())
        self.assertTrue(expected['browser-ui'])
        self.assertTrue(expected['wasm-parity'])
        self.assertTrue(expected['scoped-tests'])
        self.assertFalse(expected['campaign-soak'])
        self.assertEqual([name for name, run in gate.required_jobs(plan('docs')).items() if run], ['docs-check'])

    def test_required_failure_cancel_skip_and_missing_result_all_fail(self):
        value = plan()
        for name in ('browser-ui', 'wasm-parity'):
            for result in ('failure', 'cancelled', 'skipped', None):
                needs = outcomes(value)
                needs[name]['result'] = result
                with self.subTest(name=name, result=result), self.assertRaises(ValueError):
                    gate.verify_jobs(value, needs)
        for mutation in ('missing', 'extra', 'scope'):
            needs = outcomes(value)
            if mutation == 'missing': del needs['browser-ui']
            elif mutation == 'extra': needs['unregistered'] = {'result': 'success'}
            else: needs['scope']['result'] = 'failure'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                gate.verify_jobs(value, needs)

    def test_browser_and_replay_verify_one_build_before_publication(self):
        workflow = (ROOT / '.github/workflows/web-checks.yml').read_text()
        build = workflow.split('  web-build:\n', 1)[1].split('  wasm-parity:\n', 1)[0]
        replay = workflow.split('  wasm-parity:\n', 1)[1].split('  browser-ui:\n', 1)[0]
        browser = workflow.split('  browser-ui:\n', 1)[1].split('  resupply-ui:\n', 1)[0]
        smoke = 'node tests/browser_engine_smoke.mjs build/web'
        self.assertIn("if: needs.scope.outputs.reuse == 'true'\n        run: " + smoke, build)
        for job in (replay, browser):
            self.assertIn('needs: [scope, web-build]', job)
            self.assertIn("if: needs.scope.outputs.web == 'true' && needs.scope.outputs.reuse != 'true'", job)
            self.assertIn('artifact-ids: ${{ needs.web-build.outputs.artifact_id }}', job)
            self.assertIn('CONTENT_SHA: ${{ needs.web-build.outputs.content_sha256 }}', job)
        self.assertLess(replay.index('--content-sha256 "$CONTENT_SHA"'), replay.index(smoke))
        needs = workflow.split('  gate:\n    needs: [', 1)[1].split(']', 1)[0]
        self.assertEqual(set(needs.split(', ')), {'scope', *gate.JOBS})

    def test_plan_cannot_remove_full_checks_or_publish_documentation(self):
        bad = [plan('full', rules=False), plan('full', groups=['boot']),
               plan('docs', publish=True), plan(native=False, python_groups=['global', 'compat']),
               plan(groups=['boot', 'unregistered']), plan(groups=['boot', 'boot']),
               plan(web='true'), plan(head='not-a-commit')]
        for value in bad:
            with self.subTest(value=value), self.assertRaises(ValueError): gate.validate_plan(value)
        with self.assertRaises(ValueError): gate.validate_plan(plan(), 'c' * 40)
        gate.validate_plan(plan(groups=sorted(gate.GROUPS), scenario_ids=['mainland194-06'],
                                python_groups=['global', 'event-scenes']))

    def test_scoped_event_backdrops_require_both_groups(self):
        gate.validate_plan(plan(groups=['boot', 'event-scenes'], python_groups=['global', 'event-scenes']))
        with self.assertRaises(ValueError):
            gate.validate_plan(plan(groups=['boot', 'event-scenes']))
        with self.assertRaises(ValueError):
            gate.validate_plan(plan(python_groups=['global', 'event-scenes']))

    def test_summary_quotes_filenames_and_lists_skipped_groups(self):
        value = plan(changed_files=['`\nmalicious.md'], reasons=['cover change'])
        text = gate.summary(value)
        self.assertIn('not needed for this scope', text)
        self.assertNotIn('`\nmalicious.md', text)

    def test_exact_artifact_matches_and_changes_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'runtime').mkdir()
            raw = b'approved static entry'
            (root / 'index.html').write_bytes(raw)
            files = {'index.html': dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())}
            digest = hashlib.sha256((json.dumps(files, separators=(',', ':')) + '\n').encode()).hexdigest()
            identity = dict(schema='tk2-static-build-v1', commit=HEAD, files=files, content_sha256=digest)
            (root / 'runtime/build.json').write_text(json.dumps(identity))
            gate.verify_artifact(root, HEAD, digest)
            for mutation in ('file', 'extra', 'head', 'hash', 'symlink'):
                with self.subTest(mutation=mutation):
                    if mutation == 'file': (root / 'index.html').write_bytes(b'changed')
                    elif mutation == 'extra': (root / 'unexpected.txt').write_text('extra')
                    elif mutation == 'symlink': (root / 'alias').symlink_to(root / 'index.html')
                    with self.assertRaises(ValueError):
                        gate.verify_artifact(root, 'c' * 40 if mutation == 'head' else HEAD,
                                             '0' * 64 if mutation == 'hash' else digest)
                    (root / 'index.html').write_bytes(raw)
                    for path in ('unexpected.txt', 'alias'):
                        (root / path).unlink(missing_ok=True)

    def test_documentation_checks_local_links_without_running_game(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, text=True).strip()
            git('init', '-q'); git('config', 'user.email', 'ci@example.invalid'); git('config', 'user.name', 'CI fixture')
            (root / 'target.md').write_text('target\n')
            (root / 'README.md').write_text('before\n')
            git('add', '.'); git('commit', '-qm', 'base'); base = git('rev-parse', 'HEAD')
            (root / 'README.md').write_text('[local](target.md) [web](https://example.invalid/)\n')
            git('add', '.'); git('commit', '-qm', 'docs'); head = git('rev-parse', 'HEAD')
            value = plan('docs', base=base, head=head)
            gate.check_docs(value, root)
            (root / 'README.md').write_text('[missing](missing.md)\n')
            git('add', '.'); git('commit', '-qm', 'broken'); value['head'] = git('rev-parse', 'HEAD')
            with self.assertRaisesRegex(ValueError, 'Broken repository link'):
                gate.check_docs(value, root)


class VerifiedCandidateTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / 'release'
        (self.source / 'runtime').mkdir(parents=True)
        raw = b'approved static entry'
        (self.source / 'index.html').write_bytes(raw)
        files = {'index.html': dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())}
        content = hashlib.sha256((json.dumps(files, separators=(',', ':')) + '\n').encode()).hexdigest()
        self.identity = dict(schema='tk2-static-build-v1', commit=HEAD, files=files, content_sha256=content)
        (self.source / 'runtime/build.json').write_text(json.dumps(self.identity))
        self.archive = self.root / 'candidate.zip'
        with ZipFile(self.archive, 'w') as zipped:
            for relative in ('index.html', 'runtime/build.json'):
                zipped.write(self.source / relative, relative)
        self.context = dict(head=HEAD, run_id=12, attempt=2)
        self.inputs = dict(artifact_id=22, archive_sha256=self.archive_digest(), content_sha256=content)
        self.record = verified_web.make_record(self.source, **self.context, **self.inputs)

    def archive_digest(self):
        return hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def test_exact_archive_is_verified_by_pages_after_gate_validation(self):
        record = verified_web.validate_record(self.record, **self.context)
        metadata = dict(id=22, name=f'candidate-web-{HEAD}', workflow_run={'id': 12},
                        digest='sha256:' + record['archive_sha256'], expired=False)
        verified_web.verify_metadata(record, metadata)
        self.assertEqual(verified_web.verify_archive(record, self.archive, self.root / 'pages'), self.identity)
        for changes in ({'id': 21}, {'workflow_run': {'id': 13}}, {'expired': True},
                        {'name': 'verified-web-' + HEAD}, {'digest': 'sha256:' + '0' * 64}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verified_web.verify_metadata(record, dict(metadata, **changes))

    def test_record_is_bound_to_commit_run_and_attempt(self):
        for changes in ({'commit': 'f' * 40}, {'run_id': 13}, {'attempt': 1},
                        {'artifact_id': True}, {'archive_sha256': ''}, {'content_sha256': 'invalid'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verified_web.validate_record(dict(self.record, **changes), **self.context)

    def test_tampered_archive_files_and_paths_are_rejected(self):
        (self.source / 'index.html').write_text('modified')
        with self.assertRaisesRegex(ValueError, 'Release file changed'):
            verified_web.make_record(self.source, **self.context, **self.inputs)
        with ZipFile(self.archive, 'w') as zipped:
            zipped.write(self.source / 'index.html', 'index.html')
            zipped.write(self.source / 'runtime/build.json', 'runtime/build.json')
        with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
            verified_web.verify_archive(self.record, self.archive, self.root / 'pages')
        with self.assertRaisesRegex(ValueError, 'Release file changed'):
            verified_web.verify_archive(dict(self.record, archive_sha256=self.archive_digest()),
                                        self.archive, self.root / 'pages')
        with ZipFile(self.archive, 'a') as zipped:
            zipped.writestr('../index.html', 'unsafe')
        with self.assertRaisesRegex(ValueError, 'Unsafe path'):
            verified_web.verify_archive(dict(self.record, archive_sha256=self.archive_digest()),
                                        self.archive, self.root / 'pages')


class PRVerificationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'ci@example.invalid')
        self.git('config', 'user.name', 'CI fixture')
        (self.root / 'game.txt').write_text('before\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        self.base = self.git('rev-parse', 'HEAD')
        (self.root / 'game.txt').write_text('after\n')
        self.git('commit', '-qam', 'squash merge')
        self.head = self.git('rev-parse', 'HEAD')
        self.tree = self.git('rev-parse', 'HEAD^{tree}')
        self.tested = self.git('commit-tree', self.tree, '-p', self.base, '-m', 'tested merge')
        self.release = plan('full', head=self.head, base=self.base, reasons=[])
        self.candidate = dict(repository='kai987/game', number=3, feature='f' * 40,
                              base=self.base, run_id=30, attempt=2)
        self.proof = pr_reuse.receipt(self.root, dict(self.release, head=self.tested, publish=False),
                                      'kai987/game', 3, 'f' * 40, 30, 2)
        self.commit = dict(sha=self.tested, tree={'sha': self.tree},
                           parents=[{'sha': self.base}, {'sha': 'f' * 40}])

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, text=True).strip()

    def test_equal_tree_uses_pr_checks_but_requires_local_build(self):
        self.assertNotEqual(self.tested, self.head)
        evidence = pr_reuse.verify(self.root, self.release, self.candidate, self.proof,
                                   api=lambda _: self.commit)
        self.assertEqual(evidence, dict(number=3, run_id=30, attempt=2, head=self.tested, tree=self.tree))
        value = dict(self.release, pr_reuse=evidence)
        needs = outcomes(value)
        for job in gate.JOBS:
            if job != 'web-build':
                needs[job]['result'] = 'skipped'
        gate.verify_jobs(value, needs)
        for name, result in [('web-build', 'skipped'), ('browser-ui', 'failure'),
                             ('browser-ui', 'success'), ('scope', 'cancelled')]:
            invalid = deepcopy(needs)
            invalid[name]['result'] = result
            with self.subTest(name=name, result=result), self.assertRaises(ValueError):
                gate.verify_jobs(value, invalid)
        with self.assertRaises(ValueError):
            gate.validate_plan(dict(value, publish=False))

    def test_large_portrait_diff_keeps_the_receipt_small_and_reusable(self):
        paths = [f'game/assets/portraits/white/san14-candidate-{index:04}.png'
                 for index in range(1, 1057)]
        pr_plan = dict(self.release, head=self.tested, publish=False, changed_files=paths,
                       removed_scenario_ids=[], reasons=['Portrait asset: ' + name for name in paths])
        self.assertGreater(len(json.dumps(pr_plan).encode()), pr_reuse.MAX_RECEIPT_BYTES)
        proof = pr_reuse.receipt(self.root, pr_plan, 'kai987/game', 3, 'f' * 40, 30, 2)
        proof_path = self.root / 'receipt.json'
        pr_reuse.write(proof_path, proof)
        self.assertLess(proof_path.stat().st_size, 1024)
        self.assertEqual(set(proof['plan']), set(pr_reuse.RECEIPT_PLAN_KEYS))
        self.assertEqual(pr_plan['changed_files'], paths)
        evidence = pr_reuse.verify(self.root, dict(self.release, removed_scenario_ids=[]),
                                   self.candidate, gate.read_json(proof_path), api=lambda _: self.commit)
        self.assertEqual(evidence['tree'], self.tree)

    def test_scope_tree_run_attempt_and_tested_merge_parents_must_match(self):
        for proof, commit in (
                (dict(self.proof, tree='d' * 40), self.commit),
                (dict(self.proof, attempt=1), self.commit),
                (dict(self.proof, number=4), self.commit),
                (dict(self.proof, plan=plan('scoped', head=self.tested, publish=False)), self.commit),
                (self.proof, dict(self.commit, tree={'sha': 'd' * 40})),
                (self.proof, dict(self.commit, parents=[{'sha': 'd' * 40}, {'sha': 'f' * 40}])),
                (self.proof, dict(self.commit, parents=[{'sha': self.base}, {'sha': 'd' * 40}]))):
            with self.subTest(proof=proof, commit=commit), self.assertRaises(ValueError):
                pr_reuse.verify(self.root, self.release, self.candidate, proof, api=lambda _: commit)
        scoped = plan('scoped', head=self.head, groups=['boot', 'scenarios'], native=True,
                      scenario_ids=['mainland184-02', 'mainland217-07'])
        pr_plan = dict(scoped, head=self.tested, publish=False)
        pr_reuse.verify(self.root, scoped, self.candidate, dict(self.proof, plan=pr_plan), api=lambda _: self.commit)
        with self.assertRaisesRegex(ValueError, 'exact release plan'):
            pr_reuse.verify(self.root, scoped, self.candidate, dict(self.proof, plan=dict(
                pr_plan, scenario_ids=['mainland217-07'])), api=lambda _: self.commit)

    def test_find_requires_same_repository_completed_run_and_receipt_step(self):
        repo = dict(full_name='kai987/game')
        pull = dict(number=3, merge_commit_sha=self.head, merged_at='2026-11-10T09:01:00Z',
                    base=dict(ref='main', repo=repo), head=dict(sha='f' * 40, ref='codex/fix', repo=repo))
        run = dict(id=30, run_attempt=2, event='pull_request', status='completed', conclusion='success',
                   path=pr_reuse.WORKFLOW, head_sha='f' * 40, head_branch='codex/fix', head_repository=repo,
                   updated_at='2026-11-10T09:00:00Z', pull_requests=[])
        job = dict(name='verify / gate', status='completed', conclusion='success', head_sha='f' * 40,
                   run_id=30, run_attempt=2,
                   steps=[dict(name='Upload PR verification receipt', conclusion='success')])
        event = dict(ref='refs/heads/main', after=self.head, before=self.base, forced=False)

        def api(endpoint):
            if '/pulls?' in endpoint:
                return [pull]
            if '/runs?' in endpoint:
                return {'workflow_runs': [run]}
            self.assertIn('/runs/30/attempts/2/jobs?', endpoint)
            return {'jobs': [job]}

        self.assertEqual(pr_reuse.find('kai987/game', self.head, event, api=api), self.candidate)
        for target, changes in ((run, {'conclusion': 'failure'}), (run, {'status': 'in_progress'}),
                                (run, {'updated_at': '2026-11-10T09:02:00Z'}),
                                (job, {'steps': []}), (job, {'run_attempt': 1}), (pull, {'merged_at': None}),
                                (pull['head'], {'repo': {'full_name': 'fork/game'}}),
                                (event, {'forced': True})):
            with self.subTest(changes=changes), patch.dict(target, changes), self.assertRaises(ValueError):
                pr_reuse.find('kai987/game', self.head, event, api=api)

    def test_missing_receipt_falls_back_to_full_and_keeps_publication(self):
        path = self.root / 'test-plan.json'
        pr_reuse.write(path, plan(head=self.head, base=self.base, reasons=[]))
        subprocess.run([sys.executable, '-B', str(ROOT / 'tools/ci/pr_reuse.py'), 'decide', '--plan', str(path)],
                       cwd=self.root, env={**os.environ, 'GITHUB_SHA': self.head, 'GITHUB_REPOSITORY': 'kai987/game'},
                       capture_output=True, check=True)
        fallback = gate.read_json(path)
        self.assertTrue(fallback['full'])
        self.assertTrue(fallback['publish'])
        self.assertNotIn('pr_reuse', fallback)
        self.assertTrue(gate.required_jobs(fallback)['browser-ui'])

    def test_takeover_requires_full_plan_matching_both_parents_and_source_tree(self):
        repo = {'full_name': 'kai987/game'}
        head = dict(ref='feature', sha=self.head, repo=repo)
        base = dict(ref='main', sha=self.base, repo=repo)
        pr = dict(number=3, head=head, base=base)
        event = dict(pull_request=pr, repository={'default_branch': 'main'})

        def matches(tested, mode='full', **changes):
            scope = plan(mode, head=tested, publish=False)
            scope.update(changes)
            return dispatch_route.eligible_tree(self.root, repo['full_name'], event, scope, tested)

        tested = self.git('commit-tree', self.tree, '-p', self.base, '-p', self.head, '-m', 'merge')
        self.assertTrue(matches(tested))
        self.assertFalse(matches(self.tested))  # Single parent, even though the tree matches.
        different = self.git('commit-tree', self.base + '^{tree}', '-p', self.base, '-p', self.head, '-m', 'other')
        self.assertFalse(matches(different))
        for mode in ('scoped', 'docs'):
            self.assertFalse(matches(tested, mode))
        self.assertFalse(matches(tested, publish=True))
        for changes in ({'ref': 'main'}, {'sha': self.base}, {'repo': {'full_name': 'fork/game'}}):
            with self.subTest(changes=changes), patch.dict(head, changes):
                self.assertFalse(matches(tested))
        with self.assertRaises(ValueError):
            matches(tested, head=self.head)


class DispatchRouteTests(unittest.TestCase):
    repository = 'kai987/game'
    branch = 'ci/test+route'

    def setUp(self):
        same_repo = {'full_name': self.repository}
        self.pr = dict(number=5, state='open',
                       head=dict(ref=self.branch, sha='a' * 40, repo=same_repo),
                       base=dict(ref='main', sha='b' * 40, repo=same_repo))
        self.row = dict(id=16, run_attempt=2, event='workflow_dispatch', status='in_progress',
                        path=pr_reuse.WORKFLOW, head_sha=self.pr['head']['sha'],
                        head_branch=self.branch, head_repository=same_repo)
        self.step = dict(name='Admit standalone verification', conclusion='success')
        self.job = dict(name='route', conclusion='success', run_id=16, run_attempt=2, steps=[self.step])

    def api(self, endpoint):
        if '/workflows/remake.yml/runs?' in endpoint:
            self.assertIn('branch=ci%2Ftest%2Broute', endpoint)
            return {'workflow_runs': [self.row]}
        if endpoint.endswith('/attempts/2/jobs?per_page=100'):
            return {'jobs': [self.job]}
        self.assertEqual(endpoint, 'repos/kai987/game/pulls/5')
        return self.pr

    def test_targets_only_admitted_live_manual_attempt(self):
        pr = deepcopy(self.pr)
        def attempts():
            return dispatch_route.covered_attempts(self.repository, pr, self.api)
        self.assertEqual(attempts(), ['16-2'])
        for target, changes in (
                (self.row, {'event': 'pull_request'}), (self.row, {'event': 'schedule'}),
                (self.row, {'path': '.github/workflows/pages.yml'}), (self.row, {'head_branch': 'other'}),
                (self.row, {'head_sha': 'b' * 40}), (self.row, {'status': 'completed'}),
                (self.row, {'head_repository': {'full_name': 'fork/game'}}),
                (self.job, {'conclusion': None}), (self.job, {'run_attempt': 1}),
                (self.step, {'conclusion': 'skipped'}), (self.pr, {'state': 'closed'}),
                (self.pr['head'], {'sha': 'c' * 40}), (self.pr['base'], {'ref': 'other'})):
            with self.subTest(changes=changes), patch.dict(target, changes):
                self.assertEqual(attempts(), [])

    def test_manual_clicks_link_to_pr_before_any_check_registers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            gh = path / 'gh'
            gh.write_text('#!/bin/sh\ncat "$CI_PULL_FIXTURE"\n')
            gh.chmod(0o755)
            output, summary, fixture = (path / name for name in ('outputs', 'summary', 'pulls.json'))
            other = deepcopy(self.pr)
            other['head']['repo']['full_name'] = 'fork/game'
            fixture.write_text(json.dumps([other, self.pr]))
            env = {**os.environ, 'GITHUB_REPOSITORY': self.repository, 'GITHUB_REF_NAME': self.branch,
                   'GITHUB_SERVER_URL': 'https://github.com', 'GITHUB_OUTPUT': str(output),
                   'GITHUB_STEP_SUMMARY': str(summary), 'CI_PULL_FIXTURE': str(fixture),
                   'PATH': str(path) + os.pathsep + os.environ['PATH']}
            command = [sys.executable, '-B', str(ROOT / 'tools/ci/dispatch_route.py'), 'route']
            for _ in range(3):
                subprocess.run(command, check=True, env=env)
            self.assertEqual(output.read_text().count('standalone=false'), 3)
            self.assertEqual(summary.read_text().count('https://github.com/kai987/game/pull/5/checks'), 3)
            self.assertEqual(summary.read_text().count('ci-full'), 3)
            fixture.write_text(json.dumps([other]))
            subprocess.run(command, check=True, env=env)
            self.assertEqual(output.read_text().count('standalone=true'), 1)
            fixture.write_text('invalid API response')
            before = output.read_bytes()
            self.assertNotEqual(subprocess.run(command, env=env, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
