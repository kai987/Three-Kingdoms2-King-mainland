"""Audit the successful, nonpublishing V306 evidence CI and its artifacts."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re



def read(path):
    return json.loads(path.read_bytes())


def save(path,t):
    path.write_text(json.dumps(t,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def rule_counts(run, job_logs):
    details={}
    result=defaultdict(Counter)
    all_ids=defaultdict(set)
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
        identities=re.findall(r'\((test_remake_[\w.]+)\)(?=\s|$)',raw)
        assert len(identities)==total and len(set(identities))==total,(job['name'],total,len(identities))
        assert not all_ids[lane].intersection(identities),(lane,shard,'duplicated tests')
        all_ids[lane].update(identities)
        values=dict(reported=total,executed=total-len(skipped),passed=total-len(skipped),failed=0,skipped=len(skipped))
        result[lane].update(values)
        details[lane+','+shard]=dict(job=job['databaseId'],log_sha256=sha256(file.read_bytes()).hexdigest(),
                                    skip_details=skipped,ids=sorted(identities),**values)
    assert len(details)==12 and len(result)==2
    assert all_ids['python']==all_ids['rust']
    experiment=sorted(i for i in all_ids['python'] if i.startswith('test_remake_army_ration_budget.'))
    assert experiment and all('army_ration_budget' not in s for r in details.values() for s in r['skip_details'])
    return dict(by_backend=result,by_job=details,feature_on_rule_tests=experiment)


def main():
    args=ArgumentParser()
    args.add_argument('ci',type=Path)
    args.add_argument('out',type=Path)
    args.add_argument('--head',required=True)
    args.add_argument('--run',required=True,type=int)
    args.add_argument('--attempt',required=True,type=int)
    a=args.parse_args()
    ci,out=a.ci,a.out
    head,run_id,attempt=a.head,a.run,a.attempt
    run=read(ci/'github-run.json')
    plan=read(ci/'test-plan/test-plan.json')
    verified=read(ci/'verified/verified-candidate.json')
    artifacts=read(ci/'github-artifacts.json')['artifacts']
    assert run['headSha']==plan['head']==verified['commit']==head and run['databaseId']==verified['run_id']==run_id
    assert run['conclusion']=='success' and run['status']=='completed' and run['attempt']==verified['attempt']==attempt
    assert plan['full'] and not plan['publish'] and run['event']=='workflow_dispatch'
    required_steps=('Actual WASM campaign and CPU replay parity','Rust rules and reproducible native/WASM build',
        'Browser scripts and interaction checks','Offline journey identity and transport decision evidence',
        'Require every execution and exact Python/Rust state, save and RNG parity')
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
            assert case['attempts'] and case['attempts'][-1]['status']=='passed',case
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
        assert row['head']==head and row['run_id']==run_id and row['run_attempt']==attempt and row['failure'] is None,file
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
    merged=read(next((ci/'soak-parity').rglob('merged.json')))
    assert (merged['head'],merged['run_id'],merged['run_attempt'])==(head,run_id,attempt)
    assert all(r['parity'] for r in merged['cases'])
    save(out/'github-soak-merged.json',merged)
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
    offline_step='Offline journey identity and transport decision evidence'
    focused=[]
    for line in (ci/'collected-job-excerpts.log').read_text().splitlines():
        if offline_step in line:
            focused.append(line.rstrip())
    observed=sorted(re.findall(r'\((test_v305[456]_[\w.]+)\) \.\.\. ok', '\n'.join(focused)))
    local=(out/'local-focused-tests.log').read_text()
    expected=sorted(re.findall(r'\((test_v305[456]_[\w.]+)\) \.\.\. ok', local))
    assert (observed==expected and len(observed)==len(set(observed))==len(expected) and {n.split('.')[0] for n in observed}==
        {'test_v3054_journeys','test_v3055_evidence','test_v3056_observation','test_v3056_quotes'}), (expected,observed)
    assert sum(bool(re.search(rf'Ran {len(expected)} tests in ',line)) for line in focused)==1,focused
    (out/'github-offline-step.log').write_text('\n'.join(focused)+'\n',encoding='utf-8')
    native=[]
    runtime={}
    lines=[]
    tests=Counter()
    for line in (ci/'collected-job-excerpts.log').open(encoding='utf-8'):
        match=re.search(r'campaign-rules \((python|rust), (\d)\).*?Ran (\d+) tests?',line)
        if match:
            tests[match.group(1),match.group(2)]+=int(match.group(3))
        if 'verify / native-rules' in line:
            counted=re.search(r'test result: ok\. (\d+) passed; (\d+) failed;',line)
            if counted:
                assert int(counted[2])==0,line
                native.append(int(counted[1]))
            wasm=re.search(r'Rust/WASM parity: (\d+)\s*Python reference vectors passed',line)
            if wasm:
                runtime['wasm_vectors']=int(wasm[1])
                lines.append(line.rstrip())
        if 'verify / web-build' in line and '{"ok":true,"pyodide":' in line:
            runtime['pyodide']=json.loads(line[line.index('{"ok":true,'):])
            lines.append(line.rstrip())
        if 'Verified candidate' in line:
            lines.append(line.rstrip())
    assert set(tests)=={(backend,str(shard)) for backend in ('python','rust') for shard in range(1,7)},tests
    assert native and runtime.get('wasm_vectors',0)>0 and runtime['pyodide']['ok'], (native,runtime)
    node_files=(ci/'node-test-files.txt').read_text().splitlines()
    assert len(node_files)==len(set(node_files)) and all(n.startswith('tests/test_remake_') for n in node_files)
    resupply=[]
    resupply_total=None
    for line in (ci/'resupply.log').read_text().splitlines():
        result=re.search(r'([✓-])\s+\d+ \[(desktop|touch)-resupply\] › (.*)',line)
        if result:
            resupply.append(dict(project=result[2],status='passed' if result[1]=='✓' else 'skipped',
                                 identity=result[3]))
        if ' passed (' in line:
            resupply_total=int(re.search(r'\b(\d+) passed \(',line)[1])
    assert resupply_total==sum(r['status']=='passed' for r in resupply) and len(resupply)==6,resupply
    proof=dict(resupply=resupply,rule_execution=rule_counts(run,ci/'jobs'),offline_evidence_step=dict(status='passed',tests=observed),
        native_tests_passed=sum(native),actual_build_runtime=runtime,node_test_scripts=len(node_files),
        browser_earlier_failed_attempts=sum(at['status']!='passed' for group in browser.values()
             for case in group.values() for at in case['attempts']),run=run_id,attempt=attempt,url=run['url'],head=head,job_counts=dict(count),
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
          'python_rust_test_counts','offline_evidence_step','native_tests_passed','node_test_scripts','browser_earlier_failed_attempts')},indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
