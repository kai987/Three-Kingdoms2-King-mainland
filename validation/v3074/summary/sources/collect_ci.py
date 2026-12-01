"""Record the exact non-publishing verification from the public GitHub Actions API."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

REPO='kai987/Three-Kingdoms2-King-mainland'
BRANCH='codex/personnel-competition-v3074'
def api(url):
    return subprocess.check_output(['gh','api',f'repos/{REPO}/actions/{url}'])
def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def check(value,message):
    if not value: raise ValueError(message)
def collect(dest,run,sha,final=False):
    dest.mkdir(exist_ok=True,parents=True)
    workflow=json.loads(api(f'runs/{run}'))
    check((workflow['id'],workflow['head_sha'],workflow['head_branch'],workflow['event'])==
          (run,sha,BRANCH,'workflow_dispatch'),'wrong CI source')
    attempt=workflow['run_attempt']
    jobs=json.loads(api(f'runs/{run}/attempts/{attempt}/jobs?per_page=100'))
    artifacts=json.loads(api(f'runs/{run}/artifacts?per_page=100'))
    check(len(jobs['jobs'])==jobs['total_count'] and len(artifacts['artifacts'])==artifacts['total_count'],'incomplete page')
    save(dest/'github-ci.json',workflow)
    save(dest/'github-jobs.json',jobs)
    save(dest/'github-artifacts.json',artifacts)
    logdir=dest/'job-logs';logdir.mkdir(exist_ok=True)
    def fetch(job):
        f=logdir/f"{job['id']}.log.gz"
        if job['status']=='completed' and job['conclusion']!='skipped' and not f.exists():
            data=api(f"jobs/{job['id']}/logs")
            check(data.strip(),job['name'])
            f.write_bytes(gzip.compress(data,mtime=0))
    with ThreadPoolExecutor(5) as workers:
        list(workers.map(fetch,jobs['jobs']))
    data={}
    for art in artifacts['artifacts']:
        name=art['name']
        for prefix,filename in [('test-plan','final-ci-plan'),('verified-candidate','verified-candidate'),
                                ('browser-timing-summary','browser-case-summary'),('campaign-soak-parity','campaign-soak-parity')]:
            if not name.startswith(prefix+'-'+sha):continue
            path=dest/(filename+'.json')
            if not path.exists():
                blob=api(f"artifacts/{art['id']}/zip")
                check('sha256:'+hashlib.sha256(blob).hexdigest()==art['digest'],name)
                with ZipFile(BytesIO(blob)) as z:
                    files=[f for f in z.namelist() if f.endswith('.json')]
                    if filename=='browser-case-summary':
                        check('summary.json' in files,name)
                        files=['summary.json']
                    check(len(files)==1,(name,files));path.write_bytes(z.read(files[0]))
            data[filename]=json.loads(path.read_bytes())
    if 'final-ci-plan' in data:
        plan=data['final-ci-plan']
        check(plan['head']==sha and plan['full'] and plan['publish'] is False,'invalid verification plan')
    if not final:return
    check(workflow['status']=='completed','still running')
    results=[]
    labels=[]
    test_pattern=re.compile(r'^test_\S+ \((test_\S+?)\)(?: \.\.\. (.*))?$')
    summary={}
    for job in jobs['jobs']:
        key=job['name']
        if job['conclusion']=='skipped':continue
        log=gzip.decompress((logdir/f"{job['id']}.log.gz").read_bytes()).decode(errors='replace')
        # Unit test verbosity 2 may write test ID, invocation notice and result on separate lines.
        lines=[re.sub(r'^\d{4}-\d\d-\d\dT\S+ ','',s) for s in log.splitlines()]
        covered=('campaign-rules (' in key or key.endswith('source-and-browser'))
        pending=None
        for line in lines:
            if 'V3074 invocation {' in line:
                record=json.loads(line.split('V3074 invocation ',1)[1]);labels.append(dict(job_id=job['id'],job_name=key,**record))
            if not covered:continue
            m=test_pattern.match(line)
            if m:
                pending=m.group(1);line=m.group(2) or ''
            elif pending and ' ... ' in line:
                line=line.rsplit(' ... ',1)[1]
            if pending and (line=='ok' or line.startswith(('skipped ','FAIL','ERROR','expected failure','unexpected success'))):
                results.append(dict(job=key,id=pending,status=line));pending=None
        if 'campaign-rules (' in key:
            n=re.findall(r'Ran (\d+) tests? in',log)
            check(len(n)==1,('campaign run count',key,n))
            selected=[r for r in results if r['job']==key]
            check(len(selected)==int(n[0]),('incomplete test IDs',key,len(selected),n[0]))
            summary[key]=dict(tests=int(n[0]),statuses=dict(Counter(r['status'].split()[0] for r in selected)))
    save(dest/'test-identities.json',results)
    save(dest/'synthetic-ci-invocations.json',labels)
    save(dest/'campaign-test-counts.json',summary)
    with (dest/'job-status.csv').open('w') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['id','name','status','conclusion','started_at','completed_at','url'])
        for j in jobs['jobs']:writer.writerow([j[k] for k in ['id','name','status','conclusion','started_at','completed_at','html_url']])
    if workflow['conclusion']=='success':
        check(set(data)=={'final-ci-plan','verified-candidate','browser-case-summary','campaign-soak-parity'},'missing acceptance artifact')
        gate=data['verified-candidate'];check(gate['commit']==sha and gate['run_id']==run and gate['attempt']==attempt,'gate')
        binary,=[a for a in artifacts['artifacts'] if a['id']==gate['artifact_id']]
        check(binary['digest']=='sha256:'+gate['archive_sha256'],'binary provenance')
        for engine in ('rust','python'):
            found=[r['id'] for r in results if f'campaign-rules ({engine},' in r['job'] and
                   'test_remake_personnel_competition.CompetitionTests.' in r['id'] and r['status']=='ok']
            check(len(found)==2 and len(set(found))==2,('missing actual backend cases',engine,found))
        check(sum('test_v3074_evidence.CompetitionEvidenceTests.' in r['id'] and r['status']=='ok'
                  for r in results)==7,'missing actual evidence cases')
        check([r['event'] for r in labels].count('runner')==9,'CI synthetic run count')
        check(all(j['conclusion'] in ('success','skipped') for j in jobs['jobs']),'unclassified jobs')
    save(dest/'ci-results.json',dict(run=run,sha=sha,attempt=attempt,conclusion=workflow['conclusion'],
         jobs=dict(Counter(j['conclusion'] for j in jobs['jobs'])),
         campaign={engine:sum(d['tests'] for k,d in summary.items() if '('+engine+',' in k) for engine in ('python','rust')},
         actual_offline_ids=sum(r['job'].endswith('source-and-browser') and r['id'].startswith('test_v30') for r in results),
         controlled=dict(Counter(r['event'] for r in labels))))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--run',type=int,required=True)
    p.add_argument('--sha',required=True);p.add_argument('--final',action='store_true')
    a=p.parse_args();collect(a.output,a.run,a.sha,a.final)
