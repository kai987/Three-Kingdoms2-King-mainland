"""Read-only measurements on actual faction phases; install only in a diagnostic process."""
from collections import Counter
from functools import wraps
import sys
from time import perf_counter

from remake import faction_economy, grain_dispatch, granary_planning, regional_market
from remake import transport_candidates as candidates, transport_coordination as coord
from remake.transport_offer_cache import CityOfferCache


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.install(coord, 'run', self.scheduler)
        self.install(coord, '_run_recovery', self.recovery)
        self.install(coord, 'observe', self.observe)
        for obj, name, key in (
            (faction_economy, 'plan', 'economy'), (coord, '_discover', 'discover'),
            (coord, '_timers', 'episodes'), (candidates.Pass, 'build', 'page'),
            (grain_dispatch, '_options', 'ordinary_options'),
            (granary_planning.Network, 'collect', 'granary_collect'),
            (regional_market.Planner, 'options', 'regional_options'),
            (regional_market.Planner, 'prepare_page', 'regional_prepare'),
            (coord, '_try_recovery', 'try'), (coord, 'select', 'select'),
            (coord, '_commit', 'commit'), (CityOfferCache, 'after_order', 'invalidate'),
        ):
            self.install(obj, name, lambda fn, key=key: self.timer(fn,key))

    def reset(self):
        self.rows = []
        self.guards = Counter()
        self.row = None
        self.stack = []

    def install(self, obj, name, wrap):
        original = getattr(obj, name)
        setattr(obj, name, wraps(original)(wrap(original)))

    def scheduler(self, fn):
        def run(game, state, owner, phase):
            count = len(self.rows)
            start = perf_counter()
            result = fn(game, state, owner, phase)
            if len(self.rows) == count:
                self.guards[owner, phase, 'calls'] += 1
                self.guards[owner, phase, 'ms'] += (perf_counter()-start)*1000
            return result
        return run

    def recovery(self, fn):
        def run(game, state, owner, phase):
            assert self.row is None
            row = dict(owner=owner,phase=phase,ms=Counter(),calls=Counter(),orders=[],pages=[])
            self.row = row
            start = perf_counter()
            try:
                return fn(game, state, owner, phase)
            finally:
                row['inclusive'] = (perf_counter()-start)*1000
                row['unwrapped'] = row['inclusive'] - sum(row['ms'].values())
                self.rows.append(row)
                self.row = None
        return run

    def observe(self, fn):
        def observed(event, state, **details):
            if self.row is not None:
                if event == 'scheduler':
                    self.row['counts'] = details
                    frame = sys._getframe(1).f_locals
                    self.row['termination'] = (frame['outcome'] or
                        ('no_actionable_demand' if not frame['actionable'] else 'pages_exhausted'))
                elif event in ('dispatch','dispatch_failed'):
                    keys = ('source','target','channel','books_used','reason','retained_purchase',
                            'source_gold_before','source_gold_after','source_grain_before','source_grain_after')
                    self.row['orders'].append({k:details.get(k) for k in keys})
            return fn(event,state,**details)
        return observed

    def timer(self, fn, key):
        def timed(*args, **kwargs):
            row = self.row
            if row is None:
                return fn(*args, **kwargs)
            row['calls'][key] += 1
            frame = [0.]
            self.stack.append(frame)
            start = perf_counter()
            try:
                result = fn(*args, **kwargs)
            finally:
                elapsed = (perf_counter()-start)*1000
                self.stack.pop()
                if self.stack:
                    self.stack[-1][0] += elapsed
                row['ms'][key] += elapsed-frame[0]
            if key=='page':
                row['pages'].append(dict(kinds=dict(Counter(d.kind for d in args[1])),
                                         channels=dict(Counter(c.channel for c in result))))
            return result
        return timed

    def finish(self):
        assert self.row is None and not self.stack
        return dict(phases=self.rows,guards=[
            dict(owner=o,phase=p,calls=v,ms=self.guards[o,p,'ms'])
            for (o,p,k),v in self.guards.items() if k=='calls'])
