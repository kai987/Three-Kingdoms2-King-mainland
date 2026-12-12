"""City-to-city quotes within a single synchronous recovery scheduler phase."""

from math import isqrt

from . import grain_dispatch, market_pricing, regional_market, strategic_granary


class CityOfferCache:
    def __init__(self):
        self.lanes = {}
        self._sources = ()
        self._blocks = ()
        self._source_block = {}
        self._summaries = {}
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
        self._summaries.clear()

    def _drop_pair(self, source, target):
        self.lanes.pop((source, target), None)
        previous = self._summaries.get(target)
        if previous is not None:
            previous[2].pop(self._source_block.get(source), None)

    def _prepare_blocks(self, sources):
        # Contiguous blocks retain both budget order and first rejection order.
        # One changed source invalidates one block per destination. A square
        # root balances the number of blocks against the cost of rereading one.
        if sources != self._sources:
            self._sources = sources
            width = max(1, isqrt(len(sources)))
            self._blocks = tuple(sources[i:i+width] for i in range(0, len(sources), width))
            self._source_block = {s: i for i, block in enumerate(self._blocks) for s in block}
            self._summaries.clear()

    def _read_block(self, sources, demand, gates, missing):
        rows, counts = [], {}
        matched = demand
        for source in sources:
            entry = self.lanes.get((source, demand.target))
            if entry is None or entry[1] != gates or (entry[0] is not matched and entry[0] != demand):
                missing.append(source)
                continue
            matched = entry[0]
            if entry[2]:
                rows.extend(entry[2])
            if entry[3]:
                for reason, n in entry[3].items():
                    counts[reason] = counts.get(reason, 0) + n
        return rows, counts

    def replay(self, demand, gates):
        """Return valid offers in source order, their blockers and the exact missing lanes."""
        if not self.lanes:
            return [], {}, self._sources
        target = demand.target
        previous = self._summaries.get(target)
        if previous is None or previous[0] != demand or previous[1] != gates:
            previous = self._summaries[target] = demand, gates, {}
        summaries = previous[2]
        rows, counts, missing = [], {}, []
        for index, sources in enumerate(self._blocks):
            block = summaries.get(index)
            if block is None:
                before = len(missing)
                block = self._read_block(sources, demand, gates, missing)
                # A partial block must be revisited after its fresh rows arrive.
                if len(missing) == before:
                    summaries[index] = block
            rows.extend(block[0])
            for reason, n in block[1].items():
                counts[reason] = counts.get(reason, 0) + n
        return rows, counts, tuple(missing)

    def refresh(self, state, owner, plan):
        self._prepare_blocks(tuple(plan.budgets))
        # A bounded shipment history can also drop an unrelated reverse-route
        # blocker. Pending granary reservations affect both ends before launch.
        blocked = {('ordinary', a, b) for a, b in grain_dispatch._reverse_shipments(state, owner)}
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
        if self.dirty:
            affected = {self._source_block.get(key) for key in self.dirty}
            for key in self.dirty:
                self._summaries.pop(key, None)
            for _, _, summaries in self._summaries.values():
                for index in affected:
                    summaries.pop(index, None)
            self.lanes = {lane: entry for lane, entry in self.lanes.items()
                          if lane[0] not in self.dirty and lane[1] not in self.dirty}
            self.dirty.clear()
        self.plan = plan
