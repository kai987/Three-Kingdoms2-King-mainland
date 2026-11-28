"""Assemble and verify the V305 archive from sealed runs and technical receipts."""
from argparse import ArgumentParser
import csv
import hashlib
import json
from pathlib import Path
from shutil import copy2, copytree
from zipfile import ZIP_STORED, ZipFile

HARD_LIMIT=90*1024*1024


def read(path):
    return json.loads(path.read_bytes())


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()


def files(root):
    return sorted(path for path in root.rglob('*') if path.is_file() and '__pycache__' not in path.parts)


def csv_rows(path):
    with path.open(encoding='utf-8',newline='') as file:
        return list(csv.DictReader(file))


def bundle(output, raw, name, selection):
    package=output/'bundles'/(name+'.zip')
    package.parent.mkdir(parents=True,exist_ok=True)
    inventory={}
    with ZipFile(package,'w',compression=ZIP_STORED) as zipped:
        for item in sorted(selection):
            path='raw/'+item.relative_to(raw).as_posix()
            if path in inventory:
                raise ValueError(f'Duplicate bundle member {path}')
            inventory[path]=dict(bytes=item.stat().st_size,sha256=sha(item))
            zipped.write(item,path)
    if package.stat().st_size>=HARD_LIMIT:
        raise ValueError(f'Bundle exceeds the frozen bound: {name}')
    with ZipFile(package) as zipped:
        if zipped.testzip() is not None or set(zipped.namelist())!=inventory.keys():
            raise ValueError(f'Archive integrity error: {package}')
        for member,identity in inventory.items():
            with zipped.open(member) as stream:
                if hashlib.file_digest(stream,'sha256').hexdigest()!=identity['sha256']:
                    raise ValueError(f'Compressed member hash mismatch: {member}')
    evidence=dict(path=package.relative_to(output).as_posix(),bytes=package.stat().st_size,
                  sha256=sha(package),members=inventory)
    write(package.with_suffix('.manifest.json'),evidence)
    return dict(path=evidence['path'],bytes=evidence['bytes'],sha256=evidence['sha256'],files=len(inventory))


def main(engine,raw,output,remote):
    protocols=engine/'docs/transport-safety-v305'
    summary=output/'summary'
    checks=summary/'checks'
    for dir_ in ('docs','data','checks','sources','evidence'):
        (summary/dir_).mkdir(parents=True,exist_ok=True)
    copy2(protocols/'protocol.json',checks)
    copy2(protocols/'README.md',summary/'docs'/'rules.md')
    copy2(protocols/'protocol.json',summary/'docs')
    copy2(raw/'matrix-gate.json',checks)
    for phase in ('controlled','history','fixed','legacy-fixed','matrix','preflight','unobserved','stable'):
        for name in ('plan','completed'):
            copy2(raw/phase/(name+'.json'),checks/f'{phase}-{name}.json')
    for phase in ('controlled','history','fixed','legacy-fixed','matrix'):
        copytree(raw/'summaries'/phase,summary/'data'/phase,dirs_exist_ok=True)
    for file in files(raw/'diagnostics'):
        copy2(file,checks)
    for name in ('performance-summary.csv','performance-status.json','plan.json'):
        destination=summary/'data' if name.endswith('.csv') else checks
        copy2(raw/'performance'/name,destination/('performance-plan.json' if name=='plan.json' else name))
    copy2(remote,checks/'github-ci.json')
    technical=['python','rust-python','rust-crate','node','wasm','pyodide','build-web-ci-head','browser-ci-head','worker-profile']
    (checks/'local-logs').mkdir(exist_ok=True)
    for name in technical:
        copy2(raw/'technical'/(name+'.log'),checks/'local-logs')
    copy2(raw/'technical/browser-worker-perf.json',checks)
    for name in ('v305_verify','v305_fixed','v305_observe','v305_performance'):
        copy2(engine/'tools/economy-balance'/(name+'.py'),summary/'sources')
    for name in ('history-windows.py','gate-evidence.py','replay-legacy.py','worker-profile.cjs'):
        copy2(engine/'build/v305'/name,summary/'sources')
    for folder in sorted((engine/'build/browser-results').glob('*road-relief*')):
        suffix='touch' if folder.name.endswith('touch-chromium') else 'desktop'
        for path in folder.glob('road-relief-*.png'):
            copy2(path,summary/'evidence'/f'{suffix}-{path.name}')
    packages=[]
    for mode in ('B0','B1','B2'):
        selection=[raw/'matrix/plan.json',raw/'matrix/completed.json']
        for case in sorted((raw/'matrix').glob(mode+'-*')):
            selection.extend(files(case))
        packages.append(bundle(output,raw,'v305-matrix-'+mode,selection))
    groups={
        'preflight':('preflight','unobserved','stable','controlled-python'),
        'fixed':('fixed','controlled'),
        'historical':('history',),
        'legacy':('legacy-fixed',),
        'performance':('performance',),
    }
    for name,paths in groups.items():
        selection=[file for phase in paths for file in files(raw/phase)]
        packages.append(bundle(output,raw,'v305-'+name,selection))
    source=read(raw/'matrix/plan.json')['source']
    ci=read(remote)
    perf=read(raw/'performance/performance-status.json')
    sample=csv_rows(raw/'summaries/matrix/scenario-scores.csv')
    alerts=csv_rows(raw/'summaries/matrix/balance-alerts.csv')
    fixed=read(raw/'summaries/fixed/fixed-coverage.json')
    gates=read(raw/'matrix-gate.json')
    writes={k:0 for k in ('grain','gold','ownership')}
    for row in sample:
        amounts=json.loads(row['warehouse_rows'])
        for key in writes:
            writes[key]+=amounts.get(key,0)
    stage=dict(G0=dict(status='pass',independent_base='5061e80e7bb1fdca584ac459101f9243a184dada'),
        G1=dict(status='pass' if ci['conclusion']=='success' else 'not_passed',local='pass',github=ci['conclusion'],
                user_interface_profiles=['zh-Hant 1280x800 Chromium','ja 390x844 touch Chromium']),
        G2=dict(status='pass',coverage=fixed,history_replay_count=9,controlled_mechanisms=2,
                unavailable=['126','1685','1706','1723','1902','2095','3634-concurrency-only']),
        G3=dict(execution='pass',completed=len(sample),turns=sum(int(r['completed_turns']) for r in sample),
                independent_ledger='pass',city_postings=writes,raw_event_rows=sum(int(r['raw_sequences']) for r in sample),
                economic_admission='fail',balance_alert_rows=len(alerts),natural_rescue_orders=sum(int(r['road_orders']) for r in sample),
                safety_evacuations='documented case-level receipts; population and military harm worsened in matched arms',
                road_increment='not_established',performance=perf),
        G4='not_run',G5='not_run',default_mode='off')
    write(checks/'stage-status.json',stage)
    write(checks/'simulation-manifest.json',dict(stage_evidence=stage,engine=source,
        technical_engine=gates['verified_engine_source'],final_ci_head=ci['headSha'],ci_link=ci['url'],
        package_count=len(packages),archives=packages,source_map=dict(
            numerical_matrix=source['source'],fixed_and_mechanisms=gates['verified_engine_source']['source'],
            browser_worker=ci['headSha'],rule_bundle='source and frozen scenario inputs share identical content'),
        plans={phase:sha(raw/phase/'plan.json') for phase in ('controlled','history','fixed','legacy-fixed','matrix','preflight','performance')}))
    write(checks/'bundles.json',packages)


def checklists(output):
    all_files=[file for file in files(output) if file.name!='SHA256SUMS.txt']
    (output/'SHA256SUMS.txt').write_text(''.join(f'{sha(file)}  {file.relative_to(output).as_posix()}\n'
                                               for file in all_files),encoding='utf-8')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for name in ('source','raw','archive','ci'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--checksums',action='store_true')
    args=parser.parse_args()
    if args.checksums:
        checklists(args.archive)
    else:
        main(args.source,args.raw,args.archive,args.ci)
