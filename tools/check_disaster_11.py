"""Reproduce the paired 190 CE source and road sample in docs/disaster-11.md.

Run with python3 -B tools/check_disaster_11.py > /tmp/disaster-11.jsonl
Each line compares one complete seed-year, including all quiet years. The
digest on stderr covers the exact bytes emitted to stdout.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import road_disasters as rd, seismic_belts as belts
from remake.campaign import Catalog

YEAR = 190
PAIRS = 4096
SCENARIO = ROOT/'game/data/campaigns/190-01.json'


def sample(game, seed, version, cities):
    calendar = rd.calendar if version == rd.VERSION else belts.calendar
    for slot in sorted(calendar(seed, YEAR)):
        month, period = divmod(slot, 3)
        state = SimpleNamespace(seed=seed, year=YEAR, month=month+1, day=1+period*10,
                                turn=slot+1, cities=cities[month])
        closures, reports = rd._impacts(game, state, version)
        by_event = {}
        for row in closures:
            by_event.setdefault(row['id'], []).append([row['piece'], row['intensity'], row['end']-row['start']])
        if version == rd.VERSION:
            for row in closures:
                if row['id'] in by_event:
                    yield [slot, row['id'], row['magnitude'], row['towns'], by_event.pop(row['id'])]
        else:
            for d in reports:
                hits = by_event.pop(d['event'], [])
                assert len(hits) == d['roads'] == len({hit[0] for hit in hits})
                yield [slot, d['event'], d['magnitude'], d['towns'], hits, d['origin']]
        assert not by_event


def main():
    catalog = Catalog(SCENARIO)
    game = SimpleNamespace(catalog=catalog)
    cities = [catalog.active_city_ids(YEAR, m) for m in range(1, 13)]
    totals = [Counter(), Counter()]
    keys = Counter()
    digest = sha256()
    for seed in range(1, PAIRS+1):
        pair = [seed]
        for counter, version in zip(totals, (rd.VERSION, belts.VERSION)):
            rows = list(sample(game, seed, version, cities))
            pair.append(rows)
            counter['years'] += 1
            counter['events'] += len(rows)
            counter['quiet'] += int(not rows)
            for _, event, mag, towns, hits, *_ in rows:
                counter['M7+'] += int(mag >= 70)
                counter['with_cities'] += int(bool(towns))
                counter['with_roads'] += int(bool(hits))
                counter['strokes'] += len(hits)
                if version == belts.VERSION:
                    keys[event.split('-', 2)[2]] += 1
        raw = (json.dumps(pair, separators=(',', ':'), sort_keys=True)+'\n').encode()
        sys.stdout.buffer.write(raw)
        digest.update(raw)
    assert set(keys) == {b.key for b in belts.BELTS}
    print(json.dumps(dict(sha256=digest.hexdigest(), v1=totals[0], v2=totals[1],
                          sources=keys), sort_keys=True), file=sys.stderr)


if __name__ == '__main__':
    main()
