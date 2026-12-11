"""Experimental city-only follow-up planning. Python retains the live budget and every payment."""
from contextlib import contextmanager
from contextvars import ContextVar
from . import ai_core, army_relief, grain_timing, granary_demand, logistics, monsoon_followup
from . import personnel_reservation, strategic_granary
from .transport_demands import Demand
from .officers import is_generated_ref

_active = ContextVar('resident_faction_recovery', default=None)
MAX_U32 = (1 << 32) - 1


def active():
    phase = _active.get()
    return phase if phase is not None and phase.handle is not None else None


def words(values):
    return all(type(n) is int and 0 <= n <= MAX_U32 for n in values)


@contextmanager
def phase(state, owner, stage):
    ledger = state.extension['transport_coordination']
    supported = (stage == 'followup' and state.extension['transport_coordination_rules_version'] == 30412
                 and ledger['efficiency'] and ledger['features'].get('diversity')
                 and grain_timing.POOL not in state.extension and not state.extension.get(monsoon_followup.FIELD)
                 and not state.extension.get(personnel_reservation.FIELD) and ai_core.enabled())
    context = Context() if supported else None
    token = _active.set(context)
    try:
        yield
    finally:
        try:
            if context is not None:
                context.close()
        finally:
            _active.reset(token)


class Context:
    def __init__(self):
        self.handle = ai_core.invoke('faction_recovery_v1', action='open')
        self.generation = 0
        self.known = {}
        self.bids = []
        self.pending = None

    def call(self, action, **fields):
        return ai_core.invoke('faction_recovery_v1', action=action, handle=self.handle,
                              generation=self.generation, **fields)

    def close(self):
        if self.handle is not None:
            if not self.call('close'):
                raise RuntimeError('Lost recovery context')
            self.handle = None
        self.known.clear()
        self.bids.clear()
        self.pending = None

    def shortages(self, game, state, plan):
        keys = list(plan.cities)
        if len(keys) > 512:
            self.close()
            return None
        cities = []
        for key in keys:
            forecast = plan.cities[key]
            grain = state.cities[key].grain
            stock = max(0, grain - plan.budgets[key]['reserved_grain'])
            docks = forecast.wharf_receipts
            receipts = bool(docks or any(item[2] for item in forecast.timeline))
            conditional = dict(forecast.conditional_receipts)
            if (receipts or any(x[1] for x in forecast.gaps)) and strategic_granary.enabled(state):
                for tick, amount in granary_demand.held_deliveries(game, state, plan, key):
                    conditional[tick] = conditional.get(tick, 0) + amount
            timeline = [(*item, docks.get(i, 0), conditional.get(i, 0))
                        for i, item in enumerate(forecast.timeline, 1)]
            if (not words((grain, stock)) or len(timeline)>128 or len(forecast.gaps)>128
                    or any(not words(item) for item in timeline)
                    or any(not words(item) for item in forecast.gaps)):
                self.close()
                return None
            cities.append(dict(stock=grain, cutoff_stock=stock, first_missing=bool(forecast.first_missing),
                               gaps=forecast.gaps, timeline=timeline, has_receipts=receipts,
                               has_conditional=bool(conditional)))
        records = self.call('demand', cities=cities, limit=logistics.LIMIT)
        now = army_relief._calendar_tick(state)
        rows = []
        for key, record in zip(keys, records, strict=True):
            if record is not None:
                ahead, priority, gross, remaining, conditional, gaps = record
                rows.append(Demand(plan.owner, 'city', key, priority, now + 10 * ahead, gross, remaining,
                                   gross - remaining, conditional, tuple((now + 10*t, v) for t, v in gaps),
                                   ('local', 'ordinary', 'granary', 'regional')))
        return rows

    def packet(self, row):
        demand = row.demand
        if demand.kind != 'city' or demand.plan_id is not None or row.followup_bounds:
            return None
        _, channel, source, target, mode, ids = row.key
        key = (demand.key, channel, source, target, mode, ids)
        values = dict(priority=demand.priority, original=demand.original_deadline, remaining=demand.remaining,
                      arrival=row.arrival, worst=row.conservative_arrival, net=row.net,
                      conservative=row.conservative_net, load=row.load, rations=row.rations, days=row.days,
                      back=row.return_days, books=row.command_books, gold=row.gold, deadline=demand.deadline)
        if (not words(values.values()) or not row.command_books or len(ids)>99
                or any(type(ident) is not int and not is_generated_ref(ident) for ident in row.escorts)
                or any(type(s) is not str or len(s.encode())>256 for s in (*key[:5], *ids))
                or len(demand.installments)>128 or any(not words(pair) for pair in demand.installments)):
            return None
        return dict(key=key, installments=demand.installments, **values)

    def page(self, results):
        groups, fresh = [], []
        for group in results.values():
            ids = []
            for row in group:
                code = self.known.get(id(row))
                if code is None:
                    packet = self.packet(row)
                    if packet is None or len(self.bids)>=4096:
                        self.close()
                        return None
                    code = len(self.bids)
                    self.known[id(row)] = code
                    self.bids.append(row)  # Keep the identity stable for the lifetime of this pass.
                    fresh.append(packet)
                ids.append(code)
            groups.append(ids)
        if sum(map(len,groups))>4096:
            self.close()
            return None
        kept = self.call('page', groups=groups, fresh=fresh)
        return [self.bids[i] for i in kept]

    def select(self, choices, books, reserve):
        if not words((books, reserve)) or len(choices)>4096:
            self.close()
            return NotImplemented
        ids = [self.known[id(row)] for row in choices]
        index = self.call('select', ids=ids, books=books, reserve=reserve)
        if index is None:
            return None
        self.pending = (self.generation, index)
        return self.bids[index]

    def verify(self, row, ticket):
        if ticket != self.pending or self.pending != (self.generation, self.known.get(id(row))):
            raise RuntimeError('Obsolete recovery proposal')

    def ack(self, row, ticket, success, spent, books):
        self.verify(row, ticket)
        result = 'paid' if success else 'spent' if spent else 'refused'
        next_generation = self.call('ack', selected=self.pending[1], outcome=result, books=books)
        if next_generation != self.generation + 1:
            raise RuntimeError('Unexpected recovery decision generation')
        self.generation = next_generation
        self.pending = None
        if not success:
            self.close()  # Continue from the actual mutation and current refused set.
