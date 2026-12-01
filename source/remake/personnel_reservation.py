"""One opt-in last-slot substitution in the 30412 regional purchase path."""
from . import command_books, historical_campaigns, logistics, logistics_strategy, march_supply
from . import strategic_granary, staging_supply, transport_capacity
from .errors import GameError

FIELD = 'personnel_reservation_rules_version'
VERSION = 3075


def supported(state):
    from . import transport_coordination
    return (logistics_strategy.staging(state) and transport_capacity.enabled(state, 'double_dispatch')
            and state.extension.get(transport_coordination.FIELD) == transport_coordination.CONSUMPTION)


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION) or version and not supported(state):
        raise GameError('操作参数无效。')
    if version:
        state.extension[FIELD] = version


def validate(state):
    if FIELD in state.extension and (type(state.extension[FIELD]) is not int
            or state.extension[FIELD] != VERSION or not supported(state)):
        raise ValueError('Invalid personnel reservation rules')


def free_stock(state, city, plan):
    free = max(0, city.grain - plan.budgets[city.id]['reserved_grain'])
    if strategic_granary.enabled(state, 'coordination'):
        return min(free, strategic_granary.protection(state, city, book=plan.commitments)['free'])
    return min(free, strategic_granary.available(state, city), staging_supply.available(state, city))


def compare(game, state, regional, choices, plan, now, books):
    demand = regional.demand
    if (demand.kind != 'city' or not demand.installments or demand.original_deadline <= now
            or regional.source == regional.target or len(regional.escorts) != 1):
        return None
    source, city = state.cities[regional.source], state.cities[regional.target]
    if source.owner != demand.owner or city.owner != demand.owner:
        return None
    local = next((row for row in choices if row.channel == 'local' and row.demand == demand
                  and row.source == city.id == row.target and row.load >= demand.remaining
                  and row.arrival == now and row.escorts), None)
    gold_floor = plan.budgets[city.id]['wage_gold'] + plan.commitments.amount(city.id, 'gold')
    if local and local.gold > city.gold - gold_floor:
        return None
    if not local or books < local.command_books + command_books.cost('transfer'):
        return None

    # Pay every installment, including gaps between bills, out of uncommitted physical stock.
    # No future harvest, conditional shipment, or previously credited inbound is spendable here.
    last = max(t for t, _ in demand.installments)
    timeline = plan.cities[city.id].timeline
    if not now < last <= now + len(timeline) * 10 or (last - now) % 10:
        return None
    due = sum(bill for _, bill, _ in timeline[:(last-now)//10])
    surplus = free_stock(state, city, plan) + local.load - due
    if not due or surplus < 0:
        return None
    policy = logistics._pool(state)['cities'][source.id]['policy']
    if (not policy['enabled'] or plan.budgets[source.id]['threatened']
            or historical_campaigns.hold_longyou_garrison(game, state, source)
            or any(getattr(source, key) < policy['reserve_' + key] for key in ('gold','reserves'))
            or logistics._present_count(game, state, source) != policy['reserve_officers'] + 1):
        return None
    front = logistics._target(game, state, source, policy)
    if (front is None or front.id in (city.id, source.id) or front.owner != source.owner
            or front not in logistics._fronts(game, state, source.owner)):
        return None
    staffing = logistics._transfer_staffing(game, state, source, front, policy)
    if (staffing['slots'] != 1 or (not plan.budgets[front.id]['threatened']
            and logistics._present_count(game, state, front) + staffing['inbound'] > 2)):
        return None
    mode, crew, reason = logistics.transfer_party(game, state, source, front, policy, 1)
    if reason:
        return None
    route = game._travel_path(state, source.id, front.id, source.owner, mode, adjacent=False, officers=crew)
    if not route or not logistics.safe_capacity_route(game, state, route) or logistics._dangerous(route, policy):
        return None
    bag = march_supply.estimate(state, crew, route, game=game, ordinary=True,
                                stock=staging_supply.available(state, source))
    floor = max(policy['reserve_grain'], plan.budgets[source.id]['minimum_export_floor'])
    if plan.budgets[source.id]['front']:
        floor = max(floor, plan.budgets[source.id]['safety_reserve'])
    if free_stock(state, source, plan) - bag < floor:
        return None
    # Preserve the other urgent action for which the allocator may have preferred
    # a regional bid. An ordinary shipment spends warehouse stock and travel food.
    busy = set(crew).union(local.escorts)
    for peer in choices:
        if peer.demand.key == demand.key or peer.demand.priority > 2 or not peer.original_effect:
            continue
        if (busy.intersection(peer.escorts)
                or peer.command_books + local.command_books + command_books.cost('transfer') > books):
            return None
        if peer.source == city.id and (peer.channel != 'ordinary'
                or peer.load + peer.rations > surplus or local.gold + peer.gold > city.gold - gold_floor):
            return None
    return local, front, crew, mode
