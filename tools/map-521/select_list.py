"""Make a review list. All classifications are editorial, no game asset is modified."""
from pathlib import Path
from collections import Counter,defaultdict
import csv, json
import numpy as np
d=Path('docs/verification/map-521')
people=list(map(json.loads,(d/'index.jsonl').read_text().splitlines()))
notes={}
for line in (d/'notes.txt').read_text().splitlines():
    i,action,tags,note=line.split('|')
    i=int(i)
    assert i not in notes and people[i]['n']==i
    notes[i]=(action,tags.split(),note)
scores=json.loads((d/'scores.json').read_text())
ids=np.array([r['id'].split('@')[0] for r in people])
mask=np.triu(ids[:,None]!=ids[None,:],1)
women=np.array([r['women'] for r in people])
for v in ['519','520']:
    a=np.load(d/f'v{v}.npy',allow_pickle=False)
    assert a.shape==(1224,128) and abs(np.linalg.norm(a,axis=1)-1).max()<1e-5
    sim=a@a.T
    expected=scores[v]
    actual={(int(i),int(j)):float(sim[i,j]) for i,j in np.argwhere(mask&(sim>=.85))}
    assert len(actual)==expected['over']==len(expected['pairs'])
    for i,j,value in expected['pairs']:assert abs(actual[i,j]-value)<1e-6
    assert sum(women[i] and women[j] for i,j in actual)==expected['women']
pairs=scores['520']['pairs']
# Select one endpoint per remaining pair, prioritizing shared people. Prefer
# keeping established leads, not repainting both sides of a visual match.
fixed={i for i,(action,_,_) in notes.items() if action!='保留'}
protected=set(range(16))|{34,43,56,57,60,61,219,227,288,294,351,488,552,645,674,763,971,1025,1107,1115,1159,1163,1173,1220}
chosen=[]
edges=[(i,j) for i,j,s in pairs if not {i,j}&fixed]
todo=edges.copy()
while todo:
    counts=Counter(i for edge in todo for i in edge)
    n=max(counts,key=lambda i:(counts[i]/(7 if i in protected else 1.7 if i>1097 or i<64 else 1),counts[i],i))
    chosen.append(n)
    todo=[edge for edge in todo if n not in edge]
for n in chosen[::-1]:
    if all(set(edge)&(set(chosen)-{n}) for edge in edges):chosen.remove(n)
assert all(set(edge)&set(chosen) for edge in edges)
near=defaultdict(list)
for i,j,s in pairs:
    near[i].append([j,s])
    near[j].append([i,s])
for r in people:
    i=r['n']
    r['near']=near.get(i,[])
    r['action'],r['tags'],r['note']=notes.get(i,('保留',[], ''))
    if i in chosen:
        assert i not in notes and not r['locked']
        r.update(action='对照候选',tags=['五官相似'],note='与'+people[near[i][0][0]]['name']+('的' if len(near[i])==1 else '等的')+'相似度较高。先并排看眉眼、鼻形和下颌。若小头像仍难区分，优先调整本幅，沿用现有盔冠、年龄与肤色。')
    if not r['note']:
        if r['near']:r['note']='保留作对照。相似组合已有另一方列入建议。'
        elif r['inspect']:r['note']='已放大复核，眼口轮廓可辨，暂不因像素数或局部对比度列入重画。'
        else:r['note']='本次未发现需要优先返工的明显问题。'
    r['order']=list(notes).index(i) if i in notes else len(notes)+(chosen.index(i) if i in chosen else len(chosen)+i)
assert all(not people[i]['locked'] for i in fixed|set(chosen))
assert {x['name'] for x in people if x['locked']}=={'赵氏贞','祝融'}
assert all(people[i]['action']=='保留' for i in (20,31))
assert all(p['sha'][4]!=p['sha'][3] for p in people if '复原战盔' in p['tags'])
stats=dict(people=len(people),inspected=sum(p['inspect'] for p in people),actions=Counter(r['action'] for r in people),
           women=Counter(r['action'] for r in people if r['women']),tags=Counter(t for r in people for t in r['tags']),
           involved=len(near),pairs=len(pairs),left_after_art_review=len(edges),uncovered=0,unmatched=0)
out=[{k:v for k,v in r.items() if k not in ['sha','key','years','detail','eyeSpan']} for r in people]
(d/'review.json').write_text(json.dumps(dict(stats=stats,people=out,pairs=pairs),ensure_ascii=False,separators=(',',':'))+'\n')
(d/'stats.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
print(stats)

# Keep the full set of decisions, in priority order, for offline review.
with (d/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['姓名','建议','问题或保留原因','调整说明','女性角色','相似组合及分数（≥ 0.85）','画像编号'])
    for r in sorted(people,key=lambda r:r['order']):
        related='、'.join(f"{people[j]['name']} {score:.6f}" for j,score in r['near'])
        w.writerow([r['name'],r['action'],'、'.join(r['tags']),r['note'],'是' if r['women'] else '',related,r['id']])
