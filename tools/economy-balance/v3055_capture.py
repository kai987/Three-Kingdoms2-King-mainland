"""Observe actual V3053 Python frame inputs. Never call the instrumented rules."""
import ast
from collections import Counter
from contextlib import contextmanager
from dataclasses import fields, is_dataclass
from inspect import getsourcelines
from pathlib import Path
import sys
from textwrap import dedent


FOCUS_CITIES = {'jiujiang', 'xindu', 'danyang'}
FOCUS_MARCHES = {190: ('liu_zhang', 43, 47), 219: ('liu_zhang', 52, 64),
                 222: ('wei', 52, 57), 242: ('wei', 62, 72),
                 240: ('wei', 62, 67), 241: ('wei', 62, 67)}
FORECAST_CITIES = {'jiujiang', 'xindu'}
TOOL_ID = 3


def freeze(value):
    """Copy supported evidence without retaining any live simulation references."""
    if value is None or type(value) in (bool, int, str, float):
        return value
    if isinstance(value, dict):
        if all(isinstance(k, (str, int)) for k in value):
            return {str(k): freeze(v) for k, v in value.items()}
        return [[freeze(k), freeze(v)] for k, v in value.items()]
    if isinstance(value, (list, tuple)):
        return [freeze(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return [freeze(v) for v in sorted(value, key=lambda x: (type(x).__name__, str(x)))]
    if is_dataclass(value):
        return {key.name: freeze(getattr(value, key.name)) for key in fields(value)}
    if all(hasattr(value, key) for key in ('id', 'owner', 'grain', 'gold', 'reserves', 'roster')):
        return {**{k: getattr(value, k) for k in ('id', 'owner', 'grain', 'gold', 'reserves')},
                'officers': list(value.roster.officer_ids)}
    raise TypeError(f'Unexpected diagnostic type {type(value).__name__}')


def selected(local, names):
    return {k: freeze(local[k]) for k in names.split() if k in local}


def resources(state, city, *, people=False):
    row = state.cities[city]
    result = freeze(row)
    result['development'] = freeze(state.extension.get('city_development', {}).get('cities', {}).get(city))
    if people:
        result['roster'] = [{'id': ident, 'troops': state.officers[ident].troops,
                             'health': state.officers[ident].health, 'alive': state.officers[ident].alive,
                             'owner': state.officers[ident].faction_id}
                            for ident in row.roster.officer_ids]
    return result


def active_units(state, owner):
    return [{'id': row['id'], 'source': row['source'], 'target': row['target'],
             'status': row['status'], 'officers': list(row['officers']),
             'clock': row['supply']['clock_tick'], 'bag': row['supply']['remaining'],
             'route_day': row['supply']['route_days'], 'work': row['supply'].get('winter', {}).get('work'),
             'birth_turn': row.get('mission', row)['departure_turn']}
            for row in state.extension['travel']['marches'] if row['owner'] == owner]


def convoys(state, owner):
    return [dict(id=r['id'], source=r['source'], target=r['target'], status=r['status'],
                 owner=r['owner'], cargo=freeze(r['cargo']), bag=r['journeys'][-1]['supply']['remaining'],
                 clock=r['journeys'][-1]['supply']['clock_tick'], arrived=r['delivery_done'],
                 held=freeze(r.get('hold')), relief=freeze(r.get('relief')),
                 eta=r['journeys'][-1]['arrival_turn'], officers=list(r['officers']),
                 path=list(r['journeys'][-1]['quote']['path']))
            for r in state.extension['logistics']['convoys'] if r['owner'] == owner]


def date(state):
    return [state.year, state.month, state.day]


def marks(function, strings, branches):
    """Bind named statements and actual short-circuit exits to exact source lines."""
    source, beginning = getsourcelines(function)
    body = ast.parse(dedent(''.join(source))).body[0]
    found = {}
    for needle, tag in strings.items():
        matches = [beginning+i for i, line in enumerate(source) if line.strip().startswith(needle)]
        if len(matches) != 1:
            raise ValueError(f'{function.__qualname__}: ambiguous instrumentation {needle!r}: {matches}')
        found[matches[0]] = tag
    if branches:
        # Ignore nested functions and expressions. An executed continue/raise records only that
        # short circuit, never evaluates the remaining operands in a rule condition.
        for statement in ast.walk(body):
            if isinstance(statement, (ast.Continue, ast.Raise)):
                found.setdefault(beginning+statement.lineno-1, 'short_circuit')
    return found


def rule_probes():
    # Imports remain lazy so offline fixture and accounting tools run without a game installation.
    from remake import army_relief, battle_supply, campaign, city_economy, domestic, faction_economy, grain_dispatch
    from remake import logistics, march_supply, military_budget, route_safety, staging_supply
    from remake import strategic_ai, transport_capacity, winter_travel

    def probe(fn, group, fields='', *, lines=None, branches=False, result=True):
        return fn.__code__, (f'{fn.__module__.split(".")[-1]}.{fn.__qualname__}', group, fields,
                             marks(fn, lines or {}, branches), result)
    return dict((
        probe(campaign.Campaign._observe_turn, 'command', result=False),
        probe(campaign.Campaign._complete_turn, 'command', 'month_changed harvest', result=False),
        probe(campaign.Campaign._monthly_calendar, 'command', 'harvest', result=False),
        probe(campaign.Campaign._arrivals, 'command', result=False),
        probe(campaign.Campaign._queue_march, 'departure',
              'source target ids kind mode battle_grain grain quote row stops', result=False),
        probe(strategic_ai.run, 'command', lines={
            "if not command_books.can_spend(state,city.owner):": 'city_book_gate',
            "if (ai.v21 or ai.granary or ai.coordinated_transport)": 'ordinary_priority_gate',
            "if road_done is not None and city.owner not in road_done:": 'road_phase_gate',
        }, result=False),
        probe(strategic_ai.StrategicAI.economy_plan, 'a_cache'),
        probe(strategic_ai.StrategicAI.grain_outlook, 'a_cache', result=False),
        probe(strategic_ai.StrategicAI.support_endgame, 'a_owner',
              'owner plan approaches targets requests fronts', result=False),
        probe(strategic_ai.StrategicAI.support_frontline, 'a_owner',
              'owner plan pending due requests protected recovery occupied sources grain_goal gold_goal troops ids key', lines={
                'for _, _, key, gold, grain in requests:': 'frontline_ranked_requests',
                'if logistics.dispatch_ai_supply(': 'frontline_consider',
              }, result=False),
        probe(strategic_ai.StrategicAI.depart, 'strategic_depart',
              'city plan order ids target quote usable budget reserve', branches=True),
        probe(domestic.prioritize_grain, 'planning', 'owner coordinated strategic requests urgent'),
        probe(domestic.run_automatic, 'planning', 'owner cities discretionary_cities budgeted plans defer_transport',
              result=False),
        probe(domestic.finish_faction_turn, 'planning', 'owner coordinated strategic planned', result=False),
        probe(faction_economy.plan, 'a_plan',
              'owner turns granary coordinated winter_reserves next_date'),
        probe(faction_economy._forecast, 'a_forecast',
              'city row inbound booked turns next_income timeline gaps balances'),
        probe(grain_dispatch.dispatch, 'a_owner', 'owner keys blocker local_orders used records'),
        probe(military_budget.sortie, 'sortie',
              'city target ids quote back active fixed defenders grain target_grain', result=True),
        probe(logistics.dispatch_ai_supply, 'a_owner',
              'owner target gold_goal grain_goal gold_need grain_need protected_officers protected max_turns '
              'require_return seasonal active_origins physical threatened grain_room source groups candidates '
              'capacity_candidates policy rations floor return_rations wanted load prepaid ceiling selected '
              'mode quote outbound_quote cargo escort escorts gold grain delivered coverage priority', lines={
                'groups.setdefault(permissions': 'accepted_escort_for_donor',
                'candidates.append((priority,': 'ranked_donor',
                'dispatch(game, state, dict(source=source_id': 'selected_supply',
              }, branches=True),
        probe(logistics.auto_dispatch_city, 'a_city',
              'city_id plans non_grain proposed reason donor recipient remaining floor mode cargo prepaid physical quote returning policy room net'),
        probe(logistics.preview, 'a_city', 'city_id'),
        probe(logistics._safe_options, 'routing', 'source target policy choices'),
        probe(logistics._safe_quote, 'routing', 'source target policy'),
        probe(logistics._inbound, 'a_inbound', 'key'),
        probe(logistics.gross_shipment, 'convoy_budget', 'quote needed cap'),
        probe(logistics.projected_grain, 'convoy_projection', 'quote grain progress remainder position'),
        probe(logistics._present_count, 'eligible', 'source'),
        probe(logistics.escort_rations, 'convoy_budget', 'ids outward backward reserves'),
        probe(battle_supply.departure_quote, 'departure_budget', 'ids quote battle_grain'),
        probe(march_supply.estimate, 'departure_budget', 'ids quote reserves'),
        probe(staging_supply.assess, 'departure_budget', 'city ids quote'),
        probe(logistics._eligible, 'eligible', 'source busy assigned ids capacity_checks'),
        probe(logistics.inbound_grain, 'inbound_row', 'row'),
        probe(transport_capacity.dispatch_blocker, 'donor_gate', 'source active'),
        probe(logistics.escort_defence, 'donor_gate', 'source ids'),
        probe(logistics.dispatch, 'dispatch',
              'owner payload emergency_grain source target policy eligible ids cargo mode quote grain '
              'physical_enabled policy_grain checked_fields relief special', branches=True),
        probe(army_relief.Planner.__init__, 'military_planner', 'owner coordinated', result=False),
        probe(army_relief.requirement, 'military_need',
              'now progress left urgent days dynamic published forecast position stop horizon units funded '
              'node stopped protected local required lower due'),
        probe(army_relief.windows, 'military_need', 'stopped funded_wait_until now position'),
        probe(army_relief.Planner.source_reason, 'military_planner', 'source policy'),
        probe(army_relief.Planner.estimates, 'military_planner', 'ident exclude eta grain'),
        probe(army_relief.Planner.candidates, 'military_planner',
              'source budget selected cargo origin loads urgent_only targets policy ids floor available '
              'home now remaining pairs blocked slot ident booked demand route result mode dates eta wait '
              'needed team troop_count return_key back bag room net percent rank', lines={
                'if not remaining:': 'demands_after_bookings',
                'if return_key in self.return_quotes:': 'return_cache_read',
                'results.append((rank,result))': 'ranked_military_option',
              }, branches=True),
        probe(route_safety.open_ai, 'road_owner', 'owner opportunities options offer', result=True),
        probe(route_safety.Planner.offers, 'road_target',
              'kind automatic source evidence episode units dynamic supply results current need gap'),
        probe(staging_supply.available, 'refill', 'city army', result=True),
        probe(staging_supply.refill_budget, 'refill', 'city army route_day stock next_calendar protected all_held own discretionary'),
        probe(staging_supply.settle, 'refill', 'row city amount tick', result=False),
        probe(march_supply.advance_unit, 'march',
              'unit_kind target weighted shared_meals next_calendar has_staging', lines={
                "wanted=max(0,rules.ceil_div(units*budget": 'before_refill',
                'city=state.cities[city_id]': 'eligible_refill',
                'if army is not None and has_staging:': 'actual_refill_allowance',
                'used,missing=_meal(': 'before_unit_meal',
                'meal=[units,used,moved,missing]': 'after_unit_meal',
                '_record(supply,tick,None);continue': 'arrival_padding',
              }, result=False),
        probe(winter_travel.forecast, 'weather', 'quote position stop segments waiting node'),
        probe(winter_travel.checkpoint_forecast, 'weather', 'quote position stop days weight'),
        probe(winter_travel.ration_weight, 'weather', 'quote position stop minimum days ration blocked'),
        probe(winter_travel.day, 'weather', 'position rest_region moving on_leg stop'),
        probe(winter_travel.medium, 'weather_detail', 'part row snow road ice_status speed ration cargo'),
        probe(winter_travel.wait_rate, 'weather_detail', 'region snow'),
        probe(city_economy.settle_turn_grain, 'command', lines={
            'paid = min(due, city.grain)': 'before_city_meal',
            'if not missing:': 'after_city_meal',
        }, result=False),
    ))


class Capture:
    """Keep diagnostics and actual call counts outside the campaign transaction."""

    def __init__(self, count_only=False, probes=None):
        self.count_only = count_only
        self.probes = rule_probes() if probes is None else probes
        self._by_label = {probe[0]: probe for probe in self.probes.values()}
        self.sequence = 0
        self.pending = None
        self.last_counts = {}
        self.failed_counts = {}
        self.window = None
        self._plan_book = []

    @contextmanager
    def installed(self):
        monitor = sys.monitoring
        e = monitor.events
        monitor.use_tool_id(TOOL_ID, 'tk2-v3055-replay')
        try:
            for event, callback in ((e.PY_START, self._start), (e.PY_RETURN, self._return),
                                    (e.PY_YIELD, self._yield), (e.LINE,self._line)):
                monitor.register_callback(TOOL_ID, event, callback)
            for code, (_, _, _, lines, _) in self.probes.items():
                event = e.PY_START | e.PY_RETURN
                if code.co_flags & 0x20:
                    event |= e.PY_YIELD
                if lines and not self.count_only:
                    event |= e.LINE
                monitor.set_local_events(TOOL_ID, code, event)
            yield
        finally:
            for code in self.probes:
                monitor.set_local_events(TOOL_ID, code, 0)
            for event in (e.PY_START, e.PY_RETURN, e.PY_YIELD, e.LINE):
                monitor.register_callback(TOOL_ID, event, None)
            monitor.free_tool_id(TOOL_ID)

    def command(self, invoke, *, number, ledger_position):
        if self.pending is not None:
            raise RuntimeError('Nested diagnostic command')
        self.pending = []
        self.window = number
        self._ledger = ledger_position
        self._counts = Counter()
        self._calls = {}
        self._already_selected = set()
        self._plan_book = []
        self.failed_counts = {}
        try:
            invoke()
            for index, row in enumerate(self.pending, self.sequence+1):
                row['sequence'] = index
            self.sequence += len(self.pending)
            self.last_counts = dict(self._counts)
            return self.pending
        except BaseException:
            self.failed_counts = dict(self._counts)
            raise
        finally:
            self.pending = self.window = self._calls = self._counts = self._ledger = self._already_selected = None
            self._plan_book = []

    def _start(self, code, offset):
        if self.pending is None:
            return
        meta = self.probes[code]
        self._counts[meta[0]+':start'] += 1
        if self.count_only or self.window < 43:
            return
        frame = sys._getframe(1)
        scope = self._scope(meta[1], frame)
        if scope:
            context, state = scope
            ident = len(self.pending) + 1
            self._calls[id(frame)] = (ident, context, state)
            self._emit(frame, 'enter', ident, **context)

    def _return(self, code, offset, outcome):
        if self.pending is None:
            return
        label, group, names, _, keeps_result = self.probes[code]
        self._counts[label+':return'] += 1
        if not self._calls:
            return
        frame = sys._getframe(1)
        call = self._calls.pop(id(frame), None)
        if call:
            locals_ = frame.f_locals
            result = {'result': freeze(outcome)} if keeps_result and group not in {'a_cache','a_plan','dispatch'} else {}
            self._emit(frame, 'return', call[0], **dict(call[1], **self._snapshot(group, locals_, call, outcome), **result))

    def _yield(self, code, offset, value):
        if self.pending is None:
            return
        self._counts[self.probes[code][0]+':yield'] += 1
        if self._calls:
            frame = sys._getframe(1)
            if call := self._calls.get(id(frame)):
                self._emit(frame, 'yield', call[0], value=freeze(value))

    def _line(self, code, line):
        if self.pending is None or self.window < 43:
            return
        label, group, names, matches, _ = self.probes[code]
        tag = matches.get(line)
        if tag is None:
            return sys.monitoring.DISABLE
        frame = sys._getframe(1)
        call = self._calls.get(id(frame))
        if call is None:
            return
        if tag=='selected_supply' and call[0] in self._already_selected:
            return
        if tag=='selected_supply':
            self._already_selected.add(call[0])
        row = self._milestone(group, tag, frame.f_locals, call)
        if row is not None:
            self._emit(frame, tag, call[0], **row)

    def _scope(self, group, frame):
        d = frame.f_locals
        self_ = d.get('self')
        state = d.get('state') or getattr(self_, 'state', None)
        if state is None:
            return None
        turn = self.window
        city = d.get('target') or d.get('city')
        source = d.get('source')
        army = d.get('army') or d.get('unit') or d.get('row')
        if 'payload' in d and group == 'dispatch':
            source_id, target_id = d['payload'].get('source'), d['payload'].get('target')
        else:
            source_id, target_id = getattr(source,'id',None), getattr(city,'id',None)
        owner = d.get('owner') or getattr(self_,'owner',None) or getattr(city,'owner',None) or getattr(source,'owner',None)
        if not owner and group=='a_forecast':
            owner=getattr(d.get('city'),'owner',None)
        aid = army.get('id') if isinstance(army, dict) else army if isinstance(army,int) else None
        if isinstance(army,dict):
            owner = army.get('owner', owner)
        a = turn == 52 and owner == 'wei'
        c = owner == 'liu_zhang' and (43<=turn<=47 or 51<=turn<=64)
        focused = aid in FOCUS_MARCHES and owner==FOCUS_MARCHES[aid][0] and FOCUS_MARCHES[aid][1]<=turn<=FOCUS_MARCHES[aid][2]
        parent = next((f for f in parents(frame) if id(f) in self._calls), None)
        parent_group = self.probes[parent.f_code][1] if parent is not None else None
        context = dict(owner=owner, origin=source_id, target=target_id, army=aid)
        if group == 'command':
            context = {}
        elif group == 'a_cache':
            if not a:
                return None
            cache = self_.economy_plans if frame.f_code.co_name=='economy_plan' else self_.grain_outlooks
            context.update(cache_hit=owner in cache,
                           existing_plan=self._plan_ref(cache.get(owner), state))
        elif group in ('a_owner','a_plan','a_forecast','a_city','a_inbound','inbound_row'):
            key = d.get('city_id') or d.get('key') or target_id
            if group=='a_city':
                a = turn==52 and key=='jiujiang'
            elif group=='a_inbound':
                a = turn==52 and key in FORECAST_CITIES
            elif group=='a_forecast':
                a = a and key in FORECAST_CITIES
            elif group=='inbound_row':
                a = a and isinstance(army,dict) and army['target'] in FORECAST_CITIES
            if not a:
                return None
            context.update(key=key)
        elif group in ('planning','road_owner','military_planner'):
            if not (c or a and group=='planning'):
                return None
            if group=='military_planner' and d.get('ident') is not None and d['ident'] not in (190,219):
                return None
        elif group in ('military_need','march','road_target','refill'):
            if not focused or group=='march' and d['unit_kind']!='march' or group=='road_target' and d['kind']!='march':
                return None
        elif group in ('departure','strategic_depart','sortie'):
            relevant = ((a and (source_id in FOCUS_CITIES or getattr(d.get('city'),'id',None) in FOCUS_CITIES))
                        or (c and (source_id or getattr(d.get('city'),'id',None)) in ('nanjun','xincheng','nanyang','xiangyang'))
                        or (turn==62 and owner=='wei' and (source_id or getattr(d.get('city'),'id',None))=='jiujiang'))
            if not relevant:
                return None
        elif group=='dispatch':
            if not (a and (source_id in FORECAST_CITIES or target_id in FORECAST_CITIES)
                    or c and d['payload'].get('target_march') in (190,219)):
                return None
        elif group in ('routing','eligible','donor_gate'):
            if parent_group not in {'a_owner','a_city','dispatch','military_planner','routing','eligible'}:
                return None
        elif group in ('weather','weather_detail'):
            if parent_group not in {'march','military_need','road_target','dispatch','routing','refill','departure','weather'}:
                return None
            if group=='weather_detail' and parent_group!='weather':
                return None
        elif group in ('convoy_budget','convoy_projection','departure_budget'):
            if group=='departure_budget' and parent_group!='departure':
                return None
            if group!='departure_budget' and parent_group not in {'a_owner','dispatch'}:
                return None
        context.update(self._start_values(group, d, state, owner, source_id,target_id))
        return context, state

    def _plan_ref(self, plan, state):
        # A serial anchored to the captured return, not a persisted key or a memory address.
        if plan is None:
            return None
        for ident, observed in reversed(self._plan_book):
            if observed is plan:
                return ident
        self._plan_book.append((len(self._plan_book)+1,plan))
        return self._plan_book[-1][0]

    def _start_values(self, group, d, state, owner, source, target):
        values = {}
        if group in {'a_owner','a_plan','a_cache','dispatch','road_owner','planning','military_planner','departure'}:
            books = state.extension['command_books']['factions'].get(owner,{})
            values['books'] = book_state(books, state, owner)
        if group=='a_plan' or group=='a_owner' and 'gold_goal' in d:
            values['warehouses'] = {key:resources(state,key) for key in sorted(FORECAST_CITIES)}
            values['convoys_in_scope'] = [r for r in convoys(state,owner) if r['target'] in FORECAST_CITIES or r['source'] in FORECAST_CITIES]
        if group in {'planning','road_owner','military_planner'}:
            values['marches_visible'] = active_units(state,owner)
        if group in {'departure','dispatch'}:
            values['source_before'] = resources(state,source,people=True)
            values['target_before'] = resources(state,target)
        if group=='dispatch':
            values.update(selected(d,'payload emergency_grain donor_budget strategic_order regional_order road_order'))
        if group=='a_owner' and 'gold_goal' in d:
            values.update(selected(d,'target gold_goal grain_goal max_turns require_return seasonal protected_officers'))
            plan=d.get('economy_plan')
            values['plan_ref']=self._plan_ref(plan,state)
            if plan:
                values['commitments']=[freeze(v) for v in plan.commitments.held.values()]
                values['relevant_budgets']={k:freeze(plan.budgets[k]) for k in sorted(FORECAST_CITIES) if k in plan.budgets}
        if group in {'military_need','march','road_target'}:
            row=d.get('army') or d.get('unit') or d.get('row')
            values['column'] = unit_state(row)
        if group=='road_target':
            values['condition_counts_before'] = freeze(d['self'].blockers)
            values['searches_before'] = d['self'].searches
        return values

    def _snapshot(self, group, d, call, outcome):
        state = call[2]
        # Record small semantic outputs. The state itself never enters the evidence log.
        result = {}
        if group=='a_plan':
            result['plan_ref']=self._plan_ref(outcome,state)
            result['budget'] = {k:freeze(outcome.budgets[k]) for k in sorted(FORECAST_CITIES) if k in outcome.budgets}
            result['forecasts'] = {k:freeze(outcome.cities[k]) for k in sorted(FORECAST_CITIES) if k in outcome.cities}
            result['commitments'] = [freeze(v) for v in outcome.commitments.held.values()]
        elif group=='a_cache':
            if hasattr(outcome,'budgets'):
                result['plan_ref'] = self._plan_ref(outcome,state)
        elif group=='dispatch' and isinstance(outcome,dict):
            result['convoy'] = selected(outcome,'id status source target owner officers cargo original_eta relief')
            result['departed'] = selected(outcome['journeys'][-1],'quote supply arrival_turn')
        elif group=='military_planner' and 'game' in d and 'coordinated' in d:
            planner=d['self']
            result['actual_needs'] = freeze(planner.demands)
            result['node_windows'] = freeze(planner.windows)
            result['linked_convoys'] = {str(k):[r['id'] for r in rows] for k,rows in planner.convoys.items()}
            result['stats'] = freeze(planner.stats)
        elif group=='military_planner' and 'self' in d and 'budget' in d:
            result['stats'] = freeze(d['self'].stats)
        elif group=='march':
            result['column'] = unit_state(d['unit'])
        elif group=='road_target':
            result['condition_counts_after'] = freeze(d['self'].blockers)
            result['searches_after'] = d['self'].searches
        elif group=='a_city' and isinstance(d.get('plans'),dict):
            result['budgets']={k:freeze(d['plans'][k]) for k in sorted(FORECAST_CITIES) if k in d['plans']}
        elif group=='command':
            month_changed=d.get('month_changed')
            if month_changed is not None:
                result['month_changed']=month_changed
        return result

    def _milestone(self, group, tag, d, call):
        state = call[2]
        if tag in {'city_book_gate','ordinary_priority_gate','road_phase_gate'}:
            city = d['city']
            if city.owner not in ('liu_zhang','wei') or city.owner=='wei' and self.window not in (52,62):
                return None
            books = state.extension['command_books']['factions'].get(city.owner,{})
            return dict(owner=city.owner, city=city.id, cursor=d['x']['ai_cursor'],
                        books=book_state(books,state,city.owner),
                        **selected(d,'road_done relief_done escort_checked'),
                        route_safety_mode=state.extension.get('route_safety_mode'),
                        marches_visible=active_units(state,city.owner) if city.owner=='liu_zhang' else None)
        if tag in {'before_city_meal','after_city_meal'}:
            if d['key'] not in FOCUS_CITIES:
                return None
            # The food trial can satisfy part of required before the grain debit.
            # paid and missing still belong to the previous city at the first mark.
            fields = 'population residents installment required due'
            if tag == 'after_city_meal':
                fields += ' paid missing'
            return dict(city=freeze(d['city']), tick=state.turn*10,
                        garrison=d['garrisons'][d['key']], active=d['stationed_before'][d['key']],
                        **selected(d,fields))
        if group=='march':
            values=selected(d,'tick target city_id progress distance position end region dynamic divisor '
                'units troops ids reserves upcoming blocked changed_target frost budget leg_budget wanted '
                'shared_meals next_calendar has_staging')
            for key in ('wanted','amount','stock','required','used','missing'):
                if tag=='before_refill':
                    values.pop(key,None)
            values['supply'] = supply_state(d['supply'])
            if tag=='eligible_refill':
                values['city_stock']=resources(state,d['city_id'])
                values['staging_bookings']=freeze(state.extension.get('ai_supply_nodes',[]))
            elif tag=='actual_refill_allowance':
                values.update(selected(d,'stock allowed committed essential amount refill'))
                values['city_stock']=resources(state,d['city_id'])
            if tag in ('before_unit_meal','after_unit_meal'):
                values.update(selected(d,'moving rate today moved previous_credit'))
            if tag=='after_unit_meal':
                values.update(selected(d,'used missing required lost refill'))
            return values
        names = self._by_label[self.pending[call[0]-1]['site']][2]
        values = selected(d, names)
        if group=='military_planner' and tag=='return_cache_read':
            values['cache_hit']=d['return_key'] in d['self'].return_quotes
        if group=='a_owner' and 'source' in d:
            key=d['source'].id
            if key in state.extension['logistics']['cities']:
                values['transport_policy']=freeze(state.extension['logistics']['cities'][key]['policy'])
        return values

    def _emit(self, frame, event, call, **values):
        label,group,names,_,_=self.probes[frame.f_code]
        state = self._calls[id(frame)][2] if id(frame) in self._calls else None
        if state is None and event=='return':
            d=frame.f_locals
            state=d.get('state') or getattr(d.get('self'),'state',None)
        if event in ('enter','return'):
            d=frame.f_locals
            for key in names.split():
                if key in d and key!='plans' and key not in values:
                    values[key]=freeze(d[key])
            if event=='enter' and group=='military_planner' and 'self' in d and 'budget' in d:
                values['actual_needs']=freeze(d['self'].demands)
                values['node_windows']=freeze(d['self'].windows)
        self.pending.append(dict(command=self.window, ledger_cursor=self._ledger(), event=event, call=call,
                                 site=label, source_file=Path(frame.f_code.co_filename).name,
                                 line=frame.f_lineno, stack=[f'{Path(f.f_code.co_filename).stem}.{f.f_code.co_qualname}' for f in parents(frame)
                                     if '/source/remake/' in f.f_code.co_filename or '/tools/economy-balance/' in f.f_code.co_filename][:9],
                                 phase=state.phase if state else None, calendar=date(state) if state else None,
                                 turn=state.turn if state else None, **values))

def parents(frame):
    parent=frame.f_back
    while parent:
        yield parent
        parent=parent.f_back


def book_state(books, state, owner):
    row = selected(books,'total used legacy_used orders')
    row['remaining'] = max(0,row.get('total',0)-row.get('used',0)) if owner not in state.extension.get('ended_factions', ()) else 0
    return row


def supply_state(book):
    return selected(book,'schema troops officers reserves elapsed_days route_days loaded received consumed '
                    'remaining credit_units start_tick clock_tick closed_tick winter waiting shortage_days '
                    'shortage_streak lost retreat_requested')


def unit_state(row):
    return dict(**selected(row,'id owner source target officers status kind departure_turn arrival_turn mission quote'),
                supply=supply_state(row['supply']))
