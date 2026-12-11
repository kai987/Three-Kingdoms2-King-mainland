"""City-to-city quotes within a single synchronous recovery scheduler phase."""

from . import grain_dispatch, market_pricing, regional_market, strategic_granary
from .transport_lane_index import LaneIndex


class CityOfferCache:
    def __init__(self):
        self.lanes = {}
        self.index = None
        self.budgets = {}
        self.roster_totals = {}
        self.economy_rows = {}
        self.plan = None
        self.dirty = set()
        self.blocked_pairs = set()
        self.holds = set()

    def after_order(self, row, success):
        # An ordinary dispatch or purchase touches two city endpoints. An
        # unsuccessful compound order can still have purchased or reserved
        # stock. Military, relay and personnel orders have wider effects.
        if success and row.channel in ('ordinary', 'local', 'granary', 'regional'):
            self.dirty.update((row.source, row.target))
            self.roster_totals.pop(row.source, None)
            self.roster_totals.pop(row.target, None)
            self.budgets.pop(row.source, None)
            self.budgets.pop(row.target, None)
            self.economy_rows.pop(row.source, None)
            self.economy_rows.pop(row.target, None)
        else:
            self.clear()

    def clear(self):
        self.roster_totals.clear()
        self.budgets.clear()
        self.economy_rows.clear()
        self.clear_lanes()

    def clear_lanes(self):
        self.lanes.clear()
        if self.index is not None:
            self.index.targets.clear()

    def refresh(self, state, owner, plan):
        # A bounded shipment history can also drop an unrelated reverse-route
        # blocker. Pending granary reservations affect both ends before launch.
        sources = tuple(plan.budgets)
        if self.plan is None:
            self.index = LaneIndex(sources) if not self.lanes else None
        elif self.index is not None and self.index.sources != sources:
            # Historical entries for departed/reintroduced cities may have different
            # demand bases. Continue from the live flat cache for the rest of this pass.
            self.index = None
        blocked = {('ordinary', a, b) for a, b in grain_dispatch._reverse_shipments(state, owner)}
        if market_pricing.stage(state) >= market_pricing.PROCUREMENT:
            blocked.update(('regional', r['source'], r['target'])
                           for r in market_pricing.pool(state)['orders'].values()
                           if r['owner'] == owner and r['purpose'] == 'procurement'
                           and (r['status'] in regional_market.PENDING or r['created'] == state.turn))
        for _, source, target in blocked ^ self.blocked_pairs:
            self.lanes.pop((source, target), None)
            if self.index is not None:
                self.index.discard_pair(source, target)
        self.blocked_pairs = blocked
        holds = {(r['source'], r['target'], r['id'], r['load'], r['rations'])
                 for r in strategic_granary.commitments(state) if r['owner'] == owner}
        for source, target, *_ in holds ^ self.holds:
            self.dirty.update((source, target))
        self.holds = holds
        if self.plan is not None:
            for key, budget in plan.budgets.items():
                if budget != self.plan.budgets.get(key) or plan.cities[key] != self.plan.cities.get(key):
                    self.dirty.add(key)
        if self.dirty:
            if self.index is not None:
                self.index.discard_cities(self.dirty)
            self.lanes = {lane: entry for lane, entry in self.lanes.items()
                          if lane[0] not in self.dirty and lane[1] not in self.dirty}
            self.dirty.clear()
        self.plan = plan
