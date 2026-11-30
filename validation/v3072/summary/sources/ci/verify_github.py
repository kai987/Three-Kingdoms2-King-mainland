"""Audit the successful, nonpublishing V3.0.7.2 tools CI and its artifacts."""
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


def rule_counts(run, job_logs, scope):
    details={}
    result=defaultdict(Counter)
    all_ids=defaultdict(set)
    for job in run['jobs']:
        info=re.search(r'campaign-rules \((python|rust), (\d+)\)',job['name'])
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
    assert len(details)==len(scope['matrix']['campaign-rules']) and set(result)=={'python','rust'}
    assert all_ids['python']==all_ids['rust']
    experiment=sorted(i for i in all_ids['python'] if i.startswith(
        ('test_remake_node_wait.',)))
    assert experiment and all('node_wait' not in s for r in details.values() for s in r['skip_details'])
    required=scope['feature_on_test_ids']
    assert required and all(i in experiment for i in required)
    execution={}
    for backend in ('python','rust'):
        markers=[]
        for job in run['jobs']:
            if f'campaign-rules ({backend}, ' in job['name']:
                text=(job_logs/f"{job['databaseId']}.log").read_text()
                markers.extend(json.loads(line.split('V307_MECHANISM ',1)[1])
                               for line in text.splitlines() if 'V307_MECHANISM ' in line)
        assert len(markers)==1 and markers[0]['actual_courier']==1 and markers[0]['actual_nonzero_return']==3
        assert markers[0]['actual_zero_receipt']==2 and markers[0]['same_batch_rollback']==1
        execution[backend]=markers[0]
    return dict(by_backend=result,by_job=details,mechanism_execution=execution,feature_on_rule_tests=experiment, required_feature_tests=required,
                per_backend_coverage={lane:dict(passed=required,failed=[],skipped=[],missing=[])
                                      for lane in sorted(result)})


def main():
    args=ArgumentParser()
    args.add_argument('ci',type=Path)
    args.add_argument('out',type=Path)
    args.add_argument('--head',required=True)
    args.add_argument('--run',required=True,type=int)
    args.add_argument('--attempt',required=True,type=int)
    args.add_argument('--expected-offline',required=True,type=Path)
    a=args.parse_args()
    ci,out=a.ci,a.out
    head,run_id,attempt=a.head,a.run,a.attempt
    run=read(ci/'github-run.json')
    scope=read(ci/'expected-scope.json')
    assert scope['head']==head
    plan=read(ci/'test-plan/test-plan.json')
    verified=read(ci/'verified/verified-candidate.json')
    artifacts=read(ci/'github-artifacts.json')['artifacts']
    assert run['headSha']==plan['head']==verified['commit']==head and run['databaseId']==verified['run_id']==run_id
    assert run['conclusion']=='success' and run['status']=='completed' and run['attempt']==verified['attempt']==attempt
    assert plan['full'] and not plan['publish'] and run['event']=='workflow_dispatch'
    required_steps=('Actual WASM campaign and CPU replay parity','Rust rules and reproducible native/WASM build',
        'Browser scripts and interaction checks','Offline journey identity and transport decision evidence',
        'Require every execution and exact Python/Rust state, save and RNG parity',
        'Verify complete timing coverage and report measured shard costs',
        'Verify the original candidate after every required check passed')
    steps={s['name']:s['conclusion'] for job in run['jobs'] for s in job['steps'] if s['name'] in required_steps}
    assert set(steps)==set(required_steps) and all(c=='success' for c in steps.values()),steps
    checked=next(a for a in artifacts if a['name']=='candidate-web-'+head)
    assert checked['id']==verified['artifact_id'] and checked['digest']=='sha256:'+verified['archive_sha256']
    assert checked['workflow_run']['head_sha']==head and checked['workflow_run']['id']==run_id
    count=Counter(j['conclusion'] for j in run['jobs'])
    selected=set(scope['required_jobs']).union(*map(set,scope['matrix'].values()))
    observed={r['name']:r['conclusion'] for r in run['jobs']}
    assert all(observed.get(job)=='success' for job in selected),(selected-observed.keys(),observed)
    skipped={job for job,value in observed.items() if value=='skipped'}
    assert {v.split(' (')[0] for v in skipped}==set(scope['policy_skip_families']) and set(count)=={'success','skipped'}, skipped
    assert set(observed)==selected|skipped
    build_job=next(j for j in run['jobs'] if j['name']=='verify / web-build')
    producer_log=ci/'jobs'/f"{build_job['databaseId']}.log"
    producer_text=producer_log.read_text()
    produced = [json.loads(line[line.index('{"output": '):]) for line in producer_text.splitlines()
                if '{"output": ' in line and '"content_sha256":' in line]
    assert len(produced)==1 and produced[0]['commit']==head
    assert produced[0]['content_sha256']==verified['content_sha256']
    assert f"Artifact ID {checked['id']}" in producer_text
    assert f"SHA256 digest of uploaded artifact zip is {verified['archive_sha256']}" in producer_text
    gate_job=next(j for j in run['jobs'] if j['name']=='verify / gate')
    gate_log=ci/'jobs'/f"{gate_job['databaseId']}.log"
    assert f"Verified candidate {checked['id']}, content SHA-256 {verified['content_sha256']}" in gate_log.read_text()
    build_checks={}
    for job in run['jobs']:
        if job['name'] not in scope['matrix']['browser-ui']:
            continue
        use=next(step for step in job['steps'] if step['name']=='Require the exact immutable candidate')
        assert use['conclusion']=='success'
        logfile=ci/'jobs'/f"{job['databaseId']}.log"
        rawlog=logfile.read_text()
        assert verified['content_sha256'] in rawlog, (job['name'],'build content receipt missing')
        assert f"artifact-ids: {checked['id']}" in rawlog, job['name']
        assert f"SHA256 digest of downloaded artifact is {verified['archive_sha256']}" in rawlog, job['name']
        build_checks[job['name']]=dict(job=job['databaseId'],step=use,artifact_id=checked['id'],
            content_sha256=verified['content_sha256'],archive_sha256=verified['archive_sha256'],
            job_log_sha256=sha256(logfile.read_bytes()).hexdigest())
    raw=[read(p) for p in (ci/'browser-summary').rglob('*-shard-*.json')]
    assert len(raw)==len(scope['matrix']['browser-ui'])
    browser=defaultdict(dict)
    for shard in sorted(raw,key=lambda s:(s['project'],s['shard'])):
        assert shard['status']=='passed' and shard['commit']==head
        for case in shard['cases']:
            assert case['attempts'] and case['attempts'][-1]['status']=='passed',case
            assert case['id'] not in browser[shard['project']],case
            browser[shard['project']][case['id']]=dict(case,shard=shard['shard'])
    assert set(browser)=={'desktop-chromium','touch-chromium'}
    for project, items in browser.items():
        assert {key:case['title'] for key,case in items.items()} == scope['browser_cases'],project
    sharded = {(row['project'],row['shard']) for row in raw}
    expected_shards = {(project,int(shard)) for project,shard in (
        name.removeprefix('verify / browser-ui (').removesuffix(')').split(', ')
        for name in scope['matrix']['browser-ui'])}
    assert sharded == expected_shards
    target={}
    for project,items in browser.items():
        row=next(case for case in items.values() if case['title']=='road relief is opt-in and settles a real aid delivery and return')
        target[project]=row
    probes=sorted((ci/'soak').rglob('*.json'))
    assert len(probes)==len(scope['matrix']['campaign-soak-replay'])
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
            backends=leg.get('backends',report['backends'])
            executions.append(dict(leg=leg['name'],backends=backends,completed=stats['completed_turns'],
                calendar_days=10*stats['completed_turns'],end_turn_commands=stats['commands'].get('end_turn',0),
                committed_game_commands=sum(stats['commands'].values()),loads=len(stats['checkpoints']),
                commands=stats['commands'],final_save_sha256=stats['final_save_sha256'],command_sha256=stats['command_sha256']))
            if row['case']=='middle':
                assert row['requested_turns']==144
                middle.setdefault(row['seed'],set()).add((stats['final_save_sha256'],stats['command_sha256']))
        resources[file.stem]=dict(group=row['case'],seed=row['seed'],backend=row['backend'],
            requested=row['requested_turns'],executions=executions,file_sha256=sha256(file.read_bytes()).hexdigest())
    middle_seeds = {int(name.split(', ')[1]) for name in scope['matrix']['campaign-soak-replay'] if '(middle,' in name}
    assert set(middle)==middle_seeds and all(len(fingerprints)==1 for fingerprints in middle.values())
    merged=read(next((ci/'soak-parity').rglob('merged.json')))
    assert (merged['head'],merged['run_id'],merged['run_attempt'])==(head,run_id,attempt)
    assert all(r['parity'] for r in merged['cases'])
    save(out/'github-soak-merged.json',merged)
    all_legs=[leg for probe in resources.values() for leg in probe['executions']]
    totals={field:sum(len(leg['backends'])*leg[field] for leg in all_legs)
            for field in ('completed','calendar_days','end_turn_commands','committed_game_commands','loads')}
    totals['physical_backend_legs']=sum(len(leg['backends']) for leg in all_legs)
    totals['execution_jobs']=len(probes)
    coverage=defaultdict(set)
    registry={}
    shards=defaultdict(set)
    for f in (ci/'campaign-timings').rglob('campaign-timings.json'):
        row=read(f)
        lane=row['backend']
        assert row['passed'] and len(row['files'])==row['file_count']
        assert not (coverage[lane]&set(row['files']))
        coverage[lane].update(row['files'])
        shards[lane].add(row['shard'])
        registry[lane]=row['all_file_count']
    assert coverage['python']==coverage['rust'] and all(len(coverage[k])==registry[k] and
        set(scope['python_registered_paths'])=={'tests/'+f.removeprefix('tests/') for f in coverage[k]}
        for k in ('python','rust'))
    for backend in ('python','rust'):
        assert shards[backend]=={int(name.split(', ')[1][:-1]) for name in scope['matrix']['campaign-rules']
                                 if f'({backend}, ' in name}

    offline_step='Offline journey identity and transport decision evidence'
    focused=[]
    for line in (ci/'collected-job-excerpts.log').read_text().splitlines():
        if offline_step in line:
            focused.append(line.rstrip())
    observed=sorted(re.findall(r'\((test_v\d+_[\w.]+)\) \.\.\. ok', '\n'.join(focused)))
    expected=read(a.expected_offline)
    assert observed==expected and len(observed)==len(set(observed)), (expected,observed)
    assert sum(bool(re.search(rf'Ran {len(expected)} tests in ',line)) for line in focused)==1,focused
    transparency = [json.loads(line.split('V3071_TRANSPARENCY ', 1)[1]) for line in focused
                    if line.count('V3071_TRANSPARENCY ') == 1]
    assert len(transparency) == 1 and transparency[0]['runners'] == 3 and transparency[0]['committed'] == 2
    assert transparency[0]['rolled_back'] == transparency[0]['failed'] == 1
    (out/'github-offline-step.log').write_text('\n'.join(focused)+'\n',encoding='utf-8')
    native=[]
    runtime={}
    lines=[]
    tests=Counter()
    for line in (ci/'collected-job-excerpts.log').open(encoding='utf-8'):
        match=re.search(r'campaign-rules \((python|rust), (\d+)\).*?Ran (\d+) tests?',line)
        if match:
            tests[match.group(1),match.group(2)]+=int(match.group(3))
        if 'verify / native-rules' in line:
            if '{"cross_host": true' in line:
                runtime['wasm_cross_host_build'] = json.loads(line[line.index('{"cross_host": true'):])
                lines.append(line.rstrip())
            if '{"native":' in line:
                runtime['native_build'] = json.loads(line[line.index('{"native":'):])
                lines.append(line.rstrip())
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
    assert set(tests)=={(backend,str(shard)) for backend,nums in shards.items() for shard in nums},tests
    assert native and runtime.get('wasm_vectors',0)>0 and runtime['pyodide']['ok'], (native,runtime)
    clean_wasm = scope['committed_wasm']
    cross_host = runtime['wasm_cross_host_build']
    assert cross_host['committed_sha256'] == clean_wasm['sha256']
    assert runtime['native_build']['sha256'] == cross_host['rebuilt_sha256']
    runtime['wasm_vector_input'] = dict(path='game/wasm/march_core.wasm', **clean_wasm,
                                        rebuilt_vector_run=False, reproducing_command='node tests/march_wasm_parity.cjs')
    node_files=(ci/'node-test-files.txt').read_text().splitlines()
    assert node_files==scope['node_test_paths']
    browser_step=next(step for j in run['jobs'] if j['name']=='verify / source-and-browser'
                      for step in j['steps'] if step['name']=='Browser scripts and interaction checks')
    assert browser_step['conclusion']=='success'
    resupply=[]
    resupply_total=None
    for line in (ci/'resupply.log').read_text().splitlines():
        result=re.search(r'([✓-])\s+\d+ \[(desktop|touch)-resupply\] › (.*)',line)
        if result:
            resupply.append(dict(project=result[2],status='passed' if result[1]=='✓' else 'skipped',
                                 identity=result[3]))
        if ' passed (' in line:
            resupply_total=int(re.search(r'\b(\d+) passed \(',line)[1])
    assert resupply_total==sum(r['status']=='passed' for r in resupply) and resupply_total>0,resupply
    proof=dict(resupply=resupply,rule_execution=rule_counts(run,ci/'jobs',scope),offline_evidence_step=dict(status='passed',tests=observed,
                   new_tests=[name for name in observed if name.startswith('test_v3072_attribution.')],
                   inherited_v3071_transparency=transparency[0]),
        native_tests_passed=sum(native),actual_build_runtime=runtime,node_test_scripts=len(node_files),
        browser_earlier_failed_attempts=sum(at['status']!='passed' for group in browser.values()
             for case in group.values() for at in case['attempts']),run=run_id,attempt=attempt,url=run['url'],head=head,job_counts=dict(count),
        policy_skips={'docs-check':'full non-documentation check','scoped-tests':'full matrix replaces scoped tests'},
        full=True,publish=False,required_runtime_steps=steps,browser_total=sum(map(len,browser.values())),
        browser_distinct=len(browser['desktop-chromium']),browser_shards=len(raw),
        viewports=scope['browser_dimensions'],soak_actual_execution_totals=totals,
        required_job_statuses=dict(passed=sorted(selected),skipped=sorted(skipped),failed=[],cancelled=[],missing=[]),
        browser_registry_sha256=scope['browser_registry_sha256'], browser_discovery_execution_exact=True,
        specific_road_flow=target,soak_144_dual_backend_reconciled=True,middle_seeds=sorted(middle),
        python_rust_test_counts=dict(Counter({lane:sum(v for (k,_),v in tests.items() if k==lane) for lane in ('python','rust')})),
        unit_test_counts_by_shard={','.join(pair):n for pair,n in sorted(tests.items())},
        build_artifact=dict(verified=verified,remote=checked,browser_consumer_checks=build_checks,
            producer=dict(job=build_job['databaseId'],output=produced[0],
                          job_log_sha256=sha256(producer_log.read_bytes()).hexdigest()),
            gate=dict(job=gate_job['databaseId'],job_log_sha256=sha256(gate_log.read_bytes()).hexdigest())),
        python_rust_registry_files=registry, count_exact_by_backend=sum(tests.values()),
        browser_cases={k:len(v) for k,v in browser.items()})
    save(out/'github-acceptance.json',proof)
    save(out/'github-soak-index.json',resources)
    save(out/'github-browser-case-sets.json',dict(browser))
    (out/'github-runtime-excerpts.log').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    for name,data in (('github-ci',run),('verified-candidate',verified),('github-test-plan',plan)):
        save(out/f'{name}.json',data)
    save(out/'github-expected-scope.json',scope)
    print(json.dumps({k:proof[k] for k in ('job_counts','browser_total','browser_shards','middle_seeds',
          'python_rust_test_counts','offline_evidence_step','native_tests_passed','node_test_scripts','browser_earlier_failed_attempts')},indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
