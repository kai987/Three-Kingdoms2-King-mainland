"""Recompute predecessor identities and restore an actual v2.11 voyage."""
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

base = 'cf82a2fad10762567bce98e7e8cb9187ac4ed2af'
# Check the entire stored closure/repair namespace, not only the ferry under test.
from remake.road_disasters import road_index
index = road_index()
prior_geometry = json.loads(subprocess.check_output(
    ['git', 'show', base+':game/config/route-geometry.json'], cwd=root))['routes']
slots = {}
for key, route in sorted(prior_geometry.items()):
    for i, part in enumerate(route['parts']):
        if part['mode'] == 'land':
            for j, piece in enumerate(part['pieces']):
                token = sha256(f'{key}/{i}/{j}'.encode()).hexdigest()[:16]
                saved_id = slots.setdefault(piece['d'], token)
                assert index.curves[saved_id] == piece['d']
                assert saved_id in index.sections[key]
assert len(slots) == 514 and len(index.curves) == 530
records = {}
with TemporaryDirectory() as directory:
    for path in sorted((root/'game/data/campaigns').glob('[0-9]*.json')):
        original = subprocess.check_output(['git','show',base+':'+path.relative_to(root).as_posix()],cwd=root)
        current = Catalog(path)
        digest = sha256(original).hexdigest()
        assert digest in current.previous_catalog_hashes, path
        records[path.stem] = dict(previous=digest,current=current.sha256)
        prior = subprocess.check_output(['git','show','ad2e67f434954bdb74cf8803986c1548f3b71673:'+path.relative_to(root).as_posix()],cwd=root)
        records[path.stem]['preview'] = sha256(prior).hexdigest()
        assert records[path.stem]['preview'] in current.previous_catalog_hashes, path
        if path.stem == '234-02':
            from remake.restore_routes import departure_quote
            from remake.route_hazards import evaluate_leg
            data = json.loads(original)
            earlier = subprocess.check_output(['git','show','7c1924cdc4834adb28eb913bdbd207f00e701abb:'+path.relative_to(root).as_posix()],cwd=root)
            assert sha256(earlier).hexdigest() in current.previous_catalog_hashes
            old_routes = {r['id']:r for r in data['travel_routes']}
            for field in ('travel_routes','exploration_routes'):
                assert {r['id'] for r in data[field]} <= {r['id'] for r in current.data[field]}
            records[path.stem]['preserved_pieces'] = len(slots)
            count = 0
            with using_backend('python'):
                for route in current.data['travel_routes']:
                    previous = old_routes.get(route['id'])
                    if not previous or previous == route:
                        continue
                    for a,b in ((route['from'],route['to']),(route['to'],route['from'])):
                        for month in range(1,13):
                            old_quote = evaluate_leg(data,previous,a,b,month)
                            new_quote = evaluate_leg(current.data,route,a,b,month)
                            assert departure_quote(new_quote, old_quote) == old_quote
                            count += 1
            assert count == 36*24, count
            records[path.stem]['old_quotes'] = count
        if path.stem == '263-05':
            old = Path(directory)/path.name
            old.write_bytes(original)
            with using_backend('python'):
                game = Campaign(Catalog(old))
                game.command('new',dict(faction='wei',seed=2026),0)
                officer = next(i for i in game.state.cities['liaodong'].roster.officer_ids
                               if game.state.officers[i].troops)
                game.command('transfer',dict(source='liaodong',target='donglai',
                                             officers=[officer],route_mode='sea'),game.revision)
                order, = game.state.extension['travel']['marches']
                saved = game.export_save()
                loaded = Campaign(current)
                loaded.load_save(saved,0)
                assert loaded.state.extension['travel']['marches'] == [order]
                reloaded = Campaign(current)
                reloaded.load_save(loaded.export_save(),0)
                assert reloaded.state.extension['travel']['marches'] == [order]
                quote = reloaded._travel_path(reloaded.state,'liaodong','donglai','wei','sea')
                leg, = quote['routes']
                delta = quote['days'] - order['quote']['days']
                assert delta == 0
                records[path.stem].update(old_days=order['quote']['days'],new_days=quote['days'])
assert len(records)==29
print(json.dumps(records,indent=2))
