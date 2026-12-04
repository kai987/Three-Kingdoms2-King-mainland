"""Recompute full-turn timings from the four raw browser-control replays."""
import json
from pathlib import Path
from statistics import mean, median

def read(name):
    return [json.loads(line) for line in Path(name+'.jsonl').read_text().splitlines()]

runs = [read(label) for label in ('main1', 'final1', 'final2', 'main2')]
assert all(len(run) == 4 for run in runs)
for base, new, repeat, again in zip(*runs, strict=True):
    for r in (new, repeat, again):
        for k in ('save_sha256', 'parity_turns', 'save_checksums', 'view_checksums'):
            assert base[k] == r[k]
    a=base['control_ms']+again['control_ms']
    b=new['control_ms']+repeat['control_ms']
    assert len(a)==len(b)==10
    print(json.dumps(dict(start=base['samples'][0]['turn'],median_before=median(a),
                          median_after=median(b),mean_before=mean(a),mean_after=mean(b),
                          first_before=[a[0],a[5]],first_after=[b[0],b[5]],
                          reduction=100*(1-median(b)/median(a)))))
july = [run[0]['samples'][0] for run in runs]
for key in ['aiTransport','findRoutes','aiEconomy','prepareView','check','arrivals','wire','render']:
    print(json.dumps(dict(category=key,before=mean([july[0][key],july[3][key]]),
                          after=mean([july[1][key],july[2][key]]))))
