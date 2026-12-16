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


class _Destination:
    """Ordered subsets of the existing lane cache for one demand and book gate."""

    __slots__ = ('demand', 'gates', 'valid', 'offers', 'blocked')

    def __init__(self, demand, gates):
        self.demand, self.gates = demand, gates
        self.valid = 0
        self.offers = {}
        self.blocked = {}

    def add(self, bit, rows, reasons):
        self.valid |= bit
        if rows:
            self.offers[bit] = rows
        if reasons:
            self.blocked[reasons] = self.blocked.get(reasons, 0) | bit

    def discard(self, bit, entry):
        self.valid &= ~bit
        if entry[2]:
            del self.offers[bit]
        if entry[3]:
            reasons = entry[3].ordered
            mask = self.blocked[reasons] & ~bit
            if mask:
                self.blocked[reasons] = mask
            else:
                del self.blocked[reasons]

    def replay(self, rows):
        for bit in sorted(self.offers):
            rows.extend(self.offers[bit])
        # An offer may have rejected alternatives. For each shared reason
        # sequence the first surviving source determines insertion order.
        totals = {}
        for reasons, mask in sorted(self.blocked.items(), key=lambda item: item[1] & -item[1]):
            n = mask.bit_count()
            for reason in reasons:
                totals[reason] = totals.get(reason, 0) + n
        return totals


class CityOfferCache:
    def __init__(self):
        self.lanes = {}
        self.destinations = {}
        self.order = None
        self.bits = {}
        self.full = 0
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

    def bind_sources(self, budgets):
        order = tuple(budgets)
        # An existing flat ledger can contain unindexed or returning
        # sources. Keep its per-lane demand and gate checks until reset.
        if self.lanes and (not self.destinations or order != self.order):
            self.destinations = None
        if order == self.order:
            return
        self.sources = None
        if not self.lanes:
            self.destinations = {}
        self.order = order
        self.bits = {source: 1 << i for i, source in enumerate(order)}
        self.full = (1 << len(order)) - 1

    def _drop_pair(self, source, target):
        entry = self.lanes.pop((source, target), None)
        if entry is not None and self.destinations:
            self.destinations[target].discard(self.bits[source], entry)

    def _flat(self, demand, gates, rows):
        missing, totals = [], {}
        for source in self.order:
            entry = self.lanes.get((source, demand.target))
            if entry is None or entry[1] != gates or entry[0] != demand:
                missing.append(source)
                continue
            rows.extend(entry[2])
            if entry[3]:
                for reason in entry[3].ordered:
                    totals[reason] = totals.get(reason, 0) + 1
        return tuple(missing), totals

    def read_destination(self, demand, gates, rows, missing):
        """Append reusable offers, then return ordered missing cities and blockers."""
        if self.destinations is None:
            return self._flat(demand, gates, rows)
        target = demand.target
        page = self.destinations.get(target)
        if page is None or page.gates != gates or page.demand != demand:
            # The caller immediately prices every missing source for this
            # destination before another page can be consulted.
            self.destinations[target] = _Destination(demand, gates)
            return self.order, None
        if not page.valid:
            return self.order, None
        absent = self.full ^ page.valid
        if absent not in missing:
            # Several demands usually lost exactly the same source cities.
            keys = []
            rest = absent
            while rest:
                bit = rest & -rest
                keys.append(self.order[bit.bit_length()-1])
                rest ^= bit
            missing[absent] = tuple(keys)
        return missing[absent], page.replay(rows)

    def clear_routes(self):
        self.lanes.clear()
        self.destinations = {}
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
        self.bind_sources(plan.budgets)
        self.reverse = grain_dispatch._reverse_shipments(state, owner)
        blocked = {('ordinary', a, b) for a, b in self.reverse}
        if market_pricing.stage(state) >= market_pricing.PROCUREMENT:
            blocked.update(('regional', r['source'], r['target'])
                           for r in market_pricing.pool(state)['orders'].values()
                           if r['owner'] == owner and r['purpose'] == 'procurement'
                           and (r['status'] in regional_market.PENDING or r['created'] == state.turn))
        for _, source, target in blocked ^ self.blocked_pairs:
            self._drop_pair(source, target)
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
            # Remove whole destinations first. Other columns lose only
            # affected sources. Their remaining entries preserve budget order.
            if self.destinations is not None:
                for changed in self.dirty:
                    if self.destinations.pop(changed, None) is not None:
                        for source in self.order:
                            self.lanes.pop((source, changed), None)
                for changed in self.dirty:
                    for target in self.destinations:
                        self._drop_pair(changed, target)
            else:
                self.lanes = {lane: entry for lane, entry in self.lanes.items()
                              if lane[0] not in self.dirty and lane[1] not in self.dirty}
            self.dirty.clear()
        self.plan = plan
