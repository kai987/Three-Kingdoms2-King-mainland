"""Recompute pooled gates and per-seed outcomes from receipts, not terminal logs."""
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import median
from run import PLAN, D

ARMS = ('control','candidate')
PILOT = ('200-01','208-10','210-11','234-02')


def case_totals(rows):
    start, end = Counter(rows[0]['owners']), set(rows[-1]['owners'])
    small = {k for k, n in start.items() if n <= 2}
    moves = [item for r in rows[1:] for item in r['trades']]
    assert len({o['id'] for o in moves}) == len(moves)
    trades = [o for o in moves if o['buyer']!=o['seller'] and not o['returned'] and o['good']!='grain']
    private = [o for o in moves if 'private' in o and not o['returned']]
    stats = rows[-1]['market']
    if stats:
        assert stats['arrived'] == len(private)
        assert stats['returned'] == sum('private' in o and o['returned'] for o in moves)
        assert stats['retail'] == sum(o['cash']+o['paid'] for o in private)+sum(
            stats[k] for k in ('loss','risk','margin','duty'))
        assert all(o['private']['margin'] > 0 for o in private)
    return dict(orders=len(trades), merchant=sum('private' in o for o in trades),
                sales=sum(o['cash'] for o in trades), goods=Counter(o['good'] for o in trades),
                unpaid=sum(r['unpaid'] for r in rows[1:]), missing=sum(r['missing'] for r in rows[1:]),
                winter=sum(r['missing'] for r in rows[1:] if r['date'][1] in (12,1,2)),
                realms=len(end), small=len(small&end), gold=rows[-1]['gold'], grain=rows[-1]['grain'],
                cpu=round(sum(r['cpu'] for r in rows[1:]),5), market=stats)


def both(pairs):
    summary = {}
    for arm in ARMS:
        all_runs = [p[arm] for p in pairs]
        if not all_runs:
            return {}
        totals = {k:sum(r[k] for r in all_runs) for k in all_runs[0] if k not in ('cpu','goods','market')}
        totals['cpu'] = round(median(r['cpu'] for r in all_runs),5)
        for k in ('goods','market'):
            totals[k] = sum((Counter(r[k]) for r in all_runs),Counter())
        summary[arm] = totals
    return summary


def gates(summary):
    a,b = [summary[k] for k in ARMS]
    return {**{k:b[k] <= max(1.05*a[k],a[k]+5) for k in ('unpaid','missing')},
            **{k:b[k] >= .98*a[k] for k in ('realms','small')},
            'cpu':b['cpu'] <= 1.10*a['cpu'],
            'orders':b['orders']>a['orders'], 'variety':len(b['goods'])>=len(a['goods'])+2}


def read(path):
    with gzip.open(path) as f:
        return json.load(f)


def report(arm_name, prior=None):
    prefix = '' if arm_name == 'candidate' else arm_name + '-'

    panel = json.loads((D/'survey.json').read_text())
    cases = Path(PLAN['cases']).read_text().splitlines()
    assert len(panel) == 30 and sorted(cases)==sorted(panel)
    survey = {}
    for record in panel.values():
        assert record['control']['bids'].keys() == record['candidate']['bids'].keys()
    for mode in ARMS:
        cells = [entry for case in panel.values() for entry in case[mode]['bids'].values()]
        survey[mode] = dict(cells=len(cells),offers=sum(n>0 for n,_ in cells),multi=sum(h>1 for _,h in cells))
    pairs, pilot, excluded, losses = [],[],[],[]
    for case in cases:
        for seed in PLAN['seeds']:
            key = f'{case}_{seed}'
            runs = {}
            for arm in ARMS:
                folder = 'control' if arm == 'control' else arm_name
                path = D/folder/(key+'.json.gz')
                if not path.exists():
                    excluded.append([key,arm,'missing'])
                    continue
                obj = read(path)
                assert (obj['case'],obj['seed'],obj['arm']) == (case,seed,folder)
                if obj['status']!='complete' or len(obj['rows'])!=PLAN['turns']+1:
                    excluded.append([key,arm,obj['status'],len(obj['rows'])-1,obj.get('error','')])
                    continue
                assert len(obj['save'])==64
                assert all(row['gold'] >= 0 and row['grain'] >= 0 for row in obj['rows'])
                runs[arm] = obj['rows']
            if len(runs)<2:
                continue
            for row, other in zip(*runs.values(),strict=True):
                assert row['date']==other['date']
            for field in ('gold','grain','owners','missing','unpaid'):
                assert runs['control'][0][field]==runs['candidate'][0][field]
            result = dict(key=key,**{arm:case_totals(rows) for arm,rows in runs.items()})
            pairs.append(result)
            if result['control']['realms']-result['candidate']['realms']>=3:
                losses.append(key)
            if case in PILOT:
                pilot.append({arm:case_totals(rows[:37]) for arm,rows in runs.items()})
    totals = both(pairs)
    checks = gates(totals) if totals else {}
    checks['coverage'] = len(pairs)==60 and not excluded
    if prior:
        checks['relief'] = bool(prior['gates']['coverage'] and checks['coverage']
                                and totals['candidate']['missing'] < prior['totals']['candidate']['missing'])
    attempts = {}
    for path in sorted((D/'interrupted').glob('*.gz')):
        obj = read(path)
        rows = obj['rows']
        replay = read(D/'control'/path.name)['rows']
        for r,s in zip(rows,replay):
            assert {k:v for k,v in r.items() if k!='cpu'}=={k:v for k,v in s.items() if k!='cpu'}
        attempts[path.name] = dict(completePrefix=len(rows)-1, failure=obj['error'].splitlines()[-1])
    summary = dict(arm=arm_name,count=len(pairs), gates=checks, passed=all(checks.values()), survey=survey,
                   pilot=both(pilot), totals=totals, losses=losses, interrupted=attempts, unpaired=excluded)
    print(json.dumps({k:summary[k] for k in ('count','gates','totals','losses')},ensure_ascii=False))
    (D/(prefix+'summary.json')).write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    (D/(prefix+'pairs.json')).write_text(json.dumps(pairs,indent=2,sort_keys=True)+'\n')
    rows = ['# 逐局三年觀戰', '', '每欄依序為對照和候選。成交僅計跨勢力非糧工商交割，小勢力為開局僅有一至二城且期末仍持城的勢力。','',
            '| 劇本與種子 | 成交 | 成交品類 | 欠俸人次 | 缺餐城旬 | 期末勢力 | 小勢力存續 | CPU 秒 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for pair in pairs:
        def cell(k):
            values = (pair[a][k] for a in ARMS)
            return ' → '.join(str(len(v) if k=='goods' else round(v,2)) for v in values)
        rows.append('| '+' | '.join([pair['key'],*(cell(k) for k in
                    ('orders','goods','unpaid','missing','realms','small','cpu'))])+' |')
    (D/(prefix+'pairs.md')).write_text('\n'.join(rows)+'\n')


    return summary


def compare():
    panels = [json.loads((D/name).read_text()) for name in ('pairs.json','aid-pairs.json')]
    by_case = [{p['key']:p['candidate'] for p in pairs} for pairs in panels]
    rows = []
    for key in sorted(by_case[0].keys() & by_case[1].keys()):
        a,b = (p[key] for p in by_case)
        rows.append(dict(key=key, **{k:b[k]-a[k] for k in
                         ('missing','winter','unpaid','realms','small','orders','gold','grain')}))
    (D/'relief-deltas.json').write_text(json.dumps(rows,indent=2)+'\n')


if __name__ == '__main__':
    prior = report('candidate')
    if (D/'aid').exists():
        report('aid', prior)
        compare()
