"""Pair the 1.1 and 1.2 190 CE earthquake fields with a controlled city exposure."""
from collections import Counter
from hashlib import sha256
import json
import sys
from types import SimpleNamespace

from check_disaster_11 import Catalog, SCENARIO, PAIRS, YEAR, sample
from remake import quake_losses as q, seismic_belts

# Same pre-event exposure for every city. This isolates the hazard and
# mitigation terms from migration, owners, earlier shocks and the economy.
CONTROL = dict(stock=100000, residents=100000, preparedness=40, prior_damage=0, level=0)


def main():
    catalog = Catalog(SCENARIO)
    game = SimpleNamespace(catalog=catalog)
    cities = [catalog.active_city_ids(YEAR, month) for month in range(1, 13)]
    checksum = sha256()
    totals, hazards, first = Counter(), Counter(), {}
    for seed in range(1, PAIRS+1):
        left = list(sample(game, seed, seismic_belts.VERSION, cities))
        right = list(sample(game, seed, q.VERSION, cities))
        if left != right:
            raise ValueError(f'Unmatched seed {seed}')
        totals['pairs'] += 1
        totals['quiet'] += int(not right)
        results = []
        for slot, event, _, towns, roads, _ in right:
            totals['quakes'] += 1
            totals['closed'] += len(roads)
            assert len(towns) == len({key for key, _ in towns})
            exposures = []
            for key, degree in towns:
                month, day = slot//3+1, (slot%3)*10+1
                args = (catalog, seed, event, month, day, key, degree)
                plain = q.estimate(*args, **CONTROL)
                built = q.estimate(*args, **dict(CONTROL, level=3))
                ready = q.estimate(*args, **dict(CONTROL, preparedness=99))
                assert plain['secondary'] == built['secondary']
                assert 0 <= built['grain_loss'] <= plain['grain_loss'] <= CONTROL['stock']
                assert 0 <= plain['population_loss'] <= CONTROL['residents']
                assert 0 <= plain['damage_added'] <= 50
                assert plain['population_loss'] % 100 == 0
                assert all(ready[k] <= plain[k] for k in ('grain_loss', 'population_loss', 'damage_added'))
                totals['cities'] += 1
                totals['stock_loss'] += plain['grain_loss']
                totals['protected_loss'] += built['grain_loss']
                hazards[plain['secondary']] += 1
                first.setdefault(plain['secondary'], (seed, month, day, key, degree))
                exposures.append([key, degree, plain['secondary'], plain['grain_loss'], built['grain_loss'],
                                  plain['population_loss'], plain['damage_added'], ready['grain_loss']])
            results.append(exposures)
        row = [seed, left, right, results]
        data = (json.dumps(row, sort_keys=True, separators=(',', ':'))+'\n').encode()
        checksum.update(data)
        sys.stdout.buffer.write(data)
    print(dict(totals), dict(hazards), first, checksum.hexdigest(), file=sys.stderr)
    if totals['pairs'] != 4096 or totals['cities'] == 0 or totals['protected_loss'] >= totals['stock_loss']:
        raise SystemExit('Invalid sample or no protection observed')


if __name__ == '__main__':
    main()
