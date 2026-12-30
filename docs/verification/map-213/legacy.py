"""Recompute predecessor identities and restore an actual v2.12 voyage."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root/'source'))
from remake.campaign import Campaign, Catalog
from remake.march_core import using_backend

base = '1088499ad715d6de39e6020ad443bd4002d2906d'
# Check the entire stored closure/repair namespace, not only the ferry under test.
from remake.road_disasters import road_index
index = road_index()
prior_geometry = json.loads(subprocess.check_output(
    ['git', 'show', base+':game/config/route-geometry.json'], cwd=root))['routes']
slots = {}
from remake.map_211_legacy import EXTRA
for key, route in sorted(prior_geometry.items(), key=lambda kv:(kv[0] in EXTRA, kv[0])):
    for i, part in enumerate(route['parts']):
        if part['mode'] == 'land':
            for j, piece in enumerate(part['pieces']):
                token = sha256(f'{key}/{i}/{j}'.encode()).hexdigest()[:16]
                saved_id = slots.setdefault(piece['d'], token)
                assert index.curves[saved_id] == piece['d']
                assert saved_id in index.sections[key]
assert len(slots) == 530 and len(index.curves) == 530
records = {}
with TemporaryDirectory() as directory:
    for path in sorted((root/'game/data/campaigns').glob('[0-9]*.json')):
        original = subprocess.check_output(['git','show',base+':'+path.relative_to(root).as_posix()],cwd=root)
        current = Catalog(path)
        digest = sha256(original).hexdigest()
        assert digest in current.previous_catalog_hashes, path
        records[path.stem] = dict(previous=digest,current=current.sha256)
        prior_211 = subprocess.check_output(['git','show','cf82a2fad10762567bce98e7e8cb9187ac4ed2af:'+path.relative_to(root).as_posix()],cwd=root)
        records[path.stem]['v211'] = sha256(prior_211).hexdigest()
        assert records[path.stem]['v211'] in current.previous_catalog_hashes, path
        prior = subprocess.check_output(['git','show','ad2e67f434954bdb74cf8803986c1548f3b71673:'+path.relative_to(root).as_posix()],cwd=root)
        records[path.stem]['preview'] = sha256(prior).hexdigest()
        assert records[path.stem]['preview'] in current.previous_catalog_hashes, path
        if path.stem == '234-02':
            from remake.restore_routes import departure_quote
            from remake.route_hazards import evaluate_leg, route_allowed
            data = json.loads(original)
            earlier = subprocess.check_output(['git','show','7c1924cdc4834adb28eb913bdbd207f00e701abb:'+path.relative_to(root).as_posix()],cwd=root)
            assert sha256(earlier).hexdigest() in current.previous_catalog_hashes
            from remake.map_212_legacy import BRIDGES
            def flatten(d):
                return {r['id']:r for field in ('travel_routes','exploration_routes')
                        for row in d[field] for r in (row, *row.get('transit_variants', ()))}
            old_routes, new_routes = flatten(data), flatten(current.data)
            assert old_routes.keys() == new_routes.keys()
            records[path.stem]['preserved_pieces'] = len(slots)
            count, denied = 0, []
            with using_backend('python'):
                for key, bridges in BRIDGES.items():
                    route, previous = new_routes[key], old_routes[key]
                    assert previous['bridge_days'] == bridges != route['bridge_days']
                    for a,b in ((route['from'],route['to']),(route['to'],route['from'])):
                        for month in range(1,13):
                            if not route_allowed(data,previous,a,b):
                                assert not route_allowed(current.data,route,a,b)
                                denied.append([key,a,b,month])
                                continue
                            old_quote = evaluate_leg(data,previous,a,b,month)
                            new_quote = evaluate_leg(current.data,route,a,b,month)
                            assert departure_quote(new_quote, old_quote) == old_quote, key
                            assert departure_quote(new_quote, new_quote) == new_quote
                            edited = dict(old_quote, days=old_quote['days']+1)
                            assert departure_quote(new_quote, edited) != edited
                            count += 1
            assert count+len(denied) == len(BRIDGES)*24 == 2400, count
            assert len(denied) == 12 and all(r[:3] == ['yinping:shujun:land','shujun','yinping'] for r in denied)
            records[path.stem]['forbidden'] = denied
            records[path.stem]['old_quotes'] = count
            # Exercise both deltas in sequence, including links whose
            # bridge count changed in both editions.
            predecessor = json.loads(prior_211)
            prior_legs = flatten(predecessor)
            count = 0
            with using_backend('python'):
                for key, previous in prior_legs.items():
                    route = new_routes[key]
                    if previous == route:
                        continue
                    for a,b in ((route['from'],route['to']),(route['to'],route['from'])):
                        if not route_allowed(predecessor,previous,a,b):
                            assert not route_allowed(current.data,route,a,b)
                            continue
                        for month in range(1,13):
                            old_quote = evaluate_leg(predecessor,previous,a,b,month)
                            new_quote = evaluate_leg(current.data,route,a,b,month)
                            assert departure_quote(new_quote, old_quote) == old_quote, key
                            count += 1
            records[path.stem]['v211_quotes'] = count
        if path.stem in ('234-02','263-05'):
            source,target,mode,change = (('anding','jincheng','land',4) if path.stem == '234-02'
                                         else ('liaodong','donglai','sea',0))
            old = Path(directory)/path.name
            old.write_bytes(original)
            with using_backend('python'):
                game = Campaign(Catalog(old))
                game.command('new',dict(faction='wei',seed=2026),0)
                officer = next(i for i in game.state.cities[source].roster.officer_ids
                               if game.state.officers[i].troops)
                game.command('transfer',dict(source=source,target=target,
                                             officers=[officer],route_mode=mode),game.revision)
                order, = game.state.extension['travel']['marches']
                saved = game.export_save()
                loaded = Campaign(current)
                loaded.load_save(saved,0)
                assert loaded.state.extension['travel']['marches'] == [order]
                reloaded = Campaign(current)
                reloaded.load_save(loaded.export_save(),0)
                assert reloaded.state.extension['travel']['marches'] == [order]
                quote = reloaded._travel_path(reloaded.state,source,target,'wei',mode)
                leg, = quote['routes']
                delta = quote['days'] - order['quote']['days']
                assert delta == change, (source, target, delta)
                records[path.stem].update(old_days=order['quote']['days'],new_days=quote['days'])
assert len(records)==29
print(json.dumps(records,indent=2))
