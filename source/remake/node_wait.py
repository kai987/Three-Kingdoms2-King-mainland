"""Opt-in decisions for ordinary armies stalled at a real friendly depot."""
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import NamedTuple

from . import public_granary
from . import army_relief, historical_campaigns, logistics, logistics_rules as rules, logistics_strategy
from . import march_supply, node_refill, route_safety, winter_climate, winter_forecast, winter_travel, winter_weather
from .errors import GameError
from .route_hazards import route_allowed

FIELD = 'node_wait_rules_version'
VERSION = 307
WINDOW = march_supply.RETREAT_DAYS


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION):
        raise GameError('中繼滯留規則版本無效。')
    if version:
        state.extension[FIELD] = version


def normalize(extension):
    value = extension.get(FIELD)
    if type(value) is int and value == 0:
        del extension[FIELD]


def validate(state):
    if FIELD in state.extension and (type(state.extension[FIELD]) is not int or state.extension[FIELD] != VERSION):
        raise ValueError('Invalid node wait rules')


def supported(state):
    return state.extension.get(FIELD) == VERSION and node_refill.supported(state)


def stationary_tail(book, now):
    """Check only this journey and the last WINDOW day slots."""
    if book['clock_tick'] != now or now - book['start_tick'] < WINDOW:
        return ()
    tick, tail = now, []
    for period in reversed(book['periods']):
        if period['turn'] != (tick-1)//10+2 or len(period['days']) != (tick-1)%10+1:
            return ()
        for meal in reversed(period['days']):
            if meal is None or meal[2] != 0:
                return ()
            tail.append((tick, meal))
            if len(tail) == WINDOW:
                return tuple(reversed(tail))
            tick -= 1
    return ()


class Trip(NamedTuple):
    days: int
    weight: int
    seasonal: dict | None

    @property
    def conservative_days(self):
        return max(self.days, self.seasonal['expected_arrival_days']) if self.seasonal else self.days

    @property
    def conservative_weight(self):
        return max(self.weight, self.seasonal['total_ration_weight']) if self.seasonal else self.weight

    @property
    def minimum_weight(self):
        return min(self.weight, self.seasonal['total_ration_weight']) if self.seasonal else self.weight


@dataclass(frozen=True, slots=True)
class Relay:
    city: str
    position: int
    stop: int
    units: int
    divisor: int
    bag: int
    credit: int
    weight: int
    allowance: int
    basic: int
    tail: tuple

    @property
    def funds(self):
        return self.bag*self.divisor+self.credit


class Exit(NamedTuple):
    city: str
    quote: dict
    days: int
    weight: int
    grain_at_receipt: int


def _trip(game, state, quote, *, position=0, stop=None, start_in=0):
    days, weight, blocked = winter_travel.checkpoint_forecast(game,state,quote,position=position,stop=stop)
    if blocked or days is None:
        return None
    seasonal = None
    if winter_climate.forecast_enabled(state) and days:
        seasonal = winter_forecast.estimate(game,state,quote,position=position,stop=stop,
                                             start_in=start_in,conservative=True)
        if seasonal['bounded'] or seasonal['currently_blocked']:
            return None
    return Trip(days,weight,seasonal)


def _region(game, city):
    return game.catalog.climate.cities[city]['climate_region_id']


def _waiting(game, state, city, days, *, start_in=0):
    if not days:
        return 0
    region = _region(game,city)
    current = winter_travel.wait_rate(state,region)
    if winter_climate.forecast_enabled(state):
        return winter_forecast.stationary_weight(state,region,days,current,start_in=start_in)
    return current*days


def _crew(state, row):
    return [i for i in row['officers'] if state.officers[i].alive and state.officers[i].faction_id==row['owner']]


class Batch:
    """Read-only decisions within one calendar, ownership and road snapshot."""

    def __init__(self, game, state):
        self.game, self.state = game, state
        self.now = (state.turn-1)*10
        self.protection = node_refill.Protection(game,state)
        self._roads = None
        self._convoys = None
        self._road_custody = None
        self._land = None
        self._return_paths = {}
        self.counts = dict(relays=0, eligible=0, rescue_checks=0, convoy_index=0, road_index=0, return_paths=0)
        self.measured = logistics_strategy.observed()

    def _route_legal(self, quote, owner, position, stop, *, hostile_terminal=False, policy=None):
        if self._roads is None:
            self._roads = {r['id']:r for r in self.game._known_routes(self.state)}
            self.counts['road_index'] += 1
        offset = 0
        for leg in quote['routes']:
            start, offset = offset, offset+leg['days']*winter_travel.QUANTA
            if offset<=position:
                continue
            if start>=stop:
                break
            a, b = leg['from'], leg['to']
            road = self._roads.get(leg['id'])
            if (road is None or not route_allowed(self.game.catalog.data,road,a,b)
                    or policy is not None and not logistics._permitted_route(self.game,policy,road)):
                return False
            holder = self.state.cities[b].owner
            if hostile_terminal and b==quote['path'][-1]:
                if historical_campaigns.allied(self.state,owner,holder):
                    return False
            elif not historical_campaigns.transit_allowed(self.state,owner,holder):
                return False
        return True

    def relay(self, row):
        game, state, now = self.game, self.state, self.now
        book, quote = row['supply'], row['quote']
        if (not node_refill.outbound(row) or row['history'] or 'battle_return' in row
                or 'winter' not in book or march_supply.book_version(book)!=rules.CURRENT
                or book['closed_tick'] is not None):
            return None, 'other_journey'
        if row.get('hold') or book['retreat_requested'] or row['reason']!='outbound':
            return None, 'already_held_or_returning'
        tail = stationary_tail(book,now)
        if not tail:
            return None, 'ten_days_not_observed'
        city_id = march_supply.current_city(row)
        progress, position = book['route_days'], winter_travel.work(book)
        distance = march_supply.next_supply_days(state,quote,row['owner'],progress)
        if not node_refill.at_relay(state,row,city_id,progress,quote,distance):
            return None, 'not_friendly_relay'
        if self.protection.on_road_order(row['id']):
            return None, 'road_relief'
        ids = _crew(state,row)
        if not ids:
            return None, 'no_members'
        stop = (progress+distance)*winter_travel.QUANTA
        if winter_travel.closed_at_node(state,quote,position):
            return None, 'ice'
        if not self._route_legal(quote,row['owner'],position,stop,hostile_terminal=row['kind']=='attack'):
            return None, 'route_blocked'
        if stop==quote['days']*winter_travel.QUANTA and row['kind']=='transfer' and state.cities[row['target']].owner!=row['owner']:
            return None, 'target_changed'
        self.counts['relays'] += 1
        units, divisor = march_supply.ration_units(state,ids), march_supply.book_denominator(book)
        bag, credit = book['remaining'], book['credit_units']
        weight = winter_travel.ration_weight(game,state,quote,position=position,stop=stop)
        available = self.protection.allowance(state.cities[city_id],army=row['id'],route_day=progress).total
        relay = Relay(city_id,position,stop,units,divisor,bag,credit,weight,
                      min(available,march_supply.LIMIT-bag),
                      node_refill.deficit(units,weight,bag*divisor+credit,divisor),tail)
        return relay, 'can_depart' if relay.allowance>=relay.basic else None

    def _rescuers(self, row):
        if self._convoys is None:
            self._convoys = defaultdict(dict)
            self.counts['convoy_index'] += 1
            for convoy in logistics._pool(self.state)['convoys']:
                key = convoy['owner'],convoy['target_march']
                if convoy['target_march'] is not None:
                    self._convoys[key][convoy['id'],len(convoy['journeys'])-1] = convoy
            self._road_custody = {task['target'] for task in self.state.extension.get(route_safety.POOL,{}).get('missions',{}).values()
                                  if task['kind']=='convoy' and task['phase']=='approach'}
        return self._convoys.get((row['owner'],row['id']),{}).items()

    def rescue(self, army, relay, key, convoy):
        game, state, now = self.game, self.state, self.now
        journey = convoy['journeys'][-1]
        book, quote = journey['supply'],journey['quote']
        contract = convoy.get(army_relief.FIELD)
        data = dict(convoy=key[0],journey_index=key[1],deadline=contract['wait_until'] if contract else None)

        self.counts['rescue_checks'] += 1
        if (convoy['owner']!=army['owner'] or convoy['target_march']!=army['id']
                or not contract or convoy['status']=='returning' or convoy['delivery_done']
                or convoy['reason'] not in ('outbound','rendezvous_wait','rendezvous_replanned') or convoy.get('hold')
                or 'road_relief' in convoy or convoy['id'] in self._road_custody
                or book['retreat_requested'] or book['closed_tick'] is not None or not convoy['cargo']['grain']):
            return dict(data,reason='inactive_relief')
        if convoy['target']!=relay.city or journey['target']!=relay.city or quote['path'][-1]!=relay.city:
            return dict(data,reason='different_meeting')
        ids = _crew(state,convoy)
        if not ids or state.cities[convoy['source']].owner!=army['owner']:
            return dict(data,reason='escort_unavailable')
        if (book['clock_tick']!=now or 'winter' not in book or march_supply.book_version(book)!=rules.CURRENT
                or state.extension[winter_weather.POOL]['tick']!=now):
            return dict(data,reason='unverified_clock')
        position = winter_travel.work(book)
        here = march_supply.current_city(journey)
        if (here is not None and not historical_campaigns.transit_allowed(state,convoy['owner'],state.cities[here].owner)
                or not self._route_legal(quote,convoy['owner'],position,quote['days']*winter_travel.QUANTA,
                                         policy=convoy['route_policy'])):
            return dict(data,reason='blocked_route')
        trip = _trip(game,state,quote,position=position)
        if trip is None:
            return dict(data,reason='uncertain_arrival')
        eta = max(now+1,now+trip.conservative_days)
        data.update(eta=eta,position=position,current_days=trip.days,conservative_days=trip.conservative_days)
        if eta>contract['wait_until'] or eta>now+army_relief.MAX_LATE_DAYS:
            return dict(data,reason='late')
        wait = _waiting(game,state,relay.city,eta-now)
        funds = relay.funds-relay.units*wait
        data.update(wait_weight=wait,wait_cost=relay.units*wait,funds_at_meeting=funds)
        if funds<0:
            return dict(data,reason='meals_unfunded')

        end = army_relief.boundary(eta)
        back = army_relief.safe_end(game,state,convoy['source'],relay.city,convoy['owner'],ids,convoy['route_policy'],end)
        backward = _trip(game,state,back[1],start_in=end-now) if back else None
        if backward is None:
            return dict(data,reason='escort_no_return')
        escort_units = march_supply.ration_units(state,ids)
        escort_divisor = march_supply.book_denominator(book)
        cargo = convoy['cargo']['grain']
        remainder = convoy[logistics.LOSS_FIELD]
        net_cargo = winter_travel.checkpoint_cargo(game,state,quote,cargo,position=position,remainder=remainder)
        if trip.seasonal:
            net_cargo = min(net_cargo,winter_forecast.net_cargo(cargo,trip.seasonal,remainder))
        for risk in journey['risks']:
            if not risk['applied']:
                hazard = quote['routes'][risk['legs'][0]]['hazard']
                percent = (100-hazard['loss_percent_max'] if risk['kind']=='monsoon_storm'
                           else risk['survival_numerator'])
                net_cargo = net_cargo*percent//risk['survival_denominator']
        outward = trip.weight+_waiting(game,state,relay.city,eta-now-trip.days,start_in=trip.days)
        if trip.seasonal:
            days = trip.seasonal['expected_arrival_days']
            outward = max(outward,trip.seasonal['total_ration_weight']+
                          _waiting(game,state,relay.city,eta-now-days,start_in=days))
        spent = node_refill.deficit(escort_units,outward,book['credit_units'],escort_divisor)
        escort_bag = max(0,book['remaining']-spent)
        escort_credit = spent*escort_divisor+book['credit_units']-escort_units*outward
        at_meeting = net_cargo-max(0,spent-book['remaining'])
        data.update(cargo=cargo,cargo_after_risk=net_cargo,cargo_at_meeting=at_meeting,
                    escort_bag=escort_bag,escort_credit=escort_credit,escort_spent=spent)
        if at_meeting<=0:
            return dict(data,reason='cargo_spent')
        actual_back = march_supply.quoted_weight(game,state,back[1],back[1]['days'])
        back_weight = max(actual_back,backward.conservative_weight)
        wait_back = max((end-eta)*rules.RATION_SCALE,_waiting(game,state,relay.city,end-eta,start_in=eta-now))
        protected = army_relief.ration_budget(escort_units,0,wait_back,back_weight,credit=escort_credit).total
        army_bag, army_credit = divmod(funds,relay.divisor)
        hypothetical = dict(army,supply=dict(army['supply'],remaining=army_bag,credit_units=army_credit,clock_tick=eta))
        need = army_relief.requirement(game,state,hypothetical,protection=self.protection).required
        maximum = min(at_meeting,march_supply.LIMIT-army_bag)
        net = army_relief.handoff_grain(maximum,protected,escort_bag,need)
        data.update(return_city=back[1]['path'][-1],escort_protection=protected,
                    required=need,maximum=maximum,net=net,army_bag_at_meeting=army_bag)
        destination = state.cities[data['return_city']]
        # Cargo left after handoff still belongs to the escort. Bound what the
        # current receiving warehouse may have to accept after the journey.
        minimum_cost = node_refill.deficit(escort_units,backward.minimum_weight,escort_credit,escort_divisor)
        dock_grain = max(0,at_meeting+escort_bag-net-minimum_cost)
        if protected>at_meeting+escort_bag-net or dock_grain>public_granary.room(self.game,self.state,destination):
            return dict(data,reason='escort_cannot_receive')
        onward = _trip(game,state,army['quote'],position=relay.position,stop=relay.stop,start_in=eta-now)
        if onward is None:
            return dict(data,reason='uncertain_departure')
        # Without 231 keep the same grouped basic condition as actual node departure.
        weight = max(relay.weight,onward.seasonal['total_ration_weight']) if onward.seasonal else relay.weight
        data.update(next_weight=weight)
        return dict(data,reason='eligible' if net and funds+net*relay.divisor>=relay.units*weight else 'net_insufficient')

    def _return_path(self, row, here, city):
        if here==city:
            return self.game._quote([here],[])
        key = row['owner'],here,city
        if key not in self._return_paths:
            if self._land is None:
                self._land = logistics._safe_engine(self.game,dict(allow_sea=False,allow_special=False))
            self.counts['return_paths'] += 1
            self._return_paths[key] = self.game._supply_retreat_quote(self.state,row,here,city,land_engine=self._land)
        return self._return_paths[key]

    def _room(self,row,city):
        return army_relief._receive_room(self.game,self.state,city,row['owner'],row['officers'])

    def exit(self,row,relay):
        game, state = self.game,self.state
        rejections = []

        def choice(city):
            if not self._room(row,city):
                rejections.append((city.id,'city_full'))
                return None
            if city.id!=relay.city and not relay.funds:
                rejections.append((city.id,'unfunded'))
                return None
            quote = self._return_path(row,relay.city,city.id)
            trip = _trip(game,state,quote) if quote else None
            if trip is None:
                rejections.append((city.id,'no_bounded_route'))
                return None
            if relay.funds<relay.units*trip.conservative_weight:
                rejections.append((city.id,'unfunded'))
                return None
            food_spent = node_refill.deficit(relay.units,trip.minimum_weight,relay.credit,relay.divisor)
            leftover = relay.bag-food_spent
            if leftover>public_granary.room(game,state,city):
                rejections.append((city.id,'resource_full'))
                return None
            return Exit(city.id,quote,winter_travel.quote_days(game,state,quote),trip.conservative_weight,leftover)

        # The origin has priority, followed by the only zero-length route.
        for key in (row['source'],relay.city):
            selection = choice(state.cities[key])
            if selection:
                return selection,rejections
        alternatives = (choice(city) for city in state.cities.values()
                        if city.owner==row['owner'] and city.id not in (row['source'],relay.city))
        return min((item for item in alternatives if item),key=lambda item:(item.days,item.city),default=None),rejections

    def execute(self,row,relay,selection):
        state = self.state
        city = state.cities[selection.city]
        book = row['supply']
        if (march_supply.current_city(row)!=relay.city or not self._room(row,city)
                or book['clock_tick']!=self.now or book['retreat_requested']
                or selection.quote['path'][0]!=relay.city or selection.quote['path'][-1]!=city.id
                or _crew(state,row)!=row['officers']
                or march_supply.ration_units(state,row['officers'])!=relay.units
                or book['remaining']*relay.divisor+book['credit_units']<relay.units*selection.weight
                or selection.grain_at_receipt>public_granary.room(self.game,self.state,city)):
            raise RuntimeError('Node wait exit changed before execution')
        result = self.game._execute_supply_retreat(state,row,relay.city,city.id,selection.quote,'node_wait_return')
        if result=='received_here':
            # The immediate arrival changes both occupied places and future city meals.
            self.protection = node_refill.Protection(self.game,state)
        return result

    def apply(self,row):
        state = self.state
        relay, excluded = self.relay(row)
        facts = dict(unit_id=row['id'],owner=row['owner'],tick=self.now,journey_index=len(row['history']),
                     journey_start=row['supply']['start_tick'])
        if excluded:
            if self.measured:
                logistics_strategy.observe('node_wait_excluded',state,**facts,reason=excluded,
                                           relay=asdict(relay) if relay else None)
            return
        self.counts['eligible'] += 1
        assessments = [self.rescue(row,relay,key,convoy) for key,convoy in self._rescuers(row)]
        valid = min((item for item in assessments if item['reason']=='eligible'),
                    key=lambda item:(item['eta'],item['convoy']),default=None)
        destination = None
        rejections = []
        if valid:
            action = 'wait'
            self.game._node_wait_event(state,row,relay.city,valid['convoy'],valid['eta']-self.now)
        else:
            destination,rejections = self.exit(row,relay)
            if destination:
                action = self.execute(row,relay,destination)
            else:
                action = 'no_exit'
                self.game._node_wait_event(state,row,relay.city,None,None)
        if self.measured:
            logistics_strategy.observe('node_wait_decision',state,**facts,city=relay.city,
                relay=asdict(relay),decision=action,chosen_convoy=valid['convoy'] if valid else None,
                rescues=assessments,exit=destination._asdict() if destination else None,
                return_rejections=rejections)


def settle(game,state):
    if not supported(state):
        return
    rows = state.extension['travel']['marches']
    if not rows:
        return
    batch = Batch(game,state)
    for row in sorted(rows,key=lambda row:row['id']):
        batch.apply(row)
    if batch.measured:
        logistics_strategy.observe('node_wait_batch',state,tick=batch.now,**batch.counts)
