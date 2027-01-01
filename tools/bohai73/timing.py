"""Compare the same catalog, access, sailing rules and weather month in both editions."""
import csv
import json
from math import ceil
from collections import Counter
from pathlib import Path
from remake import bohai_channel, bohai_survey, route_hazards, survey_march
from remake.session import CampaignSession

out = Path('docs/verification/bohai73')
base = Path('game/data')
paths = [base/p for folder in ('campaigns','supplements')
         for p in json.loads((base/folder/'index.json').read_text())['catalogs']]
assert len(set(paths)) == 30
south = set(bohai_channel.ICE)
north = {'bohai:liaoxi:sea','bohai:liaodong:sea'}
excluded, rows = [], []
diffs = Counter()
segments = {}
services = {}
for path in paths:
    session = CampaignSession([path],record_journal=False)
    core = next(iter(session.catalogs.values()))
    for full, source in [(False,core),(True,session.world_catalog(core))]:
        old = survey_march.apply(source,prior_south=True)
        new = session.surveyed_catalog(source)
        assert session.surveyed_catalog(source) is new
        before, after = old.climate.routes,new.climate.routes
        assert set(before)==set(after)
        assert {k for k in before if before[k]!=after[k]} == south.intersection(before)
        active=set(new.data['active_cities'])
        for key in sorted(north|south):
            r=after.get(key)
            if not r or not {r['from'],r['to']} <= active:
                excluded.append([path.stem,int(full),key,'inactive endpoint'])
                continue
            for a,b in ((r['from'],r['to']),(r['to'],r['from'])):
                old_days, new_days=[],[]
                for month in range(1,13):
                    for cat,days in [(old,old_days),(new,new_days)]:
                        leg=route_hazards.evaluate_leg(cat.data,cat.climate.routes[key],a,b,month)
                        assert leg['days'] == route_hazards._python_evaluate_leg(
                            cat.data, cat.climate.routes[key], a, b, month)['days']
                        days.append(leg['days'])
                    if key in south:
                        # For diagnosis only. Sea time is rounded on the entire
                        # voyage, not separately on the western buoy approach.
                        rules = new.data['travel_rules']
                        flow = 'downstream' if a=='bohai' else 'upstream'
                        river_speed = rules['river_speeds']['yangtze'][flow]
                        sea_speed = (leg['hazard'] or {}).get('speed_km_per_day',rules['speeds']['sea'])
                        def hours(s):
                            return (s[0][1]/river_speed+s[1][1]/sea_speed)*24
                        oh,nh = hours(bohai_survey.SOUTH),hours(bohai_channel.SOUTH)
                        segments[flow,river_speed,sea_speed] = [round(x,3) for x in (oh,nh,oh-nh)]
                        old_sea,new_sea = before[key]['sea_km'],r['sea_km']
                        for cat,days,km in [(old,old_days,old_sea),(new,new_days,new_sea)]:
                            route = cat.climate.routes[key]
                            access = ceil((route['land_km']+route.get('altitude_km',0))/rules['speeds']['plain'])
                            inland = route['inland_days'][int(a!=route['from'])]
                            fixed = rules['embark_days']+route['bridge_days']+route['transfer_days']
                            assert days[-1] == access + inland + fixed + ceil(km/sea_speed)
                        services[key,a,b,sea_speed,old_sea,new_sea] = [round(24*((bohai_survey.SOUTH[0][1]-
                            bohai_channel.SOUTH[0][1])/river_speed+(old_sea-new_sea)/sea_speed),3),
                            old_days[-1],new_days[-1]]
                    diffs[new_days[-1]-old_days[-1]]+=1
                if key in south:
                    assert 10.3 <= before[key]['distance_km']-r['distance_km'] <= 10.7
                else:
                    assert old_days==new_days
                rows.append([path.stem,int(full),key,a,b,before[key]['distance_km'],r['distance_km'],
                             ','.join(map(str,old_days)),','.join(map(str,new_days))])
for name,head,table in [
    ('sailing','flow river_speed sea_speed old_hours new_hours saved_hours',
     [list(k)+v for k,v in sorted(segments.items())]),
    ('service_hours','service from to sea_speed old_sea_km new_sea_km unrounded_saved_hours old_days new_days',
     [list(k)+v for k,v in sorted(services.items())]),
    ('timing','opening full route from to old_km new_km old_days_jan_dec new_days_jan_dec',rows),
    ('unavailable','opening full route reason',excluded),
]:
    with (out/(name+'.tsv')).open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows([head.split(),*table])
print('directions',len(rows),'excluded',Counter(r[2]for r in excluded),'day changes',diffs)
assert len(rows)==1140
