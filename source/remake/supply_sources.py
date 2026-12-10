"""Shared inputs for one faction's synchronous, read-only supply enumeration."""
from . import city_economy, domestic, facilities, historical_campaigns, transport_capacity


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
