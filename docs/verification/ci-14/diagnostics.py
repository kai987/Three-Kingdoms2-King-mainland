"""Separate observed critical paths and idle estimates from actual runner time."""
from datetime import datetime
from pathlib import Path
from statistics import median
import json

here=Path(__file__).resolve().parent

def seconds(a,b):
    return (datetime.fromisoformat(b)-datetime.fromisoformat(a)).total_seconds()

def summarize(root):
    rows=[]
    for line in (root/'series.tsv').read_text().splitlines():
        arm,sha,run=line.split()
        d=root/run
        jobs=json.loads((d/'jobs.json').read_text())
        start=jobs['created_at']
        active={j['name']:j for j in jobs['jobs'] if j['conclusion']=='success'}
        browser=[j for k,j in active.items() if ' / browser-ui (' in k]
        last=max([j for k,j in active.items() if k!='verify / gate'],key=lambda j:j['completed_at'])
        wait=max(seconds(j['created_at'],j['started_at']) for j in browser)
        if root==here and arm=='B':
            assert active['verify / resupply-ui']['started_at']>=active['verify / wasm-parity']['completed_at']
        difference=0
        for backend in ('python','rust'):
            for shard in range(1,7):
                data=json.loads((d/f'{backend}-{shard}.json').read_text())
                left,right=[sum(data['module_ms'][n] for n in w['files']) for w in data['workers']]
                difference+=abs(left-right)
        rows.append(dict(run=run,arm=arm,max_browser_queue_s=wait,last_before_gate=last['name'],
                         last_start_s=seconds(start,last['started_at']),last_finish_s=seconds(start,last['completed_at']),
                         campaign_worker_difference_s=difference/1000))
    return dict(rows=rows,medians={arm:{field:median(r[field] for r in rows if r['arm']==arm)
                for field in ('max_browser_queue_s','campaign_worker_difference_s')} for arm in 'AB'})

print(json.dumps(dict(first=summarize(here/'first'),revised=summarize(here)),indent=2))
