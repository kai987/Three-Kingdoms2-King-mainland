"""Shared inputs for one faction's synchronous, read-only supply enumeration."""
from . import city_economy, domestic, facilities, historical_campaigns, logistics, staging_supply, transport_capacity


class RouteBook(dict):
    """Policy-indexed paths for one faction with one dated physical context."""
    facts = None


def route_book(game, state, owner, weather):
    """Directed paths shared across this owner's scheduling phases in a single AI turn."""
    phase = getattr(game, '_ai_routes', None)
    if weather is None or phase is None or phase[0] is not game.catalog.data:
        return None
    roads = game._known_routes(state)
    owners = {c.owner for c in state.cities.values()}
    transit = frozenset(f for f in owners if historical_campaigns.transit_allowed(state, owner, f))
    territory = tuple((key, city.owner) for key, city in state.cities.items())
    signature = (state.turn, territory, transit, transport_capacity.enabled(state, 'mode_aware_ai_policy'),
                 transport_capacity.enabled(state), transport_capacity.base_capacity(state))
    key = 'faction_supply_paths', owner
    record = phase[1].get(key)
    if record is None or record[0] is not roads or record[1] is not weather or record[2] != signature:
        record = phase[1][key] = roads, weather, signature, RouteBook()
    return record[3]


class SupplySources:
    def __init__(self, game, state, owner):
        self.cities = {key: city for key, city in state.cities.items() if city.owner == owner}
        self.activity = transport_capacity.activity(state)
        self.posts = domestic.appointments(state, owner)
        # Envoys and court visitors may still have troops in garrison. A market
        # escort and a military donor therefore need distinct absence sets.
        self.absent_troops = city_economy.absent_troops(game, state)
        self.absent_officers = game._march_ids(state) | facilities._battle_ids(state)
        self.assigned = {ident for row in state.extension['ai_strategy'].get(owner, {}).get('orders', ())
                         if row['march_id'] is None and row['departure_turn'] >= state.turn
                         for ident in row['officers']}
        self._blockers = {}
        self._escorts = {}
        self._policies = {}
        self._held = None
        self._free = {}

    def policy(self, state, city, *, automatic):
        """All automatic channels read the same policy until Pass.next_plan."""
        if not automatic:
            return state.extension['logistics']['cities'][city.id]['policy']
        if city.id not in self._policies:
            raw = state.extension['logistics']['cities'][city.id]['policy']
            self._policies[city.id] = transport_capacity.ai_policy(state, city.owner, raw, automatic=True)
        return self._policies[city.id]

    def unstaged(self, state, city):
        # Scope is one read, even on failed orders. Revalidate the active
        # bookings once and leave room, reserves and spending to each caller.
        if self._held is None:
            held = {}
            for row in staging_supply.active(state):
                key = row['city']
                held[key] = held.get(key, 0) + row['reserved']
            self._held = held
        return max(0, city.grain - self._held.get(city.id, 0))

    def free_grain(self, state, city):
        # The same staging, relay and granary commitments apply across
        # routes until next_plan discards this read after an order.
        if city.id not in self._free:
            self._free[city.id] = transport_capacity.current_grain(
                state, city, unstaged=self.unstaged(state, city))
        return self._free[city.id]

    def blocker(self, state, city):
        # This object belongs to one plan. Pass.next_plan discards it before
        # repricing after any order, including failed compound purchases.
        if city.id not in self._blockers:
            self._blockers[city.id] = transport_capacity.dispatch_blocker(state, city, self.activity)
        return self._blockers[city.id]

    def pick(self, game, state, city, policy, absent, locked, key):
        """Share automatic duty checks. Apply the channel's own absence and reservation rules."""
        if len(city.roster.officer_ids) <= policy['reserve_officers']:
            return None
        if city.id not in self._escorts:
            roster = tuple(i for i in city.roster.officer_ids
                           if state.officers[i].alive and state.officers[i].faction_id == city.owner)
            candidates = logistics._eligible(game, state, city, absent=(), automatic=True, capacity_checks=True)
            self._escorts[city.id] = roster, candidates, {}
        roster, candidates, ranked = self._escorts[city.id]
        if not candidates:
            return None
        spare = len(roster) - policy['reserve_officers']
        if spare <= 0 or (spare <= len(absent) and sum(i in absent for i in roster) >= spare):
            return None
        # Ranking is independent of the caller's absences and reservations.
        # Different channels may break ties differently for generated staff.
        if key not in ranked:
            ranked[key] = sorted(candidates, key=lambda i: (state.officers[i].troops, key(i)))
        for ident in ranked[key]:
            if ident not in absent and ident not in locked:
                return ident
        return None

    def lightest(self, game, state, city, policy, absent, locked, key, *, threatened=None):
        escort = self.pick(game, state, city, policy, absent, locked, key)
        # Defence checks only the remaining troop total. If removing the
        # lightest eligible escort fails, no heavier escort can pass.
        if escort is None or not logistics.escort_defence(
                game, state, city, [escort], threatened=threatened, absent=absent, capacity_checks=True):
            return None
        return escort
