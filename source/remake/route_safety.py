"""Versioned road stops for physical convoy and march relief."""
from . import grain_rotation
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cached_property

from . import army_relief, command_books, historical_campaigns, logistics, logistics_strategy
from . import logistics_rules as rules, march_supply, transport_capacity, transport_emergency as emergency
from . import route_network, route_observation, winter_travel, winter_weather
from .officers import ref_sort_key
from .errors import GameError
from .route_hazards import evaluate_leg, route_allowed


FIELD = 'route_safety_rules_version'
MODE = 'route_safety_mode'
POOL = 'route_safety'
LEGACY_VERSION = 305
CUSTODY_VERSION = 3051
COST_VERSION = 3052
VERSION = 3053
COST_VERSIONS = (COST_VERSION, VERSION)
CUSTODY_VERSIONS = (CUSTODY_VERSION, *COST_VERSIONS)
VERSIONS = (LEGACY_VERSION, *CUSTODY_VERSIONS)
MODES = ('off', 'safety', 'full')
ORDER = 'dispatch_road_relief'
MAX_CORRIDORS = 4
MAX_ESCORTS = 3
MAX_ATTEMPTS = 2
MAX_WAIT = 30
HISTORY = 200
WORK = winter_travel.QUANTA


def configure(state, requested, mode):
    if (type(requested) is not int or requested not in (0, *VERSIONS) or mode not in MODES
            or (requested == 0) != (mode == 'off')
            or requested and rules.version(state) != rules.CURRENT):
        raise GameError('糧道安全規則版本或模式無效。')
    if requested:
        state.extension.update({FIELD: requested, MODE: mode, POOL: dict(next_id=1, episodes={}, missions={}, history=[])})


def mode(state):
    return state.extension.get(MODE, 'off')


def _pool(state):
    return state.extension[POOL]


def _book(kind, row):
    return _journey(kind, row)['supply']


def _journey(kind, row):
    return row['journeys'][-1] if kind == 'convoy' else row


def _units(state, kind, row):
    reserves = row['cargo']['reserves'] if kind == 'convoy' else 0
    return march_supply.ration_units(state, row['officers'], reserves)


def _key(kind, row):
    return f"{row['owner']}:{kind}:{row['id']}"


def _amount(state, units, weight, credit=0):
    return army_relief.ration_budget(units, weight, 0, 0, credit=credit, safety=0).total


def _convoys(state):
    return logistics._pool(state)['convoys']


def _marches(state):
    return state.extension['travel']['marches']


def _remaining(kind, row):
    # At departure the existing ration engine can only use actual provisions.
    # A convoy carrying cargo can perform its usual conversion when a need arises.
    return emergency.available(row) if kind == 'convoy' else _book(kind, row)['remaining']


def _eligible_target(kind, row):
    if kind == 'convoy':
        return (row['target_march'] is None and not any(key in row for key in ('convoy_relief', 'road_relief', 'relief', 'regional', 'strategic'))
                and (row['status'] != 'outbound' or _book(kind, row)['waiting'] or _book(kind, row)['retreat_requested']))
    return row.get('status') != 'returning' and not _book(kind, row)['retreat_requested']


def _report(state, event, **row):
    if 'kind' in row:
        row['unit_kind']=row.pop('kind')
    route_observation.emit(state,event,**row)


@dataclass(frozen=True)
class Corridor:
    home: str
    origin: str
    road: str
    outward: dict
    reverse: dict
    start: int
    midpoint: int
    end: int


def _direction(game, state, raw, a, b):
    if not route_allowed(game.catalog.data, raw, a, b):
        return None
    leg = evaluate_leg(game.catalog.data, raw, a, b, state.month)
    if leg is None or leg.get('hazard'):
        return None
    return game._quote([a, b], [leg])


def _road_quotes(game, state, raw, origin, home):
    if raw is None or raw['mode'] != 'land' or {raw['from'], raw['to']} != {origin, home}:
        return None
    forward = _direction(game, state, raw, origin, home)
    reverse = _direction(game, state, raw, home, origin)
    if (not forward or not reverse or forward['days'] != reverse['days']
            or forward['days'] < 2 or forward['days'] % 2):
        return None
    return forward, reverse


def _scope(game, state, quote, start, end, dynamic):
    if dynamic:
        days, weight, loss, ice = winter_travel.forecast(game, state, quote, position=start, stop=end)
        return None if ice else (days, weight, loss)
    days = (end-start)//WORK
    parts = rules.plan(quote, march_supply.travel_rules(game))
    weights = rules.weight(parts, start//WORK, days)
    loss = rules.weight(parts, start//WORK, days, rates=rules.CARGO_GRAIN_LOSS_BPS)
    return days, weights, loss


def _wait(game, state, quote, position, days, dynamic):
    if dynamic:
        return days*emergency.wait_weight(game, state, quote['path'][0]), 0
    parts = rules.plan(quote, march_supply.travel_rules(game))
    return (days*rules.weight(parts, position//WORK, 1),
            days*rules.weight(parts, position//WORK, 1, rates=rules.CARGO_GRAIN_LOSS_BPS))


def _gross(need, loss):
    if loss >= rules.LOSS_SCALE:
        return None
    return rules.ceil_div(need*rules.LOSS_SCALE, rules.LOSS_SCALE-loss)


class Planner:
    """Maps and unit indices live only for a read or one faction decision."""

    def __init__(self, game, state):
        self.game, self.state = game, state
        self.active = transport_capacity.activity(state)
        self.roads = {}
        self.adjacent = defaultdict(list)
        for raw in game._known_routes(state):
            if raw['mode']=='land' and raw['from'] in state.cities and raw['to'] in state.cities:
                self.roads[raw['id']] = raw
                for city in (raw['from'], raw['to']):
                    self.adjacent[city].append(raw)
        self.active_targets = {task['episode'] for task in _pool(state)['missions'].values() if task['phase']=='approach'}
        self.targets = [(kind, row) for kind, rows in (('convoy', _convoys(state)), ('march', _marches(state)))
                        for row in rows if _eligible_target(kind, row)]
        self.searches = 0
        self.quotes = 0
        self.blockers = Counter()
        self.requests = {}
        self.denied = {}

    def corridors(self, kind, row, *, evidence=None):
        game, state = self.game, self.state
        journey = _journey(kind, row)
        position = winter_travel.work(journey['supply'])
        if kind == 'convoy':
            origin = march_supply.current_city(journey)
            if origin is None or emergency.can_receive(game, state, row, state.cities[origin]):
                if evidence is not None:
                    evidence['corridor_entries'].append(dict(origin=origin,
                        result='not_at_node' if origin is None else 'local_reception_legal'))
                return []
            raw_choices = [(next(iter({raw['from'], raw['to']} - {origin}), None), raw, 0, 0)
                           for raw in self.adjacent[origin]]
            if len(row['journeys']) >= logistics.RULES['max_journeys']:
                if evidence is not None:
                    evidence['corridor_entries'].append(dict(origin=origin,result='journey_limit'))
                return []
        else:
            start = 0
            raw_choices = []
            for leg in journey['quote']['routes']:
                end = start+leg['days']*WORK
                if start <= position < (start+end)//2:
                    origin = leg['from']
                    raw = self.roads.get(leg['id'])
                    if raw and _direction(game, state, raw, origin, leg['to']) == game._quote([origin, leg['to']], [leg]):
                        raw_choices.append((leg['to'], raw, start, position-start))
                    elif evidence is not None:
                        evidence['corridor_entries'].append(dict(origin=origin,home=leg['to'],road=leg['id'],
                            result='wrong_road_or_direction'))
                    break
                start = end
            else:
                if evidence is not None:
                    evidence['corridor_entries'].append(dict(result='outside_outbound_first_half'))
        found = []
        for home, raw, offset, traveled in sorted(raw_choices, key=lambda item: (item[0] or '', item[1]['id'])):
            item=dict(home=home,road=raw['id'],origin=origin) if evidence is not None else None
            if item is not None:
                evidence['corridor_entries'].append(item)
            if home is None or state.cities[home].owner != row['owner']:
                if item is not None:
                    item['result']='no_friendly_far_node'
                continue
            if kind == 'convoy' and not emergency.can_receive(game, state, row, state.cities[home]):
                if item is not None:
                    item['result']='remote_reception_blocked'
                continue
            self.searches += 1
            pair = _road_quotes(game, state, raw, origin, home)
            if pair is None:
                if item is not None:
                    item['result']='not_legal_symmetric_road'
                continue
            if item is not None:
                item['result']='geometry_passed'
            forward, reverse = pair
            length = forward['days']*WORK
            found.append((Corridor(home, origin, raw['id'], forward, reverse, offset,
                                   offset+length//2, offset+length), traveled))
            if len(found)==MAX_CORRIDORS:
                if evidence is not None:
                    evidence['corridors_capped']=True
                break
        return found

    def offers(self, kind, row, *, automatic, source=None, evidence=None):
        game, state = self.game, self.state
        owner = row['owner']
        key = _key(kind,row)
        episode = _pool(state)['episodes'].get(key)
        if key in self.active_targets or episode and (episode['attempts']>=MAX_ATTEMPTS
                                                       or episode['deadline']<=emergency.tick_now(state)):
            self.blockers['active_or_exhausted'] += 1
            if evidence is not None:
                evidence['short_circuit']=('active_mission' if key in self.active_targets else
                    'attempts_exhausted' if episode['attempts']>=MAX_ATTEMPTS else 'deadline_reached')
            return []
        supply = _book(kind,row)
        if not row['officers'] or supply['clock_tick'] != emergency.tick_now(state):
            self.blockers['receiver_clock_or_people'] += 1
            if evidence is not None:
                evidence['short_circuit']='receiver_no_people' if not row['officers'] else 'receiver_clock_mismatch'
            return []
        units = _units(state,kind,row)
        dynamic = 'winter' in supply
        results = []
        corridors = self.corridors(kind,row,evidence=evidence)
        if not corridors:
            self.blockers['no_corridor'] += 1
        for road, position in corridors:
            home = state.cities[road.home]
            current = _remaining(kind,row)
            if source is not None and home.id != source:
                continue
            trace=dict(donor=home.id,road=road.road,position=position,stock='not_evaluated',
                       escorts='not_evaluated',eligible=[]) if evidence is not None else None
            if trace is not None:
                evidence['donors'].append(trace)
            length = road.end-road.start
            half = length//2
            policy = logistics._pool(state)['cities'][home.id]['policy']
            target_in = _scope(game,state,road.outward,position,half,dynamic)
            target_out = _scope(game,state,road.outward,half,length,dynamic)
            if target_in is None or target_out is None:
                self.blockers['closed_road'] += 1
                if trace is not None:
                    trace['result']='closed_road'
                continue
            need = _amount(state,units,target_in[1]+target_out[1],supply['credit_units'])
            if trace is not None:
                trace.update(target_budget=need,target_funds=current)
            if need <= current:
                self.blockers['receiver_funded'] += 1
                if trace is not None:
                    trace['result']='receiver_funded'
                continue
            gap = need-current
            self.requests[key] = min(gap,self.requests.get(key,gap))
            blocked = army_relief.source_blocker(game,state,home,policy,self.active)
            if trace is not None:
                trace['source_gate']=blocked or 'passed'
                trace['command_books']=(command_books.remaining(state,owner)
                    if blocked not in ('wrong_phase','not_owned') else 'not_evaluated')
            if automatic:
                restriction = ('transport_disabled' if not policy['enabled'] else
                               'protected_garrison' if historical_campaigns.hold_longyou_garrison(game,state,home)
                               else None)
                if restriction:
                    blocked = 'donor_policy'
                    if trace is not None:
                        trace['policy']=restriction
                    if logistics_strategy.observed():
                        _report(state,'donor_filter',episode=key,donor=home.id,road=road.road,reason=restriction)
            if blocked:
                self.blockers[blocked] += 1
                if trace is not None:
                    trace['result']=blocked
                continue
            if not logistics._permitted_route(game,policy,self.roads[road.road]):
                self.blockers['donor_route_policy'] += 1
                if trace is not None:
                    trace['result']='donor_route_policy'
                continue
            out = _scope(game,state,road.reverse,0,half,dynamic)
            back = _scope(game,state,road.outward,half,length,dynamic)
            if out is None or back is None:
                self.blockers['closed_road'] += 1
                if trace is not None:
                    trace['result']='closed_road'
                continue
            now = supply['clock_tick']
            eta = now+max(target_in[0],out[0])
            deadline=episode['deadline'] if episode else now+MAX_WAIT
            wait_until=min(deadline,now+MAX_WAIT)
            wait, _ = _wait(game,state,road.outward,half,eta-now-target_in[0],dynamic)
            before = _amount(state,units,target_in[1]+wait,supply['credit_units'])
            if kind=='convoy' and row['cargo']['grain'] and before>supply['remaining']:
                # Cargo needed before handoff is checked conservatively after road exposure.
                loss = rules.ceil_div(row['cargo']['grain']*(target_in[2]+_wait(game,state,road.outward,half,
                    eta-now-target_in[0],dynamic)[1]),rules.LOSS_SCALE)
                current=max(supply['remaining'],_remaining(kind,row)-loss)
            if kind=='convoy' and (current>logistics.LIMIT or not transport_capacity.fits(
                    game,state,row,road.outward,minimum=before)):
                self.blockers['receiver_capacity'] += 1
                if trace is not None:
                    trace['result']='receiver_capacity'
                continue
            if trace is not None:
                trace.update(eta=eta,deadline=deadline,wait_limit=wait_until,needed_before_meeting=before)
            if eta>wait_until or before>current:
                self.blockers['receiver_cannot_reach'] += 1
                if trace is not None:
                    trace['result']='receiver_cannot_reach'
                continue
            wait_until = eta
            net = max(1,_amount(state,units,target_in[1]+wait+target_out[1],supply['credit_units'])-current)
            earliest_wait = army_relief.boundary(eta)-now-out[0]
            wait_weight, wait_loss = _wait(game,state,road.reverse,half,earliest_wait,dynamic)
            cargo = _gross(net,out[2]+wait_loss)
            if cargo is None or cargo>policy['max_grain']:
                self.blockers['cargo_limit'] += 1
                if trace is not None:
                    trace['result']='cargo_limit'
                continue
            # Road relief dispatches an ordinary convoy. The receiver may
            # have assault passage that does not extend to its donor. Reuse
            # this only within one read or decision, before ownership changes.
            if owner not in self.denied:
                self.denied[owner] = route_network.denied(game, state, owner)
            if road.road in self.denied[owner]:
                self.blockers['transit'] += 1
                if trace is not None:
                    trace['result'] = 'transit'
                continue
            stock = emergency.stock(game,state,home)
            if trace is not None:
                trace.update(stock=stock,warehouse=home.grain,policy_reserve=policy['reserve_grain'],cargo=cargo)
            escorts = sorted(logistics._eligible(game,state,home),key=lambda i:(state.officers[i].troops,ref_sort_key(i)))[:MAX_ESCORTS]
            if trace is not None:
                trace['escorts']=list(escorts)
            for ident in escorts:
                self.quotes += 1
                if not logistics.escort_defence(game,state,home,[ident]):
                    self.blockers['donor_defence'] += 1
                    if trace is not None:
                        trace['eligible'].append(dict(officer=ident,result='donor_defence'))
                    continue
                provisions = army_relief.ration_budget(march_supply.ration_units(state,[ident]),out[1],wait_weight,back[1])
                cap = transport_capacity.physical(game,state,road.reverse)['physical_capacity'] if (
                    transport_capacity.enabled(state,'physical_capacity')) else None
                insufficient=cargo+provisions.total>stock or cap is not None and cargo+provisions.total>cap
                if trace is not None:
                    trace['eligible'].append(dict(officer=ident,escort_rations=provisions.total,
                        return_rations=provisions.returning,cap=cap,result='unfunded' if insufficient else 'viable'))
                if insufficient:
                    self.blockers['donor_grain_or_capacity'] += 1
                    continue
                results.append(dict(episode=key,kind=kind,target=row['id'],owner=owner,
                    source=home.id, origin=road.origin, road=road.road, officer=ident, cargo=cargo,
                    net=net, rations=provisions.total, return_rations=provisions.returning, receiver_rations=before,
                    eta=eta, exit_days=target_out[0], turn_back=army_relief.boundary(eta),
                    deadline=deadline, wait_until=wait_until, target_stop=road.midpoint,
                    sender_stop=half, out=road.reverse, back=road.outward, target_path=road.outward))
            if not escorts:
                self.blockers['no_spare_officer'] += 1
                if trace is not None:
                    trace['result']='no_spare_officer'
        return sorted(results,key=lambda x:(x['eta'],x['rations']+x['cargo'],x['road'],ref_sort_key(x['officer'])))


def _checkbook(book, ident, stop, tick):
    book.setdefault('road_checks',[]).append(dict(id=ident,stop=stop,issued=tick,closed=None))


def _close_check(book, ident, tick):
    for check in reversed(book.get('road_checks', ())):
        if check['id']==ident and check['closed'] is None:
            check['closed']=tick
            return


def _commit(game, state, target, offer):
    now = emergency.tick_now(state)
    pool = _pool(state)
    ident = pool['next_id']
    kind = offer['kind']
    available = _remaining(kind,target)
    source = state.cities[offer['source']]
    before = source.grain
    row = logistics.dispatch(game,state,dict(source=source.id,target=offer['origin'],officers=[offer['officer']],
        route_mode='land',cargo=dict(gold=0,grain=offer['cargo'],reserves=0)),offer['owner'],road_order=offer)
    row['road_relief'] = ident
    if kind=='convoy':
        ready = logistics._begin_journey(game,state,target,offer['origin'],source.id,'land',offer['target_path'],
                                          status='returning',reason='unsafe_return',prepaid=offer['receiver_rations'])
        if not ready:
            raise GameError('道路接濟條件已改變。')
        target.pop('emergency',None)
    episode = _request(state,kind,target,offer['net'])
    episode['attempts'] += 1
    task = dict(id=ident,episode=offer['episode'],kind=kind,target=target['id'],sender=row['id'],
        owner=row['owner'],source=source.id,origin=offer['origin'],road=offer['road'],created=now,
        eta=offer['eta'],wait_until=offer['wait_until'],target_stop=offer['target_stop'],sender_stop=offer['sender_stop'],
        planned_grain=offer['net'],received=0,phase='approach',reason=None,handoff=None,returned=None,
        receiver_end=None,receiver_moved=None,reusable_turn=None)
    pool['missions'][str(ident)] = task
    pool['next_id'] += 1
    _checkbook(_book(kind,target),ident,task['target_stop'],now)
    _checkbook(emergency.book(row),ident,task['sender_stop'],now)
    _report(state,'order',**task,officers=list(row['officers']),target_provisions=available,
            sender_provisions=offer['rations'],cargo=row['initial_cargo']['grain'],before=before,after=source.grain,
            order_cost=command_books.cost('dispatch_transport'),deadline=episode['deadline'],required=episode['required'])
    return task


def _request(state, kind, row, required):
    key = _key(kind,row)
    episodes = _pool(state)['episodes']
    if key not in episodes:
        now=emergency.tick_now(state)
        episodes[key]=dict(issued=now,deadline=now+MAX_WAIT,required=required,attempts=0,delivered=0,timely=0)
        _report(state,'request',episode=key,unit_kind=kind,unit_id=row['id'],owner=row['owner'],**episodes[key])
    return episodes[key]


def _inputs(offer):
    return {key:offer[key] for key in ('kind','target','source','road','officer')}


def execute(game, state, payload, owner):
    if (mode(state)!='full' or not isinstance(payload,dict) or set(payload)!={'kind','target','source','road','officer'}
            or type(payload['target']) is not int or payload['kind'] not in ('convoy','march')
            or not isinstance(payload['source'],str) or not isinstance(payload['road'],str)
            or type(payload['officer']) not in (int,str) or owner not in game.catalog.factions):
        raise GameError('道路接濟參數無效。')
    planner = Planner(game,state)
    for kind,target in planner.targets:
        if (kind,target['id'],target['owner'])!=(payload['kind'],payload['target'],owner):
            continue
        choices = planner.offers(kind,target,automatic=False,source=payload['source'])
        for offer in choices:
            if _inputs(offer)==payload:
                return _commit(game,state,target,offer)
    raise GameError('道路接濟條件已改變，請重新查詢。')


def open_ai(game,state,owner):
    # Owners without a moving formation avoid the graph and donor scan.
    if not command_books.can_spend(state,owner,'dispatch_transport'):
        if logistics_strategy.observed() and any(key.startswith(owner+':') for key in _pool(state)['episodes']):
            _report(state,'owner_skipped',owner=owner,tick=emergency.tick_now(state),
                    reason='command_books',scope='planner_not_entered')
        return False
    if not any(row['owner']==owner and _eligible_target(kind,row)
               for kind,rows in (('convoy',_convoys(state)),('march',_marches(state))) for row in rows):
        return False
    planner = Planner(game,state)
    options=[]
    opportunities=0
    observing=logistics_strategy.observed()
    for kind,row in planner.targets:
        if row['owner']==owner:
            opportunities += 1
            prior=planner.blockers.copy() if observing else None
            evidence=(dict(corridor_entries=[],donors=[],corridors_capped=False,short_circuit=None)
                      if observing else None)
            choices = planner.offers(kind,row,automatic=True,evidence=evidence)
            key = _key(kind,row)
            need = planner.requests.get(key)
            if need is not None:
                episode=_request(state,kind,row,choices[0]['net'] if choices else need)
                _report(state,'assessment',episode=key,owner=owner,required_now=need,original=episode['required'],
                        deadline=episode['deadline'],attempts=episode['attempts'],
                        blockers=dict(planner.blockers-prior) if observing else None)
            _report(state,'opportunity',episode=key,unit_kind=kind,unit_id=row['id'],owner=owner,
                    viable=len(choices),position=winter_travel.work(_book(kind,row)))
            if evidence is not None and (key in _pool(state)['episodes'] or choices):
                journey=_journey(kind,row)
                _report(state,'candidate_review',episode=key,unit_kind=kind,unit_id=row['id'],owner=owner,
                    tick=emergency.tick_now(state),position=march_supply.current_city(journey),
                    work=winter_travel.work(journey['supply']),path=journey['quote']['path'],
                    bag=journey['supply']['remaining'],officers=list(row['officers']),
                    viable=len(choices),**evidence)
            if choices:
                options.append((choices[0],row))
    _report(state,'planner',owner=owner,opportunities=opportunities,searches=planner.searches,
            candidates=planner.quotes,viable=len(options),rejected=dict(planner.blockers))
    if not options:
        return False
    offer,row = min(options,key=lambda pair:(pair[0]['eta'],pair[0]['rations']+pair[0]['cargo'],
                                             pair[0]['episode'],pair[0]['road']))
    _commit(game,state,row,offer)
    return True


@dataclass(frozen=True)
class Motion:
    stop: int
    interior: bool = False


class Frame:
    """Snapshot the active road duties once per simulation day."""

    def __init__(self,game,state,rows,convoys,tick):
        self.game,self.state,self.tick = game,state,tick
        self.march = {row['id']:row for row in rows}
        self.convoy = {row['id']:row for row in convoys}
        self.roads = {raw['id']:raw for raw in game._known_routes(state) if raw['mode']=='land'}
        self.moves = {}
        self.pairs = []
        for task in _pool(state)['missions'].values():
            sender = self.convoy.get(task['sender'])
            target = self.receiver(task)
            if sender is None:
                self.cancel(task,sender,target,'sender_missing')
                if task['returned'] is None:
                    task['returned'] = dict(tick=tick,city=None,reason='sender_missing')
                continue
            book = emergency.book(sender)
            if task['phase']=='return':
                if not _return_legal(game,state,sender,self.roads.get(task['road'])):
                    self.moves['convoy',sender['id']] = Motion(winter_travel.work(book))
                continue
            if task['phase']=='approach':
                pair = self.routes(task)
                status=self.approach_status(task,sender,target,pair)
                if status:
                    self.cancel(task,sender,target,status)
                else:
                    self.moves['convoy',sender['id']] = Motion(task['sender_stop'],interior=True)
                    self.moves[task['kind'],target['id']] = Motion(task['target_stop'])
                    self.pairs.append((task,sender,target,pair[0]))
                    continue
            self.moves['convoy',sender['id']] = Motion(winter_travel.work(book))

    def motion(self, kind, row):
        return self.moves.get((kind,row['id']))

    def receiver(self, task):
        return (self.convoy if task['kind']=='convoy' else self.march).get(task['target'])

    def routes(self, task):
        donor=self.state.cities.get(task['source'])
        if donor is None or donor.owner!=task['owner']:
            return None
        return _road_quotes(self.game,self.state,self.roads.get(task['road']),task['origin'],task['source'])

    def approach_status(self,task,sender,target,pair):
        if pair is None or pair[0]['days']*WORK!=2*task['sender_stop']:
            return 'road_or_receiver_access'
        if self.tick>task['wait_until']:
            return 'window_expired'
        if (target is None or target['owner']!=task['owner'] or sender['owner']!=task['owner']
                or not target['officers'] or not sender['officers']):
            return 'receiver_or_escort_missing'
        if any(_book(kind,row)['retreat_requested'] or _book(kind,row)['clock_tick']!=self.tick-1
               for kind,row in (('convoy',sender),(task['kind'],target))):
            return 'movement_interrupted'
        journey=_journey(task['kind'],target)
        if (sender['journeys'][-1]['quote']!=pair[1]
                or not _stop_on_road(journey,task,recipient=True)
                or not task['target_stop']-task['sender_stop']<=winter_travel.work(journey['supply'])<=task['target_stop']):
            return 'receiver_moved'
        return None

    def cancel(self,task,sender,target,reason):
        if task['phase']!='approach':
            return
        task.update(phase='recall',reason=reason)
        if target is not None:
            _close_check(_book(task['kind'],target),task['id'],self.tick-1)
        _report(self.state,'cancel',mission=task['id'],episode=task['episode'],tick=self.tick,reason=reason)

    def handoffs(self):
        game,state,tick = self.game,self.state,self.tick
        for task,sender,target,back in self.pairs:
            source=state.cities[task['source']]
            sender_book,target_book = emergency.book(sender),_book(task['kind'],target)
            if not (sender_book['clock_tick']==target_book['clock_tick']==tick
                    and winter_travel.work(sender_book)==task['sender_stop']
                    and winter_travel.work(target_book)==task['target_stop']):
                continue
            if (sender_book['shortage_streak'] or target_book['shortage_streak']
                    or not sender['officers'] or not target['officers']):
                self.cancel(task,sender,target,'unfunded_meal')
                continue
            if task['kind']=='convoy' and not emergency.can_receive(game,state,target,source):
                self.cancel(task,sender,target,'receiver_city_full')
                continue
            dynamic='winter' in sender_book
            length=back['days']*WORK
            stop=task['sender_stop']
            returning=_scope(game,state,back,stop,length,dynamic)
            target_return=_scope(game,state,back,stop,length,'winter' in target_book)
            if returning is None or target_return is None:
                self.cancel(task,sender,target,'return_unavailable')
                continue
            wait=_wait(game,state,sender['journeys'][-1]['quote'],stop,army_relief.boundary(tick)-tick,dynamic)[0]
            protected=_amount(state,_units(state,'convoy',sender),returning[1]+wait,sender_book['credit_units'])
            deficit=max(0,protected-sender_book['remaining'])
            needed=max(0,_amount(state,_units(state,task['kind'],target),target_return[1],target_book['credit_units'])
                       -_remaining(task['kind'],target))
            room=logistics.LIMIT-target_book['remaining']
            if task['kind']=='convoy' and transport_capacity.enforced(state,target):
                cap=transport_capacity.physical(game,state,back)['physical_capacity']
                if cap is not None:
                    room=min(room,cap-emergency.available(target))
            amount=min(needed,room,sender['cargo']['grain']-deficit)
            if amount<=0:
                self.cancel(task,sender,target,'already_funded' if not needed else 'protected_return_or_capacity')
                continue
            before=target_book['remaining']
            cargo_before=sender['cargo']['grain']
            grain_rotation.handoff(state, sender, target, amount)
            march_supply.receive(target_book,amount,'convoy',sender['id'],state.turn)
            logistics._cargo_change(sender,'road_supply',dict(sender['cargo'],grain=cargo_before-amount),tick,
                dict(mission=task['id'],road=task['road'],kind=task['kind'],target=target['id']))
            sender['delivered']['grain'] += amount
            sender['delivery_done'] = True
            sender_book['waiting'] = True
            task.update(phase='handed',handoff=tick,received=amount,reason=None)
            _close_check(target_book,task['id'],tick)
            episode=_pool(state)['episodes'][task['episode']]
            on_time=min(amount,episode['required']-episode['timely']) if tick<=episode['deadline'] else 0
            episode['delivered']+=amount
            episode['timely']+=on_time
            _report(state,'handoff',mission=task['id'],episode=task['episode'],tick=tick,road=task['road'],
                    receiver=target['id'],sender=sender['id'],need=needed,room=room,protected=protected,
                    sender_rations=sender_book['remaining'],cargo_before=cargo_before,cargo_after=sender['cargo']['grain'],
                    receiver_before=before,receiver_after=target_book['remaining'],grain=amount,timely=on_time)

    def observe(self):
        if not logistics_strategy.observed():
            return
        for task in _pool(self.state)['missions'].values():
            for kind,side,row in ((task['kind'],'receiver',self.receiver(task)),('convoy','sender',self.convoy.get(task['sender']))):
                if row is None:
                    continue
                journey=_journey(kind,row)
                book=journey['supply']
                _report(self.state,'position',mission=task['id'],episode=task['episode'],side=side,tick=self.tick,
                        unit_kind=kind,unit_id=row['id'],clock=book['clock_tick'],city=march_supply.current_city(journey),
                        route=[leg['id'] for leg in journey['quote']['routes']],work=winter_travel.work(book),
                        bag=book['remaining'],cargo=row['cargo']['grain'] if kind=='convoy' else 0,
                        phase=task['phase'],meals=book['consumed'],hunger=book['shortage_days'],losses=book['lost'])

    def receiver_progress(self):
        for task in _pool(self.state)['missions'].values():
            receiver=self.receiver(task)
            if task['handoff'] is None or receiver is None:
                continue
            journey=_journey(task['kind'],receiver)
            if task['receiver_moved'] is None and winter_travel.work(journey['supply'])>task['target_stop']:
                task['receiver_moved']=self.tick
                _report(self.state,'receiver_resumed',mission=task['id'],tick=self.tick)
            if task['kind']=='march' and task['receiver_end'] is None and task['receiver_moved'] is not None:
                here=march_supply.current_city(journey)
                if here==task['source'] and self.state.cities[here].owner==task['owner']:
                    task['receiver_end']=dict(tick=self.tick,city=here,reason='reached_supply')
                    _report(self.state,'receiver_end',mission=task['id'],**task['receiver_end'])


def reconcile(game,state):
    if mode(state)!='full' or not _pool(state)['missions']:
        return
    # A standalone diplomacy, arrival or succession command may invalidate
    # an order without advancing the movement clock.
    current=emergency.tick_now(state)
    Frame(game,state,_marches(state),_convoys(state),current+1)
    settle(game,state)


def can_review(state):
    return mode(state)!='off'


def frame(game,state,rows,convoys,tick):
    if mode(state)=='full' and _pool(state)['missions']:
        return Frame(game,state,rows,convoys,tick)
    return None


def managed(state,row):
    if mode(state)!='full':
        return False
    return ('road_relief' in row or any(task['kind']=='convoy' and task['target']==row['id'] and task['phase']=='approach'
                                     for task in _pool(state)['missions'].values()))


def discharged(state, ident):
    """Close this party's remaining receipt after the physical handoff or recall."""
    for task in state.extension.get(POOL, {}).get('missions', {}).values():
        if task['sender'] == ident and task['returned'] is None:
            task['returned'] = dict(tick=emergency.tick_now(state), city=None, reason='empty_closed')
        if task['kind'] == 'convoy' and task['target'] == ident and task['receiver_end'] is None:
            task['receiver_end'] = dict(tick=emergency.tick_now(state), city=None, reason='empty_closed')
            _report(state, 'receiver_end', mission=task['id'], officers=[], reusable_turn=None, **task['receiver_end'])


def docked(state,row,city,tick):
    if mode(state)!='full':
        return
    for task in _pool(state)['missions'].values():
        if row['id']==task['sender']:
            task['returned']=dict(city=city,tick=tick,reason='received')
            task['reusable_turn']=state.turn+logistics.RULES['receipt_turns']
            journey=row['journeys'][-1]
            book=journey['supply']
            officers=list(row['officers'])
            route=journey['quote']
            distance=sum(leg['days'] for leg in route['routes'][:route['path'].index(city)])
            physical=march_supply._completion_tick(book,distance)
            if physical is None:
                physical=tick
            if state.extension[FIELD] in CUSTODY_VERSIONS:
                task['returned'].update(officers=officers,physical_tick=physical)
            _report(state,'sender_return',mission=task['id'],officers=list(row['officers']),
                    cargo=row['cargo']['grain'],bag=book['remaining'],
                    shortage=sum(j['supply']['shortage_days'] for j in row['journeys']),
                    losses=sum(j['supply']['lost'] for j in row['journeys']),
                    reusable_turn=task['reusable_turn'],city=city,tick=tick,physical_tick=physical,reason='received')
        if task['kind']=='convoy' and row['id']==task['target']:
            task['receiver_end']=dict(city=city,tick=tick,reason='received')
            _report(state,'receiver_end',mission=task['id'],officers=list(row['officers']),
                    reusable_turn=state.turn+logistics.RULES['receipt_turns'],**task['receiver_end'])


def _return_legal(game,state,sender,raw):
    journey=sender['journeys'][-1]
    return (raw is not None and state.cities[journey['target']].owner==sender['owner']
            and _direction(game,state,raw,journey['source'],journey['target'])==journey['quote'])


def _finish_sender(game,state,sender,task,roads):
    journey=sender['journeys'][-1]
    book=journey['supply']
    tick=book['clock_tick']
    here=march_supply.current_city(journey)
    if here is not None and emergency.can_receive(game,state,sender,state.cities[here]):
        logistics._dock(game,state,sender,state.cities[here],terminal_tick=tick)
        return
    raw=roads.get(task['road'])
    if task['phase']=='return' and _return_legal(game,state,sender,raw):
        return
    routes=_road_quotes(game,state,raw,task['origin'],task['source'])
    if routes is None or len(sender['journeys'])>=logistics.RULES['max_journeys']:
        return
    position=winter_travel.work(book)
    for quote in routes:
        origin,city=quote['path']
        if not emergency.can_receive(game,state,sender,state.cities[city]):
            continue
        length=quote['days']*WORK
        reversed_route=quote['path']!=journey['quote']['path']
        start=length-position if reversed_route else position
        returning=_scope(game,state,quote,start,length,'winter' in book)
        if returning is None:
            continue
        need=_amount(state,emergency.convoy_units(state,sender),returning[1],book['credit_units'])
        if need>emergency.available(sender) or not transport_capacity.fits(game,state,sender,quote,minimum=need):
            continue
        _close_check(book,task['id'],tick)
        if logistics._begin_journey(game,state,sender,origin,city,'land',quote,status='returning',
                reason='escort_return',prepaid=need,road_start=start):
            task['phase']='return'
            _report(state,'reverse' if reversed_route else 'redirect',mission=task['id'],tick=tick,
                    road=task['road'],work=position,opposite_work=start,road_length=length,
                    necessary_rations=need,receiving_city=city)
            return


def settle(game,state):
    if mode(state)!='full':
        return
    pool=_pool(state)
    if not pool['missions'] and not pool['episodes']:
        return
    convoys={row['id']:row for row in _convoys(state)}
    marches={row['id']:row for row in _marches(state)}
    tick=emergency.tick_now(state)
    roads={raw['id']:raw for raw in game._known_routes(state) if raw['mode']=='land'} if pool['missions'] else {}
    for ident,task in list(pool['missions'].items()):
        sender=convoys.get(task['sender'])
        target=(convoys if task['kind']=='convoy' else marches).get(task['target'])
        if sender is not None and task['phase']!='approach':
            _finish_sender(game,state,sender,task,roads)
        if sender is None and task['returned'] is None:
            task['returned']=dict(tick=tick,city=None,reason='sender_missing')
            if task['phase']=='approach':
                task.update(phase='recall',reason='sender_missing')
                if target is not None:
                    _close_check(_book(task['kind'],target),task['id'],tick)
        if target is None and task['receiver_end'] is None:
            task['receiver_end']=dict(tick=tick,city=None,reason='left_queue')
            _report(state,'receiver_end',mission=task['id'],**task['receiver_end'])
        if task['returned'] is None or task['handoff'] is not None and task['receiver_end'] is None:
            continue
        task['phase']='closed'
        pool['history'].append(task)
        del pool['missions'][ident]
        _report(state,'finish',**task)
    if len(pool['history'])>HISTORY:
        del pool['history'][:-HISTORY]
    present={_key(kind,row) for kind,inventory in (('convoy',convoys.values()),('march',marches.values()))
             for row in inventory}
    retained={task['episode'] for task in (*pool['missions'].values(),*pool['history'])}
    for key in pool['episodes'].keys()-present-retained:
        del pool['episodes'][key]


def _return_threats(state,owner):
    arrivals={}
    for march in _marches(state):
        if march['kind']=='attack' and march['owner']!=owner and not historical_campaigns.allied(state,owner,march['owner']):
            city,turn=march['target'],march['arrival_turn']
            arrivals[city]=min(turn,arrivals.get(city,turn))
    return arrivals


def _return_threatened(state,option,arrivals):
    quote=option.quote
    eta=state.turn+(quote.days+9)//10
    return quote.risk or any(city in arrivals and arrivals[city]<=eta for city in quote.route['path'][1:])


def _return_cargo(game,state,row,option):
    # A fresh return carries up to the current bag or the new prepayment,
    # whichever is greater. Only prepayment above the bag consumes the load.
    additional=max(0,option.budget.total-emergency.book(row)['remaining'])
    grain=max(0,row['cargo']['grain']-additional)
    return logistics.projected_grain(game,option.quote.route,grain,
                                    remainder=row.get(logistics.LOSS_FIELD,0),state=state)


def _economical_custody(game,state,row,option):
    cargo=row['cargo']
    return (not cargo['grain'] or cargo['reserves'] or cargo['treasure']
            or _return_cargo(game,state,row,option)>option.budget.total)


def _funded_home(game,state,row,closest,feasible,checked):
    if checked is not None:
        checked['home_preference']='not_evaluated'
    if closest.target==row['source'] or row['delivery_done'] or not row['cargo']['grain']:
        return closest
    # Keep the nearest refuge within the independently carried budget as a
    # fallback. Home must use exactly the same legal exit before continuing.
    if closest.budget.total>emergency.book(row)['remaining']:
        if checked is not None:
            checked['home_preference']='refuge_requires_cargo_rations'
        return closest
    prefix=closest.quote.route['routes']
    home=sorted((option for option in feasible if option.target==row['source']
                 and option.quote.route['routes'][:len(prefix)]==prefix),key=emergency.option_rank)
    threats=_return_threats(state,row['owner']) if home else {}
    rejection='no_funded_home_on_exit'
    for option in home:
        if _return_threatened(state,option,threats):
            rejection='return_threat'
        elif winter_travel.seasonal_forecast(game,state,option.quote.route)['reaches']:
            rejection='return_weather'
        elif _return_cargo(game,state,row,option)<=option.budget.total:
            rejection='return_rations_outweigh_cargo'
        else:
            if checked is not None:
                checked['home_preference']='funded_home_on_exit'
            return option
    if checked is not None:
        checked['home_preference']=rejection
    return closest


class _SafetyReview(emergency.Review):
    @cached_property
    def land_neighbors(self):
        # Geometry lasts for this review phase. Ownership, access, city
        # capacity and transport funding are evaluated on the live state.
        neighbors=defaultdict(set)
        for road in self.game._known_routes(self.state):
            origin,destination=road['from'],road['to']
            if road['mode']=='land' and origin in self.state.cities and destination in self.state.cities:
                neighbors[origin].add(destination)
                neighbors[destination].add(origin)
        return neighbors


def _rear_refuge(game,state,row,closest,feasible,review):
    if (closest.quote.risk or row['delivery_done'] or not row['cargo']['grain']
            or closest.budget.total<=emergency.book(row)['remaining']):
        return closest
    lead=closest.quote.route['routes']
    horizon=closest.quote.days+emergency.REVIEW_DAYS
    options=[option for option in feasible if option.target!=closest.target and not option.quote.risk
             and option.quote.days<=horizon and option.quote.route['routes'][:len(lead)]==lead]
    if not options:
        return closest
    owner=row['owner']
    neighbors=review.land_neighbors
    pressure={}
    for city in {option.target for option in options}|{closest.target}:
        pressure[city]=sum(1 for node in neighbors.get(city,())
            if (neighbor:=state.cities[node].owner) not in ('neutral',owner)
            and not historical_campaigns.allied(state,owner,neighbor))
    threats=_return_threats(state,owner)
    return next((option for option in sorted(options,
                   key=lambda x:(pressure[x.target],emergency.option_rank(x)))
                 if pressure[option.target]<pressure[closest.target]
                 and not _return_threatened(state,option,threats)
                 and not winter_travel.seasonal_forecast(game,state,option.quote.route)['reaches']),closest)


def _custody_options(game,state,row,review,here,checked,*,costed=False):
    """Keep an undelivered load in the original supply area if its own escort can return."""
    home=state.cities[row['source']]
    if row['delivery_done']:
        rejection='already_delivered'
    elif here==home.id:
        rejection='already_home'
    elif not any(row['cargo'].values()):
        rejection='empty_cargo'
    elif len(row['journeys'])>=logistics.RULES['max_journeys']:
        rejection='journey_limit'
    elif not emergency.can_receive(game,state,row,home):
        rejection='home_cannot_receive'
    # Free stock here excludes committed supply and the next civilian,
    # garrison and wage payments. A node that needs the load keeps it.
    elif not emergency.stock(game,state,state.cities[here]):
        rejection='local_protected_stock'
    else:
        rejection=None
    if rejection:
        if checked is not None:
            checked['custody_rejected']=rejection
        return []
    options=[]
    threats=_return_threats(state,row['owner'])
    for option in review.options(row,here,[home.id]):
        quote=option.quote
        if option.budget.total>emergency.book(row)['remaining']:
            rejection='own_rations'
        elif _return_threatened(state,option,threats):
            rejection='return_threat'
        elif winter_travel.seasonal_forecast(game,state,quote.route)['reaches']:
            rejection='return_weather'
        elif costed and not _economical_custody(game,state,row,option):
            rejection='return_rations_outweigh_cargo'
        else:
            rejection=None
            options.append(option)
        if checked is not None:
            checked['alternatives'].append(_exit_evidence(option,rejection))
    if checked is not None:
        checked['custody_rejected']=(None if options else
            checked['alternatives'][0]['rejection'] if checked['alternatives'] else 'no_legal_home_quote')
    return options


def _exit_evidence(option,rejection):
    return dict(city=option.target,days=option.quote.days,required=option.budget.total,
                risk=option.quote.risk,roads=[leg['id'] for leg in option.quote.route['routes']],rejection=rejection)


def _escape(game,state,row,review=None,*,automatic=False,checked=None):
    if not _eligible_target('convoy',row) or managed(state,row):
        if checked is not None:
            checked['escape_rejected']='ineligible_or_managed'
        return None, None
    book=emergency.book(row)
    here=march_supply.current_city(row['journeys'][-1])
    if here is None or not (book['waiting'] or book['retreat_requested'] or state.cities[here].owner!=row['owner']):
        if checked is not None:
            checked['escape_rejected']='not_at_node' if here is None else 'not_stranded'
        return None,None
    review=review or _SafetyReview(game,state)
    city=state.cities[here]
    blocker=logistics._receiving_blocker(game,state,row,city,returning=True) if city.owner==row['owner'] else 'wrong_owner'
    if checked is not None:
        checked['local_receive']=blocker or 'legal'
    if blocker is None:
        if automatic and state.extension[FIELD] in CUSTODY_VERSIONS:
            options=_custody_options(game,state,row,review,here,checked,
                                     costed=state.extension[FIELD] in COST_VERSIONS)
            if options:
                return here,min(options,key=emergency.option_rank)
        return here,None
    if len(row['journeys'])>=logistics.RULES['max_journeys']:
        if checked is not None:
            checked['escape_rejected']='journey_limit'
        return None,None
    receiving=[key for key,city in state.cities.items() if emergency.can_receive(game,state,row,city)]
    options=review.options(row,here,sorted(receiving))
    feasible=[option for option in options if option.budget.total<=emergency.available(row)]
    if checked is not None:
        checked.update(considered=len(options),receiving=len(receiving))
        checked['alternatives'].extend(_exit_evidence(o,None if o.budget.total<=emergency.available(row) else 'rations')
                                       for o in sorted(options,key=emergency.option_rank)[:3])
    if not feasible:
        if checked is not None:
            checked['escape_rejected']='no_funded_quote' if options else 'no_legal_receiving_quote'
        return None,None
    closest=min(feasible,key=emergency.option_rank)
    selected=closest
    version=state.extension[FIELD]
    if automatic and version in COST_VERSIONS:
        selected=_funded_home(game,state,row,closest,feasible,checked)
        if version==VERSION and selected is closest:
            selected=_rear_refuge(game,state,row,closest,feasible,review)
            if checked is not None and selected is not closest:
                checked['rear_refuge_from']=closest.target
    return here,selected


def _evacuate(game,state,row,here,option):
    if option is None:
        return logistics._dock(game,state,row,state.cities[here])
    route=option.quote.route
    if logistics._keep_return_journey(row,here,option.target,route):
        if state.extension[FIELD] in CUSTODY_VERSIONS:
            emergency.book(row)['waiting']=False
        return True
    if logistics._begin_journey(game,state,row,here,option.target,option.quote.mode,route,
            status='returning',reason='unsafe_return',prepaid=option.budget.total):
        row.pop('emergency',None)
        _report(state,'evacuation',unit_kind='convoy',unit_id=row['id'],owner=row['owner'],from_city=here,
                city=option.target,route=[leg['id'] for leg in route['routes']],required=option.budget.total,
                days=option.quote.days,tick=emergency.tick_now(state))
        return True
    return False


def _resolve_exit(game,state,row,review=None,*,automatic):
    # Diagnostics observe the existing assessment and execution, never a second
    # call to planning or a second inventory posting.
    checked=dict(alternatives=[],local_receive='not_evaluated',custody_rejected='not_evaluated',
                 escape_rejected='not_evaluated',home_preference='not_evaluated') if logistics_strategy.observed() else None
    here,option=_escape(game,state,row,review,automatic=automatic,checked=checked)
    if checked is None:
        return here is not None and _evacuate(game,state,row,here,option)
    journey=row['journeys'][-1]
    before=dict(unit_kind='convoy',unit_id=row['id'],owner=row['owner'],
                birth_turn=row['journeys'][0]['departure_turn'],journey_index=len(row['journeys'])-1,
                tick=emergency.tick_now(state),officers=list(row['officers']),original_target=row['original_target'],
                original_eta=row.get('original_eta'),source=row['source'],position=march_supply.current_city(journey),
                work=winter_travel.work(journey['supply']),cargo=dict(row['cargo']),bag=journey['supply']['remaining'],
                cause=row['reason'],original_delivered=row['delivery_done'],automatic=automatic,
                **checked)
    executed=here is not None and _evacuate(game,state,row,here,option)
    action=('delegate' if here is None else 'receive_here' if option is None else
            'keep_return' if journey is row['journeys'][-1] else 'start_return')
    _report(state,'safety_decision',**before,action=action,executed=executed,
            receiving_city=option.target if option is not None else here,
            selected=_exit_evidence(option,None) if option is not None else None,
            reason=('no_funded_safe_exit' if here is None else 'receive_at_owned_node' if option is None else
                    'preserve_undelivered_cargo' if checked['local_receive']=='legal' else
                    'funded_home_on_exit' if checked['home_preference']=='funded_home_on_exit' else
                    'funded_rear_refuge' if 'rear_refuge_from' in checked else 'funded_accessible_refuge'))
    return executed


def review_returns(game,state):
    review=None
    for row in list(_convoys(state)):
        if not _eligible_target('convoy',row) or not emergency.book(row)['waiting']:
            continue
        review=review or _SafetyReview(game,state)
        _resolve_exit(game,state,row,review,automatic=True)


def execute_exit(game,state,payload,owner):
    if (not can_review(state) or state.phase!='city' or not isinstance(payload,dict) or set(payload)!={'target'}
            or type(payload['target']) is not int):
        raise GameError('道路撤離參數無效。')
    row=next((row for row in _convoys(state) if row['id']==payload['target'] and row['owner']==owner),None)
    if row is not None and _resolve_exit(game,state,row,automatic=False):
        return True
    raise GameError('道路撤離條件已改變，請重新查詢。')


def _stop_on_road(journey,task,*,recipient):
    start=0
    a,b=(task['origin'],task['source']) if recipient else (task['source'],task['origin'])
    stop=task['target_stop'] if recipient else task['sender_stop']
    for leg in journey['quote']['routes']:
        length=leg['days']*WORK
        if (leg['id'],leg['from'],leg['to'],leg['mode'])==(task['road'],a,b,'land'):
            return length==2*task['sender_stop'] and stop==start+length//2
        start+=length
    return False


def _released_escorts(game,state,task,cache):
    returned=task['returned']
    if not returned or not returned.get('officers'):
        return []
    city=state.cities[returned['city']]
    pool=logistics._pool(state)
    if city.id not in cache:
        cache[city.id]=set(logistics._eligible(game,state,city)) if state.phase in ('city','ai') else set()
    result=[]
    for ident in returned['officers']:
        until=pool['receipts'].get(str(ident),0)
        if until>state.turn:
            status='escort_cooling'
        elif city.owner!=task['owner'] or ident not in city.roster.officer_ids:
            status='escort_not_present'
        elif ident not in cache[city.id]:
            status='escort_other_duty'
        elif not command_books.can_spend(state,task['owner'],'dispatch_transport'):
            status='command_books'
        else:
            status=transport_capacity.dispatch_blocker(state,city) or 'escort_eligible'
        result.append(dict(officer=ident,status=status,reusable_turn=until if status=='escort_cooling' else None))
    return result


def view(game,state,owner):
    pool=_pool(state)
    tasks=[dict(task) for task in pool['missions'].values() if owner in (task['owner'],'observer')]
    history=[dict(task) for task in reversed(pool['history']) if owner in (task['owner'],'observer')][:5]
    roster_cache={}
    for task in (*tasks,*history):
        if state.extension[FIELD] in CUSTODY_VERSIONS:
            task['escort_status']=_released_escorts(game,state,task,roster_cache)
    result=dict(mode=mode(state),version=state.extension[FIELD],tasks=tasks,history=history,options=[],exits=[],risks=[])
    if state.phase!='city' or owner not in game.catalog.factions:
        return result
    planner=Planner(game,state) if mode(state)=='full' else None
    for row in _convoys(state):
        if row['owner']!=owner or not _eligible_target('convoy',row):
            continue
        journey=row['journeys'][-1]
        book=journey['supply']
        here=march_supply.current_city(journey)
        if not (book['waiting'] or book['retreat_requested'] or here and state.cities[here].owner!=owner):
            continue
        start,choice=_escape(game,state,row)
        if start is not None:
            result['exits'].append(dict(target=row['id'],origin=start,city=choice.target if choice else start,
                                        days=choice.quote.days if choice else 0,grain=choice.budget.total if choice else 0))
        result['risks'].append(dict(kind='convoy',target=row['id'],city=here,grain=emergency.available(row),
                                    reason=row.get('reason')))
    if planner:
        for kind,row in planner.targets:
            if row['owner']!=owner:
                continue
            previous=planner.blockers.copy()
            choices=planner.offers(kind,row,automatic=False)
            reasons=list((planner.blockers-previous).keys())
            risk=next((item for item in result['risks'] if (item['kind'],item['target'])==(kind,row['id'])),None)
            if risk is None and (choices or _key(kind,row) in planner.requests):
                journey=_journey(kind,row)
                risk=dict(kind=kind,target=row['id'],city=march_supply.current_city(journey),
                          grain=_remaining(kind,row),reason=None)
                result['risks'].append(risk)
            if risk is not None:
                journey=_journey(kind,row)
                risk.update(restrictions=reasons,position=march_supply.current_city(journey) or march_supply.last_city(journey))
            if choices:
                offer=choices[0]
                result['options'].append(dict(**_inputs(offer),origin=offer['origin'],eta=offer['eta'],
                    now=emergency.tick_now(state),exit_days=offer['exit_days'],grain=offer['net'],cargo=offer['cargo'],
                    rations=offer['rations'],return_rations=offer['return_rations'],receiver_rations=offer['receiver_rations']))
    return result


def validate(state):
    extension=state.extension
    keys={FIELD,MODE,POOL}&extension.keys()
    if not keys:
        return
    if keys!={FIELD,MODE,POOL} or type(extension[FIELD]) is not int or extension[FIELD] not in VERSIONS or (
            extension[MODE] not in ('safety','full') or rules.version(state)!=rules.CURRENT):
        raise ValueError('Road safety rules version')
    pool=_pool(state)
    if not isinstance(pool,dict) or set(pool)!={'next_id','episodes','missions','history'} or (
            type(pool['next_id']) is not int or not 1<=pool['next_id']<=1_000_001
            or not isinstance(pool['episodes'],dict) or not isinstance(pool['missions'],dict)
            or not isinstance(pool['history'],list) or len(pool['history'])>HISTORY):
        raise ValueError('Road safety ledger')
    convoys={row['id']:row for row in _convoys(state)}
    marches={row['id']:row for row in _marches(state)}
    if mode(state)=='safety' and (pool['next_id']!=1 or any(pool[k] for k in ('episodes','missions','history'))):
        raise ValueError('Safety mode cannot hold a road mission')
    active=set();senders=set();identities=set()
    clock=emergency.tick_now(state)
    expected={'id','episode','kind','target','sender','owner','source','origin','road','created','eta','wait_until',
              'target_stop','sender_stop','planned_grain','received','phase','reason','handoff','returned',
              'receiver_end','receiver_moved','reusable_turn'}
    for task in (*pool['missions'].values(),*pool['history']):
        if not isinstance(task,dict) or set(task)!=expected or task['kind'] not in ('march','convoy') or (
                any(type(task[key]) is not int or task[key]<0 for key in ('id','target','sender','created','eta',
                   'wait_until','target_stop','sender_stop','planned_grain','received'))
                or not 0<task['id']<pool['next_id'] or task['id'] in identities or not task['sender_stop']
                or task['target_stop']<task['sender_stop'] or task['sender_stop']%WORK
                or task['phase'] not in ('approach','handed','recall','return','closed')
                or task['created']>clock or not task['created']<task['eta']<=task['wait_until']
                or task['episode'] not in pool['episodes'] or task['source'] not in state.cities
                or task['origin'] not in state.cities or task['origin']==task['source']
                or task['episode']!=f"{task['owner']}:{task['kind']}:{task['target']}"
                or task['handoff'] is not None and not task['created']<task['handoff']<=min(clock,task['wait_until'])
                or bool(task['received'])!=(task['handoff'] is not None)):
            raise ValueError('Road safety mission')
        identities.add(task['id'])
        returned=task['returned']
        if extension[FIELD] in CUSTODY_VERSIONS and returned and returned['city'] is not None and (
                set(returned)!={'city','tick','reason','physical_tick','officers'}
                or returned['city'] not in state.cities
                or type(returned['physical_tick']) is not int or not task['created']<=returned['physical_tick']<=returned['tick']
                or not isinstance(returned['officers'],list) or any(type(i) not in (int,str) for i in returned['officers'])
                or len(set(returned['officers']))!=len(returned['officers'])):
            raise ValueError('Road safety receiving manifest')
        if task['phase']=='closed':
            if task not in pool['history'] or task['returned'] is None:
                raise ValueError('Road safety terminal receipt')
            continue
        if pool['missions'].get(str(task['id'])) is not task or task['sender'] in senders:
            raise ValueError('Road safety active identity')
        senders.add(task['sender'])
        sender=convoys.get(task['sender'])
        if sender is None:
            if task['phase']=='approach' and task['returned'] is not None:
                raise ValueError('Road safety returned before handoff')
        elif (sender.get('road_relief')!=task['id'] or sender['owner']!=task['owner'] or sender['source']!=task['source']
                or sender['delivered']['grain']!=task['received'] or not _stop_on_road(sender['journeys'][0],task,recipient=False)
                or [(entry['day'],entry['reference']['target']) for entry in sender['cargo_ledger'] if entry['kind']=='road_supply']
                    != ([(task['handoff'],task['target'])] if task['handoff'] is not None else [])):
            raise ValueError('Road safety escort receipt')
        target=(convoys if task['kind']=='convoy' else marches).get(task['target'])
        if task['phase']=='approach':
            if (task['episode'] in active or sender is None or target is None or target['owner']!=task['owner']
                    or not _stop_on_road(_journey(task['kind'],target),task,recipient=True)
                    or not _open_check(emergency.book(sender),task,'sender')
                    or not _open_check(_book(task['kind'],target),task,'target')):
                raise ValueError('Road safety active checkpoint')
            active.add(task['episode'])
    if any(str(row['road_relief']) not in pool['missions'] for row in convoys.values() if 'road_relief' in row):
        raise ValueError('Road escort lacks its duty')
    for key,episode in pool['episodes'].items():
        if not isinstance(key,str) or not isinstance(episode,dict) or set(episode)!={
                'issued','deadline','required','attempts','delivered','timely'} or any(
                type(value) is not int or value<0 for value in episode.values()) or not (
                0<episode['required'] and episode['attempts']<=MAX_ATTEMPTS
                and episode['issued']<=clock and episode['issued']<episode['deadline']<=episode['issued']+MAX_WAIT
                and episode['timely']<=min(episode['required'],episode['delivered'])):
            raise ValueError('Road safety episode')


def _open_check(book, task, side):
    return [check for check in book.get('road_checks',()) if check['closed'] is None]==[
        dict(id=task['id'],stop=task[side+'_stop'],issued=task['created'],closed=None)]
