"""Reconcile dated game receipts and evaluate the preregistered three-arm panel."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys
from run import D, PLAN

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.trade63.report import case_totals, read

OLD = Path(PLAN['old'])
ARMS = ('control', 'aid', 'candidate')


def food(rows):
    # Market v2 sends 4..30 lots. Old cargo, including barter, is at most 3.
    moves = [o for r in rows[1:] for o in r['trades'] if o['good']=='grain' and o['amount']>3]
    arrived = [o for o in moves if not o['returned']]
    out = dict(returns=len(moves)-len(arrived))
    for kind, test in (
            ('treasury', lambda o: 'private' not in o),
            ('civilian', lambda o: 'private' in o),
            ('public_import', lambda o: 'private' not in o and o['buyer']!=o['seller']),
            ('private_import', lambda o: 'private' in o and o['buyer']!=o['seller']),
            ('autumn_dispatch', lambda o: rows[o['turn']-o['turns']]['date'][1] in (9,10,11)),
            ('winter_arrival', lambda o: rows[o['turn']-1]['date'][1] in (12,1,2))):
        done = [o for o in arrived if test(o)]
        out[kind] = len(done)
        out[kind+'_grain'] = sum(100*o['amount'] for o in done)
    return out


def totals(pairs, arm):
    values = [p[arm] for p in pairs]
    result = {}
    for k in values[0]:
        if k == 'cpu':
            result[k] = round(median(r[k] for r in values), 5)
        elif isinstance(values[0][k], dict):
            result[k] = sum((Counter(r[k]) for r in values), Counter())
        else:
            result[k] = sum(r[k] for r in values)
    return result


def check(t):
    c, a, b = (t[k] for k in ARMS)
    return dict(missing=b['missing']<a['missing'] and b['missing']<=322,
                winter=b['winter']<a['winter'] and b['winter']<=61,
                unpaid=b['unpaid']<=a['unpaid']*1.05, realms=b['realms']>=c['realms']*.98,
                small=b['small']>=c['small']*.98, cpu=b['cpu']<=c['cpu']*1.10,
                orders=b['orders']>c['orders'], types=len(b['goods'])>=len(c['goods'])+2,
                deliveries=b['public_import']>0 and b['civilian']>0 and b['autumn_dispatch']>0)


def same(a, b):
    # Runtime is not part of game state. Old archives did not record city gaps.
    omit = {'cpu','gaps'}
    return all({k:v for k,v in r.items() if k not in omit} == {k:v for k,v in s.items() if k not in omit}
               for r,s in zip(a,b,strict=True))


def report():
    pairs, excluded, pilot, repeats = [], [], [], []
    gaps = Counter()
    cases = Path(PLAN['cases']).read_text().splitlines()
    assert len(set(cases)) == len(cases) == 30
    for case in cases:
        for seed in PLAN['seeds']:
            key = f'{case}_{seed}'
            name = key+'.json.gz'
            arms = {}
            for arm in ARMS:
                path = (D if arm=='candidate' else OLD)/arm/name
                if not path.exists():
                    excluded.append([key, arm, 'absent'])
                    continue
                obj = read(path)
                assert (obj['case'], obj['seed'], obj['arm']) == (case,seed,arm)
                rows = obj['rows']
                if len(rows)!=PLAN['turns']+1 or obj['status']!='complete':
                    excluded.append([key,arm,obj['status'],len(rows)-1,obj.get('error','')])
                    continue
                assert len(obj['save'])==64 and all(min(row['grain'], row['gold'])>=0 for row in rows)
                arms[arm] = rows
                if arm=='aid' and (D/'aid'/name).exists():
                    replay = read(D/'aid'/name)
                    assert same(replay['rows'],rows) and replay['save']==obj['save']
                    repeats.append(key)
                if arm=='candidate' and (D/'pilot'/name).exists():
                    trial = read(D/'pilot'/name)
                    n = len(trial['rows'])
                    assert same(trial['rows'], rows[:n])
                    if trial['status']=='complete':
                        assert trial['save']==obj['save']
                    pilot.append([key,trial['status'],n-1,trial.get('error','').splitlines()[-1:]])
            if len(arms)!=3:
                continue
            for a,b,c in zip(*arms.values(),strict=True):
                assert a['date']==b['date']==c['date']
                assert len(c['gaps'])==c['missing']
                gaps.update(c['gaps'].keys())
            for k in ('owners','grain','gold','unpaid','missing'):
                assert len({str(rows[0][k]) for rows in arms.values()})==1
            pairs.append(dict(key=key, **{k:case_totals(v)|food(v) for k,v in arms.items()}))
    if not pairs:
        print(excluded[:2])
        return
    table = {k:totals(pairs,k) for k in ARMS}
    gates = check(table)
    gates['coverage'] = len(pairs)==60 and not excluded and len(repeats)==3 and len(pilot)==6
    shifts = {}
    for field in ('missing','winter','unpaid','realms','small'):
        delta = {r['key']: r['candidate'][field]-r['aid'][field] for r in pairs}
        shifts[field] = {k:v for k,v in delta.items() if v}
    losses = [r['key'] for r in pairs if r['candidate']['realms']<=r['control']['realms']-3]
    doc = dict(count=len(pairs), unpaired=excluded, pilot=pilot, repeats=repeats, totals=table, gates=gates,
               gaps=dict(gaps.most_common()), changes=shifts, lost_three_or_more=losses)
    for k, r in table.items():
        print(len(pairs), k, *(r[j] for j in ('missing','winter','unpaid','realms','small','cpu',
                                             'orders','public_import','private_import','civilian')))
    print(gates)
    if '--write' not in sys.argv:
        return
    for stem, data in (('pairs',pairs), ('summary',doc)):
        (D/(stem+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False,sort_keys=True)+'\n')
    md = ['# 分劇本結果','', '各欄按原版、上一版救濟、本次糧運排列。最後兩欄為本次已送達單數。','',
          '| 劇本及種子 | 缺餐城旬 | 冬季缺餐 | 欠俸人月 | 持城勢力 | 存續小勢力 | 官府跨境購糧 | 民運糧單 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in pairs:
        def col(field):
            return ' / '.join(str(r[a][field]) for a in ARMS)
        md.append('| '+' | '.join([r['key']]+[col(k) for k in ('missing','winter','unpaid','realms','small')]
                                  +[str(r['candidate'][k]) for k in ('public_import','civilian')])+' |')
    (D/'pairs.md').write_text('\n'.join(md)+'\n')


if __name__=='__main__':
    report()
