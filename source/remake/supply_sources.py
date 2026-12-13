"""Shared inputs for one faction's synchronous, read-only supply enumeration."""
from . import city_economy, domestic, facilities, historical_campaigns, logistics, transport_capacity


def route_book(game, state, owner, weather):
    """Directed paths shared across this owner's scheduling phases in a single AI turn."""
    phase = getattr(game, '_ai_routes', None)
    if weather is None or phase is None or phase[0] is not game.catalog.data:
        return None
    roads = game._known_routes(state)
    owners = {c.owner for c in state.cities.values()}
    transit = frozenset(f for f in owners if historical_campaigns.transit_allowed(state, owner, f))
    territory = tuple((key, city.owner) for key, city in state.cities.items())
    signature = (state.turn, territory, transit, transport_capacity.enabled(state, 'mode_aware_ai_policy'))
    key = 'faction_supply_paths', owner
    record = phase[1].get(key)
    if record is None or record[0] is not roads or record[1] is not weather or record[2] != signature:
        record = phase[1][key] = roads, weather, signature, {}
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

    def blocker(self, state, city):
        # This object belongs to one plan. Pass.next_plan discards it before
        # repricing after any order, including failed compound purchases.
        if city.id not in self._blockers:
            self._blockers[city.id] = transport_capacity.dispatch_blocker(state, city, self.activity)
        return self._blockers[city.id]

    def lightest(self, game, state, city, policy, absent, locked, key, *, threatened=None):
        """Share automatic duty checks. Apply the channel's own absence and reservation rules."""
        if city.id not in self._escorts:
            roster = tuple(i for i in city.roster.officer_ids
                           if state.officers[i].alive and state.officers[i].faction_id == city.owner)
            candidates = logistics._eligible(game, state, city, absent=(), automatic=True, capacity_checks=True)
            self._escorts[city.id] = roster, candidates
        roster, candidates = self._escorts[city.id]
        if sum(i not in absent for i in roster) <= policy['reserve_officers']:
            return None
        escort = min((i for i in candidates if i not in absent and i not in locked),
                     key=lambda i: (state.officers[i].troops, key(i)), default=None)
        # Defence checks only the remaining troop total. If removing the
        # lightest eligible escort fails, no heavier escort can pass.
        if escort is None or not logistics.escort_defence(
                game, state, city, [escort], threatened=threatened, absent=absent, capacity_checks=True):
            return None
        return escort
