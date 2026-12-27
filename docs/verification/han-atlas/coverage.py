"""Regenerate the city table and check all opening projections from this checkout."""
from collections import Counter
from hashlib import sha256
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'source'))
from remake import agriculture, economic_regions, industry, strategy_economy
from remake.map_presentation import city_names
sys.path.insert(0, str(ROOT / 'game'))
from build_locales import convert
from remake.session import CampaignSession

OUT = ROOT / 'build/han-atlas'
OUT.mkdir(exist_ok=True, parents=True)
names = dict(horses='馬匹', iron='鐵材', tools='農具', timber='木材', silk='絲帛', tea='茶葉',
             salt='鹽', spice='香料', rattan='藤材', hide='皮革', catapult='霹靂車', shield='甲盾',
             vine='藤甲（假想）', bow='連弩', woodox='木牛', horsecart='流馬', brocade='蜀錦')
products = dict(names, iron='鐵器')
stages = json.loads((ROOT / 'game/locales/zh-hant.json').read_text())['stages']


def traditional(name):
    for stage in stages:
        name = convert(name, stage)
    return name


totals = []
inputs = {}
with (OUT / 'cities-184.csv').open('w', encoding='utf-8-sig', newline='') as f:
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow(['184 年二月全域城名', '經濟區', '原有工坊', '地域原料', '工藝優勢', '馬種',
                     '每季馬產上限（批）', '耕牛產地', '造船優勢', '城池 ID'])
    data = ROOT / 'game/data'
    for name in [item for group in ('campaigns', 'supplements')
                 for item in json.loads((data / group / 'index.json').read_text())['catalogs']]:
        source = data / name
        inputs[name] = sha256(source.read_bytes()).hexdigest()
        session = CampaignSession([source], record_journal=False)
        base = session.game.catalog
        for scope, catalog in [('core', base), ('world', session.world_catalog(base))]:
            year, month = catalog.data['start_year'], catalog.data['start_month']
            active = catalog.active_city_ids(year, month)
            lookup = catalog.local_products
            labels = city_names(catalog, year, month)
            assert set(lookup) == set(catalog.map_cities)
            assert len(set(active)) == len(active)
            counts = Counter()
            for key in active:
                row = lookup[key]
                rank, raw, crafts, ship = industry.region(key)
                assert row == dict(product=strategy_economy.product(key), raw=list(raw), crafts=list(crafts),
                                   horses=rank, pony=key in industry.PONY, oxen=key in agriculture.OX_DISTRICTS,
                                   shipwright=ship)
                counts.update(raw)
                counts.update({f'horse{rank}': int(rank > 0), 'oxen': int(row['oxen']), 'shipyard': int(ship)})
                if source.stem == '184-02' and scope == 'world':
                    writer.writerow([traditional(labels[key]), economic_regions.REGIONS[economic_regions.region(key)][0],
                                     products[row['product']], '、'.join(map(names.get, raw)), '、'.join(map(names.get, crafts)),
                                     '馱馬' if row['pony'] else '軍馬' if rank else '', rank,
                                     '是' if row['oxen'] else '', '是' if ship else '', key])
            totals.append(dict(scenario=source.stem, scope=scope, cities=len(active), **(+counts)))
assert len(inputs) == 30 and len(totals) == 60
first = totals[1]
assert [first[k] for k in ('cities','iron','salt','oxen','horse3','horse2','horse1')]==[207,46,7,63,31,9,6]
result = dict(openings=len(inputs),views=len(totals),cities=sum(row['cities'] for row in totals))
print(result,first)
(OUT / 'coverage.json').write_text(json.dumps(dict(summary=result, inputs=inputs, totals=totals),
                                             ensure_ascii=False, indent=2)+'\n')
