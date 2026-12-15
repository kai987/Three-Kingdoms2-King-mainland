"""City-to-city quotes within a single synchronous recovery scheduler phase."""

from . import grain_dispatch, market_pricing, regional_market, strategic_granary


class _SourceRows:
    """Pre-route classifications for this recovery pass, never complete offers."""

    def __init__(self, duties):
        self.duties = duties
        self.ordinary = {}
        self.granary = {}
        self.regional = {}

    def discard(self, dirty):
        for key in dirty:
            self.ordinary.pop(key, None)
        # The other channels key their rows by (city, pricing options...).
        # Keep emergency releases and market stock protection separate.
        for table in (self.granary, self.regional):
            for key in tuple(table):
                if key[0] in dirty:
                    del table[key]


class CityOfferCache:
    def __init__(self):
        self.lanes = {}
        self.budgets = {}
        self.roster_totals = {}
        self.economy_rows = {}
        self.plan = None
        self.dirty = set()
        self.blocked_pairs = set()
        self.reverse = None
        self.holds = set()
        self.sources = None
        self._city_order = False

    def source_rows(self, state, owner, context):
        # A purchase or dispatch can use personnel at its endpoints. If
        # assignments changed across the faction, no prior crew is trusted.
        duties = (state.turn, owner, state.extension['leaders'].get(owner),
                  context.posts.get('civil'), context.posts.get('military'), context.assigned)
        if self.sources is not None and self.sources.duties != duties:
            self.clear_routes()
        if self.sources is None:
            self.sources = _SourceRows(duties)
        return self.sources

    def clear_routes(self):
        self.lanes.clear()
        self.sources = None
        self._city_order = False

    def after_order(self, row, success):
        # An ordinary dispatch or purchase touches two city endpoints. An
        # unsuccessful compound order can still have purchased or reserved
        # stock. Military, relay and personnel orders have wider effects.
        if success and row.channel in ('ordinary', 'local', 'granary', 'regional'):
            self._city_order = True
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
        self.clear_routes()
        self.plan = self.reverse = None

    def conflicts(self, state, quote):
        """Only purchases in this plan use the indexed, directional rule."""
        if quote['purpose'] != 'procurement' or self.plan is None or quote['owner'] != self.plan.owner:
            return regional_market.conflicts(state, quote)
        return ('regional', quote['source'], quote['target']) in self.blocked_pairs

    def refresh(self, state, owner, plan):
        # A bounded shipment history can also drop an unrelated reverse-route
        # blocker. Pending granary reservations affect both ends before launch.
        self.reverse = grain_dispatch._reverse_shipments(state, owner)
        blocked = {('ordinary', a, b) for a, b in self.reverse}
        if market_pricing.stage(state) >= market_pricing.PROCUREMENT:
            blocked.update(('regional', r['source'], r['target'])
                           for r in market_pricing.pool(state)['orders'].values()
                           if r['owner'] == owner and r['purpose'] == 'procurement'
                           and (r['status'] in regional_market.PENDING or r['created'] == state.turn))
        for _, source, target in blocked ^ self.blocked_pairs:
            self.lanes.pop((source, target), None)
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
        # Only a known city transaction is a bounded mutation. An
        # unannounced replan, a partial purchase or a broader order gets
        # new source rows. Never carry source data into another AI phase.
        if not self._city_order:
            self.sources = None
        self._city_order = False
        if self.dirty:
            if self.sources is not None:
                self.sources.discard(self.dirty)
            # Endpoints in an existing book belong to the prior plan.
            # Sparse changes need only touch the two directed rows per city.
            if self.plan is not None and 2*len(self.dirty)*len(self.plan.budgets) < len(self.lanes):
                for changed in self.dirty:
                    for other in self.plan.budgets:
                        self.lanes.pop((changed, other), None)
                        self.lanes.pop((other, changed), None)
            else:
                self.lanes = {lane: entry for lane, entry in self.lanes.items()
                              if lane[0] not in self.dirty and lane[1] not in self.dirty}
            self.dirty.clear()
        self.plan = plan
