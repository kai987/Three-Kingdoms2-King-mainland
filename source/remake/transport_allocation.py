"""Bounded, deterministic allocation shared by live and shadow coordination."""
from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property


@dataclass(frozen=True)
class Candidate:
    demand: object
    channel: str
    source: str
    target: str
    escorts: tuple
    mode: str
    arrival: int
    conservative_arrival: int
    net: int
    conservative_net: int
    load: int
    rations: int
    days: int
    return_days: int
    command_books: int
    offer: object
    gold: int = 0
    followup_bounds: tuple[bool, int, int] | None = None

    @property
    def period(self):
        return self.days + (-self.days) % 10 + self.return_days + (-self.return_days) % 10

    @cached_property
    def original_effect(self):
        tick = self.conservative_arrival if self.demand.priority <= 2 else self.arrival
        deadline = self.demand.original_deadline
        timely = tick <= deadline if self.demand.kind in ('march', 'convoy') else tick < deadline
        return min(self.demand.after(tick), self.conservative_net) if timely else 0

    @cached_property
    def key(self):
        return self.demand.key, self.channel, self.source, self.target, self.mode, tuple(map(str, self.escorts))

    @cached_property
    def efficiency_rank(self):
        return _order(self, efficient=True)

    @cached_property
    def arrival_rank(self):
        return _order(self, efficient=False)


def order(candidate, *, efficient):
    return candidate.efficiency_rank if efficient else candidate.arrival_rank


def _order(candidate, *, efficient):
    demand = candidate.demand
    at = candidate.conservative_arrival if demand.priority <= 2 else candidate.arrival
    delivered = min(candidate.net, demand.after(at))
    if demand.kind == 'march' and not delivered:
        delivered = min(candidate.net, demand.remaining)
    saving = min(delivered, candidate.original_effect)
    if efficient:
        cycle = candidate.period + 10 if candidate.mode else 1
        units = max(1, len(candidate.escorts) * cycle)
        follow = (-Fraction(delivered, candidate.command_books), -Fraction(delivered, units),
                  candidate.load + candidate.rations - delivered, candidate.gold, candidate.arrival)
    else:
        follow = (candidate.arrival, candidate.load + candidate.rations, candidate.gold)
    return (demand.priority, not saving, demand.original_deadline, -saving,
            -Fraction(delivered, max(1, demand.remaining)), *follow, candidate.key)


def compatible(first, second, books):
    return (first.demand.key != second.demand.key and first.source != second.source
            and not set(first.escorts).intersection(second.escorts)
            and first.command_books + second.command_books <= books)


def _dispatch_rows(candidates):
    # Local indices preserve the distinction between numeric and generated
    # officer ids. The final key still follows Python's original string order.
    demands, sources, officers = {}, {}, {}
    ties = {key: i for i, key in enumerate(sorted({c.key for c in candidates}))}
    rows = []
    for c in candidates:
        d = c.demand
        at = c.conservative_arrival if d.priority <= 2 else c.arrival
        delivered = min(c.net, d.after(at))
        if d.kind == 'march' and not delivered:
            delivered = min(c.net, d.remaining)
        units = max(1, len(c.escorts) * (c.period + 10 if c.mode else 1))
        rows.append((d.priority, d.original_deadline, d.remaining, delivered, c.original_effect,
                     c.net, c.command_books, units, c.load + c.rations, c.gold, c.arrival,
                     demands.setdefault(d.key, len(demands)), sources.setdefault(c.source, len(sources)),
                     [officers.setdefault(i, len(officers)) for i in c.escorts], ties[c.key]))
    return rows


def select(candidates, books, *, efficient, reserve_for_orders=0):
    from . import ai_core
    if isinstance(candidates, (list, tuple)) and len(candidates) >= 4 and ai_core.enabled():
        index = ai_core.invoke('dispatch_offer', rows=_dispatch_rows(candidates), books=books,
                               reserve=reserve_for_orders, efficient=efficient)
        return None if index is None else candidates[index]
    return _select(candidates, books, efficient=efficient, reserve_for_orders=reserve_for_orders)


def _select(candidates, books, *, efficient, reserve_for_orders=0):
    usable = [row for row in candidates if row.command_books <=
              books - (reserve_for_orders if row.demand.priority >= 3 else 0)]
    if not usable:
        return None
    ranked = sorted(usable, key=lambda row: order(row, efficient=efficient))
    winner = ranked[0]
    if not efficient or winner.demand.priority > 2:
        return winner
    # One level of look-ahead. Preserve a later urgent target's sole escort
    # if the leading target has a comparable alternative in the same tier.
    peers = [row for row in ranked if row.demand.key == winner.demand.key
             and row.original_effect >= winner.original_effect
             and row.net >= winner.net]
    for row in ranked:
        if row.demand.priority > 2:
            break
        if (row.demand.key != winner.demand.key and row.original_effect and
                not compatible(winner, row, books)):
            alternatives = [peer for peer in peers if compatible(peer, row, books)]
            if alternatives:
                return alternatives[0]
    return winner
