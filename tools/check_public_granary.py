"""Pair unchanged opening stocks with public granary v1 for every dated catalog."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import observer, public_granary as pg
from remake.campaign import Campaign, Catalog


def main():
    checksum = sha256()
    levels = Counter()
    count = total = lost = excess = 0
    data = ROOT/'game/data'
    paths = sorted(data/name for name in json.loads((data/'campaigns/index.json').read_text())['catalogs'])
    for path in paths:
        game = Campaign(Catalog(path), record_journal=False)
        state = game._new(observer.SEAT, 1)
        stocks = {key: city.grain for key, city in state.cities.items()}
        pg.configure(game, state, 1)
        pg.validate(game, state)
        seats = pg.headquarters(game, state)
        for key, city in sorted(state.cities.items()):
            info = pg.quote(game, state, city, seats)
            levels[info['level']] += 1
            total += city.grain
            lost += abs(stocks[key]-city.grain)
            excess += info['over']
            count += 1
            record = dict(scenario=path.stem, city=key, stock=stocks[key], after=city.grain,
                          grade=info['grade'], hq=info['headquarters'], level=info['level'],
                          capacity=info['capacity'])
            data = (json.dumps(record, sort_keys=True, separators=(',', ':'))+'\n').encode()
            checksum.update(data)
            sys.stdout.buffer.write(data)
    print(f'{len(paths)} scenarios, {count} cities, stock {total}, changed {lost}, excess {excess}, '
          f'levels {sorted(levels.items())}, sha256 {checksum.hexdigest()}', file=sys.stderr)
    if (len(paths), count, lost, excess) != (29, 4053, 0, 0):
        raise SystemExit('Unpaired cities or changed opening inventory')


if __name__ == '__main__':
    main()
