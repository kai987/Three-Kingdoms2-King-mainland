"""Build the pre-matrix receipt using committed command and raw accounting comparisons."""
import json
from pathlib import Path
import sys

sys.path[:0]=['tools/economy-balance','source']
from common import to_json
from v305_verify import check, read_json, read_save, sha
from v3051_validation import plan
from v3051_verify import collect


def verify(root, reference, archive, stable):
    source=read_json(root/'preflight/plan.json')['source']['source']
    paired={}
    def compare(phase, other, labels):
        count=0
        for label in labels:
            left=read_json(root/phase/label/'command-hashes.json')
            right=read_json(other/label/'command-hashes.json')
            check(left==right,('committed trace changed',phase,label))
            count+=len(left)
        return count

    cases=[row['id'] for row in read_json(root/'preflight/plan.json')['cases']]
    paired['preflight_observer_on_off']=compare('preflight',root/'preflight-unobserved',cases)
    paired['stable_off']=compare('preflight',stable,['B0-208-10-2026-211'])
    cases=[row['id'] for row in read_json(root/'entry/plan.json')['cases']]
    paired['entry_observer_on_off']=compare('entry',root/'entry-unobserved',cases)
    cases=['new-tail-convoy','new-tail-march']
    for variant in ('python','unobserved','continuous'):
        paired['tail_'+variant]=compare('new-tail-rust',root/f'new-tail-{variant}',cases)
    paired['305_exact_vs_compat']=compare('old-tail-compat',root/'old-tail-exact',['old-tail-convoy','old-tail-march'])
    out=root/'summaries'
    for phase in ('entry','new-tail-rust','new-tail-python','old-tail-exact','old-tail-compat','preflight','history'):
        rows=read_json(root/phase/'completed.json')
        output=out/phase
        if phase!='old-tail-exact':
            check(all(row['source']['source']==source for row in rows),phase)
        collect(root/phase,rows,output)
    tails=read_json(out/'new-tail-rust/escort-reuse.json')
    check({(row['officer'],row['departure']) for row in tails}=={(580,8),(291,6)},tails)
    entries=read_json(out/'entry/same-state-branches.json')
    for spec in plan()['entries']:
        focused=[row for row in entries if (row['scenario'],row['ai'])==(spec['scenario'],spec['ai'])]
        check(len(focused)==2 and focused[0]['before']['state_sha256']==focused[1]['before']['state_sha256']
              and focused[0]['before']['rng']==focused[1]['before']['rng'],focused)
    fixed=read_json(out/'fixed/fixed-coverage.json')
    check(all(row['targets']==89 and row['slots']==23 for row in fixed.values()),fixed)
    baseline=[]
    for scenario,seed,strategy in plan()['natural']['cases']:
        ident=f'B0-{scenario}-{seed}-{strategy}'
        path=reference/'raw/matrix'/ident
        row=read_json(path/'identity.json')
        current_state,_,catalog=read_save(path/'opening.save.json.gz')
        check(all(sha(path/key)==value for key,value in row['sha256'].items()),ident)
        check(row['completed_turns']==72 and current_state['seed']==seed and
              current_state['extension']['ai_logistics_strategy_version']==strategy,ident)
        baseline.append(dict(id=ident,source=row['source']['source'],seed=seed,initial_rng=current_state['rng'],
            starting_catalog=catalog,files=row['sha256'],manifest_sha256=sha(path/'identity.json'),
            initialization=row['initial_versions'],mode='reused',turns=row['completed_turns']))
    report=dict(source=source,pairwise_commands=paired,fixed=fixed,original_V305_B0=baseline,
        local='pass',fixed_phase='pass',native_and_python='pass',claim='Consecutive off replay against actual stable commands')
    to_json(root/'matrix-gate.json',report)
    print(json.dumps({key:value for key,value in report.items() if key!='original_V305_B0'},ensure_ascii=False))


if __name__=='__main__':
    verify(*map(Path,sys.argv[1:]))
