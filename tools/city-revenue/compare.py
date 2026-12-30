"""Run control and trial in separate interpreters. Build paired outputs from raw data."""
from collections import defaultdict
from pathlib import Path
import json
import sys
import time

ROOT = Path('docs/verification/city-revenue')
PLAN = json.loads((ROOT/'plan.json').read_text())
OUT = Path('build/city-revenue')


def run(variant):
    from remake.session import CampaignSession
    from remake.city_economy import monthly_income
    files = sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
    assert len(files)==PLAN['openings']
    options = json.loads(Path(PLAN['rules']).read_text()) | PLAN['options']
    if variant=='trial':
        options.update(PLAN['change'])
    starts, turns = {}, {}
    for path in files:
        session = CampaignSession([path],record_journal=False)
        for full in PLAN['worlds']:
            key = path.stem+'-'+str(int(full))
            v = session.command('new',dict(options,full_world=full,disaster_rules_version=20 if full else 19),session.revision)
            s = session.game.state
            rows = v['catalog']['city_development']['cities']
            starts[key] = {k:[c.gold,rows[k]['income']['gold']] for k,c in s.cities.items() if c.owner!='neutral'}
            if variant=='trial':
                for k,(_,expected) in starts[key].items():
                    r = s.extension['city_development']['cities'][k]
                    old,base = r['industry'],r['baseline']['industry']
                    r['industry'],r['baseline']['industry'] = 999,1
                    assert monthly_income(session.game,k,s)['gold']==expected,(key,k)
                    r['industry'],r['baseline']['industry'] = old,base
        if path.stem not in PLAN['windows']:
            continue
        for i in range(PLAN['windows'][path.stem]):
            begin = time.perf_counter()
            session.command('observe_turn',{},session.revision)
            ms = round(1000*(time.perf_counter()-begin))
            s = session.game.state
            by_owner = defaultdict(lambda:[0,0,0])
            activity = defaultdict(int)
            for k,c in s.cities.items():
                assert min(c.gold,c.grain)>=0
                if c.owner=='neutral':
                    continue
                amounts = by_owner[c.owner]
                amounts[0]+=c.gold
                amounts[1]+=c.grain
                amounts[2]+=1
                if variant=='trial' and s.day==1:
                    for name,amount in s.extension['city_revenue']['cities'][k]['previous'].items():
                        activity[name]+=amount
            turns[f'{path.stem}/{i+1}'] = dict(realms=by_owner,ms=ms,activity=activity)
        save=session.export_save(compact=True)
        session.load_save(save,session.revision)
        assert save==session.export_save(compact=True)
    (OUT/(variant+'.json')).write_text(json.dumps(dict(starts=starts,turns=turns),sort_keys=True,separators=(',',':'))+'\n')


def compare(directory):
    a,b=[json.loads((directory/(v+'.json')).read_text()) for v in ('control','trial')]
    assert a['starts'].keys()==b['starts'].keys() and len(a['starts'])==2*PLAN['openings']
    deviations = []
    for opening,base in a['starts'].items():
        trial = b['starts'][opening]
        assert base.keys()==trial.keys()
        for key,(gold,monthly) in base.items():
            assert gold==trial[key][0]
            if monthly!=trial[key][1]:
                deviations.append((opening,key,monthly,trial[key][1]))
    print('opening monthly forecast changes',len(deviations))
    for diff in deviations:
        print(*diff)
    print('openings',len(a['starts']),'pairs',sum(map(len,a['starts'].values())),'unmatched 0 opening cash discrepancies 0')
    assert a['turns'].keys()==b['turns'].keys() and len(a['turns'])==sum(PLAN['windows'].values())
    alerts=[]
    for key in sorted(a['turns'],key=lambda k:(k.split('/')[0],int(k.split('/')[1]))):
        left,right=[x['turns'][key]['realms'] for x in (a,b)]
        def check(name,x,y):
            for i,res in enumerate(('gold','grain')):
                threshold=PLAN['review']['worldStockPct' if name=='world' else 'factionStockPct']
                if abs(x[i]-y[i])*100>threshold*x[i]:
                    alerts.append((key,name,res,x[i],y[i]))
        for k in sorted(set(left)|set(right)):
            if k not in left or k not in right:
                alerts.append((key,k,'absent'))
            else:
                check(k,left[k],right[k])
        l,r=[list(map(sum,zip(*data.values()))) for data in (left,right)]
        check('world',l,r)
        print(key,l,r,b['turns'][key]['activity'])
    print('flags',len(alerts))
    for row in alerts:
        print(*row)


if __name__=='__main__':
    if sys.argv[1] in ('control','trial'):
        run(sys.argv[1])
    else:
        compare(Path(sys.argv[1]))
