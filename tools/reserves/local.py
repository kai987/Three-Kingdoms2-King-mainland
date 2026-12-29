"""Check location of the cash gaps and adequacy of grain cover on payroll day."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys
from summarize import PLAN, BASE, prior, output


def shortfall(trace, version, owner):
    amounts = Counter()
    towns = Counter()
    pool = defaultdict(Counter)
    for values in trace['rows']:
        row = dict(zip(trace['fields'],values,strict=True))
        # The opening is state.turn == 1, before any observer advance.
        date,k = row['turn']-1,row['city']
        if date<=36:
            continue
        if owner and row['owner']!=owner:
            continue
        needed = row['goldDue']
        covered,paid,issued = [row.get(x,0) for x in ('covered','paid','issued')]
        credit = row['credit']
        shortage = max(0, needed - row['gold'] - credit - covered)
        allowance = 12 * (row['mouth'] + row['grainDue'])
        disposable = row['free'] - row['workGrain']
        if version==2:
            assert covered<=max(0,needed-row['gold']-credit)
            assert paid*covered==0 and (not paid or row['gold'] >= 100+3*needed+row['workGold'])
            assert not (row['hardship'] and (paid or credit))
            assert not credit or disposable-row['inKindGrain']>=allowance//4
            if issued:
                assert credit<=needed*15//100 and disposable-row['inKindGrain']>=allowance
                assert issued==credit-max(0,needed-row['gold'])
            flow=pool[date,row['owner']]
            flow.update(covered=covered,paid=paid)
        if shortage:
            towns[k]+=shortage
        amounts.update(cityMonths=1,shortGold=shortage,shortGrain=max(0,row['grainDue']-row['grain']),
            due=needed,substitution=credit,paid=paid,covered=covered,issued=issued,
            aboveYear=max(0,disposable-allowance),free=row['free'])
    assert all(x['covered']==x['paid'] for x in pool.values())
    return dict(amounts,top=sorted(towns.items(),key=lambda x:(-x[1],x[0]))[:5])


def extra_replays(root, out, data):
    checks = {}
    for arm,names in (('winter',('18402/215-08','20810/219-07')),
                      ('districts',('18402/217-07','20810/219-07'))):
        checks[arm] = {}
        for name in names:
            seed,key = name.split('/')
            folder = root/arm/seed
            trace = json.loads((folder/(key+'.json')).read_text())
            doc = prior.compare.read(folder/'5'/(key+'.json.gz'),5,key,180)
            assert doc == prior.compare.read(root/'raw'/'final'/seed/'5'/(key+'.json.gz'),5,key,180)
            assert doc['save'] == trace['save']
            result = checks[arm][name] = Counter()
            if arm == 'winter':
                gaps = trace['gaps']
                assert len(gaps)==sum(r[4] for _,m,_,a in doc['rows'][1:] if m in (12,1,2) for r in a.values())
                assert len({(r['turn'],r['city']) for r in gaps})==len(gaps)
                for gap in gaps:
                    recent = gap['recent']
                    assert all(0<gap['turn']-r['turn']<=9 for r in recent)
                    result.update(gaps=1, recentRotation=int(any(r['issued'] for r in recent)),
                                  recentDonor=int(any(r['paid'] for r in recent)))
                continue
            assert len({m['turn'] for m in trace['months']}) == len(trace['months'])
            for month in trace['months']:
                if month['turn']-1 <= 36:
                    continue
                cities = month['cities']
                def total(field, keys):
                    return sum(cities[k][field] for k in keys)
                groups = month['districts']
                need, offer, paid = (total(field,cities) for field in ('need','offer','paid'))
                assert paid == total('covered',cities)
                if groups:
                    assert sorted(k for group in groups for k in group) == sorted(cities)
                    for group in groups:
                        assert total('paid',group)==total('covered',group)==min(
                            total('need',group),total('offer',group))
                else:
                    assert min(need,offer)==0
                result.update(months=1, unpaid=need-paid, isolated=min(need,offer)-paid,
                              insufficient=max(0,need-offer), paid=paid)
            assert result['unpaid'] == data[name]['followup']['shu']['shortGold']
            assert result['paid'] == data[name]['followup']['shu']['paid']
    prior.write(out/'trace.json',checks)


def main(root,out):
    out.mkdir(exist_ok=True,parents=True)
    data,identity = {},[]
    for name in PLAN['diagnosis']:
        seed,key=name.split('/')
        data[name]={}
        orig=prior.read(BASE,'candidate',int(seed),key)
        alt=prior.read(root/'raw','final',int(seed),key)
        python=prior.compare.read(root/'python'/seed/'5'/(key+'.json.gz'),5,key,180)
        assert python['rows']==orig['rows']
        identity.append([seed,key,'python',181,orig['save'],python['save'],int(python['save']==orig['save'])])
        for v,arm,expected in ((1,'diagnosis',orig),(2,'followup',alt)):
            trace=json.loads(gzip.decompress((root/arm/seed/(key+'.json.gz')).read_bytes()))
            native=prior.compare.read(root/arm/seed/'5'/(key+'.json.gz'),5,key,180)
            assert trace['control']==trace['save']==expected['save']==native['save']
            assert native['rows']==expected['rows']
            assert len({(r[0],r[2]) for r in trace['rows']})==len(trace['rows'])
            assert {r[0]-1 for r in trace['rows']} == set(range(3,181,3))
            identity.append([seed,key,'rust-v'+str(v),181,expected['save'],native['save'],1])
            data[name][arm]=dict(world=shortfall(trace,v,None),shu=shortfall(trace,v,'shu'))
            if v == 2:
                rows = expected['counters'][37:]
                for field, counter in (('shortGold','shuMissing'), ('covered','shuCovered')):
                    assert data[name][arm]['shu'].get(field,0) == sum(r.get(counter,0) for r in rows)
    prior.write(out/'local.json',data)
    output(out/'replays.csv','seed key engine pairedFrames control replay sameSave'.split(),identity)
    extra_replays(root,out,data)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
