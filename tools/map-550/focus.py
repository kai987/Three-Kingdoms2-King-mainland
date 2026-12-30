"""Post-sample checks for Jiangxia and the user-approved two-stat override."""
import gzip
import json
import sys
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, 'tools/map-547')
import observe
from remake.ability_review import ADJUSTMENTS

work = observe.out = Path('build/m550')
docs = Path('docs/verification/map-550')
pid = 'san14-candidate-0945'
paths = {p.stem: p for p in observe.cases}


def execute(stage):
    if stage == 'repeat':
        assert ADJUSTMENTS[pid] == {'intellect': (9, 38), 'politics': (4, 50)}
        for label, intellect, politics in [('current263', 38, 50), ('draft263', 32, 38)]:
            ADJUSTMENTS[pid] = {'intellect': (9, intellect), 'politics': (4, politics)}
            for full in (False, True):
                for seed in (2027, 2028):
                    observe.run(label, paths['263-05'], full, seed, 6)
        return
    for full in (False, True):
        for seed in (2027, 2028):
            observe.run(stage, paths['208-10'], full, seed, 6)
    if stage == 'final':
        assert ADJUSTMENTS[pid] == {'intellect':(9,38), 'politics':(4,50)}
        # Standalone diagnostic process. Do not change the running server.
        ADJUSTMENTS[pid] = {'intellect':(9,32), 'politics':(4,38)}
        for p in sorted((work/'after').glob('*-2026.json')):
            if pid in json.loads(p.read_text())[0]['distribution']:
                stem, mode, _ = p.stem.rsplit('-',2)
                observe.run('draft', paths[stem], mode=='world', 2026, 6)


def review(mode):
    source = docs/'focus.json.gz'
    if mode == 'verify':
        extra = json.loads(gzip.decompress(source.read_bytes()))
    else:
        extra = {str(p.relative_to(work)):p.read_text() for d in ['baseline','final','draft','current263','draft263']
                 for p in (work/d).glob('*.json')}
    primary = json.loads(gzip.decompress((docs/'observations.json.gz').read_bytes()))
    assert len(extra) == 32
    pairs = []
    for name, raw in sorted(primary.items()):
        if name.startswith('after/') and name.endswith('-2026.json'):
            if pid in json.loads(raw)[0]['distribution']:
                pairs.append(('刘禅',name[6:],extra['draft/'+name[6:]],raw))
            if name.startswith('after/208-10-'):
                pairs.append(('江夏',name[6:],primary['before/'+name[6:]],raw))
    for name in sorted(extra):
        if name.startswith('baseline/'):
            pairs.append(('江夏',name[9:],extra[name],extra['final/'+name[9:]]))
        if name.startswith('draft263/'):
            key = name.removeprefix('draft263/')
            pairs.append(('刘禅复验',key,extra[name],extra['current263/'+key]))
    assert len(pairs) == 26
    rows = [['对象','样本','旬','全快照相同','江夏城主','刘备或蜀汉城数','兵源','金','粮','农业','商业','民政官','军备官','在籍人数','所部','预备','差异字段','兵源变化率']]
    for study,key,old,new in pairs:
        a,b = json.loads(old),json.loads(new)
        assert len(a)==len(b)==3
        for k in ('distribution','owners','relations','draws'):
            assert a[0][k]==b[0][k],(key,k)
        for f,p in a[0]['factions'].items():
            for k in ('gold','grain','reserves','troops','count','members','land','industry'):
                assert p[k]==b[0]['factions'][f][k], (key,f,k)
        for i,(x,y) in enumerate(zip(a,b,strict=True)):
            assert x['phase']==y['phase']=='city' and x['date']==y['date'] and x['turn']==y['turn']==1+3*i
            def focus(s):
                r = s['factions']['shu']
                return [s['owners']['jiangxia'],r['count'],r['reserves']+r['troops'],r['gold'],r['grain'],
                        r['land'],r['industry'],r['civil'] or '-',r['military'] or '-',r['members'],r['troops'],r['reserves']]
            changed = ','.join(k for k in x if x[k]!=y[k]) or '-'
            left, right = focus(x), focus(y)
            rate = f'{(right[2]-left[2])*100/left[2]:+.2f}%' if left[2] else '—'
            rows.append([study,key[:-5],3*i,'是' if x==y else '否',
                         *(v if v==w else f'{v}→{w}' for v,w in zip(left,right,strict=True)),changed,rate])
    data = {'focus.tsv': ''.join('\t'.join(map(str,r))+'\n' for r in rows),
            'focus.sha256': ''.join(f'{sha256(s.encode()).hexdigest()}  {k}\n' for k,s in sorted(extra.items()))}
    if mode == 'capture':
        source.write_bytes(gzip.compress(json.dumps(extra,sort_keys=True,ensure_ascii=False).encode(),mtime=0))
        for name,text in data.items():
            (docs/name).write_text(text)
    for name,text in data.items():
        assert (docs/name).read_text() == text
    for label in ['江夏','刘禅','刘禅复验']:
        subset = [r for r in rows if r[0]==label and r[2]==6]
        print(label,len(subset),'pairs, unchanged observed fields',sum(r[3]=='是' for r in subset))


if __name__ == '__main__':
    task, = sys.argv[1:]
    if task in ('baseline','final','repeat'):
        execute(task)
    elif task in ('capture','disk','verify'):
        review(task)
    else:
        raise SystemExit(f'Unknown task {task}')
