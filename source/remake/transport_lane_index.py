"""Derived indexes of valid quotes and ordered blocker contributions in one recovery pass."""


class TargetLanes:
    __slots__ = ('demand', 'gates', 'valid', 'positive', 'blockers')

    def __init__(self, demand, gates):
        self.demand = demand
        self.gates = gates
        self.valid = 0
        self.positive = {}
        self.blockers = {}

    def store(self, bit, offers, reasons):
        self.valid |= bit
        if offers:
            self.positive[bit] = offers
        if reasons:
            signature = tuple(reasons.items())
            self.blockers[signature] = self.blockers.get(signature, 0) | bit

    def discard(self, mask):
        if self.valid & mask:
            self.valid &= ~mask
            self.positive = {bit: rows for bit, rows in self.positive.items() if not bit & mask}
            self.blockers = {signature: bits & ~mask for signature, bits in self.blockers.items()
                             if bits & ~mask}

    def replay(self):
        # A signature's lowest surviving source bit determines when its keys first appear.
        # Use every lane's ordered reasons, including rejected alternatives of a positive lane.
        totals = {}
        for reasons, bits in sorted(self.blockers.items(), key=lambda pair: pair[1] & -pair[1]):
            occurrences = bits.bit_count()
            for reason, count in reasons:
                totals[reason] = totals.get(reason, 0) + occurrences * count
        offers = [offer for bit in sorted(self.positive) for offer in self.positive[bit]]
        return offers, totals


class LaneIndex:
    def __init__(self, sources):
        self.sources = sources
        self.bits = {source: 1 << i for i, source in enumerate(sources)}
        self.all_sources = (1 << len(sources)) - 1
        self.targets = {}

    def discard_pair(self, source, target):
        table = self.targets.get(target)
        if table is not None:
            table.discard(self.bits.get(source, 0))

    def discard_cities(self, cities):
        mask = 0
        for city in cities:
            self.targets.pop(city, None)
            mask |= self.bits.get(city, 0)
        if mask:
            for table in self.targets.values():
                table.discard(mask)

    def read(self, target, demand, gates):
        table = self.targets.get(target)
        if table is None or table.demand != demand or table.gates != gates:
            self.targets[target] = TargetLanes(demand, gates)
            return self.sources, (), ()
        missing = self.all_sources & ~table.valid
        if missing == self.all_sources:
            return self.sources, (), ()
        sources = []
        while missing:
            bit = missing & -missing
            sources.append(self.sources[bit.bit_length() - 1])
            missing ^= bit
        offers, reasons = table.replay()
        return tuple(sources), offers, reasons
