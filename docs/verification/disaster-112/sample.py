"""Print paired runoff observations and monthly event counts as JSON lines."""
from collections import Counter
import json
from pathlib import Path
from types import SimpleNamespace

from remake.campaign import Catalog
from remake import linked_weather as linked, regional_hazards as hazards

catalog = Catalog(Path('game/data/campaigns/208-10.json'))
active = set(catalog.data['active_cities'])
print(json.dumps(dict(catalog=catalog.sha256, cities=len(active))))
seen = Counter()
paired = Counter()
for seed in range(1, 33):
    state = SimpleNamespace(seed=seed, extension={'road_disasters': {'version': 13}})
    data = hazards.empty()
    for turn in range(1, 37):
        year, m = divmod((turn-1)//3+9, 12)
        year += 208
        month = m+1
        day = (turn-1)%3*10 + 1
        if day == 1:
            counts, paid = Counter(), set()
        previous = data['history'][-1]['hits'] if data['history'] else {}
        exposed = {k:v['typhoon'] for k,v in previous.items()
                   if 'typhoon' in v and (k, 'flood') not in paid}
        if exposed:
            # Same city, time, rainfall, previous saturation, current weather
            # and payment history. Remove only the prior typhoon signal.
            alt = dict(data, history=list(data['history']), habitat=dict(data['habitat']))
            alt['history'][-1] = dict(hits={k:{h:n for h,n in v.items() if h != 'typhoon'}
                                            for k,v in previous.items()})
        date = year, month, day
        hazards.step(catalog, state, data, date, turn, active, {})
        hits = data['history'][-1]['hits']
        if exposed:
            def draw(*keys, limit=100):
                return hazards.roll(seed, turn, *keys, limit=limit)
            control = {k:{h:n for h,n in v.items() if h not in linked.WATER} for k,v in hits.items()}
            linked.water(catalog, alt, date, turn, active, control, draw)
            for k, level in sorted(exposed.items()):
                a = control.get(k, {}).get('flood', 0)
                b = hits.get(k, {}).get('flood', 0)
                paired.update(dict(total=1, baseline=int(bool(a)), linked=int(bool(b))))
                assert not a or b
                print(json.dumps(dict(seed=seed, turn=turn, city=k, typhoon=level, baseline=a, linked=b)))
        for city, kinds in hits.items():
            assert not set(linked.WATER) <= kinds.keys()
            for kind, level in kinds.items():
                if kind in linked.WATER:
                    assert (city, kind) not in paid
                    paid.add((city, kind))
                    seen[month, kind] += 1
                counts[kind + str(level)] += 1
        assert all(0 < n <= 100 for n in data['crop'].values())
        if day == 21:
            print(json.dumps(dict(seed=seed, year=year, month=month, counts=counts), sort_keys=True))
assert len(seen) == 24
assert paired['total'] and 5*(paired['linked'] - paired['baseline']) >= paired['total']
print(json.dumps(dict(pairs=paired, unmatched=0)))
