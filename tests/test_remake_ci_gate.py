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
with patch.object(sys, 'path', [str(ROOT / 'tools/ci'), *sys.path]):
    spec.loader.exec_module(gate)
    import manual_reuse
    import verify_study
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

    def test_wudu_evidence_cannot_be_skipped_or_publish(self):
        value = dict(plan('docs'), mode='offline-evidence', study='wudu', docs_only=False)
        self.assertEqual([k for k, required in gate.required_jobs(value).items() if required],
                         ['offline-evidence'])
        for study in (None, 'not-registered'):
            with self.assertRaises(ValueError):
                gate.validate_plan(dict(value, study=study))
        needs = outcomes(value)
        gate.verify_jobs(value, needs)
        for result in ('skipped', 'cancelled', 'failure'):
            needs['offline-evidence'] = {'result': result}
            with self.assertRaises(ValueError):
                gate.verify_jobs(value, needs)
        with self.assertRaises(ValueError):
            gate.validate_plan(dict(value, publish=True))

    def test_tampered_study_input_stops_before_recomputation(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory)
            (archive / 'SHA256SUMS').write_text(hashlib.sha256(b'original').hexdigest() + '  observation\n')
            (archive / 'observation').write_bytes(b'changed')
            with self.assertRaises(subprocess.CalledProcessError):
                verify_study.verify(gate.STUDIES['chibi'], archive, archive)

    def test_required_failure_cancel_skip_and_missing_result_all_fail(self):
        for name in ('browser-ui', 'wasm-parity', 'resupply-ui'):
            value = plan('full') if name == 'resupply-ui' else plan()
            for result in ('failure', 'cancelled', 'skipped', None):
                needs = outcomes(value)
                needs[name]['result'] = result
                with self.subTest(name=name, result=result), self.assertRaises(ValueError):
                    gate.verify_jobs(value, needs)
        value = plan()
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
        self.assertIn('            /tools/ci/\n', replay)  # gate.py and its local imports
        smoke = 'node tests/browser_engine_smoke.mjs build/web'
        self.assertIn("if: needs.scope.outputs.reuse == 'true'\n        run: " + smoke, build)
        self.assertIn('verify-shards.mjs "$BROWSER_PROJECT" "$BROWSER_SHARD"', browser)
        self.assertIn('mktemp -d "$RUNNER_TEMP/fixture-pyc.', browser)
        self.assertIn('export PYTHONPYCACHEPREFIX', browser)
        self.assertLess(browser.index('compileall -q --invalidation-mode checked-hash source/remake'),
                        browser.index('run-shard.mjs "$BROWSER_PROJECT" "$BROWSER_SHARD"'))
        self.assertIn('run-shard.mjs "$BROWSER_PROJECT" "$BROWSER_SHARD"', browser)
        supply = workflow.split('  resupply-ui:\n', 1)[1].split('  gate:\n', 1)[0]
        self.assertIn('needs: [scope, wasm-parity]', supply)
        self.assertIn("always() && !cancelled() && needs.scope.result == 'success' &&", supply)
        self.assertIn("needs.scope.outputs.resupply == 'true' && needs.scope.outputs.reuse != 'true'", supply)
        self.assertNotIn('needs.wasm-parity.result', supply)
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

    def test_candidate_upload_uses_storage_and_preserves_exact_artifact_verification(self):
        workflow = (ROOT / '.github/workflows/web-checks.yml').read_text()
        job = workflow.split('  web-build:\n', 1)[1].split('  wasm-parity:\n', 1)[0]
        upload = job.split('        id: candidate\n', 1)[1]
        self.assertIn('          compression-level: 0\n', upload)
        self.assertIn('          path: build/web\n', upload)
        self.assertIn('          include-hidden-files: true\n', upload)
        self.assertIn('          if-no-files-found: error\n', upload)
        self.assertIn('steps.candidate.outputs.artifact-digest', job)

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

    def test_full_gate_confirms_same_artifact_without_redownloading_it(self):
        request = plan('full', publish=False)
        inputs = dict(self.context, **self.inputs, attempt=1)
        checked = verified_web.make_record(self.source, **inputs)
        needs = outcomes(request)
        needs['wasm-parity']['outputs'] = {'checked_candidate': json.dumps(checked)}
        metadata = dict(id=22, name='candidate-web-' + HEAD, workflow_run={'id': 12},
                        digest='sha256:' + checked['archive_sha256'], expired=False)
        calls = []

        def confirm(record=checked, jobs=needs, artifact=metadata, scope=request, attempt=1):
            states = deepcopy(jobs)
            states['wasm-parity']['outputs'] = {} if record is None else {'checked_candidate': json.dumps(record)}
            (self.root / 'needs.json').write_text(json.dumps(states))
            (self.root / 'test-plan.json').write_text(json.dumps(scope))
            def api(endpoint):
                calls.append(endpoint)
                return artifact
            return verified_web.confirm_parity(self.root, 'test/repo', api=api, **dict(inputs, attempt=attempt))

        with patch.object(verified_web, 'verify_artifact', side_effect=AssertionError('Unexpected download')):
            self.assertEqual(confirm(), checked)
        self.assertEqual(calls, ['repos/test/repo/actions/artifacts/22'])
        for mismatch in (None, {}, dict(checked, run_id=13), dict(checked, attempt=2),
                         dict(checked, commit='c' * 40), dict(checked, artifact_id=23),
                         dict(checked, archive_sha256='e' * 64), dict(checked, content_sha256='d' * 64)):
            with self.subTest(mismatch=mismatch), self.assertRaises(ValueError):
                confirm(record=mismatch)
        for job in ('wasm-parity', 'browser-ui', 'web-build', 'campaign-soak'):
            for result in ('failure', 'skipped', 'cancelled'):
                with self.subTest(job=job, result=result), self.assertRaises(ValueError):
                    confirm(jobs={**needs, job: dict(result=result)})
        with self.assertRaises(ValueError):
            confirm(attempt=2)
        for scope in (plan('full'), plan(publish=False),
                      dict(request, manual_reuse=dict(run_id=10, attempt=1, head=HEAD, tree='b' * 40))):
            with self.subTest(mode=scope['mode']), self.assertRaises(ValueError):
                confirm(scope=scope)
        self.assertEqual(len(calls), 1, 'Invalid upstream evidence must fail before the API request')
        for change in ({'id': 23}, {'expired': True}, {'digest': 'sha256:' + '0' * 64},
                       {'name': 'other'}, {'workflow_run': {'id': 13}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                confirm(artifact=dict(metadata, **change))

    def test_gate_checks_bytes_before_and_after_smoke_and_uses_direct_download_for_reuse(self):
        workflow = (ROOT / '.github/workflows/web-checks.yml').read_text()
        scope = workflow.split('      parity_check: >-', 1)[1].split('    steps:', 1)[0]
        for name, value in [('full', 'true'), ('publish', 'false'), ('reuse', 'false'), ('independent', 'false')]:
            self.assertIn(f".outputs.{name} == '{value}'", scope)
        parity = workflow.split('  wasm-parity:\n', 1)[1].split('  browser-ui:\n', 1)[0]
        final = workflow.split('  gate:\n', 1)[1].split('  sample-ui:\n', 1)[0]
        self.assertIn('checked_candidate: ${{ steps.recheck.outputs.checked_candidate }}', parity)
        self.assertLess(parity.index('node tests/browser_engine_smoke.mjs'), parity.index('verified_web.py record'))
        for stage in (parity, final):
            self.assertIn("needs.scope.outputs.parity_check == 'true' && github.run_attempt == '1'", stage)
            self.assertIn('CANDIDATE_ARCHIVE_SHA: ${{ needs.web-build.outputs.archive_sha256 }}', stage)
        self.assertIn("if: needs.scope.outputs.web == 'true' && env.FROM_PARITY != 'true'", final)
        self.assertIn('source_args=(--root build/web)', final)
        self.assertIn('source_args=(--parity-dir build/ci)', final)
        self.assertLess(final.index('aggregate-timings.mjs'), final.index('verified_web.py record'))
        self.assertLess(final.index('verified_web.py record'), final.index('Upload the verified candidate record'))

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

    def test_pr_receipt_links_reused_manual_run_to_feature_and_tree(self):
        reuse = dict(run_id=16, attempt=1, head=self.candidate['feature'], tree=self.tree)
        pr_plan = dict(self.release, head=self.tested, publish=False, manual_reuse=reuse)
        proof = pr_reuse.receipt(self.root, pr_plan, 'kai987/game', 3, self.candidate['feature'], 30, 2)
        self.assertEqual(proof['plan']['manual_reuse'], reuse)
        pr_reuse.verify(self.root, self.release, self.candidate, proof, api=lambda _: self.commit)
        needs = outcomes(pr_plan)
        for job in gate.JOBS:
            if job != 'web-build':
                needs[job]['result'] = 'skipped'
        gate.verify_jobs(pr_plan, needs)
        needs['web-build']['result'] = 'skipped'
        with self.assertRaisesRegex(ValueError, 'web-build'):
            gate.verify_jobs(pr_plan, needs)
        with patch.dict(reuse, tree='e' * 40), self.assertRaisesRegex(ValueError, 'standalone source tree'):
            pr_reuse.verify(self.root, self.release, self.candidate, proof, api=lambda _: self.commit)

    def test_completed_manual_run_must_match_full_plan_workflow_and_reviewed_tree(self):
        repo = 'kai987/game'
        branch = 'codex/fix'
        tested = self.git('commit-tree', self.tree, '-p', self.base, '-p', self.head, '-m', 'merge')
        event = {'pull_request': {'head': dict(sha=self.head, ref=branch, repo={'full_name': repo}),
                                  'base': dict(sha=self.base, ref='main', repo={'full_name': repo})}}
        pr_plan = dict(self.release, head=tested, publish=False)
        checked = dict(pr_plan, head=self.head)
        current = dict(event='pull_request', path=pr_reuse.WORKFLOW, workflow_id=9, head_sha=self.head,
                       head_repository={'full_name': repo}, created_at='2026-12-04T02:00:00Z')
        run = dict(current, id=16, event='workflow_dispatch', status='completed', conclusion='success',
                   head_branch=branch, run_attempt=1, updated_at='2026-12-04T01:59:00Z',
                   referenced_workflows=[dict(path=f'{repo}/.github/workflows/web-checks.yml@{self.head}',
                                              sha=self.head, ref=f'refs/heads/{branch}')])
        steps = [dict(name=name, conclusion='success') for name in sorted(manual_reuse.GATE_STEPS)]
        gate_job = dict(name='verify / gate', run_id=16, run_attempt=1, status='completed',
                        conclusion='success', head_sha=self.head, steps=steps)
        artifact = dict(id=19, expired=False, name=f'test-plan-{self.head}', size_in_bytes=200)

        def api(endpoint):
            if endpoint.endswith('/runs/20'):
                return current
            if '/workflows/remake.yml/runs?' in endpoint:
                return {'workflow_runs': [run]}
            if '/attempts/1/jobs?' in endpoint:
                return {'jobs': [gate_job]}
            if '/runs/16/artifacts?' in endpoint:
                return {'artifacts': [artifact]}
            self.fail(f'Unexpected API endpoint: {endpoint}')

        def lookup():
            return manual_reuse.find(self.root, repo, pr_plan, event, 20, api=api,
                                     load_plan=lambda _repo, artifact_id: checked)
        self.assertEqual(lookup(), dict(run_id=16, attempt=1, head=self.head, tree=self.tree))
        for target, change in (
                (current, {'event': 'push'}), (run, {'workflow_id': 10}),
                (run, {'status': 'in_progress'}), (run, {'conclusion': 'failure'}),
                (run, {'run_attempt': 2}), (run, {'referenced_workflows': []}),
                (run, {'updated_at': '2026-12-04T02:01:00Z'}), (run, {'head_branch': 'other'}),
                (gate_job, {'steps': steps[:-1]}), (artifact, {'expired': True}),
                (checked, {'publish': True}), (checked, {'removed_scenario_ids': ['removed']}),
                (pr_plan, {'head': self.tested}), (event['pull_request']['head'], {'repo': {'full_name': 'fork/game'}})):
            with self.subTest(change=change), patch.dict(target, change):
                self.assertIsNone(lookup())
        with patch.object(manual_reuse, 'tree', side_effect=[self.tree, '0' * 40]):
            self.assertIsNone(lookup())
        with patch.object(manual_reuse, 'git', side_effect=[f'{self.base} {self.head}'.encode(), b'.github/workflows/remake.yml']):
            self.assertIsNone(lookup())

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
        self.assertEqual(set(proof['plan']), set(pr_reuse.RECEIPT_PLAN_KEYS) - {'manual_reuse'})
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


if __name__ == '__main__':
    unittest.main()
