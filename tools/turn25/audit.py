"""Report the final WebP hashes, pose extrema, role counts and any unpaired images."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json
from check import d,before,valid
def read(name):
    return json.loads((d/(name+'.json')).read_text())
after=read('after')
installed=read('installed')
frames=read('frames')
officers=read('officers')
clerks=read('selected')
missing=set(before)^set(after)
assert not missing,missing
assert len(after)==2609 and len(installed)==804
def shared(data):
    by_hash={}
    for name,info in data.items():
        by_hash.setdefault(info[3],[]).append(name)
    return {h:keys for h,keys in by_hash.items() if len(keys)>1}
inherited=shared(after)
assert len(inherited)==6
assert all(shared(before).get(h)==names for h,names in inherited.items())
assert len(set(r[4] for r in read('selected').values()))==732
def limits(data):
    return dict(count=len(data),yaw_over=sum(abs(v[1])>25 for v in data),
                raised_over=sum(v[2]>16 for v in data),bowed_over=sum(v[2]<=-10 for v in data),
                both_axes=sum(abs(v[1])>25 and not -10<v[2]<=16 for v in data),
                affected=sum(not valid(v[1],v[2]) for v in data),
                yaw=[min(v[1] for v in data),max(v[1] for v in data)],
                pitch=[min(v[2] for v in data),max(v[2] for v in data)])
changed=Counter()
for name,(kind,x,y,h,side,mirror) in after.items():
    prev=before[name]
    assert valid(x,y) and (kind,side,mirror)==(prev[0],prev[4],prev[5]),name
    assert sha256(Path(name).read_bytes()).hexdigest()==h
    assert (name in installed)==(h!=prev[3])==(not valid(*prev[1:3])),name
    if name in installed:
        changed[kind]+=1
        assert installed[name][1:4]==[x,y,h],name
    else:
        assert after[name]==prev
    key=Path(name).stem
    if kind=='local' and key in clerks:assert clerks[key][2:5]==[x,y,h]
    if kind=='officer':assert officers[key][1:]==[x,y,h]
assert len({r['path'] for r in frames})==len(frames)
for r in frames:
    assert after['game'+r['path']][3]==r['sha']
    assert r['offset']<=.05 and r['margin']>=0
from remake.local_portrait_data import WEIGHTS
mass=Counter(r[0] for r in officers.values())
weights=[]
for sex in range(2):
    counts=Counter()
    for c,pools in WEIGHTS.items():
        group=pools[sex]
        assert len(group)==6 and sum(w for _,w in group)==10000
        for slot,w in group:
            info=clerks[f'local-{c}-{slot}']
            assert info[-1]==w>0
            counts[info[1]]+=w
    error=max(abs(counts[z]/610000-mass[z]/1245) for z in range(6))*100
    assert error<1
    weights.append(dict(basis_points=counts,max_gap_pp=round(error,6)))
near=read('near')
print(json.dumps(dict(
    inherited_aliases=inherited,before=limits(before.values()),after=limits(after.values()),changed=changed,
    unchanged=len(after)-len(installed),unmatched=sorted(missing),
    compact_frames=len(frames),max_offset=max(r['offset'] for r in frames),
    scan_by_kind={k:limits([v for v in after.values() if v[0]==k]) for k in sorted(set(v[0] for v in after.values()))},
    active_clerks=len(clerks),regular_officers=mass,by_sex=weights,
    unused=Counter(v[-1] for v in read('unused').values()),
    similarity_review={k:len(v) for k,v in near.items()}),indent=2))
