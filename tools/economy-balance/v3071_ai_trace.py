"""Bounded, read-only projection of actually executed N3 strategic functions."""
from contextlib import contextmanager
from dataclasses import fields, is_dataclass
from pathlib import Path
import sys

from v3071_inputs import ROOT, require
from v3071_n3 import FOCUS, FRONT, MEMBER, OWNER


MODULES = {
    'strategic_ai': frozenset((
        'run', 'army', 'available', 'threat', 'reinforce', 'quote', 'reinforcement_quotes',
        'safe', 'survivors', 'provisioned', '_provisioned_in_current_weather', 'stock',
        'plan', 'grain_outlook', 'economy_plan', 'depart', 'prepare', 'support_frontline',
        'support_endgame', 'prepare_checkpoint',
    )),
    'command_books': frozenset(('remaining', 'can_spend', 'spend')),
    'domestic': frozenset(('prepare_ai', 'prioritize_grain', 'finish_faction_turn', 'appointments')),
    'faction_economy': frozenset(('plan',)),
    'staging_supply': frozenset(('assess', 'available', 'refill_budget', 'held', 'exportable', 'stock', 'relay_stock')),
    'army_ration_budget': frozenset(('plan', 'segment')),
    'travel': frozenset(('_queue_march',)),
}

EXECUTED_LINES = {
    'run': frozenset((1039, 1045, 1046, 1054, 1055, 1059, 1060, 1067, 1068, 1070,
                      1071, 1076, 1079, 1080, 1081, 1088, 1089, 1090, 1091,
                      1092, 1093, 1096, 1098, 1099)),
    'reinforce': frozenset((775, 778, 786, 791, 793, 802, 804, 809, 810, 811, 814,
                            824, 825, 826, 830, 837, 838, 840, 842, 843, 846, 850, 852, 853)),
    'quote': frozenset((192, 193, 200, 201)),
    'economy_plan': frozenset((63, 64, 66)),
    'grain_outlook': frozenset((57, 58, 60)),
}

LOCALS = (
    'city', 'source', 'target', 'exclude', 'transfer', 'ids', 'available', 'danger',
    'need', 'guards', 'kept', 'present', 'posts', 'plan', 'economy', 'outlook',
    'garrison_policy', 'chronic', 'frontier', 'incoming', 'inbound', 'inbound_troops',
    'finance', 'room', 'support', 'eligible', 'destinations', 'stage_missing', 'mode',
    'adjacent', 'departure', 'quote', 'candidate', 'ident', 'troops', 'threatened', 'chosen',
    'segments', 'stock', 'loaded', 'stops', 'owner', 'units', 'divisor', 'funds',
    'position', 'elapsed', 'amount', 'kind', 'row', 'key', 'book', 'remaining', 'limit',
    'battle_grain', 'march_stock', 'relief_done',
)


def city_id(obj):
    return getattr(obj, 'id', None)


def projection(value):
    if value is None or isinstance(value, (str, int, bool, float)):
        return value
    if hasattr(value, 'roster'):
        return {'city': value.id, 'owner': value.owner, 'grain': value.grain,
                'gold': value.gold, 'roster': list(value.roster.officer_ids)}
    if hasattr(value, 'budgets'):
        return {'budgets': {key: projection(row) for key, row in value.budgets.items() if key in FRONT}}
    if isinstance(value, dict):
        return {str(key): projection(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [projection(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((projection(item) for item in value), key=repr)
    if is_dataclass(value):
        return {field.name: projection(getattr(value, field.name)) for field in fields(value)}
    return {'omitted_type': type(value).__name__}


def city_context(values):
    return next((city for name in ('city', 'source') if (city := city_id(values.get(name))) is not None), None)


def snapshot(state, owner):
    if state is None:
        return None
    x = state.extension
    officer = state.officers.get(MEMBER)
    book = x.get('command_books', {}).get('factions', {}).get(owner, {})
    cities = {key: projection(state.cities[key]) for key in FRONT if key in state.cities}
    orders = book.get('orders', ())
    convoys = x.get('logistics', {}).get('convoys', ())
    marches = x.get('travel', {}).get('marches', ())
    return dict(turn=state.turn, phase=state.phase, cities=cities, officer=(None if officer is None else
                dict(alive=officer.alive, owner=officer.faction_id, health=officer.health, troops=officer.troops,
                     cities=sorted(key for key, city in state.cities.items() if MEMBER in city.roster.officer_ids),
                     marches=[r['id'] for r in marches if MEMBER in r['officers']],
                     convoys=[r['id'] for r in convoys if MEMBER in r['officers']])),
                books={**{key: book[key] for key in ('total', 'used') if key in book},
                       'last_order': projection(orders[-1]) if orders else None},
                reservations=projection([r for r in x.get('ai_supply_nodes', ()) if r['city'] in FRONT]),
                ai_cursor=x.get('ai_cursor'))


class StrategicTrace:
    def __init__(self, *, owner=OWNER, focus=FOCUS):
        self.owner, self.focus = owner, frozenset(focus)
        self.files = {str(ROOT / f'source/remake/{name}.py'): name for name in MODULES}
        self.rows = []
        self.sequence = 0
        self.calls = 0
        self.command = None
        self.position = lambda: None

    @contextmanager
    def installed(self):
        previous = sys.gettrace()
        require(previous is None, 'A second Python line tracer would invalidate the diagnostic')
        sys.settrace(self.dispatch)
        try:
            yield self
        finally:
            sys.settrace(previous)

    def dispatch(self, frame, event, arg):
        if self.command is None or event != 'call':
            return None
        module = self.files.get(frame.f_code.co_filename)
        name = frame.f_code.co_name
        if module is None or name not in MODULES[module]:
            return None
        local = frame.f_locals
        current_city = city_context(local)
        if module == 'strategic_ai' and name == 'run':
            def run_line(inner, event, arg):
                city = inner.f_locals.get('city')
                if (event == 'line' and inner.f_lineno in EXECUTED_LINES['run'] and
                        city_id(city) in self.focus and city.owner == self.owner and
                        (inner.f_lineno != 1039 or inner.f_locals.get('key') == city.id)):
                    self.record(inner, module, name, event, arg, None)
                return run_line
            return run_line

        owner = local.get('owner')
        city = local.get('city', local.get('source'))
        if city is not None and not isinstance(city, str):
            owner = getattr(city, 'owner', owner)
        parent = frame.f_back
        while parent is not None and current_city is None and parent.f_code.co_filename in self.files:
            current_city = city_context(parent.f_locals)
            if current_city is None and parent.f_code.co_name == 'run':
                current_city = city_id(parent.f_locals.get('city'))
            parent = parent.f_back
        faction_scope = (module, name) in {
            ('command_books', 'spend'), ('domestic', 'prioritize_grain'),
            ('domestic', 'prepare_ai'), ('domestic', 'finish_faction_turn'),
            ('faction_economy', 'plan'), ('strategic_ai', 'plan'),
            ('strategic_ai', 'economy_plan'), ('strategic_ai', 'grain_outlook'),
            ('strategic_ai', 'support_frontline'), ('strategic_ai', 'support_endgame'),
        }
        nearby = current_city in self.focus or (module == 'staging_supply' and current_city in FRONT)
        if owner is not None and owner != self.owner or not (nearby or faction_scope and owner == self.owner):
            return None
        self.calls += 1
        call = self.calls
        lines = EXECUTED_LINES.get(name, ()) if module == 'strategic_ai' else ()
        frame.f_trace_lines = bool(lines)
        self.record(frame, module, name, event, arg, call)

        def active(inner, event, result):
            if event in ('return', 'exception') or event == 'line' and inner.f_lineno in lines:
                self.record(inner, module, name, event, result, call)
            return active
        return active

    def record(self, frame, module, name, event, result, call):
        local = frame.f_locals
        if module == 'strategic_ai' and name == 'reinforce' and frame.f_lineno in (786, 791, 793, 802, 804, 809, 810):
            if city_id(local.get('target')) not in self.focus:
                return
        self.sequence += 1
        values = {key: projection(local[key]) for key in LOCALS if key in local}
        ai = local.get('self') if module == 'strategic_ai' else local.get('ai')
        state = getattr(ai, 'state', local.get('state'))
        row = dict(command=self.command, trace_sequence=self.sequence, legacy_anchor=self.position(),
                   call=call, function=f'{module}.{name}', event=event, line=frame.f_lineno, values=values)
        if event == 'return':
            row['result'] = projection(result)
        if event == 'exception':
            row['exception_type'] = result[0].__name__
        if name in ('run', 'reinforce', 'army', 'prioritize_grain', 'spend', '_queue_march', 'faction_economy'):
            if (event in ('call', 'return') or name == 'run' and frame.f_lineno in (1039, 1046, 1079, 1090, 1093, 1099)):
                row['world'] = snapshot(state, self.owner)
        if ai is not None and hasattr(ai, 'economy_plans'):
            row['cache'] = dict(economy_present=self.owner in ai.economy_plans,
                                outlook_present=self.owner in ai.grain_outlooks,
                                focused_quote_present=any(key[0] in self.focus for key in ai.quotes))
        if name == 'reinforce' and frame.f_lineno == 853:
            row['reports_before'] = projection(state.extension['ai_reports'][-3:])
        if name == 'reinforce' and event == 'return':
            row['reports_after'] = projection(state.extension['ai_reports'][-3:])
        self.rows.append(row)
