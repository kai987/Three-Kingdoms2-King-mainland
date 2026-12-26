"""Include partial or cancelled runs in study cost. They cannot qualify for retention."""
from compare import ROOT, CONTROL, SCHEDULED, elapsed, seconds, load
import json

def rollup(run):
    jobs=run['jobs']
    active=[row for row in jobs if row['conclusion']!='skipped']
    return dict(run_id=run['id'],sha=run['head_sha'],result=run['conclusion'],
        wall_seconds=seconds(run['created_at'],run['updated_at']),
        all_job_seconds=sum(elapsed(j) for j in active),
        successful_jobs=sum(j['conclusion']=='success' for j in active),
        unsuccessful=[j['name'] for j in active if j['conclusion']!='success'])

attempts=[rollup(load(path.parent,'jobs')) for path in sorted(ROOT.glob('*/jobs.json'))
          if int(path.parent.name) not in (CONTROL,SCHEDULED)]
print(json.dumps(dict(attempts=attempts,total_runner_seconds=sum(row['all_job_seconds'] for row in attempts)),indent=2))
