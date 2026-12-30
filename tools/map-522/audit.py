"""Compare every installed resource and UI crop with the frozen review roster."""
from evaluate import *
import csv
rows=records(d/'selection.jsonl')
measured=records(b/'after.jsonl')
retained={int(i):why for i,why in read(d/'retain.json').items()}
variants=read(d/'review.json')
chosen={r['num']:r for r in variants if r['used']}
assert len(chosen)==len(read(d/'choices.json'))==sum(r['used'] for r in variants)==180
assert len(set(r['path'] for r in roster))==len(set(r['id'] for r in rows))==len(rows)==1224
v=np.load(d/'after.npy',allow_pickle=False)
people=[]
groups=collections.Counter()
for n,(r,raw,s,m,o) in enumerate(zip(roster,base,rows,measured,old,strict=True)):
    assert r['n']==s['num']==raw['num']==m['num']==n and r['path']==raw['path']
    assert raw['id']+('@royal' if n>=1220 else '')==s['id']
    file=Path('game'+r['path'])
    assert s['sha']==m['sha']==sha(file)
    assert s['offset']<=.05 and s['margin']>0 and 0<=s['zone']<6
    if '--full' in sys.argv:
        np.testing.assert_allclose(v[n],feature(file,m),atol=1e-5)
    changed=n in chosen
    assert (s['sha']!=o['sha'])==changed
    if changed:
        t=chosen[n]
        assert t['sha']==s['sha'] and t['key']==s['key'] and t['cue'][0]<=.12 and t['cue'][1]<=.62
        assert not r['locked'] and r['action']!='保留'
    else:
        assert s['frame']==o['frame'] and s['key']=='old'
    candidate=r['action']=='对照候选'
    assert (candidate and not changed)==(n in retained)
    assert changed or candidate or r['action']=='保留'
    action=('另行调整' if changed else '保留') if candidate else r['action']
    groups[action]+=1
    near=int(np.argmax(np.where(ids==ids[n],-1,orig[n])))
    note=retained.get(n,'')
    if candidate and changed:
        note='原画最接近'+roster[near]['name']+'，对照小头像调整了脸部轮廓和五官。'
    elif r['locked']:note='指定保留，画像和取景均未改动。'
    elif not note and changed:note='上轮复核意见　'+r['note']
    elif not note:note='沿用原画和原取景。'
    people.append(dict(n=n,id=s['id'],name=r['name'],path=r['path'],tags=r['tags'],order=r['order'],action=action,
        women=r['women'],candidate=candidate,note=note,flips=[r['flips'][-2],bool(o['frame'][3]),s['flip']],
        side=m['side'],near=[],changed=changed))
assert groups=={'重绘':29,'精修':94,'另行调整':57,'保留':1044}
assert {r['n'] for r in roster if r['locked']}=={20,31}
assert sum(women)==55 and sum(women[list(chosen)])==18
scores=v@v.T
after=pairs(scores,mask)
assert not pairs(scores,female) and len(after)<143
actual=[[i,j,round(float(orig[i,j]),7),round(float(scores[i,j]),7)] for i,j in sorted(set(prior)|set(after))]
assert actual==read(d/'pairs.json')
for i,j,a,c in actual:
    people[i]['near'].append([j,a,c])
    people[j]['near'].append([i,a,c])
for p in people:p['near'].sort(key=lambda q:-q[1])
stat=dict(total=len(rows),changed=len(chosen),actions=groups,scanned=int(mask.sum()),unmatched=0,
          before=len(prior),after=len(after),womenMax=round(float(scores[female].max()),6),
          womenPairs=len(pairs(scores,female)),new=len(set(after)-set(prior)),
          changedOver=sum(i in chosen or j in chosen for i,j in after),down=0,
          largestOffset=max(r['offset'] for r in rows),minimumMargin=min(r['margin'] for r in rows),
          onePass=[r['num'] for r in measured if not all(r['pose'])],
          variants=len(variants),rejected=len(variants)-len(chosen))
print(stat)
dump(d/'stats.json',stat)
(d/'gallery.json').write_text(json.dumps(dict(people=people,stats=stat,pairs=sorted(actual,key=lambda p:-p[3])),ensure_ascii=False,separators=(',',':'))+'\n')
with (d/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.writer(f,lineterminator='\n')
    out.writerow(['编号','姓名','复核范围','处理','说明','旧版最高相似度','新版最高相似度','新版最相似者','画像边长','取景偏移','SHA-256'])
    for r,s in zip(people,rows):
        n=r['n']
        top=int(np.argmax(np.where(ids==ids[n],-1,scores[n])))
        out.writerow([r['id'],r['name'],roster[n]['action'],r['action'],r['note'],round(float(orig[n,ids!=ids[n]].max()),6),
            round(float(scores[n,top]),6),people[top]['name'],r['side'],s['offset'],s['sha']])
