"""Paired integration check. Each side runs the same calendar without player orders."""

import csv, sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from hashlib import sha256
from remake.campaign import Campaign, Catalog, canonical
from remake import officer_bonds as r


def run(args):
    case, seed = args
    g = Campaign(Catalog(Path('game/data/campaigns') / (case + '.json')))
    g.command('new', dict(faction='observer', seed=seed, households=True, officer_bonds=True), 0)
    out = []
    for tick in range(1, 37):
        g.command('observe_turn', {}, g.revision)
        s = g.state
        data = r.graph(s)
        r.validate(s)
        counts = Counter(e['kind'] for e in data['edges'].values())
        digest = ''
        if tick % 12 == 0:
            saved = g.export_save(compact=True)
            g.load_save(saved, g.revision)
            assert saved == g.export_save(compact=True)
            digest = sha256(canonical(saved).encode()).hexdigest()
        values = [e['value'] for e in data['edges'].values()]
        out.append(
            [
                case,
                seed,
                tick,
                s.year,
                s.month,
                s.day,
                len(values),
                min(values),
                max(values),
                *[counts[k] for k in r.KINDS],
                len(r._married(s)),
                len(s.extension['households']['children']),
                digest,
            ]
        )
    return out


if __name__ == '__main__':
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(
        [
            'case',
            'seed',
            'tick',
            'year',
            'month',
            'day',
            'edges',
            'low',
            'high',
            *r.KINDS,
            'married',
            'children',
            'reload_sha256',
        ]
    )
    with ProcessPoolExecutor(max_workers=2) as pool:
        for report in pool.map(run, [('184-02', 18402), ('208-10', 20810)]):
            writer.writerows(report)
