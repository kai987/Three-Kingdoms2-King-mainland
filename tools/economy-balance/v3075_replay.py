"""Replay a screened campaign save with exactly one optional rule difference."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import gzip
import json
from pathlib import Path

from common import Catalog, HeadlessCampaign, ROOT
from remake import logistics, logistics_strategy, personnel_reservation, transport_coordination
from remake.campaign import digest
from remake.march_core import backend_status
from v3075_screen import write


def run(source, label, output, enabled):
    facts = json.loads((source / (label + '.json')).read_text())
    packed = (source / (label + '.save.json.gz')).read_bytes()
    saved = json.loads(gzip.decompress(packed))
    game = HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/227-02.json'), record_journal=False)
    game.load_save(saved, 0)
    assert game.export_save(compact=True)['checksum'] == saved['checksum']
    if enabled:
        personnel_reservation.configure(game.state, personnel_reservation.VERSION)
    game.validate(game.state)
    cities = {facts['source'], facts['front'], facts['grain_city']}
    world = {row['turn']: row for row in json.loads((source / 'turns.json').read_text())}
    traces, snapshots = [], []
    amounts = Counter()

    def event(kind, row):
        if kind == 'city_meal_settled' and row['city'] in cities:
            if row['city'] == facts['grain_city']:
                amounts.update({k: row[k] for k in ('required_grain', 'paid_grain', 'missing_grain')})
        elif kind == 'road_march_transition' and any(p['id'] == facts['transfer'] for p in row['people']):
            pass
        elif kind in ('receipt', 'dispatch', 'dispatch_failed', 'personnel_reservation') and (
                row.get('target') in cities or row.get('source') in cities or row.get('convoy') == facts['convoy']):
            if kind == 'receipt' and row.get('convoy') == facts['convoy']:
                amounts['convoy_received'] += row['received']
        else:
            return
        traces.append(dict(event=kind, **row))

    with ExitStack() as stack:
        stack.enter_context(logistics_strategy.observing(event))
        stack.enter_context(transport_coordination.observing(event))
        for _ in range(12):
            game.command('observe_turn', {}, game.revision)
            state = game.state
            view = game.to_dict()
            view['extension'].pop(personnel_reservation.FIELD, None)
            hashed = digest(view)
            rng = [state.rng.state, state.rng.draws]
            anchor = world[state.turn]
            snapshots.append(dict(turn=state.turn, world=hashed, rng=rng,
                screen_equal=(hashed == anchor['world'] and rng == anchor['rng']),
                cities={k: dict(grain=state.cities[k].grain, gold=state.cities[k].gold,
                    present=logistics._present_count(game, state, state.cities[k]), owner=state.cities[k].owner)
                    for k in sorted(cities)}))
    write(output/(label+'.events.json.gz'), traces)
    write(output/(label+'.turns.json'), snapshots)
    return dict(case=label,enabled=enabled,backend=backend_status()['engine'],save_sha256=sha256(packed).hexdigest(),
                save_checksum=saved['checksum'],screen_equal=sum(s['screen_equal'] for s in snapshots),
                turns=len(snapshots),final_domain=snapshots[-1]['world'],events_digest=digest(traces),
                amounts=dict(amounts),substitutions=sum(row['event']=='personnel_reservation' for row in traces),
                original_deadline=facts['original_deadline'],first_tick=(facts['turn']-1)*10)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--candidate', action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    result = [run(args.source, case, args.output, args.candidate) for case in ('competition','urgent')]
    write(args.output/'report.json', result)
    print(result)
