"""Optional view response cache; never part of campaign state or save data."""
from copy import deepcopy
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import re

# Keep the existing empty, one-token and two-token requests valid.
_VIEW_TOKEN = r'(?:[a-f0-9]{64}(?::[a-f0-9]{64})?)?'
VIEW_CACHE_REQUEST = re.compile(
    rf'(?P<legacy>{_VIEW_TOKEN})|scenarios-v1\|(?P<view>{_VIEW_TOKEN})\|(?P<scenarios>(?:[a-f0-9]{{64}})?)')

SCHEMA = 'tk2-view-v1'
STATIC_FIELDS = frozenset(('world_pack', 'full_world', 'title', 'links', 'calendar_rules',
    'difficulties', 'notes', 'library_count', 'coverage', 'tactics',
    'map_presentation', 'road_additions', 'world', 'local_products',
    'scenario_id', 'faction_colors', 'sea_routes', 'travel_hazards',
    'added_city_ids', 'regional_roads', 'river_routes', 'city_label_offsets', 'city_history', 'scenarios',
    'travel_rules', 'coastal_city_ids'))
PERSON_STATE = frozenset(('year_state', 'faction', 'alive', 'location', 'intellect', 'politics', 'study_gain', 'career', 'prisoner', 'retirement_reason'))


_encoding = ContextVar('encoding_view_under_session_lock', default=False)


@contextmanager
def encoding_response():
    """The caller encodes the result as JSON before releasing its session lock."""
    token = _encoding.set(True)
    try:
        yield
    finally:
        _encoding.reset(token)


def encoding():
    return _encoding.get()


def copy_json(value):
    """Detach view JSON containers without copying immutable leaves."""
    kind = type(value)
    if kind is dict:
        return {k: copy_json(v) for k, v in value.items()}
    if kind is list:
        return [copy_json(v) for v in value]
    if kind in (str, int, float, bool, type(None)):
        return value
    return deepcopy(value)


class ViewTransport:
    """Per-tab catalog caches and a shared token for immutable opening previews."""
    def __init__(self):
        self.catalogs = OrderedDict()
        self._catalogs_without_scenarios = OrderedDict()
        self._scenario_previews = None
        self._scenarios_token = None

    def pack(self, value, source_sha, known='', *, known_scenarios=None, scenario_previews=None, shared_rows=False):
        if not isinstance(value, dict) or not {'catalog', 'game', 'revision'} <= value.keys():
            return value
        catalog = value['catalog']
        shared_scenarios = known_scenarios is not None and 'scenarios' in catalog
        catalogs = self._catalogs_without_scenarios if shared_scenarios else self.catalogs
        if shared_scenarios and (scenario_previews is None or self._scenario_previews is not scenario_previews
                                 or self._scenarios_token is None):
            # The browser runtime keeps its verified opening previews fixed for
            # the session. Cache the digest and keep the current view's list
            # available so clients with a stale token can receive it again.
            raw = json.dumps(catalog['scenarios'], sort_keys=True, ensure_ascii=False,
                             allow_nan=False, separators=(',', ':')).encode('utf-8')
            self._scenarios_token = hashlib.sha256(raw).hexdigest()
            self._scenario_previews = scenario_previews
        if source_sha not in catalogs:
            static = {key: field for key, field in catalog.items()
                      if key in STATIC_FIELDS and (key != 'scenarios' or not shared_scenarios)}
            static['library'] = [{key: field for key, field in row.items() if key not in PERSON_STATE}
                                 for row in catalog['library']]
            raw = json.dumps(static, sort_keys=True, ensure_ascii=False,
                             allow_nan=False, separators=(',', ':')).encode('utf-8')
            token = hashlib.sha256(raw).hexdigest()
            catalogs[source_sha] = (token, static)
        catalogs.move_to_end(source_sha)
        while len(catalogs) > 2:
            catalogs.popitem(last=False)
        token, static = catalogs[source_sha]
        known_static, _, known_quotes = known.partition(':')
        game = value['game']
        # Read-only route quotes depend on ownership, active cities, player,
        # year/month, winter travel conditions, allied transit and discovered routes. Troops, gold, phase, RNG and revision
        # never enter route search. Catalog bytes fix geometry and all rules.
        passage = game['extension'].get('diplomacy', {}).get('passage', {}) if game else {}
        transit = catalog.get('non_aggression', []) + [key.split('|') for key in passage]
        allies = sorted({owner for pair in transit
                         if game is not None and game['player'] in pair
                         for owner in pair if owner != game['player']})
        route_key = [source_sha, None if game is None else [game['player'], game['year'], game['month'],
            [(key, city['owner']) for key, city in game['cities'].items()],
            game['extension']['travel']['discovered'], allies]]
        if game and game['player'] != 'observer' and (winter := game['extension'].get('winter_weather')):
            route_key.append([winter['stage'],
                              {key: (row['severity'], row['depth']) for key, row in winter['regions'].items()},
                              {key: row['state'] for key, row in winter['ice'].items()}])
        if catalog.get('interrupted_routes'):
            route_key.append(['interrupted', catalog['interrupted_routes']])
        quote_token = hashlib.sha256(json.dumps(route_key, sort_keys=True,
            separators=(',', ':')).encode()).hexdigest()
        current = {key: field for key, field in catalog.items() if key not in STATIC_FIELDS}
        current['library'] = [{key: field for key, field in row.items() if key in PERSON_STATE or key == 'id'}
                              for row in catalog['library']]
        if known_quotes == quote_token:
            current.pop('travel_quotes', None)
        result = dict(transport=SCHEMA, catalog_token=token, quote_token=quote_token,
                      view=dict(value, catalog=current))
        if shared_rows and game is not None:
            # These are references within this reply, so a load or worker restart
            # never needs the previous campaign's dynamic data to reconstruct them.
            freight = current.get('logistics', {})
            ledger = game.get('extension', {}).get('logistics', {})
            if 'convoys' in ledger and freight.get('convoys') is ledger['convoys']:
                current['logistics'] = {k: v for k, v in freight.items() if k != 'convoys'}
                result['convoys_from_ledger'] = True
            civil = current.get('civil_staff')
            if civil is not None and civil['people']:
                persons = {id(row): row['id'] for row in civil['people']}
                if all(id(row) in persons for city in civil['cities'].values() for row in city['employees']):
                    current['civil_staff'] = dict(civil, cities={k: dict(city, employees=[
                        persons[id(row)] for row in city['employees']]) for k, city in civil['cities'].items()})
                    result['employee_ids'] = True
        if known_static != token:
            result['static_catalog'] = static
        if shared_scenarios:
            result['scenarios_token'] = self._scenarios_token
            if known_scenarios != self._scenarios_token:
                result['shared_scenarios'] = catalog['scenarios']
        return result
