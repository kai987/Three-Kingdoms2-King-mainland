"""Read-only facts at actual campaign transitions, outside the saved state."""
from . import logistics_strategy, march_supply, winter_travel

SCHEMA = 2


def observing():
    return logistics_strategy.observed()


def emit(state, event, **values):
    logistics_strategy.observe('road_'+event, state, event_schema=SCHEMA,
        rule=state.extension.get('route_safety_rules_version',0),
        mode=state.extension.get('route_safety_mode','off'),**values)


def march(state, row, action, *, city=None, battle=None, people=None, stored=0, lost=0, predecessor=None):
    # The caller has already performed the game action. Never infer a
    # conversion from comparing queue snapshots in different turns.
    if not observing():
        return
    supply=row['supply']
    crew=row['officers'] if people is None else people
    emit(state,'march_transition',action=action,unit_kind='march',unit_id=row['id'],
        owner=row['owner'],birth_turn=row['mission']['departure_turn'],source=row['source'],
        original_target=row['mission']['target'],journey_index=len(row['history']),
        departure_turn=row['departure_turn'],journey_source=row['journey_source'],
        target=row['target'],path=row['quote']['path'],city=city,battle_id=battle,
        location=march_supply.current_city(row),work=winter_travel.work(supply),
        clock=supply['clock_tick'],tick=(state.turn-1)*10,bag=supply['remaining'],
        credit_units=supply['credit_units'],hunger_losses=supply['lost'],
        stored_grain=stored,discarded_grain=lost,predecessor=predecessor,
        people=[dict(id=ident,owner=state.officers[ident].faction_id,
                     alive=state.officers[ident].alive,troops=state.officers[ident].troops) for ident in crew])


def battle_settlement(state,battle,report):
    if not observing():
        return
    officers={row['id'] for side in ('attackers','defenders') for row in battle[side]}
    homes={ident:city.id for city in state.cities.values() for ident in city.roster.officer_ids if ident in officers}
    successors={ident:row['id'] for row in state.extension['travel']['marches']
                if row.get('battle_return')==battle['id'] for ident in row['officers']}
    supply=battle['extended']['supply']
    emit(state,'battle_route_settled',battle_id=battle['id'],outcome=battle['outcome'],
        source=battle['source'],city=battle['target'],city_owner=state.cities[battle['target']].owner,
        tick=(state.turn-1)*10,settlement=report,days=supply['days'],
        consumed={side:row['consumed'] for side,row in supply['sides'].items()},
        people=[dict(id=ident,owner=state.officers[ident].faction_id,alive=state.officers[ident].alive,
                     troops=state.officers[ident].troops,city=homes.get(ident),
                     successor_march=successors.get(ident)) for ident in sorted(officers,key=str)])
