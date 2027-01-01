"""Compare standalone operations runs, reporting CPU seconds and peak resident MB."""
import json
from pathlib import Path
from statistics import median
root=Path(__file__).resolve().parent
samples=[json.loads(line) for line in (root/'operations.jsonl').read_text().splitlines()]
assert len(samples)==8 and all(s['passed'] and s['cases']==11 for s in samples)
for backend in ('python','rust'):
    batch=[s for s in samples if s['backend']==backend]
    control=batch[0]['threshold'][0]
    assert control in (700,2000) and [s['threshold'][0] for s in batch]==[control,36000,36000,control]
    for n in (control,36000):
        pairs=[s for s in batch if s['threshold'][0]==n]
        print(backend,n,'CPU',round(median(s['total'] for s in pairs),3),
              'GC',round(median(s['gc'] for s in pairs),3),
              'max RSS MB',round(1000*max(s['gb'] for s in pairs),2))
