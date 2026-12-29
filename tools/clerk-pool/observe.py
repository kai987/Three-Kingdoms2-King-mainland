"""Short integration check. No interventions or edited rosters."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import csv
import sys
from pathlib import Path

from remake.campaign import Campaign, Catalog, canonical
from remake import clerk_pool


def observe(options):
    case, seed = options
    g = Campaign(Catalog(Path('game/data/campaigns') / (case + '.json')))
    g.command('new', dict(faction='observer', seed=seed, households=True), 0)
    rows = []
    for tick in range(1, 37):
        g.command('observe_turn', {}, g.revision)
        s = g.state
        pool = s.extension['civil_staff']
        groups = clerk_pool.index(pool)
        main = [e['person']['id'] for items in groups.values() for e in items]
        waiting = [e['person']['id'] for shelf in pool.get('reserves', {}).values() for e in shelf['waiting']]
        limit = max(map(len, groups.values()), default=0)
        assert limit <= 10 and len(set(main + waiting)) == len(main) + len(waiting)
        assert not set(main + waiting).intersection(s.officers)
        save_digest = ''
        if tick % 12 == 0:
            save = g.export_save(compact=True)
            g.load_save(save, g.revision)
            assert save == g.export_save(compact=True)
            save_digest = sha256(canonical(save).encode()).hexdigest()
        rows.append(
            [
                case,
                seed,
                tick,
                s.year,
                s.month,
                s.day,
                len(main),
                len(waiting),
                limit,
                len(s.extension['households']['couples']),
                len(pool['people']),
                save_digest,
            ]
        )
    return rows


if __name__ == '__main__':
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(
        [
            'scenario',
            'seed',
            'tick',
            'year',
            'month',
            'day',
            'main',
            'waiting',
            'max_per_realm',
            'couples',
            'registered_clerks',
            'reload_sha256',
        ]
    )
    with ProcessPoolExecutor(max_workers=2) as workers:
        for report in workers.map(observe, [('184-02', 18402), ('208-10', 20810)]):
            out.writerows(report)
