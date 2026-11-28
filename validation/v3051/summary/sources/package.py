"""Package frozen V3051 raw records, exact GitHub evidence, and standalone tools."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from shutil import copy2, copytree
import json
import subprocess
from zipfile import ZIP_STORED, ZipFile

from v305_verify import check, read_json, sha


def write(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def files(path):
    return sorted(p for p in path.rglob('*') if p.is_file() and '__pycache__' not in p.parts)


def bundle(root, raw, title, members):
    package=root/'bundles'/f'v3051-{title}.zip'
    package.parent.mkdir(parents=True,exist_ok=True)
    manifest={}
    with ZipFile(package,'w',compression=ZIP_STORED) as archive:
        for file in sorted(members):
            key='raw/'+file.relative_to(raw).as_posix()
            check(key not in manifest,key)
            archive.write(file,key)
            manifest[key]=dict(bytes=file.stat().st_size,sha256=sha(file))
    check(package.stat().st_size<90*1024*1024,package)
    with ZipFile(package) as archive:
        check(archive.testzip() is None and set(archive.namelist())==set(manifest),package)
    result=dict(path=package.relative_to(root).as_posix(),bytes=package.stat().st_size,
                sha256=sha(package),members=manifest)
    write(package.with_suffix('.manifest.json'),result)
    return dict(path=result['path'],bytes=result['bytes'],sha256=result['sha256'],files=len(manifest))


def checksums(root):
    sums=root/'SHA256SUMS.txt'
    sums.write_text(''.join(f'{sha(file)}  {file.relative_to(root).as_posix()}\n' for file in files(root) if file!=sums),
                    encoding='utf-8')


def packs(raw,target):
    packages=[]
    groups={
        'fixed-and-history':('fixed','history'),
        'local-branches':('entry','entry-unobserved'),
        'escort-lifecycle':('new-tail-rust','new-tail-python','new-tail-continuous','new-tail-unobserved',
                            'old-tail-exact','old-tail-compat'),
        'preflight':('preflight','preflight-unobserved'),
        'performance':('performance-original','performance-extra'),
    }
    for mode in ('B1','B2'):
        groups[f'matrix-{mode}']=tuple(f'matrix/{job.name}' for job in sorted((raw/'matrix').glob(f'{mode}-*')))
    for name,phases in groups.items():
        package=target/'bundles'/f'v3051-{name}.manifest.json'
        if package.exists():
            data=read_json(package)
            check(sha(target/data['path'])==data['sha256'],package)
            packages.append(dict(path=data['path'],bytes=data['bytes'],sha256=data['sha256'],files=len(data['members'])))
            continue
        members=[path for phase in phases for path in files(raw/phase)]
        if name.startswith('matrix-'):
            members.extend([raw/'matrix/plan.json',raw/'matrix/completed.json'])
        packages.append(bundle(target,raw,name,members))
    return packages


def build(engine, work, legacy, target):
    raw=work/'evidence'
    reminders=work/'technical'
    summary=target/'summary'
    data=summary/'data'
    checks=summary/'checks'
    sources=summary/'sources'
    pictures=summary/'evidence'
    for path in (data,checks,sources,pictures):
        path.mkdir(parents=True,exist_ok=True)
    copytree(raw/'summaries',data,dirs_exist_ok=True)
    for dirname in ('transport-safety-v305','transport-safety-v3051'):
        name='v305-protocol.json' if dirname.endswith('v305') else 'protocol.json'
        copy2(engine/'docs'/dirname/'protocol.json',checks/name)
    copy2(raw/'matrix-gate.json',checks)
    copy2(raw/'summaries/matrix-opening-equivalence.json',checks)
    copy2(work/'original-baseline-check.json',checks)
    for phase in ('matrix','entry','fixed','history','new-tail-rust','new-tail-python','old-tail-exact','old-tail-compat',
                  'new-tail-continuous','new-tail-unobserved','entry-unobserved','preflight','preflight-unobserved'):
        for name in ('plan','completed'):
            copy2(raw/phase/f'{name}.json',checks/f'{phase}-{name}.json')
    for name in ('v305_verify','v3051_verify','v305_fixed','v305_observe','v3051_validation','v305_performance','v3051_performance'):
        copy2(engine/'tools/economy-balance'/f'{name}.py',sources)
    for name in ('reconcile.py','package.py','gate.py','validate-bundles.py','endpoints.py','performance-report.py'):
        copy2(work/name,sources/name)
    copy2(legacy/'build/v305/history-windows.py',sources)

    ci=read_json(reminders/'github-ci.json')
    head=subprocess.check_output(['git','-C',str(engine),'rev-parse','HEAD'],text=True).strip()
    plan=read_json(reminders/'github-test-plan.json')
    evidence=read_json(raw/'matrix-gate.json')
    measured=evidence['source']
    verify_only=ci['event']=='workflow_dispatch' and plan['full'] is True and plan['publish'] is False
    check(ci['headSha']==head and ci['conclusion']=='success' and ci['status']=='completed' and verify_only,ci)
    copy2(reminders/'github-ci.json',checks)
    copy2(reminders/'github-test-plan.json',checks)
    copy2(reminders/'github-gate-browser-count.json',checks)
    copy2(reminders/'github-superseded.json',checks)
    copy2(reminders/'archive-recompute.json',checks)
    candidate=reminders/'verified-candidate/verified-candidate.json'
    asset=read_json(reminders/'github-verified-artifact.json')
    record=read_json(candidate)
    check(record['commit']==head and record['artifact_id']==asset['id']
          and asset['digest']=='sha256:'+record['archive_sha256'] and not asset['expired'],record)
    copy2(candidate,checks)
    copy2(reminders/'github-verified-artifact.json',checks)
    copy2(work/'case-endpoint-details.json',data)
    changed=subprocess.check_output(['git','-C',str(engine),'diff','--name-only',measured,head],text=True).splitlines()
    check(set(changed)<= {'game/app.js','tests/browser_ui.spec.mjs'},changed)
    roots={}
    for identity in (measured,head):
        roots[identity]={folder:subprocess.check_output(['git','-C',str(engine),'rev-parse',f'{identity}:{folder}'],text=True).strip()
                         for folder in ('source','crates','game/data','tools/economy-balance','game/locales')}
    check(roots[measured]==roots[head],roots)
    write(checks/'version-lineage.json',dict(numerical_and_fixed=measured,final_browser_and_CI=head,changed=changed,
           unchanged_trees=roots,reason='Render the safe localized dialog markup and assert its displayed title',
           previous_exact_V305='3bc16154e2b1ca8a5a55b38f145ff08b86c915b2',
           reference_archive='06f3636cc5bf8b0ced984fb7885896f008850c7e',
           stable='5061e80e7bb1fdca584ac459101f9243a184dada',
           first_submission='f80c0678e659846ab7c735a8c2f9b103d9fe70cd'))
    logs=checks/'local-logs'
    logs.mkdir(exist_ok=True)
    for name in ('build-web','build-final','browser','browser-final','node','python-rust-development',
                 'pyodide-final','wasm','rust-wasm-build','fixed','history','entry','entry-unobserved',
                 'gates','matrix','matrix-reconcile','performance-original','performance-extra'):
        log=reminders/f'{name}.log'
        if log.exists():
            (logs/log.name).write_bytes(log.read_bytes().rstrip(b'\r\n')+b'\n')
    for path in sorted((engine/'build/browser-results').glob('*road-relief*')):
        tag='touch' if path.name.endswith('touch-chromium') else 'desktop'
        for image in path.glob('road-relief-*.png'):
            copy2(image,pictures/f'{tag}-{image.name}')
    for image in reminders.glob('replaced/*-title-before.png'):
        copy2(image,pictures/image.name)

    packages=packs(raw,target)

    base_perf=read_json(raw/'performance-original/performance-status.json')
    copy2(raw/'performance-original/performance-summary.csv',data)
    copy2(raw/'performance-extra/performance-extra.csv',data)
    copy2(raw/'performance-original/plan.json',checks/'performance-original-plan.json')
    copy2(raw/'performance-extra/plan.json',checks/'performance-extra-plan.json')
    perf=read_json(reminders/'performance-conclusion.json')
    copy2(reminders/'performance-conclusion.json',checks)
    remote=Counter(job['conclusion'] for job in ci['jobs'])
    stage=dict(
        G0={'status':'pass','protocol_commit':'f80c0678e659846ab7c735a8c2f9b103d9fe70cd'},
        G1={'status':'pass','exact_sha':head,'ci':ci['url'],'jobs':remote,'publish':False},
        G2={'status':'pass','fixed':evidence['fixed'],'held_out_missing_inputs':
              ['126','1685','1706','1723','1902','2095','3634-concurrency-only'],
              'history_cases':9,'same_state_branches':6,'escort_lifecycle':2,'paired_command_counts':evidence['pairwise_commands']},
        G3={'execution':'pass','independent_recompute':'pass','observations':15,'turn_coverage':1080,
            'new_candidate_runs':10,'new_candidate_turns':720,'reused_B0_runs':5,'reused_B0_turns':360,
            'safety_decision':'targeted_improvement','road_natural_increment':'not_established',
            'economic_admission':'fail','performance':perf},
        G4='not_run',G5='not_run',default_mode='off')
    write(checks/'stage-status.json',stage)
    write(checks/'simulation-manifest.json',dict(stage=stage,archives=packages,frozen=read_json(checks/'protocol.json'),
        source=evidence,legacy_archive='06f3636cc5bf8b0ced984fb7885896f008850c7e',
        runtime_titles_changed=changed,original_performance=base_perf,run=ci['url']))
    checksums(target)
    print(json.dumps(dict(bundles=len(packages),files=sum(row['files'] for row in packages),
                          bytes=sum(row['bytes'] for row in packages),exact=head),ensure_ascii=False))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for name in ('engine','work','legacy','target'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args()
    if args.prepare:
        copytree(args.work/'evidence/summaries',args.target/'summary/data',dirs_exist_ok=True)
        out=args.target/'summary/checks'
        out.mkdir(parents=True,exist_ok=True)
        copy2(args.engine/'docs/transport-safety-v305/protocol.json',out/'v305-protocol.json')
        print(json.dumps(packs(args.work/'evidence',args.target),ensure_ascii=False,indent=2))
    else:
        build(args.engine,args.work,args.legacy,args.target)
