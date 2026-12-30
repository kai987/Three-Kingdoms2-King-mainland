"""Regenerate the paired summary and exercise all three opt-in rules together."""
import json,runpy
from collections import Counter
from pathlib import Path
from remake import han_autonomy as han
from remake.session import CampaignSession

spec=runpy.run_path('tools/han-review.py')
plan=spec['plan']
out=spec['D']
summary=[]
for a,b in zip(*(map(json.loads,(out/(name+'.jsonl')).read_text().splitlines())
                 for name in ('base','trial')),strict=True):
    assert (a['seed'],a['full'],a['first'])==(b['seed'],b['full'],b['first'])
    keep=lambda r:set(r['first']).intersection(*r['turns'])
    keys=sorted(keep(a)&keep(b))
    def changes(row):
        return [sum(row['turns'][-1][k][i]!=row['first'][k][i] for k in keys) for i in range(8)]
    ca,cb=changes(a),changes(b)
    assert len(keys)>0 and ca[:2]==[0,0] and cb[:2]==[len(keys)]*2
    summary.append(dict(seed=a['seed'],full=a['full'],paired=len(keys),
                        exclude=sorted(set(a['first'])-set(keys)),base=ca,trial=cb))
assert len(summary)==len(plan['seeds'])*2
(out/'pairs.json').write_text(json.dumps(summary,indent=1)+'\n')
s=CampaignSession([Path('game/data')/plan['scenario']],record_journal=False)
s.command('new',dict(spec['config'],seed=2026,full_world=True,historical_women=True,
                     han_autonomy=True,historic_roads=True),0)
with (out/'two-years.jsonl').open('w') as f:
    for n in range(72):
        s.command('observe_turn',{},s.revision)
        t=s.game.state
        if t.day!=1:
            continue
        acts={k:r for k,r in t.extension[han.FIELD]['cities'].items() if han.local(t,k)}
        assert sum(r['exports'] for r in acts.values())==sum(r['imports'] for r in acts.values())
        print(t.year,t.month,Counter(r['action'] for r in acts.values()),flush=True)
        print(json.dumps(dict(year=t.year,month=t.month,accounts=acts),separators=(',',':')),file=f,flush=True)
data=s.export_save(compact=True)
s.load_save(data,s.revision)
assert data==s.export_save(compact=True)
print(s.export_save()['checksum'])
