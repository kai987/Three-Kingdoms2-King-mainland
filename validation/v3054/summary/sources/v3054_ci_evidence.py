"""Audit the successful, nonpublishing V3054 offline-tool CI and its artifacts."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

head='cec0fe6416e9b6dd6925071e5c8f4c6e61a2e71e'
run_id=46251529206


def read(path):
    return json.loads(path.read_bytes())


def save(path,t):
    path.write_text(json.dumps(t,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def rule_counts(run, job_logs):
    details={}
    result=defaultdict(Counter)
    for job in run['jobs']:
        info=re.search(r'campaign-rules \((python|rust), (\d)\)',job['name'])
        if not info:
            continue
        lane,shard=info.groups()
        file=job_logs/f"{job['databaseId']}.log"
        raw=file.read_text()
        reported=re.findall(r'Ran (\d+) tests? in [\d.]+s',raw)
        assert len(reported)==1,(job['name'],reported)
        skipped=re.findall(r"(test_[^\n]+? \.\.\. skipped [^\n]+)",raw)
        summary=re.findall(r'(?m)\bOK(?: \(skipped=(\d+)\))?\s*$',raw)
        assert len(summary)==1 and int(summary[0] or 0)==len(skipped),(job['name'],summary,skipped)
        total=int(reported[0])
        values=dict(reported=total,executed=total-len(skipped),passed=total-len(skipped),failed=0,skipped=len(skipped))
        result[lane].update(values)
        details[lane+','+shard]=dict(job=job['databaseId'],log_sha256=sha256(file.read_bytes()).hexdigest(),
                                    skip_details=skipped,**values)
    assert len(details)==12 and len(result)==2
    return dict(by_backend=result,by_job=details)


def main():
    args=ArgumentParser()
    args.add_argument('ci',type=Path)
    args.add_argument('out',type=Path)
    a=args.parse_args()
    ci,out=a.ci,a.out
    run=read(ci/'github-run.json')
    plan=read(ci/'test-plan/test-plan.json')
    verified=read(ci/'verified/verified-candidate.json')
    artifacts=read(ci/'github-artifacts.json')['artifacts']
    assert run['headSha']==plan['head']==verified['commit']==head and run['databaseId']==verified['run_id']==run_id
    assert run['conclusion']=='success' and run['status']=='completed' and run['attempt']==verified['attempt']==1
    assert plan['full'] and not plan['publish'] and run['event']=='workflow_dispatch'
    required_steps=('Actual WASM campaign and CPU replay parity','Rust rules and reproducible native/WASM build',
        'Browser scripts and interaction checks','Require every execution and exact Python/Rust state, save and RNG parity')
    steps={s['name']:s['conclusion'] for job in run['jobs'] for s in job['steps'] if s['name'] in required_steps}
    assert set(steps)==set(required_steps) and all(c=='success' for c in steps.values()),steps
    checked=next(a for a in artifacts if a['name']=='candidate-web-'+head)
    assert checked['id']==verified['artifact_id'] and checked['digest']=='sha256:'+verified['archive_sha256']
    assert checked['workflow_run']['head_sha']==head and checked['workflow_run']['id']==run_id
    count=Counter(j['conclusion'] for j in run['jobs'])
    assert all(job['conclusion']=='success' for job in run['jobs']
               if job['name'] in ('verify / gate','verify / campaign-soak','verify / resupply-ui'))
    assert len([j for j in run['jobs'] if 'campaign-rules' in j['name'] and j['conclusion']=='success'])==12
    assert len([j for j in run['jobs'] if 'browser-ui' in j['name'] and j['conclusion']=='success'])==6
    skipped={j['name'] for j in run['jobs'] if j['conclusion']=='skipped'}
    assert skipped=={'verify / docs-check','verify / scoped-tests'} and set(count)=={'success','skipped'},skipped
    raw=[read(p) for p in (ci/'browser-summary').rglob('*-shard-*.json')]
    assert len(raw)==6
    browser=defaultdict(dict)
    for shard in sorted(raw,key=lambda s:(s['project'],s['shard'])):
        assert shard['status']=='passed' and shard['commit']==head
        for case in shard['cases']:
            assert all(at['status']=='passed' for at in case['attempts']),case
            assert case['id'] not in browser[shard['project']],case
            browser[shard['project']][case['id']]=dict(case,shard=shard['shard'])
    assert set(browser)=={'desktop-chromium','touch-chromium'}
    assert set(browser['desktop-chromium'])==set(browser['touch-chromium'])
    target={}
    for project,items in browser.items():
        row=next(case for case in items.values() if case['title']=='road relief is opt-in and settles a real aid delivery and return')
        target[project]=row
    probes=sorted((ci/'soak').rglob('*.json'))
    assert len(probes)==8
    resources={}
    middle={}
    for file in probes:
        row=read(file)
        assert row['head']==head and row['run_id']==run_id and row['run_attempt']==1 and row['failure'] is None,file
        report=row['report']
        results=report['legs'] if 'legs' in report else [dict(name=row['case'],result=report['result'])]
        executions=[]
        for leg in results:
            stats=leg['result']
            assert stats['requested_turns']==row['requested_turns'] and 0<stats['completed_turns']<=stats['requested_turns'],file
            if leg['name']!='huangjin_succession':
                assert stats['completed_turns']==stats['requested_turns'],file
            else:
                assert leg['parity'] and stats['succession'],file
            executions.append(dict(leg=leg['name'],completed=stats['completed_turns'],
                final_save_sha256=stats['final_save_sha256'],command_sha256=stats['command_sha256']))
            if row['case']=='middle':
                assert row['requested_turns']==144
                middle.setdefault(row['seed'],set()).add((stats['final_save_sha256'],stats['command_sha256']))
        resources[file.stem]=dict(group=row['case'],seed=row['seed'],backend=row['backend'],
            requested=row['requested_turns'],executions=executions,file_sha256=sha256(file.read_bytes()).hexdigest())
    assert set(middle)=={3,2026} and all(len(fingerprints)==1 for fingerprints in middle.values())
    coverage=defaultdict(set)
    registry={}
    shards=defaultdict(set)
    for f in (ci/'campaign-timings').rglob('campaign-timings.json'):
        row=read(f)
        lane=row['backend']
        assert row['passed'] and row['shards']==6 and len(row['files'])==row['file_count']
        assert not (coverage[lane]&set(row['files']))
        coverage[lane].update(row['files'])
        shards[lane].add(row['shard'])
        registry[lane]=row['all_file_count']
    assert coverage['python']==coverage['rust'] and all(shards[k]==set(range(1,7)) and
        len(coverage[k])==registry[k] for k in ('python','rust'))
    lines=[]
    tests=Counter()
    for line in (ci/'full-run.log').open(encoding='utf-8'):
        match=re.search(r'campaign-rules \((python|rust), (\d)\).*?Ran (\d+) tests?',line)
        if match:
            tests[match.group(1),match.group(2)]+=int(match.group(3))
        if (('Pyodide' in line and ('pass' in line.lower() or 'parity' in line.lower()))
                or 'Verified candidate' in line or 'WASM parity' in line or 'PASSED' in line):
            lines.append(line.rstrip())
    assert set(tests)=={(backend,str(shard)) for backend in ('python','rust') for shard in range(1,7)},tests
    proof=dict(rule_execution=rule_counts(run,ci/'jobs'),run=run_id,attempt=1,url=run['url'],head=head,job_counts=dict(count),
        policy_skips={'docs-check':'full non-documentation check','scoped-tests':'full matrix replaces scoped tests'},
        full=True,publish=False,required_runtime_steps=steps,browser_total=sum(map(len,browser.values())),
        browser_distinct=len(browser['desktop-chromium']),browser_shards=len(raw),
        viewports={'desktop-chromium':'1280×800 zh-Hant','touch-chromium':'390×844 ja Chromium'},
        specific_road_flow=target,soak_144_dual_backend_reconciled=True,middle_seeds=sorted(middle),
        python_rust_test_counts=dict(Counter({lane:sum(v for (k,_),v in tests.items() if k==lane) for lane in ('python','rust')})),
        unit_test_counts_by_shard={','.join(pair):n for pair,n in sorted(tests.items())},
        build_artifact=dict(verified=verified,remote=checked),
        python_rust_registry_files=registry, count_exact_by_backend=sum(tests.values()),
        browser_cases={k:len(v) for k,v in browser.items()})
    save(out/'github-acceptance.json',proof)
    save(out/'github-soak-index.json',resources)
    save(out/'github-browser-case-sets.json',dict(browser))
    (out/'github-runtime-excerpts.log').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    for name,data in (('github-ci',run),('verified-candidate',verified),('github-test-plan',plan)):
        save(out/f'{name}.json',data)
    print(json.dumps({k:proof[k] for k in ('job_counts','browser_total','browser_shards','middle_seeds',
          'python_rust_test_counts','specific_road_flow')},indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
