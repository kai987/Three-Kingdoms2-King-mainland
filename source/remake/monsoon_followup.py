"""Opt-in comparison of an additional risky sea shipment against payable land offers."""
from dataclasses import replace

from . import logistics, monsoon_cargo
from .errors import GameError
from .transport_allocation import order

FIELD = 'monsoon_followup_rules_version'
VERSION = 30810


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION) or (
            version and state.extension.get(monsoon_cargo.FIELD) != monsoon_cargo.VERSION):
        raise GameError('操作参数无效。')
    if version:
        state.extension[FIELD] = version


def validate(state):
    if FIELD in state.extension and (type(state.extension[FIELD]) is not int or
            state.extension[FIELD] != VERSION or state.extension.get(monsoon_cargo.FIELD) != monsoon_cargo.VERSION):
        raise ValueError('Invalid additional monsoon supply rule')


def receiving_targets(state, owner, plan):
    """Refresh after each real allocation. Blocked, unloaded or returned freight gives no credit."""
    live = {c['id']: c for c in state.extension['logistics']['convoys'] if c['owner'] == owner}
    return {city for city, forecast in plan.cities.items()
            if any(f['status'] == 'reliable' and f['net'] > 0 and f['convoy'] in live
                   and logistics.pending_monsoon(live[f['convoy']], f['cargo'])
                   for f in forecast.convoy_receipts)}


def describe(game, state, candidate, route):
    """Bounds apply only to an existing route quote and never read a hidden storm roll."""
    hazards = [leg['hazard'] for leg in route['routes'] if leg.get('hazard')]
    if not hazards:
        return replace(candidate, followup_bounds=(False, candidate.conservative_net, candidate.net))
    if any(h['kind'] == 'monsoon_storm' for h in hazards):
        projected = logistics.projected_grain(game, route, candidate.load, state=state)
        interval = monsoon_cargo.arrival_range(route, projected)
        return replace(candidate, followup_bounds=(True, interval['low'], interval['high']))
    return candidate


def alternative(winner, choices, *, efficient):
    bounds = winner.followup_bounds
    if not bounds or not bounds[0] or not winner.demand.installments:
        return winner
    deadline = winner.demand.installments[0][0]
    if winner.conservative_arrival >= deadline:
        return winner
    need = winner.demand.after(winner.conservative_arrival)
    alternatives = [r for r in choices if r.demand == winner.demand and r.followup_bounds
                    and not r.followup_bounds[0] and r.conservative_arrival <= winner.conservative_arrival
                    and min(need, r.followup_bounds[1]) > min(need, bounds[2])
                    and r.load <= winner.load and r.gold <= winner.gold and r.command_books <= winner.command_books
                    and r.rations <= winner.rations and len(r.escorts) <= len(winner.escorts)
                    and r.period * len(r.escorts) <= winner.period * len(winner.escorts)]
    return min(alternatives, key=lambda r: order(r, efficient=efficient), default=winner)
