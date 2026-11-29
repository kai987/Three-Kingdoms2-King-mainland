"""Check required runner and gate failures using isolated copies."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

P = ArgumentParser(description=__doc__)
P.add_argument('developer', type=Path)
P.add_argument('plan', type=Path)
P.add_argument('output', type=Path)
ARGS = P.parse_args()
root = ARGS.developer.resolve()
sys.path.insert(0, str(root/'tools/ci'))
from gate import verify_jobs

plan = json.loads(ARGS.plan.read_bytes())
runner = 'run_v3055_evidence_tests.py'
quote_test = 'test_v3056_quotes.py'
source = root/'tools/economy-balance'


def alter(path, old, new):
    text = path.read_text()
    assert text.count(old)==1, old
    path.write_text(text.replace(old,new))


def mutate(copy, case):
    file = copy/quote_test
    if case=='missing_fixture':
        (copy/'fixtures/v3056/B2-quotes.jsonl.gz').unlink()
    elif case=='import_error':
        file.write_text('import absent_v3056_expected_error\n'+file.read_text())
    elif case=='missing_registered_test':
        alter(file, 'def test_incomplete_attempt_cannot_be_used_as_success(', 'def renamed_test(')
    elif case=='assertion_failure':
        alter(file, '(70,68,152))', '(70,68,153))')
    elif case=='abnormal_exit':
        file.write_text('raise SystemExit(17)\n'+file.read_text())
    elif case=='skip':
        alter(file, '    def test_incomplete_attempt_cannot_be_used_as_success(',
              '    @unittest.skip("deliberate coverage loss")\n    def test_incomplete_attempt_cannot_be_used_as_success(')


needs = {name:{'result':'success'} for name in ('scope','native-rules','source-and-browser',
         'campaign-rules','campaign-soak','web-build','browser-ui','resupply-ui')}
needs.update({name:{'result':'skipped'} for name in ('docs-check','scoped-tests')})
assert verify_jobs(plan,needs)['source-and-browser']
results, cases = {}, ('control','missing_fixture','import_error','missing_registered_test','assertion_failure',
                      'abnormal_exit','skip')
with TemporaryDirectory() as temporary:
    for case in cases:
        copy = Path(temporary)/case
        shutil.copytree(source,copy,ignore=shutil.ignore_patterns('__pycache__'))
        mutate(copy,case)
        run = subprocess.run([sys.executable,'-B',str(copy/runner)], text=True, stdout=subprocess.PIPE,
             stderr=subprocess.STDOUT, env=dict(os.environ,TK2_OBSERVER_RUNTIME_ROOT=str(root)))
        expected = {'control':0,'abnormal_exit':17}.get(case,1)
        assert run.returncode==expected, (case,run.returncode,run.stdout)
        excerpt = run.stdout.replace(str(copy),'<isolated-copy>').replace(str(root),'<developer>')
        results[case] = dict(exit_code=run.returncode, excerpt=excerpt.splitlines()[-14:])

for status in ('failure','cancelled','skipped','missing'):
    reports = dict(needs)
    if status=='missing':
        del reports['source-and-browser']
    else:
        reports['source-and-browser'] = {'result':status}
    try:
        verify_jobs(plan,reports)
    except ValueError as failure:
        results['gate_'+status] = str(failure)
    else:
        raise AssertionError(f'Gate accepted {status}')

gate = root/'tools/ci/gate.py'
ARGS.output.write_text(json.dumps(dict(head=plan['head'], gate_sha256=sha256(gate.read_bytes()).hexdigest(),
    single_required_offline_runner=True, cases=results),ensure_ascii=False,indent=2)+'\n')
