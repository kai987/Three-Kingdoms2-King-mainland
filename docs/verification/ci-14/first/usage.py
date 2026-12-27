"""Report all job durations, including unmatched attempts. No billed-minute estimates."""
from compare import ROOT, elapsed
import csv
import json
import sys

seen=set()
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['group','arm','run','sha','outcome','executed_jobs','runner_seconds','url'])
for group in ['series','unmatched']:
    for row in (ROOT/(group+'.tsv')).read_text().splitlines():
        arm,sha,rid=row.split()
        assert rid not in seen
        seen.add(rid)
        run=json.loads((ROOT/rid/'jobs.json').read_text())
        assert run['head_sha']==sha and run['id']==int(rid)
        jobs=[j for j in run['jobs'] if j['conclusion']!='skipped']
        assert all(j['started_at'] and j['completed_at'] and elapsed(j)>=0 for j in jobs)
        writer.writerow([group,arm,rid,sha,run['conclusion'],len(jobs),int(sum(map(elapsed,jobs))),run['html_url']])
