"""Paired game seeds. Isolate precipitation from typhoon and snow feedback."""
from collections import Counter

from remake import linked_weather, regional_hazards, seismic_belts
from test_remake_coastal_passage import start


def sample(seeds):
    catalog = start().game.catalog
    cities = ('mathura', 'tamralipti', 'madurai', 'anuradhapura')
    japan = {'kyushu', 'kinki', 'nankai'}
    shocks, months = Counter(), Counter()
    for seed in seeds:
        for world in (False, True):
            for hits in seismic_belts.calendar(seed, 208, world).values():
                for quake in hits:
                    if quake.belt.key in japan:
                        shocks[world, quake.belt.key] += 1
        data = regional_hazards.empty()
        for turn in range(1, 37):
            month = 1 + (turn-1)//3
            date = 208, month, 1 + 10*((turn-1)%3)
            hits = {}

            def draw(*keys, limit):
                return regional_hazards.roll(seed, turn, *keys, limit=limit)

            linked_weather.water(catalog, data, date, turn, set(cities), hits, draw, regional=True)
            data['history'].append(dict(turn=turn, hits=hits))
            for city, row in hits.items():
                for kind in row:
                    months[city, month, kind] += 1
    for world in (False, True):
        print('world_belts', world, *(f'{k}={shocks[world,k]}' for k in sorted(japan)))
    print('city kind rainy_hits rainy_months dry_hits dry_months')
    for city in cities:
        wet = linked_weather.CLIMATE[city][1]
        for kind in ('flood', 'drought'):
            counts = [sum(months[city,m,kind] for m in range(1,13) if (m in wet) == rainy)
                      for rainy in (True,False)]
            print(city, kind, counts[0], len(wet)*len(seeds), counts[1], (12-len(wet))*len(seeds))
            assert (counts[0]*(12-len(wet)) > counts[1]*len(wet)) == (kind == 'flood')
    assert not any(shocks[False,k] for k in japan) and all(shocks[True,k] for k in japan)


if __name__ == '__main__':
    sample(range(1, 1001))
