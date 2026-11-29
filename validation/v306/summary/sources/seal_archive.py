"""Seal the public evidence directory after all selected technical checks."""
import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
import subprocess


def sha(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def put(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('developer',type=Path)
    args=p.parse_args()
    root=args.root
    cs=root/'summary/checks'
    source=root/'summary/sources'
    data=read(root/'summary/data/independent-results.json')
    definition=read(cs/'frozen-protocol.json')
    performance=read(cs/'production-performance.json')
    gh=read(cs/'github-acceptance.json')
    gh_bundle=read(cs/'github-inputs.manifest.json')
    assert gh_bundle['sha256']==sha(cs/gh_bundle['archive']) and gh_bundle['github_run']==gh['run']
    compatibility=read(cs/'mixed-and-no-weather.json')
    negative=read(cs/'negative-cases.json')
    browser=read(cs/'browser-ui/browser-proof.json')
    git=lambda target:subprocess.check_output(['git','rev-parse',target],cwd=args.developer,text=True).strip()
    head=git('HEAD')
    inputs=data['runtime']
    expected={str(p.relative_to(root/'raw')) for p in (root/'raw').iterdir()
              if p.is_dir() and (p/'execution.json').is_file()}
    assert set(data['completed'])==expected and len(expected)==10
    assert data['local_pass'] and performance['passed'] and compatibility['status']=='passed'
    assert len(negative)>=4 and all(x['result']=='rejected' for x in negative)
    assert head==gh['head']==browser['build']['commit'] and gh['full'] and not gh['publish']
    assert browser['status']=='passed' and len(browser['profiles'])==2
    assert all(x['roundtripEqual'] and x['defaultUnchecked'] and x['mode']==306 for x in browser['profiles'])
    assert inputs and all(r['identity']['source']==git('HEAD:source') and r['identity']['game']==git('HEAD:game')
                          for r in inputs.values())
    formal={i['identity']['commit'] for i in inputs.values()}
    assert len(formal)==1
    exact_ci=read(cs/'verified-candidate.json')
    assert exact_ci['commit']==head
    assert gh['rule_execution']['feature_on_rule_tests']
    assert data['natural_pass'] is False
    conditions=dict(implementation='passed',technical='passed',mechanism_correctness='passed',
        local_effect='passed',paired_natural_trial='failed',natural_execution='complete',
        prototype_admission='rejected',default_enabled=False,full_economy_admission='not_evaluated_in_this_round',
        source_branch='codex/army-ration-budget-v306',source_head=head,
        archive_branch='codex/army-ration-budget-v306-validation-archives',publish=False,
        local_complete=4,natural_complete=6,natural_turns=432,observer_purity_turns=432,
        ci=dict(run=gh['run'],attempt=gh['attempt'],verified_commit=exact_ci['commit'],url=gh['url'],jobs=gh['job_counts']),
        negative_cases=len(negative),production_cost='passed',preexisting_p2_status='historical_closure_reused',
        technical_false_starts=[
            {'case':'pre-freeze',
             'issue':'test fixtures uncovered an extension allowlist entry and weather-stage opt-in detection',
             'resolution':'fixed implementation before candidate freeze'},
            {'case':'initial daily probe','issue':'actual daily ration frames not captured under the Recorder wrapper',
             'resolution':'observer-only repair and trusted-start replays','source':'raw/attempts/initial-ration-probe'},
            {'case':'initial separate city replay','issue':'standalone source import path','resolution':'explicit developer path'},
            {'case':'supplemental mixed-route fixture','issue':'requested further fixture turns entered an unrelated battle',
             'resolution':'asserted the real transfer and bounded next normal commands'},
            {'case':'GitHub 46283836226','issue':'superseded early candidate','resolution':'follow-up verification'},
            {'case':'GitHub 46284022442','issue':'generated ruler audit Japanese digest stale',
             'resolution':'regenerated derived audit JSON after locale change and ran complete CI on final SHA'}],
        not_run=['other candidate variants','45-arm historical matrix','five-year expansion',
                 'twenty-year expansion','2047/2048 long-term holdouts','production deployment'])
    put(cs/'stage-status.json',conditions)
    execution={
        'baseline':definition['baseline'],'baseline_trees':definition['baseline_trees'],
        'original_refs':definition['reference'],'origin_main_at_start':definition['origin_main'],
        'merge_base':definition['merge_base'],'development_frozen':definition['evidence_tool_repair']['prior_commit'],
        'actual_experiment':next(iter(formal)),'developer_final':head,'ci_head':exact_ci['commit'],
        'source_tree':git('HEAD:source'),'game_tree':git('HEAD:game'),
        'frozen_protocol_sha256':sha(cs/'frozen-protocol.json'),
        'derivation_scripts':{p.name:sha(p) for p in sorted(source.iterdir()) if p.suffix in ('.py','.mjs')},
        'canonical_raw_cases':{name:dict(identity=inputs[name]['identity'],
            files=read(root/'raw'/name/'execution.json')['files'],
            execution_sha256=sha(root/'raw'/name/'execution.json'),
            city_purity_sha256=sha(root/'raw'/name/'city-purity.json') if name.startswith('N') else None)
            for name in sorted(expected)},
        'observed_evidence':dict(meal_rows=sum(x['meals'] for x in inputs.values()),
            resource_postings=sum(x['postings'] for x in inputs.values()),
            raw_command_windows=432+2*((46-42)+(54-51)),
            committed_prefix_reconstructions=2*(42+51)),
    }
    put(cs/'execution-manifest.json',execution)
    sums=root/'SHA256SUMS.txt'
    index=cs/'file-index.json'
    files=[p for p in sorted(root.rglob('*')) if p.is_file() and p not in (sums,index)]
    assert all(not p.name.startswith('.') and '__pycache__' not in p.parts for p in files)
    entries={str(p.relative_to(root)):dict(bytes=p.stat().st_size,sha256=sha(p)) for p in files}
    put(index,dict(schema='tk2-v306-public-files-v1',files=entries,totals={
        'indexed_files':len(entries),'indexed_bytes':sum(e['bytes'] for e in entries.values()),
        'by_top_directory':dict(Counter(Path(name).parts[0] for name in entries)),
        'self_and_checksum_file_excluded':True}))
    files=sorted([*files,index])
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in files),encoding='utf-8')
    print(f'Sealed {len(files)} archive files for {head}')


if __name__=='__main__':
    main()
