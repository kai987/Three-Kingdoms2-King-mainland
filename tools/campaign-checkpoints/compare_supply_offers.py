"""Replay the observer turn and count offers at the city pricing boundary."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from remake import command_books, transport_candidates, transport_coordination
from remake.campaign import digest
from remake.session import CampaignSession


def replay(path, turns):
    raw = path.read_bytes()
    save = json.loads(raw)
    scenario = save['scenario'].removeprefix('mainland')
    session = CampaignSession([Path('game/data/campaigns') / (scenario + '.json')], record_journal=False)
    session.load_save(save, 0)
    rows = []
    for _ in range(turns):
        fresh, counts = Counter(), Counter()
        events, orders = [], []
        price = transport_candidates.Pass._city_routes
        spend = command_books.spend
        report = session.game._report_ai

        def priced(*args, **kwargs):
            for offer in price(*args, **kwargs):
                fresh[offer.channel] += 1
                yield offer

        def paid(state, city, kind, **kwargs):
            amount = spend(state, city, kind, **kwargs)
            orders.append(('order', city.owner, city.id, kind, amount))
            return amount

        def action(state, city, kind, target=None):
            report(state, city, kind, target)
            orders.append(('action', city.owner, city.id, kind, target))

        def record(kind, event):
            if kind == 'scheduler':
                counts['considered'] += event.get('candidate_count', 0)
                counts['reused'] += event.get('reused_city_candidates', 0)
            else:
                events.append((kind, event))

        with (transport_coordination.observing(record), patch.object(transport_candidates.Pass, '_city_routes', priced),
              patch.object(command_books, 'spend', paid), patch.object(session.game, '_report_ai', action)):
            view = session.command('observe_turn', {}, session.revision)
        saved = session.export_save()
        rows.append(dict(turn=saved['state']['turn'], rng=saved['state']['rng'], view=digest(view),
                         save=saved['checksum'], orders=digest([orders, saved['state']['extension']['ai_strategy']]),
                         order_entries=len(orders), decisions=digest(events), fresh_city=dict(fresh),
                         considered=counts['considered'], reused=counts['reused']))
    return dict(checkpoint=sha256(raw).hexdigest(), rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('saves', type=Path, nargs='+')
    parser.add_argument('--turns', type=int, default=5)
    args = parser.parse_args()
    for path in args.saves:
        print(json.dumps(replay(path, args.turns)), flush=True)
