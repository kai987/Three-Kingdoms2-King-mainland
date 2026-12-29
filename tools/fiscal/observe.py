"""Re-use the frozen full-campaign runner and its record format."""
import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path('tools/tax-long').resolve()))
import run

SPEC=json.loads(Path('docs/verification/fiscal/plan.json').read_text())
KEYS=Path(SPEC['catalogs']).read_text().splitlines()
ROOT=Path('build/fiscal')
assert run.PLAN==json.loads(Path(SPEC['input']).read_text())
assert len(KEYS)==len(set(KEYS))==run.PLAN['scenarios']


def one(arm,seed,key):
    assert key in KEYS and seed in SPEC['seeds']
    path=Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json')
    run.OUT=(ROOT if arm=='baseline' else ROOT/'current')/arm/str(seed)
    run.PLAN['options']['seed']=seed
    run.PLAN['turns']=SPEC['turns']
    if arm!='baseline':
        run.PLAN['options']['fiscal_balance']=1
        if arm in ('budget','books'):
            from remake import fiscal
            fiscal.FEATURES=1 if arm=='budget' else 2
            run.PLAN['turns']=SPEC['isolation']['turns']
        else:
            assert arm=='candidate'
        import audit
        finish=audit.install(run,run.OUT/'audit'/(key+'.json'),arm,seed,key)
    print('start',arm,seed,key,flush=True)
    result=run.run(SPEC['stage'],path)
    if arm!='baseline':
        finish()
    return result


if __name__=='__main__':
    if sys.argv[1]=='one':
        arm,seed,key=sys.argv[2],int(sys.argv[3]),sys.argv[4]
        # A shared queue permits idle workers to take an unstarted case
        # from another shard of this run. Atomic claim before engine setup.
        queue=ROOT/'queue'/arm
        ticket=queue/f'{seed}-{key}'
        if queue.is_dir():
            try:
                ticket.touch(exist_ok=False)
            except FileExistsError:
                print('already assigned',arm,seed,key,flush=True)
                sys.exit(0)
        result=one(arm,seed,key)
        if queue.is_dir():
            ticket.write_text('error' if result else 'done')
        sys.exit(result)
    arm=sys.argv[1]
    seeds=SPEC['seeds'][1:] if arm=='baseline' else SPEC['seeds']
    if arm in ('budget','books'):
        seeds=[SPEC['isolation']['seed']]
    tasks=[(seed,key) for key in KEYS for seed in seeds
           if (arm not in ('budget','books') or key in SPEC['isolation']['keys'])
           and (not sys.argv[3:] or f'{seed}/{key}' in sys.argv[3:])]
    assert tasks
    with concurrent.futures.ThreadPoolExecutor(int(sys.argv[2])) as workers:
        failed=list(workers.map(lambda t:subprocess.call(
            [sys.executable,__file__,'one',arm,str(t[0]),t[1]]),tasks))
    sys.exit(int(any(failed)))
