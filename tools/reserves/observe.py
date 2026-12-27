"""Independent observer process per treatment and scenario, full validation enabled."""
import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys

sys.path[:0] = ['tools/tax-long','tools/fiscal']
import run
import audit

DOC = Path('docs/verification/reserves')
SPEC = json.loads((DOC/'plan.json').read_text())
OLD = json.loads(Path(SPEC['inputs']).read_text())
KEYS = Path(OLD['catalogs']).read_text().splitlines()
assert len(KEYS)==len(set(KEYS))==30 and run.PLAN['turns']==OLD['turns']==180
OUT = Path('build/reserves/raw')


def one(arm, name):
    from remake import fiscal
    seed, key = name.split('/')
    assert key in KEYS and int(seed) in OLD['seeds']
    run.OUT = OUT/arm/seed
    fiscal.RESERVE_PHASE = SPEC['arms'].index(arm)+1
    run.PLAN['options'].update(seed=int(seed),fiscal_balance=2)
    path = Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json')
    finish = audit.install(run,run.OUT/'audit'/(key+'.json'),arm,int(seed),key)
    print('start',arm,name,flush=True)
    result = run.run(OLD['stage'],path)
    finish()
    print('end',arm,name,result,flush=True)
    return result


if __name__=='__main__':
    arm = sys.argv[1]
    if sys.argv[2]=='one':
        sys.exit(one(arm,sys.argv[3]))
    jobs = ([f'{seed}/{k}' for k in KEYS for seed in OLD['seeds']] if arm=='final' else SPEC['isolation'])
    if arm=='final':
        jobs.sort(key=lambda j: j not in SPEC['diagnosis'])
    if sys.argv[3:]:
        assert set(sys.argv[3:])<=set(jobs)
        jobs = sys.argv[3:]
    assert len(jobs)==len(set(jobs))
    with concurrent.futures.ThreadPoolExecutor(int(sys.argv[2])) as pool:
        codes=list(pool.map(lambda j:subprocess.call([sys.executable,__file__,arm,'one',j]),jobs))
    sys.exit(int(any(codes)))
