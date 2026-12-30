"""Match each old fork by both original first edges, not the nearest city."""
import json,sys,math,subprocess
from collections import Counter
from pathlib import Path
from near import root,listforks,graph
board='mainland208-10-1'
folder=sys.argv[1] if len(sys.argv)>1 else 'current'
def rows(side):
    return listforks(json.loads((root/side/(board+'.json')).read_bytes()),'trails',True)
old=rows('before')
now=rows(folder)
final=graph(json.loads((root/folder/(board+'.json')).read_bytes())['trails'])
assert len(old)==44 and sum(r[0] for r in old)==276.75
def arm(e):
    return (tuple(e['c']) if e['c'] else tuple((x+y)/2 for x,y in zip(e['a'],e['b'])),tuple(e['b']))
ramps=json.loads((root/'accepted-ramps.json').read_bytes())[board]
merged={(tuple(r['start']),tuple(sorted([arm(r['from']),arm(r['other'])]))):r for r in ramps if r['kind']=='share'}
kept={(p,pair):reach for reach,_,_,p,_,_,_,pair,*_ in now}
original={(p,pair) for _,_,_,p,_,_,_,pair,*_ in old}
assert len(original)==44 and len(kept)==len(now)
observations=subprocess.run(['node',str(Path(__file__).with_name('surface.cjs'))],
 input=json.dumps([[x.tolist(),y.tolist()] for *_,x,y in old]),text=True,capture_output=True,check=True)
surface=json.loads(observations.stdout)
assert len(surface)==44
counts=Counter()
print('序号','近城','路口X','路口Y','原长','间距','处理','原口余长','地表取样','新岔口',sep='\t')
for i,(reach,city,gap,p,l,r,same,pair,x,y) in enumerate(old):
    key=p,pair
    junction='—'
    if key in merged:
        assert key not in kept
        point=merged[key]['ramps'][0][0]['a']
        if len(final.get(tuple(point),()))>=3:
            action='共用'
            junction=','.join(map(str,point))
        else:
            action='清除岔尾'
    elif key in kept:
        action='保留'
    else:
        action='相邻分支调整'
    counts[action]+=1
    print(i+1,city,*p,reach,gap,action,kept.get(key,'—'),surface[i],junction,sep='\t')
print(counts,'outside old pairs',len(merged.keys()-original),'new close pairs',len(kept.keys()-original),file=sys.stderr)
assert len(now)<44 and sum(r[0] for r in now)<276.75
