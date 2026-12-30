"""Deterministic daily food, real checkpoints and auditable starvation."""
from . import grain_rotation
from copy import deepcopy
from . import coastal_passage, seismic_belts, plateau_march
from . import army_ration_budget, logistics_rules as rules, node_refill
from . import road_disasters, regional_hazards, seismic_field, transport_capacity, winter_travel, winter_weather
from .grain_units import denominator
from .historical_campaigns import transit_allowed
from .officers import OFFICER_TROOP_CAP

OFFICER_UNITS=100
LIMIT=100000000
MAX_DAILY_UNITS=LIMIT+99*(OFFICER_TROOP_CAP+OFFICER_UNITS)
MAX_TRAVELLING_SOLDIERS=LIMIT+99*OFFICER_TROOP_CAP
SCHEMA='tk2-segment-supply-v2'
WEIGHTED_SCHEMA='tk2-segment-supply-v3'
RETREAT_DAYS=10
_FIELDS={'schema','troops','officers','reserves','elapsed_days','route_days','loaded','received',
 'consumed','remaining','from_cargo','returned_to_cargo','credit_units','start_tick','clock_tick',
 'closed_tick','last_turn','waiting','shortage_days','shortage_streak','lost','retreat_requested',
 'refills','starvation','periods','ration_manifests'}
_WEIGHTED_FIELDS={'initial_credit','base_consumed'}


def cost(troops,officers,days,reserves=0):
    return ((troops+100*officers+reserves)*days + denominator() - 1)//denominator()


required_grain=cost


def book_version(supply):
    return rules.CURRENT if supply['schema']==WEIGHTED_SCHEMA else rules.LEGACY


def book_denominator(supply):
    return denominator() * (rules.RATION_SCALE if book_version(supply)==rules.CURRENT else 1)


def travel_rules(game):
    return game.catalog.data.get('travel_rules', {}) if game is not None else {}


def ration_units(state, ids, reserves=0):
    return sum(state.officers[i].troops for i in ids) + OFFICER_UNITS * len(ids) + reserves


def route_weight(quote, days, *, offset=0, game=None, version=rules.LEGACY):
    if version==rules.LEGACY:
        return days
    return rules.weight(rules.plan(quote, travel_rules(game)), offset, days)


def quote_supply(quote,total_troops,officer_count,reserves=0,*,game=None,version=rules.LEGACY,days=None,state=None):
    days=quote['days'] if days is None else days
    denominator_units=denominator() * (rules.RATION_SCALE if version==rules.CURRENT else 1)
    return rules.ceil_div((total_troops + OFFICER_UNITS*officer_count + reserves) *
                          quoted_weight(game,state,quote,days,version=version),denominator_units)


def quoted_weight(game,state,quote,days,*,offset=0,version=rules.CURRENT):
    if game is not None and version==rules.CURRENT and winter_weather.stage(state)>=2:
        return winter_travel.ration_weight(game,state,quote,position=offset*winter_travel.QUANTA,
                                          stop=(offset+days)*winter_travel.QUANTA)
    return route_weight(quote,days,offset=offset,game=game,version=version)


def next_supply_days(state,quote,owner,route_days=0):
    if 'routes' not in quote:return max(0,quote['days']-route_days)
    total=0
    for index,leg in enumerate(quote['routes']):
        total+=leg['days']
        if total>route_days and (state.cities[quote['path'][index+1]].owner==owner
                                or index==len(quote['routes'])-1):
            return total-route_days
    return 0


def initial_days(state,quote,owner=None):
    if 'path' not in quote:return quote['days']
    return next_supply_days(state,quote,owner or state.cities[quote['path'][0]].owner)


def estimate(state,ids,quote,reserves=0,*,game=None,version=None,ordinary=False,stock=None):
    version=rules.version(state) if version is None else version
    if ordinary and version == rules.CURRENT and army_ration_budget.supported(state) and 'path' in quote:
        owner = state.cities[quote['path'][0]].owner
        budget = army_ration_budget.segment(game, state, quote, owner)
        if budget is not None:
            units = ration_units(state, ids, reserves)
            divisor = denominator() * rules.RATION_SCALE
            return budget.need(units, divisor) if stock is None else budget.load(units, divisor, stock)
    return quote_supply(quote,sum(state.officers[i].troops for i in ids),len(ids),reserves,
                        version=version,game=game,days=initial_days(state,quote),state=state)


def remaining_requirement(game,state,journey,*,minimum_days=0,reserves=0):
    supply,quote=journey['supply'],journey['quote']
    progress=supply['route_days']
    days=next_supply_days(state,quote,journey['owner'],progress)
    version=book_version(supply)
    unit_scale=rules.RATION_SCALE if version==rules.CURRENT else 1
    travel_weight=route_weight(quote,days,offset=progress,game=game,version=version)
    travel_weight+=max(0,minimum_days-days)*unit_scale
    if 'winter' in supply:
        travel_weight=winter_travel.ration_weight(game,state,quote,position=winter_travel.work(supply),
            stop=(progress+days)*winter_travel.QUANTA,minimum=minimum_days)
    # Legacy rescue dispatches used the whole quoted ration even when the
    # receiving column already had fractional credit in its own bag.
    credit=supply['credit_units'] if version==rules.CURRENT else 0
    return max(0,rules.ceil_div(ration_units(state,journey['officers'],reserves)*travel_weight-credit,
                               book_denominator(supply)))


def create(state,ids,quote,reserves=0,*,game=None,from_cargo=False,initial_grain=None,previous=None,credit=0):
    version=rules.version(state) if previous is None else book_version(previous)
    loaded=estimate(state,ids,quote,reserves,game=game,version=version) if initial_grain is None else initial_grain
    tick=(state.turn-1)*10
    supply=dict(schema=SCHEMA,troops=sum(state.officers[i].troops for i in ids),officers=len(ids),
        reserves=reserves,elapsed_days=0,route_days=0,loaded=loaded,received=0,consumed=0,
        remaining=loaded,from_cargo=loaded if from_cargo else 0,returned_to_cargo=0,credit_units=0,
        start_tick=tick,clock_tick=tick,closed_tick=None,last_turn=state.turn,waiting=False,
        shortage_days=0,shortage_streak=0,lost=0,retreat_requested=False,refills=[],starvation=[],periods=[],
        ration_manifests=[dict(tick=tick+1,troops={str(i):state.officers[i].troops for i in ids},reserves=reserves)])
    if version==rules.CURRENT:
        credit=previous['credit_units'] if previous else credit
        supply.update(schema=WEIGHTED_SCHEMA,credit_units=credit,initial_credit=credit,base_consumed=0)
        if game is not None and winter_weather.stage(state)>=2:
            supply['winter']=dict(work=0,blocked=None)
    return supply


def current_city(journey):
    supply=journey['supply']
    dynamic=supply.get('winter')
    progress,scale=(dynamic['work'],winter_travel.QUANTA) if dynamic else (supply['route_days'],1)
    if progress==0:return journey['quote']['path'][0]
    total=0
    for index,leg in enumerate(journey['quote']['routes']):
        total+=leg['days']*scale
        if progress==total:return journey['quote']['path'][index+1]
        if progress<total:return None
    return journey['quote']['path'][-1] if progress==journey['quote']['days']*scale else None


def next_city(journey):
    supply=journey['supply']
    dynamic=supply.get('winter')
    progress,scale=(dynamic['work'],winter_travel.QUANTA) if dynamic else (supply['route_days'],1)
    total=0
    for index,leg in enumerate(journey['quote']['routes']):
        total+=leg['days']*scale
        if total>progress:return journey['quote']['path'][index+1]
    return None


def last_city(journey):
    supply=journey['supply']
    dynamic=supply.get('winter')
    progress,scale=(dynamic['work'],winter_travel.QUANTA) if dynamic else (supply['route_days'],1)
    total=0;found=journey['quote']['path'][0]
    for index,leg in enumerate(journey['quote']['routes']):
        total+=leg['days']*scale
        if total>progress:break
        found=journey['quote']['path'][index+1]
    return found


def receive(supply,grain,source_kind,source_id,turn):
    if type(grain)is not int or grain<0 or source_kind not in {'city','convoy','cargo','coast'}:
        raise ValueError('Invalid ration delivery')
    if not grain:return 0
    if supply['closed_tick'] is not None or supply['remaining']+grain>LIMIT:
        raise ValueError('Closed or overflowing ration inventory')
    supply['received']+=grain;supply['remaining']+=grain
    supply['refills'].append(dict(tick=supply['clock_tick'],turn=turn,kind=source_kind,
                                  source=source_id,grain=grain))
    return grain


def close(supply,turn):
    supply['closed_tick']=(turn-1)*10


def _meal(supply,units,weighted=None):
    divisor=book_denominator(supply)
    charge=units if weighted is None else units*weighted
    prior=supply['credit_units']
    used=min(supply['remaining'],rules.ceil_div(max(0,charge-prior),divisor))
    available=prior+used*divisor
    missing=max(0,charge-available)
    if weighted is not None:
        basic=units*rules.RATION_SCALE
        supply['base_consumed']+=min(used,rules.ceil_div(max(0,basic-prior),divisor))
    supply['credit_units']=max(0,available-charge)
    supply['remaining']-=used;supply['consumed']+=used;supply['elapsed_days']+=1
    if missing:
        supply['shortage_days']+=1;supply['shortage_streak']+=1
        if supply['shortage_streak']>=RETREAT_DAYS:supply['retreat_requested']=True
    else:supply['shortage_streak']=0
    return used,missing


def _record(supply,tick,meal):
    turn=(tick-1)//10+2
    if not supply['periods'] or supply['periods'][-1]['turn']!=turn:
        supply['periods'].append(dict(turn=turn,days=[]))
    supply['periods'][-1]['days'].append(meal)
    supply['clock_tick']=tick;supply['last_turn']=tick//10+1


def _completion_tick(supply,days):
    """The physical arrival day, independent of a mutable waiting flag."""
    if days==0:return supply['start_tick']
    initial = supply.get('road_start', 0)
    progress = initial // winter_travel.QUANTA
    if 'winter' in supply:
        progress = initial
        days *= winter_travel.QUANTA
    for index,period in enumerate(supply['periods']):
        for offset,meal in enumerate(period['days']):
            if meal is not None:progress+=meal[2]
            if progress>=days:return supply['start_tick']+index*10+offset+1
    return None


def _next_legal_refill(state, quote, owner, progress):
    distance = 0
    for leg in quote['routes']:
        distance += leg['days']
        if distance <= progress:
            continue
        holder = state.cities[leg['to']].owner
        if holder == owner:
            return leg['to']
        if not transit_allowed(state, owner, holder):
            break
    return None


def advance_unit(game,state,unit,journey,through_turn=None,*,unit_kind='march',cargo=None,
                 on_cargo_change=None,on_cargo_day=None,absolute_tick=None,parts=None,self_funded=False,
                 weather_parts=None,road_motion=None,node_meals=None,passes=None):
    supply=journey['supply'];quote=journey['quote']
    target=absolute_tick if absolute_tick is not None else ((through_turn or state.turn)-1)*10
    if supply['closed_tick'] is not None:return 0
    weighted=book_version(supply)==rules.CURRENT
    if weighted and parts is None:
        parts=rules.plan(quote,travel_rules(game))
    dynamic=supply.get('winter')
    if dynamic is not None and weather_parts is None:
        weather_parts=winter_travel.plan(game,quote,state)
    divisor=book_denominator(supply)
    from . import logistics_strategy, staging_supply, transport_coordination, transport_emergency, winter_transport
    emergency = unit_kind=='convoy' and transport_emergency.stage(state)
    convoy_safety=(unit_kind=='convoy' and not self_funded and (winter_transport.enabled(state) or emergency))
    has_staging=staging_supply.FIELD in getattr(state,'extension',{})
    shared_meals = (unit_kind == 'march' and hasattr(state, 'extension')
                    and transport_coordination.transit_protection(state, unit['owner']))
    next_calendar = shared_meals and transport_coordination.dated_transit_protection(state, unit['owner'])
    measured = logistics_strategy.observed()
    meal_floors = {}
    ordinary = (unit_kind == 'march' and cargo is None and not self_funded and road_motion is None
                and dynamic is not None and army_ration_budget.ordinary(state, unit))
    protect_nodes = (unit_kind == 'march' and cargo is None and not self_funded and road_motion is None
                     and dynamic is not None and weighted and node_refill.outbound(unit)
                     and (node_meals is not None or node_refill.supported(state)))
    coastal = seismic_belts.coastal(state) and any(r.get('mode') == 'sea' for r in quote.get('routes', ()))
    # No strategic order or disaster tick can intervene inside this meal batch.
    field_index = seismic_field.barriers(state) if seismic_field.enabled(state) else None
    if passes is None:
        passes=plateau_march.schedule(quote) if any(r.get('plateau') for r in quote.get('routes',())) else {}
    spent=0
    for tick in range(supply['clock_tick']+1,target+1):
        if supply['route_days']>=quote['days'] and not supply['waiting']:
            arrived=_completion_tick(supply,quote['days'])
            if arrived is not None and tick<=((arrived+9)//10)*10:
                _record(supply,tick,None);continue
            # A unit still queued in a later ten-day period is waiting even
            # if its arrival handler has not yet marked it explicitly.
            supply['waiting']=True
        ids=[i for i in unit['officers'] if i in state.officers and state.officers[i].alive
             and state.officers[i].faction_id==unit['owner']]
        troops=sum(state.officers[i].troops for i in ids)
        reserves=cargo['reserves'] if cargo is not None else 0
        units=troops+100*len(ids)+reserves
        manifest=dict(tick=tick,troops={str(i):state.officers[i].troops for i in ids},reserves=reserves)
        previous=supply['ration_manifests'][-1]
        if previous['troops']!=manifest['troops'] or previous['reserves']!=reserves:
            if previous['tick'] == tick:
                # The scheduled first meal can follow a roster change in the
                # departure turn. Keep one meal manifest for that day.
                supply['ration_manifests'][-1] = manifest
            else:
                supply['ration_manifests'].append(manifest)
        city_id=current_city(journey)
        progress=supply['route_days']
        distance=next_supply_days(state,quote,unit['owner'],supply['route_days'])
        position=winter_travel.work(supply)
        if road_motion is not None:
            distance=min(distance,rules.ceil_div(max(0,road_motion.stop-position),winter_travel.QUANTA))
        upcoming = next_city(journey) if city_id is not None else None
        interrupted = road_disasters.at_stop(state, journey, city_id, upcoming, field_index)
        if not interrupted and field_index is not None:
            interrupted = regional_hazards.stalled(state, journey, tick)
        blocked=(upcoming is not None and upcoming!=quote['path'][-1]
                 and not transit_allowed(state,unit['owner'],state.cities[upcoming].owner))
        changed_target=False
        if unit_kind=='convoy' and upcoming is not None:
            from .logistics import safe_execution
            changed_target=(safe_execution(state) and (position or convoy_safety)
                            and state.cities[quote['path'][-1]].owner!=unit['owner']
                            and not (road_motion is not None and road_motion.interior))
        if blocked or changed_target:
            supply['retreat_requested']=True
            unit['reason']='target_changed' if changed_target else 'route_blocked'
        frost=None
        if dynamic is not None:
            # When already on a leg, only today's meal needs a quote.
            # Full upcoming provisions are checked at real departure nodes.
            if (city_id is not None or road_motion is not None) and distance:
                end=(progress+distance)*winter_travel.QUANTA
                if road_motion is not None:
                    end=min(end,road_motion.stop)
                if convoy_safety:
                    _,leg_budget,_=winter_travel.checkpoint_forecast(game,state,quote,position=position,stop=end)
                else:
                    leg_budget=winter_travel.ration_weight(game,state,quote,position=position,stop=end)
                frost=winter_travel.closed_at_node(state,quote,position)
            else:
                leg_budget=0
            region=game.catalog.climate.cities[city_id or last_city(journey)]['climate_region_id']
            budget=leg_budget or (10 if progress>=quote['days'] and not self_funded else 1)*winter_travel.wait_rate(state,region)
            if frost or convoy_safety and (blocked or changed_target or unit.get('hold')) or self_funded and unit.get('hold'):
                budget=winter_travel.wait_rate(state,region)
        elif weighted:
            leg_budget=rules.weight(parts,progress,distance)
            budget=leg_budget or (10 if progress>=quote['days'] and not self_funded else 1)*rules.RATION_SCALE
            if (self_funded or emergency) and unit.get('hold'):
                budget=rules.RATION_SCALE
        else:
            leg_budget=distance
            budget=10 if progress>=quote['days'] else max(1,distance)
        if interrupted:
            # Account for one real waiting meal, not the provisions of a
            # journey that cannot start. Hunger and retreat still apply.
            budget = (winter_travel.wait_rate(state, region) if dynamic is not None else
                      rules.RATION_SCALE if weighted else 1)
        projected = None
        if (ordinary and city_id and distance and not blocked and not interrupted and not frost and not unit.get('hold')
                and not (supply['retreat_requested'] and unit.get('status') != 'returning')
                and state.cities[city_id].owner == unit['owner']):
            projected = army_ration_budget.segment(
                game, state, quote, unit['owner'], position=position, first_meal=tick)
            if projected is not None:
                budget = max(budget, projected.weight)
        wanted=max(0,rules.ceil_div(units*budget-supply['credit_units'],divisor)-supply['remaining'])
        refill = None
        node_decision = None
        if protect_nodes and node_refill.at_relay(state, unit, city_id, progress, quote, distance):
            city = state.cities[city_id]
            protection = node_meals if node_meals is not None else node_refill.Protection(game, state)
            pool = protection.allowance(city, army=unit['id'], route_day=progress)
            funds = supply['remaining'] * divisor + supply['credit_units']
            stop_rate = winter_travel.wait_rate(state, region)
            basic = node_refill.deficit(units, leg_budget, funds, divisor)
            meal_need = node_refill.deficit(units, stop_rate, funds, divisor)
            cap = min(pool.total, LIMIT - supply['remaining'])
            blocker = ('route_blocked' if blocked or interrupted else 'ice' if frost else 'hold' if unit.get('hold')
                       else 'retreat' if supply['retreat_requested'] else None)
            amount = node_refill.pickup(cap, basic, meal_need, wanted, blocker)
            if measured:
                refill = dict(requested_refill=wanted, own_reserved_grain=pool.own, other_reserved_grain=pool.other,
                              city_essential_rations=pool.meal.grain, actual_allowed_refill=amount,
                              warehouse_before=city.grain, warehouse_after=city.grain-amount,
                              actual_received_grain=amount)
                node_decision = (pool, cap, basic, meal_need, blocker, stop_rate)
            if amount:
                if pool.own:
                    staging_supply.settle(state,unit,city_id,amount,tick,keep_undrawn=True,marches=protection.marches)
                grain_rotation.load(state, grain_rotation.unit_id(unit), city, amount, 'expedition')
                city.grain-=amount
                receive(supply,amount,'city',city_id,state.turn)
                game._supply_event(state,'march_resupplied',unit_kind=unit_kind,unit_id=unit['id'],
                    city=city_id,owner=unit['owner'],grain=amount,lost=0,
                    shortage_days=supply['shortage_streak'],reason='city')
        elif wanted and not self_funded and city_id and state.cities[city_id].owner==unit['owner']:
            city=state.cities[city_id]
            army=unit['id'] if unit_kind=='march' else None
            stock=staging_supply.available(state,city,army=army) if has_staging else city.grain
            if emergency:
                stock=transport_emergency.stock(game,state,city)
            elif convoy_safety:
                stock=winter_transport.city_stock(game,state,city,stock)
            if shared_meals:
                allowed, committed, essential = staging_supply.refill_budget(
                    game, state, city, army, progress, stock, meal_floors, next_calendar=next_calendar)
                transport_coordination.observe('transit_refill_budget', state, owner=unit['owner'], city=city_id,
                    army=army, tick=tick, stock=city.grain, reserved_for_army=committed, city_rations=essential,
                    requested=wanted, allowed=min(wanted, allowed, LIMIT-supply['remaining']))
                stock = allowed
            amount=min(wanted,stock,LIMIT-supply['remaining'])
            if unit_kind=='convoy' and cargo is not None and transport_capacity.enabled(state,'physical_capacity'):
                amount=min(amount,transport_capacity.refill_room(game,state,unit,city_id,cargo_grain=cargo['grain']))
            if measured:
                same, other = 0, 0
                for booking in staging_supply.active(state):
                    if booking['city'] != city_id:
                        continue
                    if booking['army'] == army and booking['route_day'] == progress:
                        same += booking['reserved']
                    else:
                        other += booking['reserved']
                refill = dict(requested_refill=wanted, own_reserved_grain=same, other_reserved_grain=other,
                              city_essential_rations=essential if shared_meals else 0, actual_allowed_refill=amount,
                              warehouse_before=city.grain, warehouse_after=city.grain-amount,
                              actual_received_grain=amount)
            if army is not None and has_staging:
                staging_supply.settle(state,unit,city_id,amount,tick,keep_undrawn=next_calendar)
            if amount:
                grain_rotation.load(state, grain_rotation.unit_id(unit), city, amount, 'expedition')
                city.grain-=amount;receive(supply,amount,'city',city_id,state.turn);wanted-=amount
                # At most one combined city receipt event per unit/city/turn.
                game._supply_event(state,'march_resupplied',unit_kind=unit_kind,unit_id=unit['id'],
                    city=city_id,owner=unit['owner'],grain=amount,lost=0,
                    shortage_days=supply['shortage_streak'],reason='city')
        if wanted and cargo is not None and cargo['grain']:
            amount=min(wanted,cargo['grain'],LIMIT-supply['remaining'])
            if on_cargo_change is None:raise ValueError('Cargo ration debit needs its transport ledger')
            on_cargo_change('rations',dict(cargo,grain=cargo['grain']-amount),tick)
            receive(supply,amount,'cargo',unit['id'],state.turn)
        enough=supply['remaining']*divisor+supply['credit_units']>=units*leg_budget
        moving=(supply['route_days']<quote['days'] and not blocked and not interrupted and not changed_target and not frost and not unit.get('hold')
                and not (supply['retreat_requested'] and city_id is not None and unit.get('status')!='returning')
                and (city_id is None or enough or unit.get('status')=='returning' and not convoy_safety))
        if emergency and self_funded and city_id is not None and not enough:
            moving=False
        if road_motion is not None:
            moving=moving and position<road_motion.stop and enough
        if coastal and coastal_passage.resting(supply):
            moving = False
        moving_or_on_leg=moving or city_id is None
        cargo_weight=0
        if dynamic is not None:
            stop=winter_travel.next_checkpoint(quote,position)
            if road_motion is not None:
                stop=min(stop,road_motion.stop) if stop is not None else road_motion.stop
            rest_region=game.catalog.climate.cities[next_city(journey) or city_id or quote['path'][-1]]['climate_region_id'] if moving else region
            today=winter_travel.day(state,weather_parts,position,rest_region=rest_region,
                moving=moving,on_leg=city_id is None,stop=stop)
            moved,rate,cargo_weight=today.moved,today.ration,today.cargo
            previous_ice=dynamic['blocked']
            dynamic.update(work=position+moved,blocked=frost or today.blocked)
            supply['route_days']=dynamic['work']//winter_travel.QUANTA
        else:
            rate=rules.weight(parts,progress,1) if weighted and moving_or_on_leg else (
                rules.RATION_SCALE if weighted else None)
            moved=int(moving)
            supply['route_days']+=moved
            if on_cargo_day is not None and weighted and moving_or_on_leg:
                cargo_weight=rules.weight(parts,progress,1,rates=rules.CARGO_GRAIN_LOSS_BPS)
        if (city_id and unit_kind=='march' and not self_funded and cargo is None
                and getattr(state,'extension',{}).get('food',{}).get('stage')==3
                and state.cities[city_id].owner==unit['owner']):
            # Issue at the physical stop only. Limit the receipt to today's
            # actual meal, so nothing perishable becomes long-lived surplus.
            from . import food
            charge = units if rate is None else units*rate
            ready = min(LIMIT-supply['remaining'],max(0,charge-supply['credit_units'])//divisor)
            meal = food.field_meal(state,city_id,ready)
            if meal:
                receive(supply,meal,'city',city_id,state.turn)
        previous_credit=supply['credit_units']
        retreat_before_meal = supply['retreat_requested'] if measured else None
        used,missing=_meal(supply,units,rate);spent+=used
        supply['waiting']=(not moved and supply['route_days']<quote['days']) or (
            supply['waiting'] and supply['route_days']>=quote['days'])
        lost = 0
        if missing:
            before={str(i):state.officers[i].troops for i in ids}
            after={key:max(0,n-(n+99)//100) for key,n in before.items()}
            for ident in ids:state.officers[ident].troops=after[str(ident)]
            reserve_after=max(0,reserves-(reserves+99)//100)
            lost=sum(before.values())-sum(after.values())+reserves-reserve_after
            if cargo is not None and reserve_after!=reserves:
                if on_cargo_change is None:raise ValueError('Cargo hunger needs its transport ledger')
                on_cargo_change('starvation',dict(cargo,reserves=reserve_after),tick)
            supply['starvation'].append(dict(tick=tick,
                after_risks=sum(bool(r['applied']) for r in journey.get('risks',[])),
                before=before,after=after,reserves_before=reserves,reserves_after=reserve_after,lost=lost))
            supply['lost']+=lost;state.soldiers['lost']+=lost
            if lost:
                from . import war_recovery
                war_recovery.record(state,unit['owner'],unit.get('source',journey['source']),
                                    'convoy' if unit_kind=='convoy' else 'march',lost)
        if measured:
            charge = units if rate is None else units*rate
            required = rules.ceil_div(max(0, charge-previous_credit), divisor)
            logistics_strategy.observe('unit_meal_settled', state, tick=tick, unit_kind=unit_kind,
                unit_id=unit['id'], owner=unit['owner'], current_city=city_id, source=journey['source'],
                target=journey['target'], route=tuple(quote['path']),
                next_legal_supply_node=_next_legal_refill(state, quote, unit['owner'], progress) if refill else None,
                refill=refill, remaining_rations=supply['remaining'], required_grain=required, paid_grain=used,
                missing_grain=required-used, unserved_scaled=missing, hunger_day=bool(missing), losses=lost,
                reached_route_endpoint=bool(moved and supply['route_days'] >= quote['days']),
                retreat_requested=supply['retreat_requested'], unit_status=unit.get('status'))
        meal=[units,used,moved,missing]
        if dynamic is not None:
            meal.extend((rate,cargo_weight))
            if winter_weather.observing():
                winter_weather.report('travel',tick=tick,unit_kind=unit_kind,unit_id=unit['id'],owner=unit['owner'],
                    source=journey['source'],target=journey['target'],units=units,work=moved,
                    grain=used,missing=missing,rate=rate,normal_rate=today.normal_ration,
                    extra_grain=used-min(used,rules.ceil_div(max(0,units*today.normal_ration-previous_credit),divisor)),
                    cargo_weight=cargo_weight,normal_cargo_weight=today.normal_cargo,
                    delay=winter_travel.QUANTA if frost else today.delay,
                    blocked=dynamic['blocked'],previous_blocked=previous_ice)
        if on_cargo_day is not None and cargo_weight:
            on_cargo_day(cargo_weight,tick)
        _record(supply,tick,meal)
        if coastal and moved:
            coastal_passage.arrive(game,state,unit,journey,ids,units,position,tick)
        if passes and progress!=supply['route_days'] and supply['route_days'] in passes:
            bps,sick=passes[supply['route_days']]
            rate=plateau_march.exposure(bps,meal,winter_travel.QUANTA if dynamic else 1)
            plateau_march.settle(game,state,unit,journey,ids,tick,rate,sick,unit_kind=='convoy')
        if tick%10==0:
            recent=[r for r in supply['starvation'] if tick-10<r['tick']<=tick]
            if recent:
                game._supply_event(state,'march_starvation',unit_kind=unit_kind,unit_id=unit['id'],
                    city=current_city(journey) or last_city(journey),owner=unit['owner'],grain=0,
                    lost=sum(r['lost'] for r in recent),shortage_days=max(1,supply['shortage_streak']),reason='shortage')
    return spent


def consume(supply,departure_turn,quote,through_turn,*,game=None):
    """Pure meal-rounding helper; gameplay uses the shared daily service."""
    spent=0
    parts=rules.plan(quote,travel_rules(game)) if book_version(supply)==rules.CURRENT else None
    for tick in range(supply['clock_tick']+1,(through_turn-1)*10+1):
        if supply['route_days']>=quote['days']:_record(supply,tick,None);continue
        units=supply['troops']+100*supply['officers']+supply['reserves']
        rate=rules.weight(parts,supply['route_days'],1) if parts is not None else None
        used,missing=_meal(supply,units,rate);supply['route_days']+=1;spent+=used
        _record(supply,tick,[units,used,1,missing])
    return spent


def process_march_supply(game,state,through_turn=None):
    through_turn=state.turn if through_turn is None else through_turn;target=(through_turn-1)*10
    rows=state.extension.get('travel',{}).get('marches',[])
    convoys=state.extension.get('logistics',{}).get('convoys',[])
    clocks=[r['supply']['clock_tick'] for r in rows]+[r['journeys'][-1]['supply']['clock_tick'] for r in convoys]
    pool=state.extension.get(winter_weather.POOL)
    if pool is not None:
        clocks.append(pool['tick'])
    from . import battle_reinforcements, logistics, transport_infrastructure
    facilities_clock=transport_infrastructure.clock(state)
    if facilities_clock is not None:
        clocks.append(facilities_clock)
    if not clocks or min(clocks)>=target:return 0
    used=0
    from . import route_safety
    road_enabled=state.extension.get(route_safety.MODE)=='full'
    facility_paths=transport_infrastructure.prepare_day(game,state) if facilities_clock is not None else None
    plans={};weather_plans={};altitude_plans={}
    def passes_for(journey):
        if not game.catalog.data.get('plateau_march'):
            return ()
        key=id(journey['quote'])
        if key not in altitude_plans:
            quote=journey['quote']
            altitude_plans[key]=plateau_march.schedule(quote) if any(r.get('plateau') for r in quote['routes']) else ()
        return altitude_plans[key]
    def plan_for(journey):
        if book_version(journey['supply'])!=rules.CURRENT:
            return None
        key=id(journey)
        if key not in plans:
            plans[key]=rules.plan(journey['quote'],travel_rules(game))
        return plans[key]
    def weather_plan(journey):
        if 'winter' not in journey['supply']:
            return None
        key=id(journey)
        if key not in weather_plans:
            weather_plans[key]=winter_travel.plan(game,journey['quote'],state)
        return weather_plans[key]
    protect_nodes = node_refill.supported(state)
    for tick in range(min(clocks)+1,target+1):
        if pool is not None:
            winter_weather.advance(game,state,tick)
            if pool['stage']>=2:
                battle_reinforcements.advance_returns_day(game,state,tick)
        if facility_paths is not None:
            transport_infrastructure.advance_day(game,state,tick,facility_paths)
        if not rows and not convoys:
            continue
        road_frame=route_safety.frame(game,state,rows,convoys,tick) if road_enabled else None
        node_meals = node_refill.Protection(game, state) if protect_nodes and rows else None
        for row in list(rows):
            if row['supply']['clock_tick']<tick:
                used+=advance_unit(game,state,row,row,through_turn,absolute_tick=tick,parts=plan_for(row),passes=passes_for(row),
                    weather_parts=weather_plan(row),road_motion=road_frame.motion('march',row) if road_frame else None,
                    node_meals=node_meals)
        for row in list(convoys):
            if row['journeys'][-1]['supply']['clock_tick']<tick:
                used+=logistics.advance_supply(game,state,row,through_turn,absolute_tick=tick,
                    parts=plan_for(row['journeys'][-1]),passes=passes_for(row['journeys'][-1]),weather_parts=weather_plan(row['journeys'][-1]),
                    road_motion=road_frame.motion('convoy',row) if road_frame else None)
        logistics.rendezvous(game,state,tick=tick)
        if road_frame:
            road_frame.handoffs()
            road_frame.receiver_progress()
            road_frame.observe()
    for row in rows:
        remaining=row['quote']['days']-row['supply']['route_days']
        eta=winter_travel.eta_turn(game,state,row,through_turn)
        row['arrival_turn']=eta if eta is not None else through_turn+rules.ceil_div(remaining,10)
    if pool is not None:
        for row in convoys:
            journey=row['journeys'][-1]
            eta=winter_travel.eta_turn(game,state,journey,through_turn)
            if eta is not None:
                journey['arrival_turn']=eta
    return used


def validate(supply,quote,departure_turn,state_turn,*,game=None,version=None,allow_road=False,allow_quakes=False,
             army_state=None,army_owner=None,coastal=False):
    if not isinstance(supply,dict) or supply.get('schema') not in (SCHEMA,WEIGHTED_SCHEMA):
        raise ValueError('Segment supply fields')
    actual_version=book_version(supply)
    weighted=actual_version==rules.CURRENT
    fields=_FIELDS | _WEIGHTED_FIELDS if weighted else _FIELDS
    dynamic=supply.get('winter')
    if weighted and 'winter' in supply:
        fields=fields|{'winter'}
        if (not isinstance(dynamic,dict) or set(dynamic)!={'work','blocked'}
                or type(dynamic['work']) is not int or not 0<=dynamic['work']<=quote['days']*winter_travel.QUANTA
                or dynamic['blocked'] is not None and (not isinstance(dynamic['blocked'],str)
                    or game is not None and dynamic['blocked'] not in game.catalog.climate.winter_waters)):
            raise ValueError('Winter route position')
    road_fields={'road_checks','road_start'}&supply.keys()
    if allow_road and weighted:
        fields=fields|road_fields
    if army_state is not None and 'chibi' in supply:
        fields=fields|{'chibi'}
    coastal = coastal or seismic_belts.coastal(army_state)
    if coastal and 'coastal_raids' in supply:
        fields=fields|{'coastal_raids'}
    plateau=any(leg.get('plateau') for leg in quote.get('routes',()))
    if plateau and 'altitude' in supply:
        fields=fields|{'altitude'}
    if allow_quakes and 'quakes' in supply:
        fields=fields|{'quakes'}
    if set(supply)!=fields or version is not None and actual_version!=version:
        raise ValueError('Segment supply fields or rules')
    scale=winter_travel.QUANTA if dynamic is not None else 1
    total_work=quote['days']*scale
    initial=supply.get('road_start',0)
    if (type(initial) is not int or not 0<=initial<max(1,quote['days']*winter_travel.QUANTA)
            or dynamic is None and initial%winter_travel.QUANTA):
        raise ValueError('Road reversal start')
    offset=initial if dynamic else initial//winter_travel.QUANTA
    divisor=book_denominator(supply)
    max_missing=MAX_DAILY_UNITS * (max(rules.MARCH_SUPPLY_PERCENT.values())*rules.DAY_TICKS if weighted else 1)
    if dynamic is not None:max_missing=MAX_DAILY_UNITS*winter_travel.MAX_RATION_WEIGHT
    parts=rules.plan(quote,travel_rules(game)) if weighted and dynamic is None else None
    nodes={}
    if 'path' in quote:
        nodes[0]=quote['path'][0]
        distance=0
        for index,leg in enumerate(quote['routes']):
            distance+=leg['days']*scale;nodes[distance]=quote['path'][index+1]
    numbers=fields-{'altitude','coastal_raids','chibi','quakes','schema','waiting','retreat_requested','refills','starvation','periods','closed_tick','ration_manifests','winter','road_checks'}
    if any(type(supply[k])is not int or not 0<=supply[k]<=
           (MAX_TRAVELLING_SOLDIERS if k=='lost' else LIMIT) for k in numbers):
        raise ValueError('Segment supply integers')
    if any(type(supply[k])is not bool for k in ('waiting','retreat_requested')):
        raise ValueError('Segment supply flags')
    closed=supply['closed_tick']
    if closed is not None and (type(closed)is not int or not supply['start_tick']<=closed<=(state_turn-1)*10):
        raise ValueError('Segment supply closed clock')
    end=(state_turn-1)*10 if closed is None else closed
    if (supply['start_tick']!=(departure_turn-1)*10 or supply['clock_tick']!=end
        or supply['last_turn']!=end//10+1 or supply['credit_units']>=divisor
        or supply.get('initial_credit',0)>=divisor
        or supply['route_days']>quote['days'] or supply['officers']>100
        or supply['troops']>supply['officers']*OFFICER_TROOP_CAP or supply['from_cargo']>supply['loaded']):
        raise ValueError('Segment supply clock or manifest')
    road_checks=supply.get('road_checks',[])
    if not isinstance(road_checks,list) or len(road_checks)>64 or any(
            not isinstance(check,dict) or set(check)!={'id','stop','issued','closed'}
            or any(type(check[k]) is not int for k in ('id','stop','issued'))
            or check['id']<=0 or not 0<check['stop']<quote['days']*winter_travel.QUANTA
            or check['stop']%winter_travel.QUANTA or not supply['start_tick']<=check['issued']<=end
            or check['closed'] is not None and (type(check['closed']) is not int
                or not check['issued']<=check['closed']<=end)
            for check in road_checks):
        raise ValueError('Road checkpoint receipt')
    refills=supply['refills']
    if not isinstance(refills,list) or len(refills)>100000:raise ValueError('Segment supply refill list')
    for row in refills:
        if (not isinstance(row,dict) or set(row)!={'tick','turn','kind','source','grain'}
            or type(row['tick'])is not int or not supply['start_tick']<=row['tick']<=end
            or type(row['turn'])is not int or not 1<=row['turn']<=state_turn
            or (row['kind'] not in ('city','convoy','cargo') and not (coastal and row['kind']=='coast'))
            or type(row['source']) not in (str,int)
            or type(row['grain'])is not int or not 1<=row['grain']<=LIMIT):
            raise ValueError('Segment supply refill receipt')
    periods=supply['periods']
    if not isinstance(periods,list) or len(periods)!=(end-supply['start_tick'])//10:
        raise ValueError('Segment supply service periods')
    manifests=supply['ration_manifests']
    if not isinstance(manifests,list) or not manifests or len(manifests)>100000:
        raise ValueError('Segment ration manifests')
    previous_tick=supply['start_tick']
    for manifest in manifests:
        if (not isinstance(manifest,dict) or set(manifest)!={'tick','troops','reserves'}
            or type(manifest['tick'])is not int or not previous_tick<manifest['tick']<=max(end,supply['start_tick']+1)
            or not isinstance(manifest['troops'],dict) or len(manifest['troops'])>100
            or any(not isinstance(k,str) or type(v)is not int or not 0<=v<=OFFICER_TROOP_CAP for k,v in manifest['troops'].items())
            or type(manifest['reserves'])is not int or not 0<=manifest['reserves']<=LIMIT):
            raise ValueError('Segment ration manifest fields')
        previous_tick=manifest['tick']
    if manifests[0]['tick']!=supply['start_tick']+1:
        raise ValueError('Segment initial ration clock')
    elapsed=paid=base_paid=shortage=streak=manifest_index=0;hungry_ticks=[]
    progress=offset
    credit=supply.get('initial_credit',0)
    inventory=supply['loaded'];receipt_index=0
    ordered=sorted(refills,key=lambda r:r['tick'])
    positions={supply['start_tick']:offset}
    completed=supply['start_tick'] if quote['days']==0 else None
    for index,period in enumerate(periods):
        if (not isinstance(period,dict) or set(period)!={'turn','days'}
            or period['turn']!=departure_turn+index+1 or not isinstance(period['days'],list) or len(period['days'])!=10):
            raise ValueError('Segment supply period clock')
        for offset,meal in enumerate(period['days']):
            tick=supply['start_tick']+index*10+offset+1
            # A receipt at day N is available for day N+1. This covers both
            # city top-ups before a meal and rendezvous after that day's move.
            while receipt_index<len(ordered) and ordered[receipt_index]['tick']<tick:
                inventory+=ordered[receipt_index]['grain'];receipt_index+=1
            if meal is None:
                if (completed is None or tick>((completed+9)//10)*10):
                    raise ValueError('Travelling or waiting unit skipped its daily meal')
                positions[tick]=progress
                continue
            bounds=(MAX_DAILY_UNITS,LIMIT,scale,max_missing)
            if dynamic is not None:bounds+= (winter_travel.MAX_RATION_WEIGHT,winter_travel.MAX_CARGO_WEIGHT)
            if (not isinstance(meal,list) or len(meal)!=len(bounds)
                    or any(type(n)is not int or not 0<=n<=bound
                           for n,bound in zip(meal,bounds))):
                raise ValueError('Segment supply daily meal')
            units,used,moved,missing=meal[:4]
            charge=units
            if weighted:
                if dynamic is not None:
                    rate=meal[4]
                    if rate<rules.RATION_SCALE or not moved and progress in nodes and meal[5]:
                        raise ValueError('Winter daily exposure')
                else:
                    rate=rules.weight(parts,progress,1) if moved or nodes and progress not in nodes else rules.RATION_SCALE
                charge*=rate
                base_paid+=min(used,rules.ceil_div(max(0,units*rules.RATION_SCALE-credit),divisor))
            balance=credit+used*divisor-charge+missing
            while manifest_index+1<len(manifests) and manifests[manifest_index+1]['tick']<=tick:
                manifest_index+=1
            actual=manifests[manifest_index]
            if units!=sum(actual['troops'].values())+100*len(actual['troops'])+actual['reserves']:
                raise ValueError('Segment ration units do not match travelling people')
            if missing>charge or not 0<=balance<divisor or missing and balance:
                raise ValueError('Segment supply meal arithmetic')
            if used>inventory:raise ValueError('Meal spent grain before it was delivered')
            inventory-=used
            credit=balance;elapsed+=1;progress+=moved;paid+=used
            positions[tick]=progress
            if progress>total_work:raise ValueError('Daily movement passed the destination')
            for check in road_checks:
                if check['issued']<tick and (check['closed'] is None or tick<=check['closed']):
                    cap=check['stop'] if dynamic else check['stop']//winter_travel.QUANTA
                    if progress>cap:
                        raise ValueError('Daily movement passed the active road stop')
            if progress==total_work and completed is None:completed=tick
            if missing:shortage+=1;streak+=1;hungry_ticks.append(tick)
            else:streak=0
    if nodes:
        for receipt in refills:
            if receipt['kind']=='city' and nodes.get(positions.get(receipt['tick']))!=receipt['source']:
                raise ValueError('City supplied a unit that was elsewhere')
    if plateau:
        plateau_march.validate(supply,quote,positions,scale)
    if coastal and ('coastal_raids' in supply or any(r['kind']=='coast' for r in refills)):
        coastal_passage.validate(game.catalog,supply,quote,positions,dynamic is not None)
    if 'quakes' in supply:
        seismic_field.validate_book(supply)
    if 'chibi' in supply:
        from .historical_disasters import validate_march
        validate_march(supply,quote,positions,army_state,army_owner)
    hunger=supply['starvation']
    if not isinstance(hunger,list) or len(hunger)!=len(hungry_ticks):raise ValueError('Segment supply hunger ledger')
    lost=0
    for tick,row in zip(hungry_ticks,hunger):
        if (not isinstance(row,dict) or set(row)!={'tick','after_risks','before','after','reserves_before','reserves_after','lost'}
            or row['tick']!=tick or type(row['after_risks'])is not int or not 0<=row['after_risks']<=OFFICER_TROOP_CAP
            or not isinstance(row['before'],dict) or not isinstance(row['after'],dict)
            or set(row['before'])!=set(row['after']) or len(row['before'])>100
            or any(not isinstance(k,str) or type(v)is not int or not 0<=v<=OFFICER_TROOP_CAP for k,v in row['before'].items())
            or any(type(v)is not int or v!=max(0,row['before'][k]-(row['before'][k]+99)//100) for k,v in row['after'].items())
            or type(row['reserves_before'])is not int or not 0<=row['reserves_before']<=LIMIT
            or type(row['reserves_after'])is not int or row['reserves_after']!=max(0,row['reserves_before']-(row['reserves_before']+99)//100)
            or row['lost']!=sum(row['before'].values())-sum(row['after'].values())+row['reserves_before']-row['reserves_after']):
            raise ValueError('Segment supply hunger arithmetic')
        lost+=row['lost']
    if (supply['elapsed_days']!=elapsed or supply['route_days']!=progress//scale
        or dynamic is not None and dynamic['work']!=progress or supply['credit_units']!=credit
        or supply['consumed']!=paid or weighted and supply['base_consumed']!=base_paid
        or supply['shortage_days']!=shortage or supply['shortage_streak']!=streak
        or supply['lost']!=lost or supply['received']!=sum(r['grain'] for r in refills)
        or supply['remaining']+paid+supply['returned_to_cargo']!=supply['loaded']+supply['received']):
        raise ValueError('Segment supply inventory accounting')


def validate_departures(supply,quote,*,returning=False,game=None):
    """Require the next physical leg's food before an outbound node departure.

    Historical ownership may change after a journey. The runtime budgets as far
    as the next friendly supply city; this owner-independent lower bound checks
    only the immediately following leg, which every normal departure must fund.
    A retreat may deliberately leave without enough food to reach safety.
    """
    if returning:return
    weighted=book_version(supply)==rules.CURRENT
    dynamic=supply.get('winter')
    scale=winter_travel.QUANTA if dynamic else 1
    divisor=book_denominator(supply)
    parts=rules.plan(quote,travel_rules(game)) if weighted else None
    starts={};distance=0
    for leg in quote['routes']:
        starts[distance*scale]=rules.weight(parts,distance,leg['days']) if weighted else leg['days']
        distance+=leg['days']
    receipts={}
    for row in supply['refills']:
        receipts[row['tick']]=receipts.get(row['tick'],0)+row['grain']
    initial=supply.get('road_start',0)
    progress=initial if dynamic else initial//winter_travel.QUANTA
    inventory=supply['loaded'];credit=supply.get('initial_credit',0);tick=supply['start_tick']
    for period in supply['periods']:
        for meal in period['days']:
            inventory+=receipts.get(tick,0);tick+=1
            if meal is None:continue
            units,used,moved,missing=meal[:4]
            if moved and progress in starts and not dynamic:
                cost=starts[progress]
                for check in supply.get('road_checks',()):
                    stop=check['stop']//winter_travel.QUANTA
                    if check['issued']<tick and (check['closed'] is None or tick<=check['closed']) and stop>progress:
                        cap=rules.weight(parts,progress,stop-progress)
                        cost=min(cost,cap)
                if inventory*divisor+credit<units*cost:
                    raise ValueError('Outbound departure cannot fund its next physical leg')
            inventory-=used
            charge=units
            if weighted:
                rate=meal[4] if dynamic else (rules.weight(parts,progress,1)
                    if moved or progress<quote['days'] and progress not in starts else rules.RATION_SCALE)
                charge*=rate
            credit=max(0,credit+used*divisor-charge+missing)
            progress+=moved


def validate_strength_manifests(supply,manifest,risks,dead_keys=(),reserves_at=None):
    """Bind meal weights to actual departure, hunger and arrived weather facts."""
    dead=set(dead_keys)
    if (supply['clock_tick'] == supply['start_tick']
            and supply['ration_manifests'][0]['troops'] != manifest):
        raise ValueError('Initial meal strength differs from departure')
    # Daily position uses exact work for weather journeys and whole route
    # days in the older ledger. Compare within that same unit after arrival.
    endpoint=supply['winter']['work'] if 'winter' in supply else supply['route_days']
    progress=0;positions={supply['start_tick']:0}
    for index,period in enumerate(supply['periods']):
        for offset,meal in enumerate(period['days']):
            tick=supply['start_tick']+index*10+offset+1
            if meal is not None:progress+=meal[2]
            positions[tick]=progress
    for packet in supply['ration_manifests']:
        prior=dict(manifest);risk_count=0
        def weather(until):
            nonlocal risk_count
            while risk_count<until:
                risk=risks[risk_count]
                if not risk['applied']:raise ValueError('Meal strength uses unapplied weather')
                prior.update({k:v for k,v in risk['after'].items() if k!='cargo'})
                risk_count+=1
        for receipt in seismic_field.losses(supply):
            if receipt['tick']>=packet['tick']:break
            weather(receipt['after_risks']);prior.update(receipt['after'])
        # A weather-adjusted meal is legal only after the force physically
        # completed its route. The raw risk before/after arithmetic is checked
        # separately by the enclosing army/convoy validator.
        route_complete=positions.get(packet['tick']-1)==endpoint
        if route_complete:
            weather(sum(bool(r['applied']) for r in risks))
        removed=set(prior)-set(packet['troops'])
        if (set(packet['troops'])-set(prior) or not removed<=dead
                or any(prior[k]!=n for k,n in packet['troops'].items())):
            raise ValueError('Meal strength is not an actual travelling manifest')
        expected_reserves=reserves_at(packet['tick']) if reserves_at is not None else 0
        if packet['reserves']!=expected_reserves:
            raise ValueError('Meal reserves differ from the transport ledger')
