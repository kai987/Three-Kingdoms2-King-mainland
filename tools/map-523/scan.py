"""Read campaign openers and original paintings. Never infer a historical date from a game setting."""
import json, hashlib
from pathlib import Path
b=Path('build/m523')
d=Path('docs/verification/map-523')
def read(f):return json.loads(Path(f).read_text())
def rows(v,file):
    return list(map(json.loads,(d.parent/f'map-{v}/{file}.jsonl').read_text().splitlines()))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def portrait(v,path):return Path(('game' if v==522 else 'build/m'+str(v+1 if v<520 else 522)+'/old/game')+path)
versions=[516,517,518,519,520,522]
if __name__=='__main__':
    b.mkdir(exist_ok=True,parents=True)
    games=[]
    active={}
    for group in ['campaigns','supplements']:
        for catalog in read('game/data/'+group+'/index.json')['catalogs']:
            file=Path('game/data')/catalog
            a=read(file)
            fantasy=a['main_scenario']['group']=='if'
            games.append(dict(path=str(file),sha=sha(file),title=a['title'],year=a['start_year'],fantasy=fantasy))
            if fantasy:continue
            people={r['person_id']:r for r in a['people']}
            for kind,officers in [('仕',a['initial_officers']),('野',a['initial_free_officers'])]:
                for row in officers:
                    key=row['person_id']
                    birth=people[key].get('birth_year')
                    active.setdefault(key,[]).append([a['start_year'],a['start_year']-birth if birth else None,kind])
    assert len(games)==30 and sum(not g['fantasy'] for g in games)==24
    people=[]
    review=read(d.parent/'map-521/review.json')['people']
    for i,(r,p) in enumerate(zip(rows(521,'index'),rows(522,'selection'),strict=True)):
        assert i==p['num']==r['n'] and p['id']==r['id']
        key=r['id'].split('@')[0]
        hashes=r['sha']+[p['sha']]
        for v,h in zip(versions,hashes,strict=True):assert sha(portrait(v,r['path']))==h,(v,i)
        opens=sorted(active.get(key,[]))
        birth,service,death=r['years']
        maximum=max([t[1] for t in opens if t[1]!=None],default=None)
        span=death-birth if birth and death else None
        changed=p['key']!='old'
        age='年龄' in review[i]['tags']
        focus=changed or (maximum or 0)>=60 or (span or 0)>=70 or age or r['name'] in '黄忠 严颜 黄盖 程普 廖化 丁奉 张昭 孙坚 韩当 诸葛瑾 王濬 司马懿 诸葛亮 曹操 刘备 孙权 鲁肃 戏志才 卢植 何进 贾诩 王允 陶谦 马腾 刘表 张鲁 马良 袁绍 刘焉 王朗 荀攸 董卓 孔融 于吉 左慈 华佗 蔡邕 朱儁 皇甫嵩'.split()
        people.append(dict(n=i,id=r['id'],name=r['name'],path=r['path'],years=r['years'],changed=changed,age=age,
            focus=focus,opens=opens,maximum=maximum,span=span,hashes=hashes,flips=r['flips']+[p['flip']]))
    assert len(people)==1224 and sum(p['changed'] for p in people)==180
    (d/'openings.json').write_text(json.dumps(games,ensure_ascii=False,indent=1)+'\n')
    (d/'people.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in people))
    for desc,fn in [('focus',lambda r:r['focus']),('no dates',lambda r:not r['years'][0]),('no openings',lambda r:not r['opens']),('60+',lambda r:(r['maximum'] or 0)>=60),('70+ life',lambda r:(r['span'] or 0)>=70)]:
        print(desc,sum(map(fn,people[:1220])))
    print(people[681]['opens'])
