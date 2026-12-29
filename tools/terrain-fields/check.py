"""Compare 60 openings, weather-independent physical times and crop constraints."""
from collections import Counter
import json,sys
from pathlib import Path
from remake import route_hazards
from remake.session import CampaignSession
from catalogs import files
mode=sys.argv[1]
# Calibration controls run in their own interpreter, never on the live state.
if mode.endswith('-crop-only') or mode=='fields-initial':
    from remake import farmland
    farmland.GRAZING = {}
    if mode=='fields-initial':
        farmland.YIELD_DIVISOR = 20_000_000
    mode=mode.split('-')[0]
assert mode in ('base','fields','march','combined')
fields = mode in ('fields','combined')
march = mode in ('march','combined')
if march:
    from remake import terrain_march
rules=json.loads(Path('docs/verification/map-567/rules.json').read_text())
print('opening world cities roads legs days grain residents deficit field_km2 max_km2'.replace(' ','\t'))
saves=Path('build/terrain-fields/saves')
saves.mkdir(exist_ok=True)
for file in files:
    for full in (False,True):
        ss=CampaignSession([file],record_journal=False)
        options=dict(rules,seed=18402,faction='observer',agriculture=5,cattle_freight=True,industry=8,full_world=full)
        if fields: options['farmland']=True
        if march: options['terrain_march']=True
        v=ss.command('new',options,0)
        g=ss.game
        s=g.state
        metrics=v['catalog']['city_agriculture']
        balances=v['catalog']['city_grain_balance']
        t=Counter()
        for k,c in s.cities.items():
            a=metrics[k]
            if fields:
                f=a['fields']
                assert 0<=f['worked']<=f['area']<=f['limit']<=f['district']
                assert a['land']<=f['grade_limit']
                assert f['farm']+f['pasture']==f['area']
                assert f['farm']<=f['farm_cap'] and f['pasture']<=f['pasture_cap']
                assert (f['system']!='pasture') or (not f['farm'] and not a['farming'].get('choices'))
                t['km']+=f['area']
                t['limit']+=f['limit']
            if c.owner!='neutral':
                t['grain']+=balances[k]['production']
                t['residents']+=a['population']
                t['gap']+=int(balances[k]['production']<balances[k]['civilian'])
        for r in g._known_routes(s):
            if r['mode']!='land':continue
            t['roads']+=1
            for a,b in ((r['from'],r['to']),(r['to'],r['from'])):
                if not route_hazards.route_allowed(g.catalog.data,r,a,b):continue
                leg=route_hazards.evaluate_leg(g.catalog.data,r,a,b,s.month)
                if march:
                    leg=terrain_march.price(g.catalog.data,r,leg,s.month,terrain_march.STANDARD)
                    assert sum(row[0] for row in leg['terrain_time'].values())==round(1000*r['distance_km'])
                    assert leg['days']>r.get('bridge_days',0)
                t['legs']+=1
                t['days']+=leg['days']
        snap=ss.export_save(compact=True)
        old=saves/f'{file.stem}-{int(full)}.json'
        if mode=='base':
            old.write_text(json.dumps(snap,ensure_ascii=False))
        if mode=='combined':
            ss.load_save(snap,ss.revision)
            assert snap==ss.export_save(compact=True)
            prior=json.loads(old.read_text())
            ss.load_save(prior,ss.revision)
            from remake.compact_save import unpack
            before=unpack(prior)['state']
            for city in before['cities'].values():
                assert city['roster']['rules']['city_officer_capacity']==99
                city['roster']['rules']['city_officer_capacity']=100
            assert before==ss.export_save()['state']
        print(file.stem,int(full),len(s.cities),*[t[name] for name in ('roads','legs','days','grain','residents','gap','km','limit')],sep='\t',flush=True)
