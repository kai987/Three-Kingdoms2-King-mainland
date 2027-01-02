"""Collect call sites and native JSON traffic outside the paired timer."""
import cProfile, json, pstats, sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,'tools/engine80')
from inputs import session
from remake import campaign, march_core
out=Path(sys.argv[1])
old, run = march_core._call_bytes, campaign.Campaign._ai
counts, sent, received = Counter(), Counter(), Counter()
prof = cProfile.Profile()
def traced(lib, raw):
    reply=old(lib,raw)
    key=json.loads(raw)['op']
    counts[key]+=1
    sent[key]+=len(raw)
    received[key]+=len(reply)
    return reply
def measured(*args,**kwargs):
    march_core._call_bytes=traced
    try:
        return prof.runcall(run,*args,**kwargs)
    finally:
        march_core._call_bytes=old
campaign.Campaign._ai=measured
assert march_core.enabled()
for index in (0,1):
    s=session(index)
    for i in range(int(sys.argv[2])):
        s.command('observe_turn',{},s.revision)
stats=pstats.Stats(prof)
rows=[(Path(f).name,n,k,v[0],v[1],round(v[2],6),round(v[3],6)) for (f,n,k),v in stats.stats.items() if '/remake/' in f]
rows.sort(key=lambda r:-r[-1])
out.write_text(json.dumps(dict(turns=2*int(sys.argv[2]),calls=counts,request=sent,reply=received,rows=rows[:250]),indent=1)+'\n')
print(counts,sum(sent.values()),sum(received.values()))
for f,n,k,_,c,t,u in rows[:42]:print(f,n,k,c,t,u)
