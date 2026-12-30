"""Audit five observer turns per checkpoint. Use each revision's source via PYTHONPATH."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from remake import command_books, granary_planning, logistics, transport_candidates, winter_forecast, winter_travel
from remake.campaign import digest
from remake.session import CampaignSession

def replay(path, root, turns):
    raw = path.read_bytes()
    saved = json.loads(raw)
    chapter = saved['scenario'].removeprefix('mainland')
    session = CampaignSession([root / 'game/data/campaigns' / (chapter + '.json')], record_journal=False)
    session.load_save(saved, 0)
    rows = []
    for _ in range(turns):
        seen, counts, orders = {}, Counter(), []
        spend = command_books.spend
        report = session.game._report_ai
        def paid(state, city, kind, **kwargs):
            cost = spend(state, city, kind, **kwargs)
            orders.append(('order', city.owner, city.id, kind, cost))
            return cost
        def action(state, city, kind, target=None):
            report(state, city, kind, target)
            orders.append(('action', city.owner, city.id, kind, target))

        def watch(fn, name):
            def wrapped(game, state, quote, **kwargs):
                result = fn(game, state, quote, **kwargs)
                caller = sys._getframe(1)
                if caller.f_code is logistics.escort_rations.__code__:
                    role = 'outbound' if caller.f_locals['outward'] is quote else 'return'
                elif caller.f_code is transport_candidates.Pass.trip.__code__:
                    role = 'outbound' if caller.f_locals['quote'] is quote else 'return'
                elif caller.f_code is winter_forecast.trip.__code__:
                    role = 'outbound' if caller.f_locals['outbound'] is quote else 'return'
                elif caller.f_code is granary_planning._risk.__code__ and caller.f_back.f_code is granary_planning.Network._measure.__code__:
                    # With seasonal forecasting, collect() measures each outbound at
                    # departure and the reverse at the expected end of that journey.
                    role = 'return' if caller.f_locals['offset'] else 'outbound'
                else:
                    role = 'other'
                phase = getattr(game, '_ai_routes', None)
                if phase is None or state.phase != 'ai':
                    return result
                # Measure equal directed physical work and equal public weather within this turn.
                shape = tuple((leg['from'], leg['to'], leg['days'], winter_travel._parts_for_leg(game,leg),
                               tuple(seg['reach_id'] for seg in leg.get('river_segments', ()))) for leg in quote['routes'])
                key = (name, shape, tuple(quote['path']), state.year, state.month, state.day,
                       state.extension['winter_weather']['tick'], kwargs.get('start_in', 0),
                       kwargs.get('position', 0), kwargs.get('stop'), kwargs.get('conservative', False))
                counts[name, role, 'calls'] += 1
                if key in seen:
                    if seen[key] != result:
                        raise AssertionError((name, state.turn, 'unequal quote'))
                    counts[name, role, 'duplicates'] += 1
                else:
                    seen[key] = dict(result) if isinstance(result, dict) else result
                return result
            return wrapped
        with ExitStack() as stack:
            stack.enter_context(patch.object(command_books, 'spend', paid))
            stack.enter_context(patch.object(session.game, '_report_ai', action))
            for mod, name in ((winter_travel, 'forecast'), (winter_forecast, 'estimate')):
                stack.enter_context(patch.object(mod, name, watch(getattr(mod, name), name)))
                kernel = '_' + name + '_uncached'
                if hasattr(mod, kernel):
                    original = getattr(mod, kernel)
                    def count(game, state, *args, _fn=original, _name=name, **kwargs):
                        if getattr(game, '_ai_routes', None) and state.phase == 'ai':
                            counts[_name, 'all', 'computed'] += 1
                        return _fn(game, state, *args, **kwargs)
                    stack.enter_context(patch.object(mod,kernel,count))
            view = session.command('observe_turn', {}, session.revision)
        after = session.export_save()
        # A removed duplicate may change call counts. Compare the actual
        # distinct physical predictions across revisions independently of counts.
        predictions = sorted(digest([key, value]) for key, value in seen.items())
        rows.append(dict(predictions=digest(predictions), turn=after['state']['turn'], save=after['checksum'], view=digest(view),
                         rng=after['state']['rng'], orders=digest([orders,after['state']['extension']['ai_strategy']]),
                         order_count=len(orders), counts={'.'.join(k):v for k,v in sorted(counts.items())}))
    return dict(checkpoint=sha256(raw).hexdigest(), rows=rows)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('saves', type=Path, nargs='+')
    parser.add_argument('--turns',type=int,default=5)
    args = parser.parse_args()
    for path in args.saves:
        print(json.dumps(replay(path, Path.cwd(), args.turns)), flush=True)
