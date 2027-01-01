"""Pair new and replay prices on the same dated catalogs and all twelve departure months."""
import csv
import json
from collections import Counter
from math import ceil
from pathlib import Path
from unittest.mock import patch
from remake import outlet_survey, route_hazards, survey_march
from remake.session import CampaignSession

out=Path('docs/verification/outlets75')
root=Path('game/data')
paths=[root/p for folder in ('campaigns','supplements')
       for p in json.loads((root/folder/'index.json').read_text())['catalogs']]
assert len(set(paths))==30
keys=set(outlet_survey.REPLACEMENTS)
rows,skipped,delta=[],[],Counter()
for path in paths:
    session=CampaignSession([path],record_journal=False)
    core=next(iter(session.catalogs.values()))
    for full,base in enumerate([core, session.world_catalog(core)]):
        old=survey_march.apply(base,prior_outlets=True)
        with patch.object(survey_march,'price',wraps=survey_march.price) as spy:
            new=session.surveyed_catalog(base)
            assert session.surveyed_catalog(base) is new
            counts=Counter(c.args[0]['id'] for c in spy.call_args_list if c.args[0]['id'] in keys)
            assert all(n==1 for n in counts.values())
        a,b=old.climate.routes,new.climate.routes
        assert set(a)==set(b) and {k for k in a if a[k]!=b[k]}==keys.intersection(a)
        active=set(new.data['active_cities'])
        for k in sorted(keys):
            if k not in b or not {b[k]['from'],b[k]['to']}<=active:
                skipped.append([path.stem,full,k,'absent' if k not in b else 'inactive'])
                continue
            assert counts[k]==1 and b[k]['distance_km']<a[k]['distance_km']
            assert b[k].get('inland_days')==a[k].get('inland_days')
            for reverse in (0,1):
                start,end=(b[k]['from'],b[k]['to'])[::1-2*reverse]
                days=[[],[]]
                for month in range(1,13):
                    for cat,seq in zip((old,new),days):
                        r=cat.climate.routes[k]
                        rules=cat.data['travel_rules']
                        leg=route_hazards.evaluate_leg(cat.data,r,start,end,month)
                        speed=(leg['hazard'] or {}).get('speed_km_per_day',rules['speeds']['sea'])
                        access=ceil((r['land_km']+r.get('altitude_km',0))/rules['speeds']['plain'])
                        fixed=rules['embark_days']+r['bridge_days']+r['transfer_days']
                        expected=access+fixed+ceil(r['sea_km']/speed)+r.get('inland_days',[0,0])[reverse]
                        assert leg['days']==expected==route_hazards._python_evaluate_leg(cat.data,r,start,end,month)['days']
                        seq.append(expected)
                    assert days[1][-1]<=days[0][-1]
                    delta[days[0][-1]-days[1][-1]]+=1
                rows.append([path.stem,full,k,start,end,a[k]['distance_km'],b[k]['distance_km'],
                             *[','.join(map(str,d)) for d in days]])
for name,header,data in [('timing','opening full service source target old_km new_km old_days new_days',rows),
                         ('skipped','opening full service reason',skipped)]:
    with (out/(name+'.tsv')).open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows([header.split(),*data])
print(len(rows),len(skipped),dict(delta))
