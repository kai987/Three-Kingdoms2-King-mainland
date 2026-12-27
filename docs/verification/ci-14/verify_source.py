"""Check invariants shared by both source revisions using only Git objects."""
from collections import Counter
import ast, json, re, subprocess
from pathlib import Path
root=Path(__file__).resolve().parent
def get(sha, path):
    return subprocess.check_output(['git','show',sha+':'+path])
def tests(sha,path):
    tree=ast.parse(get(sha,path))
    return Counter((c.name, f.name) for c in tree.body if isinstance(c,ast.ClassDef)
                   for f in c.body if isinstance(f,ast.FunctionDef) and f.name.startswith('test_'))
def check(base,candidate):
    paths=set(subprocess.check_output(['git','diff','--name-only',base,candidate],text=True).splitlines())
    assert paths == {'.github/workflows/web-checks.yml','docs/testing.md',
        'tests/browser_soldier_ui.spec.mjs','tests/browser_ui.spec.mjs','tests/browser_readiness.mjs',
        'tests/test_remake_ci_gate.py','tests/test_remake_ci_shards.py',
        'tools/browser-tests/full-case-durations.json','tools/ci/run_campaign_tests.py'},paths
    for mod in ['tests/test_remake_ci_gate.py','tests/test_remake_ci_shards.py']:
        assert not tests(base,mod)-tests(candidate,mod)
    for f in ('tests/browser_soldier_ui.spec.mjs','tests/browser_ui.spec.mjs'):
        before,after=[get(rev,f).decode() for rev in (base,candidate)]
        for pattern in [r'^test\(.+',r'\.(?:click|press|fill|selectOption|check|setInputFiles|screenshot|setViewportSize)\([^\n;]*?\)',r'test\.setTimeout\([^)]+\)']:
            assert re.findall(pattern,before,re.M)==re.findall(pattern,after,re.M), (f,pattern)
    old,new=[get(rev,'.github/workflows/web-checks.yml').decode() for rev in (base,candidate)]
    block=re.compile(r'          # Each fixture and save verifier.*?          fi\n',re.S)
    early = """  resupply-ui:
    needs: scope
    if: needs.scope.outputs.resupply == 'true' && needs.scope.outputs.reuse != 'true'"""
    delayed = """  resupply-ui:
    # Leave a runner for the last browser shard during the initial fan-out.
    # A skipped or failed replay must not suppress an independently required test.
    needs: [scope, wasm-parity]
    if: >-
      always() && !cancelled() && needs.scope.result == 'success' &&
      needs.scope.outputs.resupply == 'true' && needs.scope.outputs.reuse != 'true'"""
    assert new.count(delayed)==1
    assert block.sub('',new.replace(delayed,early))==old
    print('Unchanged jobs, concurrency limits, action commands, timeouts, case registry, replay and release gates. Resupply waits for parity. Python method inventory retained.')
if __name__=='__main__':
    import sys
    check(*sys.argv[1:])
