"""Cargo range using only hazards disclosed by the route quotation."""
from .errors import GameError

FIELD = 'monsoon_cargo_rules_version'
VERSION = 3089


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION) or (
            version and state.extension.get('transport_coordination_rules_version') != 30412):
        raise GameError('操作参数无效。')
    if version:
        state.extension[FIELD] = version


def validate(state):
    if FIELD in state.extension and (type(state.extension[FIELD]) is not int
            or state.extension[FIELD] != VERSION or state.extension.get('transport_coordination_rules_version') != 30412):
        raise ValueError('Invalid monsoon cargo planning version')


def arrival_range(quote, projected):
    """Apply arrival hazards in settlement order, with one storm per entire voyage."""
    low = high = projected
    storm = False
    for leg in quote['routes']:
        hazard = leg.get('hazard')
        if not hazard:
            continue
        if hazard['kind'] == 'monsoon_storm':
            if storm:
                continue
            storm = True
            low = low * (100 - hazard['loss_percent_max']) // 100
            high = high * (100 - hazard['loss_percent_min']) // 100
        else:
            low = low * hazard['survival_numerator'] // hazard['survival_denominator']
            high = high * hazard['survival_numerator'] // hazard['survival_denominator']
    return dict(low=low, high=high) if storm else None


def shipment_view(game, state, row):
    """Return public quote facts for a visible city shipment; never inspect a rolled risk."""
    from . import logistics, strategic_granary
    if state.player not in ('observer', row['owner']) or row['target_march'] is not None or 'convoy_relief' in row:
        return None
    journey = row['journeys'][-1]
    if row['delivery_done']:
        if 'strategic' not in row:
            return None
        order = strategic_granary._order(state, row['strategic'])
        if not order or order['delivered_turn'] != state.turn:
            return None
        journey = row['journeys'][0]
        projected = order['expected_grain']
        target = order['target']
    else:
        if row['status'] != 'outbound' or logistics._arrived(journey) or not row['cargo']['grain']:
            return None
        if not any((leg.get('hazard') or {}).get('kind') == 'monsoon_storm' for leg in journey['quote']['routes']):
            return None
        projected = logistics.inbound_grain(game, row, state)
        if not projected:
            return None
        target = row['target']
    interval = arrival_range(journey['quote'], projected)
    if interval is None:
        return None
    credit_cap = interval['low'] if state.extension.get(FIELD) == VERSION else projected
    return dict(convoy=row['id'], target=target, order=row.get('strategic'), before_hazards=projected,
                credit_cap=None if row['delivery_done'] else credit_cap, interval=interval,
                received=row['delivered']['grain'] if row['delivery_done'] else None)
