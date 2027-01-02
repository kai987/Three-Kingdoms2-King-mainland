"""Current campaign: typed state, atomic transactions, battles and saved RNG.

Only current campaign catalogs are accepted; gameplay parameters remain data-driven.
"""
from __future__ import annotations

from . import grain_rotation
from copy import deepcopy
from dataclasses import asdict, dataclass, field, fields
from functools import cached_property
import hashlib
import json
import pickle
from pathlib import Path
import re
from threading import RLock
from types import SimpleNamespace

from . import battle_command, mining, seismic_field, workforce
from . import public_granary, women_debut
from . import transport_coordination, transport_infrastructure, view_transport
from .errors import GameError, INVALID_SAVE_MESSAGE
from . import history_arc, strategy, scholarship, agriculture
from . import diplomacy, grain_relief, grain_units, historical_campaigns, observer, runan_campaign, southern_mission, three_visits
from . import clerk_pool, civil_staff, domestic, logistics, presentation, treasures, facilities, equipment, command_books, battle_grid, officer_relations, city_development, battle_supply, battle_placement
from .campaign_expansion import ExpandedCampaign
from .travel import TravelCampaign, reading_marches
from . import battle_reinforcements, city_economy, economy_rules, grain_market, logistics_rules, logistics_strategy, payroll, transport_capacity
from . import disaster_costs, road_disasters
from . import granary_planning, market_pricing, regional_market, route_safety, strategic_granary, transport_emergency, winter_agriculture, winter_climate, winter_weather
from . import battle_survey, field_ambush, army_ration_budget, node_refill, node_wait, personnel_reservation, grain_timing, monsoon_cargo, monsoon_followup, transshipment
from .city_economy import frontier_maintenance
from .starting_garrisons import resolve as resolve_opening_garrisons
from .difficulty import DIFFICULTIES, catalog_choices, get_settings
from .map_presentation import city_names
from .events import empty as empty_events, emit as emit_event, transition as record_events, validate as validate_events
from .officers import (OFFICER_TROOP_CAP, CityRoster, GameRules, OfficerProfile, PersonDefinition,
                       RuntimeOfficer, YearState, advance_year, experience_tier,
                       initialize_officer, integer, is_generated_ref,
                       parse_officer_ref, deserialize_officer_ref, ref_sort_key, appearance_values)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _valid_campaign_id(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{32}', value) is not None


def verified_save_content(payload):
    """Check the shared save format and integrity before comparing catalogs."""
    try:
        from . import compact_save
        packed = isinstance(payload, dict) and type(payload.get('version')) is int and payload['version'] == 3
        fields = {'format', 'version', 'catalog_sha256', 'scenario', 'state', 'checksum'}
        if packed:
            fields.add('deflate')
        if not isinstance(payload, dict) or set(payload) != fields:
            raise ValueError('save envelope')
        content = {key: value for key, value in payload.items() if key != 'checksum'}
        if digest(content) != payload['checksum']:
            raise ValueError('save checksum')
        if packed:
            content = compact_save.unpack(content)
        state = content['state']
        if (content['format'] != 'three-kingdoms-remake-save'
                or type(content['version']) is not int or content['version'] not in (1, 2)
                or not isinstance(content['scenario'], str) or not content['scenario']
                or not isinstance(content['catalog_sha256'], str)
                or not re.fullmatch(r'[a-f0-9]{64}', content['catalog_sha256'])):
            raise ValueError('save identity')
        if (not isinstance(state, dict) or not isinstance(state.get('player'), str)
                or any(type(state.get(key)) is not int
                       for key in ('seed', 'year', 'month', 'calendar_cursor'))
                or any(not isinstance(state.get(key), dict)
                       for key in ('cities', 'officers', 'rng', 'extension'))
                or ('command_books' in state['extension']) == (content['version'] == 1)):
            raise ValueError('save structure')
        return content
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        raise GameError(INVALID_SAVE_MESSAGE) from exc


@dataclass
class SeedRng:
    state: int
    draws: int = 0

    def next(self):
        x = self.state
        x ^= (x << 13) & 0xffffffff
        x ^= x >> 17
        x ^= (x << 5) & 0xffffffff
        self.state = x & 0xffffffff
        self.draws += 1
        return self.state


@dataclass
class City:
    id: str
    owner: str
    roster: CityRoster
    gold: int
    grain: int
    reserves: int
    action_used: bool = False


@dataclass
class CampaignState:
    player: str
    seed: int
    rng: SeedRng
    year: int
    month: int
    calendar_cursor: int
    day: int = 1
    turn: int = 1
    phase: str = 'city'
    cities: dict[str, City] = field(default_factory=dict)
    officers: dict[int, RuntimeOfficer] = field(default_factory=dict)
    battle: dict | None = None
    battle_counter: int = 0
    settled_battles: list[str] = field(default_factory=list)
    completed_ai_turns: list[int] = field(default_factory=list)
    year_events: list[str] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    extension: dict = field(default_factory=dict)
    soldiers: dict = field(default_factory=lambda: {'initial': 0, 'recruited': 0, 'lost': 0})

    def fork_for_turn(self):
        """Isolate a transaction on the in-memory game graph, including shared references."""
        # Only bytes just produced here are decoded. Saves still go through validated JSON.
        return pickle.loads(pickle.dumps(self, protocol=5))


# Only declared dataclass fields belong on the wire. The enclosing session lock
# stays held until JSON encoding finishes; save exports and public views remain detached.
_WIRE_FIELDS = {kind: tuple(item.name for item in fields(kind)) for kind in
                (CampaignState, SeedRng, RuntimeOfficer, OfficerProfile, City, CityRoster, GameRules)}


def _wire_fields(record):
    return {name: getattr(record, name) for name in _WIRE_FIELDS[type(record)]}


def _wire_state(state):
    result = _wire_fields(state)
    result['rng'] = _wire_fields(state.rng)
    result['officers'] = {
        str(key): dict(_wire_fields(officer), profile=_wire_fields(officer.profile))
        for key, officer in state.officers.items()
    }
    result['cities'] = {
        key: dict(_wire_fields(city), roster=dict(_wire_fields(city.roster), rules=_wire_fields(city.roster.rules)))
        for key, city in state.cities.items()
    }
    return result


_NORTH_SEATS = ('shangjun', 'dingxiang')


def _before_map_221(data):
    """Remove only the two appended seats and their spurs from a private copy."""
    if not set(_NORTH_SEATS).issubset(data.get('active_cities', ())):
        return False
    for field in ('active_cities', 'added_city_ids'):
        for key in _NORTH_SEATS:
            data[field].remove(key)
    for field in ('initial_owners', 'city_profiles', 'initial_city_resources', 'city_income',
                  'city_coordinates', 'city_history'):
        for key in _NORTH_SEATS:
            del data[field][key]
    data['cities'] = [row for row in data['cities'] if row['id'] not in _NORTH_SEATS]
    data['city_count'] = len(data['cities'])
    data['links'] = [pair for pair in data['links'] if not set(pair).intersection(_NORTH_SEATS)]
    for field in ('travel_routes', 'regional_roads'):
        data[field] = [r for r in data[field] if r['from'] not in _NORTH_SEATS and r['to'] not in _NORTH_SEATS]
    for key, pair in list(data['transit_control'].items()):
        if pair[0] in _NORTH_SEATS or pair[1] in _NORTH_SEATS:
            del data['transit_control'][key]
    data['travel_rules']['geometry_sha256'] = '824b1cabdb995c49ff65127732102538e4eae6cf870c693aa079f13872eb8fd2'
    return True


class Catalog:
    def __init__(self, path: Path, *, playable=False, previous_han=False, previous_authorities=False, previous_seats=False, previous_roads=False):
        self.path = Path(path)
        raw = self.path.read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.data = json.loads(raw)
        if self.data.get('schema') != 'tk2-campaign-v1':
            raise ValueError('Unsupported campaign catalog schema')
        if not self.data.get('travel_rules') or not self.data.get('travel_hazards'):
            raise ValueError('Current geographic and hazard travel rules are required')
        if self.data.get('calendar_rules') != {'turn_days': 10, 'month_days': 30, 'turn_start_days': [1, 11, 21], 'monthly_settlement': 'month_rollover'}:
            raise ValueError('Current campaigns require fixed ten-day turns')
        from . import san14_appearance_reference, san14_opening_posts, succession
        self.appearance_year_corrections = san14_appearance_reference.apply(self.data)
        self.appearance_year_corrections.update(succession.apply_appearance_corrections(self.data))
        san14_opening_posts.apply(self.data)
        women_debut.apply_lifespans(self.data)
        from . import youzhou
        youzhou.annotate(self.data)
        if playable:
            self.sha256 = youzhou.opening(self.data, self.sha256)
            self.pre_han_sha256 = self.sha256
            if not previous_han:
                from . import han_court
                self.sha256 = han_court.opening(self.data, self.sha256)
                if not previous_authorities and self.data.get('youzhou_opening'):
                    from . import han_administration
                    self.pre_authorities_sha256 = self.sha256
                    self.sha256 = han_administration.opening(self.data, self.sha256)
            if not (previous_seats or previous_han or previous_authorities):
                from . import diannong
                self.pre_seats_sha256 = self.sha256
                self.sha256 = diannong.opening(self.data, self.sha256)
                if not previous_roads:
                    from . import shu_roads
                    self.pre_roads_sha256 = self.sha256
                    self.sha256 = shu_roads.opening(self.data, self.sha256)
        runan_campaign.configure_catalog(self.data)
        from . import canals
        canals.configure(self.data)
        r = self.data['rules']
        if r['city_officer_capacity'] == 99:
            r['city_officer_capacity'] = 100
        self.rules = GameRules(r['city_officer_capacity'], r['battle_officers_per_side'], r['runtime_capacity'])
        self.index_people()
        self.index_geography()

    def index_people(self):
        self.by_id, self.definitions, self.profiles = {}, {}, {}
        for row in self.data['people']:
            ident = integer(row['runtime_id'], 0, self.rules.runtime_capacity-1, 'historical officer ID')
            person = PersonDefinition(row['person_id'], row['name'], row['birth_year'],
                                      row['service_year'], row['death_year'], row['chronology_basis'])
            assert ident not in self.by_id and person.person_id not in self.definitions
            self.by_id[ident] = row
            self.definitions[person.person_id] = person
            self.profiles[ident] = OfficerProfile.from_catalog(row['profile'], person_id=person.person_id)
            appearance_values(self.profiles[ident], row.get('initialization'))
        self.ids = {row['person_id']: ident for ident, row in self.by_id.items()}
        self.factions = {f['id']: f for f in self.data['factions']}
        women_debut.index(self)
        officer_relations.validate_catalog(self)

    def index_geography(self):
        self.map_cities = {c['id']: c for c in self.data['cities']}
        self.links = {frozenset(e) for e in self.data['links']}
        self.__dict__.pop('farm_border_routes', None)
        self.__dict__.pop('local_products', None)
        self.granary_neighbors = {}
        for source, target in self.data['links']:
            self.granary_neighbors.setdefault(source, set()).add(target)
            self.granary_neighbors.setdefault(target, set()).add(source)
        from . import dated_events
        dated_events.validate_source(self)
        expected = self.data['city_count']
        assert type(expected) is int and expected > 0
        expected_people = self.data['officer_count']
        integer(expected_people, 1, self.rules.runtime_capacity, 'catalog officer count')
        assert len(self.definitions) == expected_people and len(self.map_cities) == expected

    @cached_property
    def local_products(self):
        # Public geographic traits only. Reindexing a world invalidates the
        # catalog. Availability, orders and inventories stay in the live view.
        from . import industry, strategy_economy
        result = {}
        for key in self.map_cities:
            rank, materials, crafts, shipwright = industry.region(key)
            result[key] = dict(product=strategy_economy.product(key), raw=list(materials),
                               crafts=list(crafts), horses=rank, oxen=key in agriculture.OX_DISTRICTS,
                               shipwright=shipwright, pony=key in industry.PONY)
        return result

    @cached_property
    def farm_border_routes(self):
        # Use physical land sections, never a connection across the open sea.
        roads = {}
        for route in self.data.get('travel_routes', ()):
            if route['mode'] != 'land':
                continue
            for leg in route.get('transit_variants') or (route,):
                a, b = leg['from'], leg['to']
                roads.setdefault(a, []).append((b, route, leg))
                roads.setdefault(b, []).append((a, route, leg))
        return roads

    @cached_property
    def historical_names(self):
        return frozenset(row['name'] for row in self.by_id.values())

    @cached_property
    def disaster_river_cities(self):
        # Riverbank exposure follows the authored waterways, even if closed.
        return frozenset(route[edge] for route in self.data.get('river_routes', ())
                         for edge in ('from', 'to'))

    @cached_property
    def coastal_survey(self):
        from .coastal_passage import survey
        return survey(self)

    @cached_property
    def seismic_waterways(self):
        from .seismic_cascades import geography
        return geography(self.data)

    @cached_property
    def disaster_land_routes(self):
        from .route_network import variants
        return {r['id']: r for r in variants(self.data.get('travel_routes', ()))
                if r['mode'] == 'land' and not r.get('transit_variants')}

    @cached_property
    def marked_land_routes(self):
        """Only immutable candidates, never the current closures or city set."""
        return tuple(r for r in self.data.get('travel_routes', ())
                     if r['mode'] == 'land' and (r.get('closures') or r.get('special')))

    @cached_property
    def infrastructure_routes(self):
        return transport_infrastructure.compile_routes(self)

    @cached_property
    def climate(self):
        from .climate_regions import ClimateMap
        return ClimateMap(self.data)

    @cached_property
    def previous_catalog_hashes(self):
        return tuple(self._prior_seat_upgrades)

    @cached_property
    def _prior_seat_upgrades(self):
        """Map each exact predecessor digest to whether it predates the northern seats."""
        from .restore_routes import restore_map_221
        # Reconstruct only known predecessors. Hash the full catalog for each
        # one, so unrelated changes still fail the edition check.
        try:
            raw = self.path.read_bytes()
        except OSError:
            return {}
        if hashlib.sha256(raw).hexdigest() != self.sha256:
            return {}
        data = json.loads(raw)
        rules = data.get('facility_rules', {})
        historical = (dict(drought_months=[8, 9, 10]),
                      dict(flood_months=[5, 6], drought_months=[8, 9],
                           flood_plain_chance=12, flood_mountain_chance=6, drought_chance=12))
        keys = set().union(*historical)
        if any(rules.get(key) != facilities.RULES[key] for key in keys):
            return {}
        hashes = {}

        def remember(schedule):
            data['facility_rules'] = schedule
            encoded = (json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
            hashes[hashlib.sha256(encoded).hexdigest()] = 'shangjun' not in data.get('active_cities', ())

        if restore_map_221(data):
            remember(rules)
        if _before_map_221(data):
            remember(rules)
        for previous in historical:
            remember(dict(rules, **previous))

        if any(row.get('maritime') for row in data.get('travel_routes', ())):
            from .restore_routes import before_qiantang, pre_passage_leg, restore_map_211, restore_map_212
            from .map_211_legacy import EXTRA
            if any(row['id'] in EXTRA for row in data['travel_routes']):
                if restore_map_212(data):
                    remember(rules)
                restore_map_211(data)
                remember(rules)
            if data.pop('transit_control', None) is not None:
                for field in ('travel_routes', 'river_routes', 'sea_routes'):
                    data[field] = [before_qiantang(row) for row in data[field]
                                   if not (row.get('maritime') and row['from'] == 'xindu')]
                data['travel_rules']['geometry_sha256'] = '74ac2f754ba4b5701fc1ec1c364ad507609fd2a8d6e222ba05153d474bc5f247'
                remember(rules)
            for faction in data['factions']:
                faction.pop('standard', None)
            for field in ('travel_routes', 'river_routes', 'sea_routes', 'exploration_routes'):
                data[field] = [pre_passage_leg(row) for row in data[field] if not row.get('maritime')]
            data['travel_rules']['geometry_sha256'] = '827632507b43eb38d067a8326d558ea0661bc6ea782a7f7479ac1bfd0e099611'
            remember(rules)
            for previous in historical:
                remember(dict(rules, **previous))

        # Map 2.9 only adds two independent alternatives. The prior 513
        # paths, slot IDs, transit variants and timings are unchanged.
        travel = data.get('travel_rules', {})
        if travel.get('geometry_sha256') == '827632507b43eb38d067a8326d558ea0661bc6ea782a7f7479ac1bfd0e099611':
            additions = {'fengyi:hedong:pujin:land', 'nanjun:xiangyang:dangyang:land'}
            for field in ('travel_routes', 'regional_roads'):
                rows = data.get(field, [])
                if sorted(r.get('id') for r in rows if r.get('id') in additions) != sorted(additions):
                    return hashes
                data[field] = [r for r in rows if r.get('id') not in additions]
            travel['geometry_sha256'] = '3c431d728f77f02e42e7f3ad5197e484c3d5e246c8608021192c3c3ab49bc70a'
            remember(rules)
            for previous in historical:
                remember(dict(rules, **previous))
        return hashes

    @cached_property
    def opening_garrisons(self):
        return resolve_opening_garrisons(self)

    def active_city_ids(self, year, month=1):
        date = year, month
        opened = set(self.data['active_cities'])
        for key, rule in self.data.get('city_foundings', {}).items():
            if date >= (rule['year'], rule.get('month', 1)):
                opened.add(key)
            else:
                opened.discard(key)
        # Administrative abolition affects later scenario openings. An older
        # campaign keeps its existing node, troops and actual ownership.
        opening = self.data['start_year'], self.data['start_month']
        for key, rule in self.data.get('city_retirements', {}).items():
            retired = rule['year'], rule.get('month', 1)
            reopens = rule.get('reopens')
            if opening >= retired and date >= retired and (not reopens or date < tuple(reopens)):
                opened.discard(key)
        return [key for key in self.map_cities if key in opened]

    def name(self, ident):
        return self.by_id[ident]['name']


class Campaign(TravelCampaign, ExpandedCampaign):
    def __init__(self, catalog: Catalog, *, record_journal=True):
        self.record_journal = record_journal
        self.catalog = catalog
        self.state: CampaignState | None = None
        self.revision = 0
        self.lock = RLock()
        self.journal = []
        self._experience_receipt = None

    def _note(self, state, text):
        period = {1: '上旬', 11: '中旬', 21: '下旬'}[state.day]
        state.log.append(f'{state.year}年{state.month}月{period}　{text}')
        state.log[:] = state.log[-200:]

    def _emit_event(self, state, kind, **values):
        return emit_event(self, state, kind, **values)

    def person_name(self, state, ident):
        return state.extension['civil_staff']['people'][ident]['name'] if is_generated_ref(ident) else self.catalog.name(ident)

    def faction_name(self, state, owner):
        from .dated_events import visible_factions
        return next((row['name'] for row in visible_factions(self.catalog,state) if row['id']==owner),
                    self.catalog.factions.get(owner,{}).get('name',owner))

    def person_definition(self, state, ident):
        return civil_staff.definition(state.extension['civil_staff']['people'][ident]) if is_generated_ref(ident) else history_arc.definition(state,self.catalog.definitions[self.catalog.by_id[ident]['person_id']])

    def person_profile(self, state, ident):
        base = facilities._base_profile(self, state, ident)
        return facilities.learned_profile(state,ident,base)

    def all_person_definitions(self, state):
        people = self.catalog.definitions.values()
        if history_arc.REPRIEVES in state.extension:
            people = [history_arc.definition(state,p) for p in people]
        return [*people, *(civil_staff.definition(p) for p in state.extension.get('civil_staff', {}).get('people', {}).values())]

    def _city_occupancy(self, state, city):
        return len(city.roster.officer_ids)

    def _hire_staff(self, state, payload):
        city = self._owned_city(state, payload.get('city'), action=True)
        if payload.get('from_pool') is True:
            return clerk_pool.hire(self,state,city,payload.get('candidate'))
        civil_staff.hire(self, state, city.id, payload.get('candidate'), state.player)

    def _reject_staff(self, state, payload):
        city = self._owned_city(state, payload.get('city'))
        civil_staff.reject(self, state, city.id, payload.get('candidate'), state.player)

    def _set_domestic(self, state, payload):
        from .domestic import set_policy
        set_policy(self,state,payload,state.player)

    def _set_logistics(self, state, payload):
        from .logistics import set_policy
        self._owned_city(state,payload.get('city'))
        set_policy(self,state,payload,state.player)

    def _dispatch_transport(self, state, payload):
        from .logistics import dispatch
        self._owned_city(state,payload.get('source'),action=True)
        dispatch(self,state,payload,state.player)

    def _supply_event(self,state,kind,*,unit_kind,unit_id,city,owner,grain=0,lost=0,
                      shortage_days=0,reason='city'):
        """Player-facing receipts for changes already made by the common service."""
        if owner != state.player or city not in state.cities:
            return
        details=dict(unit_kind=unit_kind,unit_id=unit_id,grain=grain,lost=lost,
                     shortage_days=shortage_days,reason=reason)
        items=state.extension.get('events',{}).get('items',[])
        previous=next((r for r in reversed(items) if r['turn']==state.turn
            and r['id']>=getattr(self,'_supply_event_floor',state.extension['events']['next_id'])
            and r['kind']==kind and r.get('details',{}).get('unit_kind')==unit_kind
            and r.get('details',{}).get('unit_id')==unit_id and r['city_ids']==[city]
            and r['details'].get('reason')==reason),None)
        if previous is not None:
            previous['details']['grain']+=grain
            previous['details']['lost']+=lost
            previous['details']['shortage_days']=shortage_days
            return
        self._emit_event(state,kind,city_ids=[city],factions=[owner],details=details)

    def _node_wait_event(self,state,army,city,convoy,eta_days):
        if army['owner']==state.player:
            reason = 'node_wait_rescue' if convoy is not None else 'node_wait_no_exit'
            details = dict(unit_id=army['id'],unit_kind='march',grain=0,lost=0,
                           shortage_days=army['supply']['shortage_streak'],reason=reason)
            if convoy is not None:
                details.update(convoy_id=convoy,eta_days=eta_days)
            self._emit_event(state,'march_retreat',city_ids=[city],factions=[army['owner']],details=details)

    def _civil_staff_view(self, state):
        result = civil_staff.view(self, state)
        if state is None:
            return result
        for key, row in result['cities'].items():
            city = state.cities[key]
            available = [person for person in row['employees'] if person['working'] and person['health'] > 0]
            candidates = self._free_candidates(state, city) if city.owner == state.player else []
            row['searchable_staff'] = available
            row['search_targets'] = [dict(id=i, name=self.person_name(state, i),
                leadership=battle_command.rating(state.officers[i]),
                politics=state.officers[i].profile.politics,
                martial_strength=state.officers[i].profile.martial_strength,
                intellect=state.officers[i].profile.intellect,
                virtue=state.officers[i].profile.virtue,
                experience=state.officers[i].experience, troops=state.officers[i].troops)
                for i in candidates]
            reason = ('not_owned' if city.owner != state.player else
                      'wrong_phase' if state.phase != 'city' else
                      'command_books' if not command_books.can_spend(state, city.owner, 'staff_recruit') else
                      'no_available_staff' if not available else
                      'no_historical_candidate' if not candidates else
                      'city_full' if self._city_occupancy(state, city) >= self.catalog.rules.city_officer_capacity else
                      'insufficient_gold' if city.gold < self.catalog.data['rules']['recruit_officer_gold'] else None)
            row['can_search'] = reason is None
            row['search_blocked_reason'] = reason
        return result

    def _new(self, faction, seed, difficulty='normal', lifespan='historical'):
        from . import dated_events
        if not isinstance(faction, str) or (
                faction != observer.SEAT and faction not in {f['id'] for f in dated_events.visible_factions(self.catalog)}):
            raise GameError('请选择一个势力。')
        integer(seed, 1, 0xffffffff, 'seed')
        if not isinstance(difficulty, str) or difficulty not in DIFFICULTIES:
            raise GameError('请选择简单、普通或困难难度。')
        if lifespan not in ('historical', 'none'):
            raise GameError('操作参数无效。')
        d = self.catalog.data
        resources, troops = self.catalog.opening_garrisons
        state = CampaignState(faction, seed, SeedRng(seed), d['start_year'], d['start_month'], d['start_year'])
        for key in d['active_cities']:
            state.cities[key] = City(key, d['initial_owners'][key],
                                     CityRoster(key, rules=self.catalog.rules), **grain_units.stocks(resources[key]))
        for row in d['initial_officers']:
            ident = self.catalog.ids[row['person_id']]
            city = state.cities[row['city']]
            if women_debut.early(self.catalog, ident, state.year):
                city.reserves += troops[row['person_id']]
                continue
            officer = initialize_officer(self.catalog.definitions[row['person_id']], ident,
                         self.catalog.profiles[ident], year=state.year, faction_id=city.owner,
                         is_ruler=row.get('ruler', False),
                         **officer_relations.opening_values(self.catalog, ident,
                                             faction_id=city.owner, is_ruler=row.get('ruler', False)),
                         troops=troops[row['person_id']], rules=self.catalog.rules,
                         resolve_death_year=row.get('resolve_death_year', False))
            state.officers[ident] = officer
            city.roster.officer_ids.append(ident)
        state.soldiers['initial'] = sum(c.reserves for c in state.cities.values()) + sum(o.troops for o in state.officers.values())
        self._initialize_expansion(state)
        diplomacy.initialize(self.catalog, state)
        state.extension.update(difficulty=difficulty, ai_strategy={}, events=empty_events())
        state.extension[grain_units.FIELD] = grain_units.CURRENT
        if grain_units.current_rations():
            state.extension[grain_units.RATION_FIELD] = grain_units.RATION_VERSION
            state.extension[economy_rules.FIELD] = economy_rules.CURRENT
            state.extension[logistics_rules.FIELD] = logistics_rules.CURRENT
            logistics_strategy.initialize(state)
            winter_weather.initialize(self, state)
        if lifespan == 'none':
            state.extension['lifespan'] = lifespan
        transport_emergency.initialize(state)
        state.extension['travel'] = dict(counter=0, marches=[], battle_arrival=False, discovered=[])
        state.extension['civil_staff'] = civil_staff.empty(self, state)
        state.extension['domestic'] = domestic.empty(self,state)
        state.extension['logistics'] = logistics.empty(self,state)
        state.extension['treasury'] = treasures.empty(self,state)
        # These are AI choices, not cheaper or stronger reward rules.
        for owner, policy in state.extension['treasury']['factions'].items():
            policy['enabled'] = owner != faction
        state.extension['facilities'] = facilities.empty(self,state)
        scholarship.refresh(self, state, opening=True)
        state.extension['city_development'] = city_development.empty(self,state)
        grain_market.initialize(self, state)
        market_pricing.initialize(state)
        strategic_granary.initialize(state)
        state.extension['equipment'] = equipment.empty(self,state)
        command_books.initialize(self, state)
        equipment.synchronize(self,state)
        for owner, policy in state.extension['facilities']['factions'].items():
            if owner != faction and d.get('facility_ai_default',True):
                policy.update(enabled=True,auto_develop=True,auto_study=True,auto_trade=True,auto_equip=True)
        if faction == observer.SEAT:
            self._note(state, f'开始{d["title"]}，各势力由电脑行动。')
            self._reconcile_factions(state)
        else:
            self._note(state, f'开始{d["title"]}，选择{self.catalog.factions[faction]["name"]}。')
        return state

    def to_dict(self, state=None):
        state = state or self.state
        if state is None:
            return None
        # Detach the same declared records as the worker. Only decode bytes
        # just produced from this in-memory transaction, never save files.
        return pickle.loads(pickle.dumps(_wire_state(state), protocol=5))

    def view(self):
        with self.lock, grain_units.using(self.state), reading_marches(self, self.state), agriculture.reading_duty(self, self.state):
            from . import dated_events
            from . import battle_experience, troop_types
            state = self.state
            cost_cache = {}
            travel = self._travel_view(state)
            expanded = self._expanded_catalog_view(state)
            available = sum(row['year_state'] == YearState.AVAILABLE.value for row in expanded['library']) if state else None
            alliances = historical_campaigns.alliances(state)
            if state is not None and view_transport.encoding():
                # Extension values already have their wire representation. The
                # worker serializes before unlock; ordinary callers receive copies.
                game_view = _wire_state(state)
            else:
                game_view = self.to_dict()
            if game_view is not None:
                month = civil_staff.month_index(state)
                for key, officer in state.officers.items():
                    profile = officer.profile
                    game_view['officers'][str(key)]['age'] = civil_staff.person_age(self, state, key, month)
                    game_view['officers'][str(key)]['profile'].update(
                        leadership=battle_command.profile_rating(profile), politics=profile.politics, charisma=profile.charisma)
            # One production quote per city for this immutable view only.
            # Keep the wire key order and never carry estimates across commands.
            development = city_development.view(self, state, cost_cache=cost_cache)
            return {'revision': self.revision, 'game': game_view,
                    'catalog': {'title': self.catalog.data['title'], 'factions': dated_events.visible_factions(self.catalog,state),
                                'observer_mode': True,
                                **({'observer_winner': observer.winner(state)} if state and state.player == observer.SEAT else {}),
                                'scheduled_factions':[self.catalog.factions[r['faction']] for r in dated_events.foundings(self.catalog)],
                                'cities': list(self.catalog.map_cities.values()),
                                'local_products': self.catalog.local_products,
                                'mineral_sites': mining.view(state),
                                'city_labor': workforce.view(state),
                                'active_cities': self.catalog.active_city_ids(
                                    state.year if state else self.catalog.data['start_year'],
                                    state.month if state else self.catalog.data['start_month']),
                                'links': self.catalog.data['links'],
                                'rules': {**self.catalog.data['rules'], 'officer_troop_capacity': OFFICER_TROOP_CAP,
                                          'recruit_grain_per_100': grain_units.amount(self.catalog.data['rules']['recruit_grain_per_100'])},
                                'grain_people_per_day': grain_units.denominator(),
                                'grain_scale': grain_units.scale(),
                                'calendar_rules': self.catalog.data['calendar_rules'],
                                'difficulties': catalog_choices(),
                                'notes': self.catalog.data['design_notes'], 'library_count': len(self.catalog.definitions),
                                'year_available': available,
                                **({'non_aggression': alliances} if alliances else {}),
                                **expanded, **travel,
                                **({'weather': winter_weather.view(self, state)} if winter_weather.stage(state) else {}),
                                'civil_staff': self._civil_staff_view(state),
                                'payroll': payroll.rules(),
                                'diplomacy': diplomacy.view(self, state),
                                'grain_recovery': (grain_relief.recovery_view(self, state, state.player)
                                                   if state and state.phase == 'city' and state.player in self.catalog.factions
                                                   else {}),
                                **({'history_choices': choices} if (choices := history_arc.view(self,state)) else {}),
                                'three_visits': three_visits.view(self, state),
                                'southern_mission': southern_mission.view(self, state),
                                'domestic':domestic.view(self, state, development=development['cities']),
                                'logistics':logistics.view(self,state,travel_quotes=travel.get('travel_quotes',{})),
                                **({'route_safety':route_safety.view(self,state,state.player)}
                                   if state and route_safety.can_review(state) else {}),
                                'treasury':treasures.view(self,state),
                                'facilities':facilities.view(self, state, cost_cache=cost_cache),
                                **({'strategic_granary':granary_planning.view(self,state)}
                                   if strategic_granary.enabled(state) and state.player != observer.SEAT else {}),
                                **({'transport_coordination':transport_coordination.view(state)}
                                   if transport_coordination.enabled(state) else {}),
                                **({'transport_infrastructure':transport_infrastructure.view(self,state,state.player)}
                                   if transport_infrastructure.enabled(state) else {}),
                                **({'transshipment':transshipment.view(self,state,state.player)}
                                   if transshipment.enabled(state) and state.player != observer.SEAT else {}),
                                **({'regional_market':regional_market.view(self,state)}
                                   if state and market_pricing.stage(state) else {}),
                                'city_development':development,
                                'battle_supply':battle_supply.view(state,state.battle) if state and state.battle else None,
                                'battle_supply_rules':battle_supply.rules(),
                                'equipment':equipment.view(self,state),
                                'command_books':command_books.view(self,state),
                                'battle_tactical':battle_grid.view(self,state,state.battle) if state else None,
                                **({'battle_experience': deepcopy(self._experience_result(state.battle, 'pending')[0])}
                                   if state and state.phase == 'result'
                                   and battle_experience.V1_FIELD in state.battle['extended'] else {}),
                                'battle_reinforcements':battle_reinforcements.view(self,state,state.battle) if state else None,
                                'officer_troop_types':troop_types.view(self,state),
                                'officer_relations':officer_relations.view(self,state),
                                'names': {str(i): self.person_name(state, i) for i in state.officers} if state else {}}}

    def command(self, kind, payload, revision):
        with self.lock, grain_units.using(None if kind == 'new' else self.state):
            if not isinstance(payload, dict):
                raise GameError('操作参数无效。')
            if self.state and self.state.player == observer.SEAT and kind not in ('new', 'observe_turn', 'observer_control'):
                raise GameError('观战模式中，各势力由电脑行动。')
            # Domain idempotency survives saves and restores, even after the UI
            # has already advanced to another phase/revision.
            if self.state and kind == 'settle' and payload.get('battle_id') in self.state.settled_battles:
                return self.view()
            if self.state and kind == 'ai' and payload.get('turn') in self.state.completed_ai_turns:
                return self.view()
            if type(revision) is not int or revision != self.revision:
                raise GameError('进度已更新，请重新选择操作。', 409)
            with presentation.capture(self) as scenes:
                before = self.to_dict() if self.record_journal else None
                if kind == 'new':
                    campaign_id = payload.get('campaign_id')
                    if 'campaign_id' in payload and not _valid_campaign_id(campaign_id):
                        raise GameError('操作参数无效。')
                    candidate = self._new(payload.get('faction'), payload.get('seed'),
                                          payload.get('difficulty', 'normal'), payload.get('lifespan', 'historical'))
                    for flag in ('terrain_march','farmland'):
                        if flag in payload:
                            if payload[flag] is not True:
                                raise GameError('操作参数无效。')
                            candidate.extension[flag] = True
                    if 'households' in payload:
                        from . import households
                        if payload['households'] is not True:
                            raise GameError('操作参数无效。')
                        households.configure(self,candidate)
                    if 'opening_marriages' in payload:
                        from . import marriage_register
                        version = payload['opening_marriages']
                        if (type(version) is not int or version != marriage_register.VERSION
                                or 'households' not in payload):
                            raise GameError('操作参数无效。')
                        households.seed_opening(self, candidate)
                    if 'officer_bonds' in payload:
                        from . import officer_bonds
                        if payload['officer_bonds'] is not True:
                            raise GameError('操作参数无效。')
                        officer_bonds.enable(self,candidate)
                    if 'farmland' in payload:
                        city_development.synchronize(self,candidate)
                        if agriculture.FIELD not in payload:
                            agriculture.configure(self, candidate, agriculture.GIS)
                    if agriculture.FIELD in payload:
                        agriculture.configure(self, candidate, payload[agriculture.FIELD])
                    if 'cattle_freight' in payload:
                        from . import cattle_freight
                        if payload[cattle_freight.FLAG] is not True:
                            raise GameError('操作参数无效。')
                        cattle_freight.enable(candidate)
                    if 'industry' in payload:
                        from . import industry
                        industry.enable(self,candidate,payload['industry'])
                    if 'city_revenue' in payload:
                        from . import city_revenue
                        city_revenue.enable(candidate,payload['city_revenue'])
                    if public_granary.FIELD in payload:
                        if payload[public_granary.FIELD] == 2 and (payload.get('industry') != 8
                                or payload.get(road_disasters.FIELD) not in (19, 20) or payload.get('food') != 3):
                            raise GameError('官倉災防需要完整產業、食物及區域災害規則。')
                        public_granary.configure(self, candidate, payload[public_granary.FIELD])
                    if battle_survey.RULE in payload:
                        version=payload[battle_survey.RULE]
                        if type(version) is not int or version!=battle_survey.VERSION:
                            raise GameError('操作参数无效。')
                        candidate.extension[battle_survey.RULE]=version
                    if field_ambush.FIELD in payload:
                        field_ambush.configure(candidate, payload[field_ambush.FIELD])
                    if logistics_strategy.FIELD in payload:
                        logistics_strategy.configure_new(candidate, payload[logistics_strategy.FIELD])
                    if winter_weather.FIELD in payload or winter_climate.OPTIONS in payload:
                        requested = payload.get(winter_weather.FIELD, 0)
                        weather_versions = (0, winter_weather.VERSION, winter_weather.CORRECTED, winter_climate.VERSION)
                        if type(requested) is not int or requested not in weather_versions:
                            raise GameError('天气规则版本无效。')
                        if requested and logistics_rules.version(candidate) != logistics_rules.CURRENT:
                            raise GameError('冬季天气需要当前后勤规则。')
                        options = payload.get(winter_climate.OPTIONS)
                        if winter_climate.OPTIONS in payload and (requested != winter_climate.VERSION or
                                                                  not isinstance(options, dict)):
                            raise GameError('氣候實驗選項需要 V2.3。')
                        try:
                            winter_weather.initialize(self, candidate, requested, options=options)
                        except ValueError as exc:
                            raise GameError('氣候實驗選項無效。') from exc
                    # Seasonal disasters consume the selected winter calendar.
                    if road_disasters.FIELD in payload:
                        road_disasters.configure(self, candidate, payload[road_disasters.FIELD])
                    if disaster_costs.FIELD in payload:
                        if not disaster_costs.valid(candidate, payload[disaster_costs.FIELD]):
                            raise GameError('操作参数无效。')
                        candidate.extension['facilities'][disaster_costs.FIELD] = disaster_costs.VERSION
                    if winter_climate.FORECAST_FIELD in payload:
                        requested = payload[winter_climate.FORECAST_FIELD]
                        if (type(requested) is not int or requested != winter_climate.FORECAST_VERSION
                                or not winter_climate.enabled(candidate)):
                            raise GameError('季節預報 V2.3.1 需要冬季氣候 V2.3。')
                        candidate.extension[winter_climate.FORECAST_FIELD] = requested
                    if transport_emergency.FIELD in payload:
                        requested = payload[transport_emergency.FIELD]
                        if type(requested) is not int or requested not in (0, transport_emergency.VERSION):
                            raise GameError('運輸應急規則版本無效。')
                        if requested and logistics_rules.version(candidate) != logistics_rules.CURRENT:
                            raise GameError('運輸應急需要目前的後勤規則。')
                        transport_emergency.initialize(candidate, requested)
                    if market_pricing.FIELD in payload or market_pricing.AUTOMATION in payload:
                        requested = payload.get(market_pricing.FIELD, 0)
                        automatic = payload.get(market_pricing.AUTOMATION, False)
                        if (type(requested) is not int or requested not in (0, market_pricing.VERSION)
                                or type(automatic) is not bool or automatic and not requested):
                            raise GameError('區域市場規則版本無效。')
                        if requested and (economy_rules.version(candidate) != economy_rules.CURRENT
                                          or logistics_rules.version(candidate) != logistics_rules.CURRENT):
                            raise GameError('區域市場需要目前的經濟及後勤規則。')
                        market_pricing.initialize(candidate,
                            (market_pricing.TRADE if automatic else market_pricing.PROCUREMENT) if requested else 0)
                    if strategic_granary.FIELD in payload or strategic_granary.OPTIONS in payload:
                        strategic_granary.initialize(candidate,payload.get(strategic_granary.FIELD,0),
                                                      payload.get(strategic_granary.OPTIONS))
                    if transport_capacity.FIELD in payload or transport_capacity.OPTIONS in payload:
                        transport_capacity.initialize(candidate,payload.get(transport_capacity.FIELD,0),
                                                      payload.get(transport_capacity.OPTIONS))
                    if transport_coordination.FIELD in payload or transport_coordination.OPTIONS in payload:
                        transport_coordination.initialize(candidate,payload.get(transport_coordination.FIELD,0),
                                                          payload.get(transport_coordination.OPTIONS))
                    if route_safety.FIELD in payload or route_safety.MODE in payload:
                        route_safety.configure(candidate,payload.get(route_safety.FIELD),payload.get(route_safety.MODE))
                    if army_ration_budget.FIELD in payload:
                        army_ration_budget.configure(candidate, payload[army_ration_budget.FIELD])
                    if node_refill.FIELD in payload:
                        node_refill.configure(candidate, payload[node_refill.FIELD])
                    if node_wait.FIELD in payload:
                        node_wait.configure(candidate,payload[node_wait.FIELD])
                    if transshipment.FIELD in payload:
                        transshipment.initialize(candidate,payload[transshipment.FIELD])
                    if transport_infrastructure.FIELD in payload:
                        transport_infrastructure.initialize(self,candidate,payload[transport_infrastructure.FIELD])
                    if monsoon_cargo.FIELD in payload:
                        monsoon_cargo.configure(candidate, payload[monsoon_cargo.FIELD])
                    if monsoon_followup.FIELD in payload:
                        monsoon_followup.configure(candidate, payload[monsoon_followup.FIELD])
                    if grain_timing.FIELD in payload:
                        grain_timing.configure(candidate, payload[grain_timing.FIELD])
                    if personnel_reservation.FIELD in payload:
                        personnel_reservation.configure(candidate, payload[personnel_reservation.FIELD])
                    if 'food' in payload:
                        from . import food
                        food.enable(self,candidate,payload['food'])
                    if 'taxation' in payload:
                        from . import taxation
                        taxation.enable(candidate,payload['taxation'])
                    if 'fiscal_balance' in payload:
                        from . import fiscal
                        fiscal.enable(candidate,payload[fiscal.FIELD])
                    if 'grain_delivery' in payload:
                        from . import grain_delivery
                        grain_delivery.configure(candidate, payload[grain_delivery.FIELD])
                    if 'civilian_market' in payload:
                        from . import civilian_market
                        civilian_market.enable(candidate, payload[civilian_market.FIELD])
                    if 'operational_rules' in payload:
                        from . import operations
                        operations.configure(candidate, payload[operations.FIELD])
                    if 'realm_support' in payload:
                        if payload['realm_support'] is not True or 'operational_rules' not in payload:
                            raise GameError('協餉守備需啟用軍政試行。')
                        candidate.extension[operations.FIELD]['support'] = True
                    if 'winter_supply' in payload:
                        if payload['winter_supply'] is not True or 'realm_support' not in payload:
                            raise GameError('冬運保俸需啟用協餉守備。')
                        candidate.extension[operations.FIELD]['winter_supply'] = True
                    if 'adaptive_payroll' in payload and (payload['adaptive_payroll'] is not True
                                                          or payload.get('civic_affairs') is not True):
                        raise GameError('彈性折俸需啟用民政試行。')
                    if 'local_finance' in payload and (payload['local_finance'] is not True
                                                       or payload.get('adaptive_payroll') is not True):
                        raise GameError('地方保俸需啟用彈性折俸。')
                    if 'district_budget' in payload and (payload['district_budget'] is not True
                                                        or payload.get('local_finance') is not True):
                        raise GameError('郡縣財政需啟用地方保俸。')
                    if 'civic_affairs' in payload:
                        from . import civic_affairs
                        if payload['civic_affairs'] is not True:
                            raise GameError('民政試行需啟用冬運保俸及家族人際關係。')
                        civic_affairs.configure(candidate, adaptive=payload.get('adaptive_payroll', False),
                                                local=payload.get('local_finance', False),
                                                budget=payload.get('district_budget', False))
                    if 'district_relief' in payload:
                        if (payload['district_relief'] is not True or payload.get('district_budget') is not True
                                or payload.get('grain_rotation') is not True):
                            raise GameError('孤城保糧需啟用郡縣財政與糧齡輪換。')
                        candidate.extension['civic_affairs']['relief'] = True
                    if 'han_autonomy' in payload:
                        from . import han_autonomy
                        if payload['han_autonomy'] is not True:
                            raise GameError('地方自治選項無效。')
                        han_autonomy.enable(self,candidate)
                    if self.catalog.data.get('historic_roads'):
                        candidate.extension.setdefault(strategy.KEY, strategy.new_pool())['road_posts'] = {}
                    if campaign_id is not None:
                        candidate.extension['campaign_id'] = campaign_id
                elif kind == 'observer_control' and self.state is not None:
                    # Seat changes are not a new action/turn. Do not run calendar,
                    # AI, payroll, events or stock settlement a second time.
                    candidate = deepcopy(self.state)
                    observer.switch(candidate, payload)
                else:
                    if self.state is None:
                        raise GameError('请先选择势力。')
                    if kind in ('end_turn', 'ai', 'arrivals', 'observe_turn'):
                        candidate = self.state.fork_for_turn()
                    else:
                        candidate = deepcopy(self.state)
                    self._supply_event_floor=candidate.extension['events']['next_id']
                    from . import disaster_response
                    methods = {'disaster_batch': lambda state, data: disaster_response.adopt(self, state, data),
                               'grain_policy': lambda state, data: grain_rotation.choose(self, state, data),
                               'persuade_officer': self._persuade_officer, 'recruit_officer': self._recruit_officer, 'transfer': self._transfer,
                               'tactic': self._tactic, 'duel_start': self._duel_start, 'duel_action': self._duel_action,
                               'allocate': self._allocate, 'allocation_close':self._allocation_close,
                               'recruit': self._recruit, 'depart': self._depart,
                               'attack': self._attack, 'retreat': self._retreat, 'settle': self._settle,
                               'battle_quick':lambda state,payload:battle_survey.delegate(self,state,payload),
                               'battle_move':self._battle_move, 'battle_wait':self._battle_wait,
                               'battle_place':self._battle_place,
                               'battle_facility':self._battle_facility,
                               'battle_reinforce':lambda state, payload: battle_reinforcements.dispatch(self,state,payload),
                               'battle_decline_support':lambda state, payload: battle_reinforcements.decline_support(self,state,payload),
                               **{action:self._siege_command(action) for action in
                                  ('siege_form','siege_orders','siege_step','siege_withdraw')},
                               'end_turn': self._end_turn, 'ai': self._ai, 'arrivals': self._arrivals,
                               'observe_turn': self._observe_turn,
                               'strategy': lambda state,payload: strategy.execute(self,state,payload),
                               'diplomacy': lambda state, payload: diplomacy.execute(self, state, payload, state.player),
                               history_arc.COMMAND: lambda state,payload: history_arc.execute(self,state,payload),
                               three_visits.COMMAND: lambda state, payload: three_visits.execute(self, state, payload),
                               southern_mission.COMMAND: lambda state, payload: southern_mission.execute(self, state, payload),
                               'hire_staff': self._hire_staff, 'reject_staff': self._reject_staff,
                               'manage_staff': lambda s, p: clerk_pool.order(self, s, p),
                               'refresh_staff': lambda s, p: clerk_pool.order(self, s, p, refresh=True),
                               'dismiss_staff': lambda s, p: civil_staff.change_service(self, s, p),
                               'rehire_staff': lambda s, p: civil_staff.change_service(self, s, p, rehire=True),
                               'staff_recruit': self._staff_recruit, 'choose_successor': self._choose_successor,
                               'set_domestic':self._set_domestic,'set_logistics':self._set_logistics,
                               'dispatch_transport':self._dispatch_transport,
                               'field_response':lambda state,payload:seismic_field.execute(self,state,payload),
                               route_safety.ORDER:lambda state,payload:route_safety.execute(self,state,payload,state.player),
                               'road_safety_exit':lambda state,payload:route_safety.execute_exit(self,state,payload,state.player),
                               strategic_granary.COMMAND:lambda state,payload:strategic_granary.execute(self,state,payload,state.player),
                               transshipment.COMMAND:lambda state,payload:transshipment.execute(self,state,payload,state.player),
                               transport_infrastructure.COMMAND:lambda state,payload:
                                   transport_infrastructure.execute(self,state,payload,state.player),
                               regional_market.COMMAND:lambda state,payload:regional_market.execute(self,state,payload,state.player),
                               **{action: self._treasury_command(action) for action in
                                  ('search_treasure','reward_officer','sell_treasure','set_governor','set_treasury_policy')},
                               **{action:self._facility_command(action) for action in
                                  ('develop_town','expand_granary','rebuild_city','relieve_city','epidemic_response','treat_officer','study_officer','trade_grain',
                                   'buy_equipment','improve_prevention','set_facility_policy')},
                               **{action:self._development_command(action) for action in
                                  ('develop_land','develop_industry','develop_population')},
                               'equip_owned':lambda state,payload:equipment.equip_owned(self,state,payload,state.player)}
                    if kind not in methods:
                        raise GameError('未提供这项操作。')
                    if (candidate.battle and battle_placement.pending(candidate.battle)
                            and kind!='battle_place'):
                        raise GameError(battle_placement.REASON)
                    if kind not in ('allocate', 'allocation_close'):
                        command_books.close_allocation(candidate, candidate.player)
                    if candidate.phase == 'battle' and kind in {
                            'attack','retreat','battle_quick','battle_move','battle_wait','battle_facility','tactic',
                            'duel_start','duel_action','siege_form','siege_orders','siege_step','siege_withdraw'}:
                        battle_supply.ensure(candidate,candidate.battle)
                    methods[kind](candidate, payload)
                    if kind == 'arrivals' and candidate.extension['pending_succession'].get(
                            candidate.player, {}).get('recruit'):
                        # An arriving transfer can fill the city offering the heir a post.
                        self._reconcile_factions(candidate)
                    self._synchronize_siege(candidate)
                if kind != 'observer_control':
                    if (kind != 'new' and candidate.turn != self.state.turn and candidate.day == 1
                            and 'civic_affairs' in candidate.extension):
                        from . import mutiny
                        mutiny.review(self, candidate)
                    city_development.synchronize(self,candidate)
                    if women_debut.FIELD not in candidate.extension:
                        women_debut.upgrade(self, candidate)
                    record_events(self, self.state, candidate, kind, payload)
                    historical_campaigns.process(self,candidate)
                    southern_mission.process(self,candidate)
                    if kind != 'new' and candidate.turn != self.state.turn:
                        from . import defensive_coalitions
                        defensive_coalitions.open_turn(self, candidate)
                    diplomacy.synchronize(self,candidate)
                    civil_staff.synchronize(self, candidate, opening=kind == 'new', monthly=candidate.day == 1)
                    logistics.synchronize(self,candidate)
                    transport_infrastructure.synchronize(self,candidate)
                    domestic.synchronize(self,candidate)
                    treasures.synchronize(self,candidate)
                    if kind != 'new' and candidate.turn != self.state.turn:
                        payroll.finish_turn(self, candidate)
                    else:
                        payroll.prune(self, candidate)
                    # A clerk can stop working at payroll, after ownership reconciliation.
                    agriculture.vacate_departures(self, candidate)
                    facilities.synchronize(self,candidate)
                    equipment.synchronize(self,candidate)
                    if kind != 'new':
                        domestic.rebalance_changed_garrisons(self, self.state, candidate)
                    from . import occupation_budget, staging_supply
                    staging_supply.synchronize(candidate)
                    strategic_granary.synchronize(candidate)
                    transshipment.synchronize(self,candidate,settle_demand=kind != 'new' and candidate.turn != self.state.turn)
                    occupation_budget.prune(candidate)
                    route_safety.reconcile(self,candidate)
                    if strategy.KEY in candidate.extension:
                        from . import strategy_districts, strategy_economy
                        strategy_economy.synchronize(candidate,candidate.extension[strategy.KEY])
                        strategy_districts.synchronize(candidate, candidate.extension[strategy.KEY])
                        if 'industry' in candidate.extension[strategy.KEY]:
                            from . import industry
                            council = candidate.extension[strategy.KEY]
                            industry.synchronize(candidate,council)
                            if 'food' in candidate.extension:
                                from . import food
                                food.synchronize(self,candidate)
                            if council['industry']['stage']>=6 and kind!='new' and candidate.month!=self.state.month:
                                from . import merchandise
                                merchandise.policies(self,candidate,council['industry'])
                    # Site transfers can refund unused construction rations.
                    # Tag excess stock only once, after the last possible refund.
                    if kind == 'new' and 'grain_rotation' in payload:
                        grain_rotation.configure(self, candidate, payload['grain_rotation'])
                    if kind == 'new' and 'opening_reserves' in payload:
                        from . import opening_reserves
                        opening_reserves.allocate(self, candidate, payload['opening_reserves'])
                    if kind != 'new' and candidate.turn != self.state.turn and candidate.day == 1:
                        grain_rotation.stabilize(self, candidate)
                    public_granary.reconcile(self, candidate)
                from .restore_routes import validating_load
                with validating_load(self.catalog.data, candidate):
                    self.validate(candidate)
                if candidate.phase == 'result':
                    from . import battle_experience
                    if battle_experience.V1_FIELD in candidate.battle['extended']:
                        self._experience_result(candidate.battle, 'pending')
                self.state = candidate
                self.revision += 1
                if self.record_journal:
                    self.journal.append({'kind': kind, 'revision': self.revision,
                                         'before_sha256': digest(before), 'after_sha256': digest(self.to_dict()),
                                         'rng_draws': candidate.rng.draws})
                return presentation.response(self.view(), self.revision, scenes)

    def _owned_city(self, state, key, *, action=False):
        if state.extension.get('pending_succession', {}).get(state.player):
            raise GameError('请先选择继承君主。')
        if state.phase != 'city' or not isinstance(key,str) or key not in state.cities:
            raise GameError('当前不能操作这座城。')
        city = state.cities[key]
        if city.owner != state.player:
            raise GameError('请选择本方城池。')
        if action:
            command_books.require(state, city.owner)
        return city

    def _treasury_command(self, kind):
        service = {'search_treasure':treasures.search, 'reward_officer':treasures.reward,
                   'sell_treasure':treasures.sell, 'set_governor':treasures.set_governor,
                   'set_treasury_policy':treasures.set_policy}[kind]
        return lambda state, payload: service(self,state,payload,state.player)

    def _development_command(self, kind):
        def execute(state,payload):
            if set(payload) - {'farm'} != {'city','actor'}:
                raise GameError('開發參數無效。')
            self._owned_city(state,payload.get('city'),action=True)
            return city_development.execute(self,state,{**payload,'kind':kind},state.player)
        return execute

    def _facility_command(self, kind, *, owner=None):
        from . import epidemics
        service = {'epidemic_response':epidemics.execute, 'expand_granary':facilities.expand_granary,
                   'rebuild_city':facilities.rebuild_city, 'relieve_city':facilities.relieve_city,
                   'develop_town':facilities.develop, 'treat_officer':facilities.treat,
                   'study_officer':facilities.study, 'trade_grain':facilities.trade,
                   'buy_equipment':facilities.buy, 'improve_prevention':facilities.prevent,
                   'set_facility_policy':facilities.set_policy}[kind]
        return lambda state,payload: service(self,state,payload,state.player if owner is None else owner)

    def _allocate(self, state, payload):
        city = self._owned_city(state, payload.get('city'))
        confirmed_batch = 'allocations' in payload
        batch = confirmed_batch or 'flow' in payload
        identity = payload.get('flow')
        if batch and identity is not None:
            command_books.require_allocation(state, city, identity)
        if confirmed_batch:
            allocations = payload['allocations']
            if (not isinstance(allocations, list) or not 1 <= len(allocations) <= 100
                    or 'officer' in payload or 'troops' in payload
                    or any(not isinstance(row, dict) or set(row) != {'officer', 'troops'}
                           for row in allocations)):
                raise GameError('操作参数无效。')
        else:
            allocations = [dict(officer=payload.get('officer'), troops=payload.get('troops'))]
        planned, seen, marching = [], set(), self._march_ids(state)
        for row in allocations:
            ident = parse_officer_ref(row['officer'], self.catalog.rules)
            troops = integer(row['troops'], 0, OFFICER_TROOP_CAP, 'troops')
            if ident in seen:
                raise GameError('操作参数无效。')
            seen.add(ident)
            if ident not in city.roster.officer_ids:
                raise GameError('武将不在本城。')
            if ident in marching:
                raise GameError('武将正在行军，不能编兵。')
            officer = state.officers[ident]
            planned.append((ident, officer, troops, troops - officer.troops))
        change = sum(row[3] for row in planned)
        if change > city.reserves:
            raise GameError('本城预备兵不足。')
        # A zero-sum reassignment still changes the garrison and costs one
        # order. All entries and their final reserve balance are checked before
        # either paying or applying any part of the confirmation.
        if not any(row[3] for row in planned):
            return
        if not batch or identity is None:
            command_books.spend(state, city, 'allocate')
            if batch:
                command_books.open_allocation(state, city)
        domestic.apply_allocation(state,city,{ident:troops for ident,_,troops,_ in planned})
        if change>0:
            from . import war_recovery
            war_recovery.record(state,city.owner,city.id,'allocation',change)
        for ident, _, troops, changed in planned:
            if changed:
                self._note(state, f'{self.person_name(state, ident)}编兵为{troops}，本城预备兵{city.reserves}。')

    def _allocation_close(self, state, payload):
        if not isinstance(payload.get('city'), str) or not isinstance(payload.get('flow'), str):
            raise GameError('配兵流程已結束，請重新開啟編兵。')
        command_books.close_allocation(state, state.player, city=payload['city'], identity=payload['flow'])

    def _recruit(self, state, payload):
        city = self._owned_city(state, payload.get('city'), action=True)
        if 'allocation_flow' in payload and type(payload['allocation_flow']) is not bool:
            raise GameError('操作参数无效。')
        r = self.catalog.data['rules']
        if city.gold < r['recruit_gold_per_100'] or city.grain < grain_units.amount(r['recruit_grain_per_100']):
            raise GameError('金钱或粮食不足。')
        city.gold -= r['recruit_gold_per_100']
        city.grain -= grain_units.amount(r['recruit_grain_per_100'])
        domestic.add_reserves(self,state,city,r['recruit_per_action'],recruited=True)
        command_books.spend(state, city, 'recruit')
        if payload.get('allocation_flow'):
            command_books.open_allocation(state, city)
        self._note(state, f'{self.catalog.map_cities[city.id]["name"]}征募{r["recruit_per_action"]}名预备兵。')

    def _depart(self, state, payload):
        source = self._owned_city(state, payload.get('source'), action=True)
        target_key = payload.get('target')
        adjacent = target_key in self._neighbors(source.id,state)
        exploring = (payload.get('route_mode') == 'explore' and
                     self._exploration_route(source.id,target_key) is not None)
        if target_key not in state.cities or not (adjacent or exploring):
            raise GameError('请选择相邻且已开放的城池。')
        target = state.cities[target_key]
        if target.owner == state.player:
            raise GameError('不能向本方城池出征。')
        ids = payload.get('officers')
        if not isinstance(ids, list) or any(not (type(i) is int or is_generated_ref(i)) for i in ids):
            raise GameError('出征名单无效。')
        for ident in ids:self._personnel_actor(state,source,ident)
        self._queue_march(state,source,target,ids,'attack',payload.get('route_mode','fastest'),
                          battle_grain=payload.get('battle_grain'))

    def _damage(self, state, attacker, defender):
        spread = 90 + state.rng.next() % 21
        effective = attacker['troops']
        if 'altitude' in state.extension.get('travel',{}):
            from .plateau_march import impairment
            effective = effective*(100-impairment(state,attacker['id']))//100
        base = effective * 3 * self.catalog.data['rules']['battle_damage_percent'] * spread
        amount = max(1, base // 40000)
        support=(state.battle or {}).get('extended',{}).get('support',{}).get(str(attacker['id']),{})
        factor=max(80,min(110,100+(support.get('morale',70)-70)//3))
        trained = max(1, amount * factor * support.get('garrison_spirit', 100) // 10000)
        panels = battle_command.panels(state, state.battle, (attacker, defender))
        command = panels[attacker['id']], panels[defender['id']]
        from . import officer_bonds
        officer_bonds.contact(state,state.battle,attacker['id'],defender['id'],command[0].ally)
        return min(defender['troops'], max(1, battle_command.losses(trained, command)))

    def _attack(self, state, payload):
        return self._expanded_attack(state, payload)

    def _retreat(self, state, payload):
        return self._expanded_retreat(state, payload)

    def _settle(self, state, payload):
        return self._expanded_settle(state, payload)

    def _end_turn(self, state, payload):
        if state.extension.get('pending_succession', {}).get(state.player):
            raise GameError('请先选择继承君主。')
        if state.phase != 'city':
            raise GameError('请先完成当前操作或战果结算。')
        if strategy.KEY in state.extension:
            from . import strategy_districts
            strategy_districts.advance(self, state, state.extension[strategy.KEY], human=True)
        history_arc.finish(self,state)
        if state.phase == 'finished':
            return
        if 'households' in state.extension:
            from . import family_ai
            family_ai.clerk_orders(self, state, execute=True)
        if 'domestic' in state.extension:
            from .domestic import finish_faction_turn
            finish_faction_turn(self,state,state.player)
        state.phase = 'ai'

    def _ai(self, state, payload):
        return self._expanded_ai(state, payload)

    def _observe_turn(self, state, payload):
        """Run one strategic turn and its due AI battles in one transaction."""
        if state.player != observer.SEAT or state.phase != 'city' or payload:
            raise GameError('当前不能推进观战。')
        history_arc.finish(self,state)
        if state.phase == 'finished':
            return
        state.phase = 'ai'
        self._ai(state, {'turn': state.turn})
        if state.phase == 'arrivals':
            self._arrivals(state, {})

    def _open_dated_cities(self, state):
        """Split an existing actual territory; do not replay historical conquest."""
        date = state.year, state.month
        active = set(self.catalog.active_city_ids(*date))
        due = {key: rule for key, rule in self.catalog.data.get('city_foundings', {}).items()
               if key in active and key not in state.cities}
        if not due:
            return
        for key, rule in due.items():
            parent = state.cities[rule['parent']]
            resources = {}
            for field in ('gold','grain','reserves'):
                resources[field] = getattr(parent,field) // rule['resource_divisor']
                if field == 'grain':
                    grain_rotation.split(self, state, parent, key, resources[field])
                setattr(parent,field,getattr(parent,field)-resources[field])
            state.cities[key] = City(key,parent.owner,CityRoster(key,rules=self.catalog.rules),**resources)
        facilities.synchronize(self,state)
        if public_granary.enabled(state):
            seats = public_granary.headquarters(self, state)
            for key, rule in due.items():
                city = state.cities[key]
                extra = max(0, city.grain - public_granary.capacity(self, state, city, seats))
                grain_rotation.move(state, city, state.cities[rule['parent']], extra)
                state.cities[rule['parent']].grain += extra
                city.grain -= extra
        city_development.synchronize(self, state, foundings=due.keys())
        treasures.synchronize(self,state)
        current_names = city_names(self.catalog, *date)
        for key, rule in due.items():
            parent = rule['parent']
            treasures.inherit_city(state, key, parent)
            if key == 'xinxing' and 'month' not in rule:
                # Keep the released year-only event text and replay output.
                self._note(state,f'{self.catalog.map_cities[key]["name"]}建郡，承接晋阳当时归属与部分资源；未新增兵员或强制转属。')
            else:
                parent_name = self.catalog.map_cities[parent]['name']
                self._note(state,f'{current_names[key]}建置，承接{parent_name}当时归属与部分资源；未新增兵员或强制转属。')

    @agriculture.duty_scope
    def _monthly_calendar(self, state, harvest=None):
        """Monthly income, healing and dated events run only at month rollover."""
        r = self.catalog.data['rules']
        self._open_dated_cities(state)
        if (self.catalog.data.get('diannong_seats') and (state.year, state.month) == (196, 10)
                and state.cities['yingchuan'].owner == 'wei'):
            self._note(state, '潁川設襄城典農中郎將，治襄城縣，統理屯田。')
        domestic.synchronize(self,state)
        if state.year > state.calendar_cursor:
            from .consort_limits import death_recorder
            events = advance_year(self.all_person_definitions(state), state.officers,
                                  [c.roster for c in state.cities.values()], state.calendar_cursor, state.year,
                                  natural_deaths=state.extension.get('lifespan') != 'none',
                                  before_death=death_recorder(self, state))
            count = 0
            for event in events:
                key = f'{event["event"]}:{event["person_id"]}:{event["year"]}'
                if key in state.year_events:
                    continue
                state.year_events.append(key)
                count += 1
                if event['event'] == 'remove_after_death_year':
                    released = event['released_troops']
                    if released:
                        if event['origin_city'] not in state.cities:
                            raise GameError('死亡兵员缺少接收城市，回合未提交。')
                        home=state.cities[event['origin_city']]
                        domestic.add_reserves(self,state,home,released,morale_value=domestic.morale(state,home.id))
                    name = next(p.name for p in self.all_person_definitions(state) if p.person_id == event['person_id'])
                    if event.get('already_dead'):
                        self._note(state, f'{name}此前已死亡，本年仅完成年代核对。')
                    else:
                        self._note(state, f'{name}到达寿命边界，释放兵员{released}归原城。')
            scholarship.refresh(self, state)
            state.calendar_cursor = state.year
            self._note(state, f'新年更新人物库，记录{count}项年代事件；未自动招募或复活人物。')
        agriculture.vacate_departures(self, state)
        agriculture.promote(self, state)
        food_batch = None
        if 'food' in state.extension:
            from . import food
            food_batch = food.start_month(self,state)
        regular_incomes = {}
        seats = public_granary.headquarters(self, state)
        new_climate = winter_climate.enabled(state)
        trace_production = new_climate and winter_weather.observing()
        assessment = None
        if 'taxation' in state.extension:
            from . import taxation
            assessment = taxation.batch(self,state,seats,posting=True)
        from . import han_autonomy
        for city in state.cities.values():
            if han_autonomy.inhabited(state,city.id):
                reports = dict(split={},revenue={}) if assessment else {}
                if trace_production:
                    income, production = city_economy.climate_production(self, city.id, state, **reports)
                    winter_weather.report('agricultural_income', year=state.year, month=state.month, turn=state.turn,
                                          city=city.id, owner=city.owner, **production)
                else:
                    income = city_economy.monthly_income(self, city.id, state, **reports)
                if food_batch:
                    income = food.credit(self,state,city,income,food_batch)
                if city.owner=='neutral':
                    income['reserves']=0
                    regular_incomes[city.id]=income
                    city.gold=min(100_000_000,city.gold+income['gold'])
                    public_granary.credit_crop(self,state,city,income['grain'],seats)
                    continue
                if assessment:
                    income = taxation.post(self,state,city,assessment,income,reports['revenue'],
                                           reports['split'],income.pop('weavers',0))
                regular_incomes[city.id] = income
                city.gold += income['gold']
                if not assessment:
                    if public_granary.enabled(state):
                        public_granary.credit_crop(self, state, city, income['grain'], seats)
                    else:
                        city.grain += income['grain']
                domestic.add_reserves(self, state, city, income['reserves'], recruited=True)
        if assessment:
            taxation.close(state,assessment)
        if agriculture.FIELD in state.extension:
            agriculture.settle_service(self, state)
        if 'city_revenue' in state.extension:
            from . import city_revenue
            city_revenue.close(state,regular_incomes)
        grain_market.restock(self, state, regular_incomes)
        han_autonomy.settle(self,state)
        frontier_maintenance(self, state)
        existing = set(state.officers)
        self._spawn_eligible(state)
        for ident, officer in state.officers.items():
            if ident in existing and officer.alive:
                officer.health = min(officer.profile.health_max, officer.health + r['monthly_heal'])
        domestic.month_rollover(self, state, regular_incomes=regular_incomes)
        if new_climate:
            winter_agriculture.mark_income(state)
        if harvest:
            facilities.settle_harvest(self, state, harvest)
        city_economy.settle_turn_grain(self, state)
        monthly_losses = facilities.month_rollover(self,state)
        city_development.month_rollover(self,state)
        return monthly_losses

    def _complete_turn(self, state):
        """Commit one fixed ten-day turn and begin the next strategic phase."""
        from . import succession

        strategy.settle(self, state)
        if 'freight' in state.extension.get(agriculture.FIELD,{}):
            from . import cattle_freight
            cattle_freight.settle(self,state)
        state.completed_ai_turns.append(state.turn)
        self._process_march_supply(state,through_turn=state.turn+1)
        # Cargo due at the end of the ten days can feed the town at closing,
        # but cannot have supplied an army that left on day one.
        if 'food' in state.extension:
            from . import food_trade
            food_trade.advance(self,state)
        state.day += 10
        month_changed = state.day > 30
        monthly_losses = ()
        if month_changed:
            from . import dynamic_diplomacy
            dynamic_diplomacy.month_end(self, state)
            harvest = facilities.close_harvest(self, state)
            state.day = 1
            state.month += 1
            if state.month > 12:
                state.month = 1
                state.year += 1
            grain_rotation.age(self, state)
            monthly_losses = self._monthly_calendar(state, harvest)
        else:
            city_economy.settle_turn_grain(self, state)
        stage = state.extension.get('taxation',{}).get('stage',0)
        if stage>=3:
            from . import tax_service
            tax_service.close_turn(state,month_changed)
            if month_changed and stage==5:
                tax_service.events(self,state)
        state.turn += 1
        if 'altitude' in state.extension.get('travel',{}):
            from .plateau_march import recover
            recover(state)
        if road_disasters.POOL in state.extension:
            road_disasters.settle(self, state, monthly_losses)
        market_pricing.refresh(state)
        if winter_weather.stage(state)>=2:
            from . import staging_supply
            staging_supply.update_weather(self,state)
        battle_reinforcements.advance_returns(self, state)
        if month_changed:
            from . import dated_events, succession_depositions
            dated_events.process(self,state)
            succession.process_ruler_death(self, state)
            succession_depositions.process(self, state)
        if 'households' in state.extension:
            from . import households
            households.settle(self,state)
        if diplomacy.modern(state):
            from . import diplomacy_envoys
            diplomacy_envoys.settle(self, state, advance=True)
        # Annual deaths release their troops to the home city. Remove those
        # officers before a hungry column freezes its next departure manifest.
        self._prune_marches(state)
        node_wait.settle(self,state)
        self._resolve_supply_retreats(state)
        logistics.synchronize(self,state)
        if route_safety.can_review(state):
            route_safety.settle(self,state)
            route_safety.review_returns(self,state)
        logistics.resolve_supply_retreats(self,state)
        regional_market.maintain(state)
        for city in state.cities.values():
            city.action_used = False
        command_books.initialize(self, state)
        state.phase = 'city'
        if seismic_field.enabled(state):
            seismic_field.assist(self, state)
        domestic.synchronize(self,state)
        treasures.synchronize(self,state)
        facilities.synchronize(self,state)
        city_development.synchronize(self,state)
        equipment.synchronize(self,state)
        if logistics.due(state) or any(r['arrival_turn'] <= state.turn for r in state.extension['travel']['marches']):
            state.phase = 'arrivals'
        if state.player != observer.SEAT and (
                not any(c.owner == state.player for c in state.cities.values())
                or (not any(o.alive and o.faction_id == state.player for o in state.officers.values())
                    and succession.preferred_successor(self, state, state.player,
                        state.extension['leaders'].get(state.player), ()) is None)):
            state.phase = 'finished'
            self._note(state, '本方已无可用驻军，本次演练结束。')
        else:
            if state.extension.get(strategy.KEY, {}).get('industry', {}).get('contracts'):
                from . import supply_contracts
                supply_contracts.advance(self, state)
            if month_changed:
                self._note(state,'新月结算：各城按规模获得金钱、粮食与预备兵收入，武将恢复体力。')
            self._note(state,'各势力本旬行动完成，进入下一旬战略阶段；每旬固定10天。')

    def export_save(self, *, compact=False):
        with self.lock:
            if self.state is None:
                raise GameError('请先开始演练。')
            value = {'format': 'three-kingdoms-remake-save', 'version': 2,
                     'catalog_sha256': self.catalog.sha256, 'scenario': self.catalog.data['id'],
                     # The compact encoder consumes the entire state under lock.
                     # Only its small recovery header can retain live references.
                     'state': _wire_state(self.state) if compact else self.to_dict()}
            if compact:
                from . import compact_save
                value = compact_save.pack(value)
                value['state'] = deepcopy(value['state'])
                if len(canonical(value).encode()) + 100 > compact_save.MAX_FILE_BYTES:
                    raise GameError('存档超过容量上限。')
            return {**value, 'checksum': digest(value)}

    def _add_northern_seats(self, state):
        """Only for verified pre-2.21 campaigns. Never resettle existing ledgers."""
        ext = state.extension
        pools = ('civil_staff', 'domestic', 'logistics', 'treasury', 'facilities', 'city_development')
        markets = ext.get(grain_market.FIELD)
        development = ext['city_development']
        for key in _NORTH_SEATS:
            if (key in state.cities or any(key in ext[pool]['cities'] for pool in pools)
                    or markets is not None and key in markets):
                raise ValueError('Unexpected frontier record in predecessor')
            city = City(key, 'neutral', CityRoster(key, rules=self.catalog.rules), 0, 0, 0)
            state.cities[key] = city
            ext['civil_staff']['cities'][key] = civil_staff._ledger(state, city)
            ext['domestic']['cities'][key] = domestic._new_city(state, city)
            ext['logistics']['cities'][key] = logistics._new_city(city)
            ext['treasury']['cities'][key] = dict(owner=city.owner, treasure=0, governor=None, governor_mode='auto')
            ext['facilities']['cities'][key] = dict(owner=city.owner, **facilities.opening_view(self.catalog.data, key))
            development['cities'][key] = city_development._new_city(self, state, city, development['schema'])
            if markets is not None:
                markets[key] = grain_market._restock(0, grain_market.supply(1, 0), grain_market._month(state))
                if market_pricing.POOL in ext:
                    # Prices already quoted this turn must not be recalculated on load.
                    snapshots = market_pricing.pool(state)['snapshots']
                    if key in snapshots:
                        raise ValueError('Unexpected frontier price in predecessor')
                    snapshots[key] = [markets[key]['stock'], markets[key]['monthly_supply']]

    def _restore_profile(self, state, ident, saved, upgrades):
        """Accept only a current profile or an exact predecessor with its own study."""
        if not is_generated_ref(ident):
            base = self.catalog.profiles[ident]
            if base.reviewed and 'review_547' not in saved['basis']:
                raw = self.catalog.by_id[ident]['profile']
                prior = OfficerProfile.from_catalog(raw)
                learned = facilities.learned_profile(state, ident, prior)
                if saved != asdict(learned):
                    # Some reviewed officers also predate the removal of the
                    # 99-point cap. Accept only that exact signed profile.
                    prior = OfficerProfile(**raw)
                    learned = facilities.learned_profile(state, ident, prior)
                    if saved != asdict(learned):
                        raise ValueError('officer identity/profile')
                # Validate against the old base before clipping earned points.
                study = state.extension.get('facilities', {}).get('study', {})
                key = str(ident)
                if key in study:
                    cap = facilities.RULES['study_cap']
                    if prior.intellect >= 80 or type(study[key]) is not int or not 1 <= study[key] <= cap-prior.intellect:
                        raise ValueError('prior study')
                    study[key] = min(study[key], cap-base.intellect)
                upgrades[ident] = self.person_profile(state, ident)
                return learned
        expected = self.person_profile(state, ident)
        if saved == asdict(expected):
            return expected
        if is_generated_ref(ident) or self.catalog.profiles[ident].reviewed:
            raise ValueError('officer identity/profile')
        # v1's 99-point cap predates the independent ability review.
        prior = facilities.learned_profile(state, ident, OfficerProfile(**self.catalog.by_id[ident]['profile']))
        if saved != asdict(prior):
            raise ValueError('officer identity/profile')
        upgrades[ident] = expected
        return prior

    def load_save(self, payload, revision):
        with self.lock:
            if type(revision) is not int or revision != self.revision:
                raise GameError('进度已更新，请重新读取。', 409)
            content = verified_save_content(payload)
            if content['scenario'] != self.catalog.data['id']:
                raise GameError(INVALID_SAVE_MESSAGE)
            if content['catalog_sha256'] != self.catalog.sha256 and (self.catalog.data.get('full_world')
                    or content['catalog_sha256'] not in self.catalog.previous_catalog_hashes):
                raise GameError('此存档与当前剧本版本不兼容。请使用创建存档时的游戏版本。')
            try:
                raw = content['state'] if payload['version'] == 3 else deepcopy(content['state'])
                # The current catalog's existing campaigns acquire the three
                # new presentation/AI preferences without replaying past events.
                extension = raw['extension']
                node_wait.normalize(extension)
                legacy = content['version'] == 1
                extension.setdefault('difficulty', 'normal')
                extension.setdefault('ai_strategy', {})
                extension.setdefault('events', empty_events())
                raw['rng'] = SeedRng(**raw['rng'])
                officers = {}
                upgrades = {}
                profile_state = SimpleNamespace(extension=extension, year=raw['year'])
                for key, row in raw['officers'].items():
                    ident = deserialize_officer_ref(key, self.catalog.rules)
                    person_id = ident if is_generated_ref(ident) else self.catalog.by_id[ident]['person_id']
                    if row['runtime_id'] != ident or row['person_id'] != person_id:
                        raise ValueError('officer identity/profile')
                    row['profile'] = self._restore_profile(profile_state, ident, row['profile'], upgrades)
                    officers[ident] = RuntimeOfficer(**row)
                raw['officers'] = officers
                cities = {}
                current_rules = asdict(self.catalog.rules)
                previous_rules = dict(current_rules, city_officer_capacity=99) if current_rules['city_officer_capacity']==100 else current_rules
                for key, row in raw['cities'].items():
                    roster = row['roster']
                    if row['id'] != key or roster['city_id'] != key or roster['rules'] not in (current_rules, previous_rules):
                        raise ValueError('city identity/rules')
                    row['roster'] = CityRoster(key, roster['officer_ids'], self.catalog.rules)
                    cities[key] = City(**row)
                raw['cities'] = cities
                candidate = CampaignState(**raw)
                if (content['catalog_sha256'] != self.catalog.sha256 and 'shangjun' in self.catalog.map_cities
                        and self.catalog._prior_seat_upgrades[content['catalog_sha256']]):
                    with grain_units.using(candidate):
                        self._add_northern_seats(candidate)
                from .succession import migrate_appearance_receipts
                migrate_appearance_receipts(self.catalog, candidate)
                runan_campaign.migrate_calendar(self.catalog, candidate)
                women_debut.migrate_calendar(self.catalog, candidate)
                if legacy:
                    command_books.initialize(self, candidate, legacy=True)
                # Existing current-catalog battles had presentation-only flags.
                # Assign their first real cells once, preserving troops and RNG.
                if candidate.battle and 'tactical' not in candidate.battle['extended']:
                    if {'deployment','conditions','placement','auto_deployment'} & set(candidate.battle['extended']):
                        raise ValueError('Modern battle is missing its saved positions')
                    tactical=battle_grid.initialize(self, candidate, candidate.battle)
                    # The former counter-based UI always saved on the player's
                    # decision. Do not strand an old defender behind an enemy
                    # turn that no command has been scheduled to execute.
                    own,_=self._player_sides(candidate)
                    tactical['side']=own
                    if own=='defenders':tactical['passed']['attackers']=True
                legacy_appointments = domestic.migrate_appointments(candidate)
                reappointed = treasures.migrate_treasury(self, candidate, legacy=legacy_appointments)
                if upgrades:
                    if not reappointed:
                        treasures.validate(self, candidate)
                    if candidate.battle:
                        for side in ('attackers', 'defenders'):
                            for unit in candidate.battle[side]:
                                ident = unit['id']
                                if ident in upgrades:
                                    if unit['martial'] != candidate.officers[ident].profile.martial_strength:
                                        raise ValueError('prior battle martial')
                                    unit['martial'] = upgrades[ident].martial_strength
                    for ident, profile in upgrades.items():
                        candidate.officers[ident].profile = profile
                    treasures.synchronize(self, candidate)
                civil_staff.migrate_profiles(self, candidate)
                mining.migrate_sites(candidate)
                from .restore_routes import validating_load
                if candidate.battle:
                    from . import battle_experience
                    battle_experience.validate_load(candidate.battle)
                with validating_load(self.catalog.data, candidate):
                    if legacy_appointments and not reappointed:
                        treasures.migrate_auto_governors(self, candidate)
                    self.validate(candidate)
                    road_disasters.validate_loaded(self, candidate)
                    if women_debut.FIELD not in candidate.extension:
                        with grain_units.using(candidate):
                            women_debut.upgrade(self, candidate)
                        self.validate(candidate)
                    if legacy_appointments or upgrades:
                        domestic.synchronize(self, candidate)
                        domestic.validate(self, candidate)
                from .battle_experience_v1 import validate_reports
                validate_reports(candidate.extension['events'])
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
                raise GameError(INVALID_SAVE_MESSAGE) from exc
            self.state = candidate
            self.revision += 1
            if self.record_journal:
                self.journal.append({'kind': 'load', 'revision': self.revision, 'after_sha256': digest(self.to_dict()), 'rng_draws': candidate.rng.draws})
            return self.view()

    def validate(self, state):
        with grain_units.using(state):
            self._validate_state(state)

    def _validate_state(self, state):
        if 'campaign_id' in state.extension and not _valid_campaign_id(state.extension['campaign_id']):
            raise ValueError('campaign identity')
        get_settings(state)
        economy_rules.validate(state)
        logistics_rules.validate(state)
        winter_weather.validate(self, state)
        road_disasters.validate(self, state)
        public_granary.validate(self, state)
        if winter_climate.FORECAST_FIELD in state.extension:
            forecast = state.extension[winter_climate.FORECAST_FIELD]
            if (type(forecast) is not int or forecast != winter_climate.FORECAST_VERSION
                    or not winter_climate.enabled(state)):
                raise ValueError('Winter forecast version')
        transport_emergency.validate_version(state)
        route_safety.validate(state)
        army_ration_budget.validate(state)
        node_refill.validate(state)
        node_wait.validate(state)
        monsoon_cargo.validate(state)
        if battle_survey.RULE in state.extension and (not battle_survey.enabled(state)
                or type(state.extension[battle_survey.RULE]) is not int):
            raise ValueError('Invalid battle rules')
        field_ambush.validate_version(state)
        monsoon_followup.validate(state)
        grain_timing.validate(state)
        personnel_reservation.validate(state)
        grain_market.validate(state)
        market_pricing.validate(state)
        command_books.validate(self, state)
        diplomacy.validate(self, state)
        civil_staff.validate(self, state)
        payroll.validate(self, state)
        battle_reinforcements.validate_returns(self, state)
        domestic.validate(self,state)
        transport_capacity.validate(state)
        transshipment.validate(self,state)
        transport_coordination.validate(state)
        transport_infrastructure.validate(self,state)
        logistics.validate(self,state)
        regional_market.validate(self,state)
        strategic_granary.validate(state)
        treasures.validate(self,state)
        facilities.validate(self,state)
        equipment.validate(self,state)
        city_development.validate(self,state)
        validate_events(self, state)
        self._validate_expansion(state)
        if ((state.player != observer.SEAT and state.player not in self.catalog.factions)
                or state.phase not in {'city', 'battle', 'result', 'ai', 'finished', 'arrivals'}):
            raise ValueError('campaign phase/player')
        if state.player == observer.SEAT and (state.phase not in {'city', 'finished'} or state.battle is not None):
            raise ValueError('observer phase')
        integer(state.year, 1, 400, 'year')
        integer(state.month, 1, 12, 'month')
        integer(state.day, 1, 21, 'day')
        if state.day not in (1, 11, 21):
            raise ValueError('calendar ten-day period')
        integer(state.turn, 1, 1000000, 'turn')
        integer(state.seed, 1, 0xffffffff, 'seed')
        integer(state.rng.state, 1, 0xffffffff, 'rng state')
        integer(state.rng.draws, 0, 100000000, 'rng draws')
        elapsed = (state.year - self.catalog.data['start_year']) * 12 + state.month - self.catalog.data['start_month']
        if state.calendar_cursor != state.year or elapsed * 3 + (state.day - 1) // 10 != state.turn - 1 or set(state.cities) != set(self.catalog.active_city_ids(state.year,state.month)):
            raise ValueError('calendar/city domain')
        if any(type(v) is not int or not 0 <= v <= 100000000 for v in state.soldiers.values()) or set(state.soldiers) != {'initial', 'recruited', 'lost'}:
            raise ValueError('soldier ledger')
        seen = set()
        for key, city in state.cities.items():
            city.roster.validate()
            if self._city_occupancy(state, city) > self.catalog.rules.city_officer_capacity:
                raise ValueError('Combined officer and civil staff capacity exceeded')
            if city.id != key or city.roster.city_id != key or city.roster.rules != self.catalog.rules or city.owner not in {*self.catalog.factions, 'neutral'} or type(city.action_used) is not bool:
                raise ValueError('city ownership/configuration')
            for value in (city.gold, city.grain, city.reserves):
                integer(value, 0, 100000000, 'city resource')
            if seen.intersection(city.roster.officer_ids):
                raise ValueError('duplicate global roster ownership')
            for ident in city.roster.officer_ids:
                officer = state.officers[ident]
                if not officer.alive or officer.faction_id != city.owner:
                    raise ValueError('city/officer faction mismatch')
            seen.update(city.roster.officer_ids)
        people = set()
        for ident, officer in state.officers.items():
            self.catalog.rules.officer_id(ident)
            if ident != officer.runtime_id or officer.person_id != self.person_definition(state, ident).person_id or officer.person_id in people or officer.profile != self.person_profile(state, ident) or officer.profile.missing:
                raise ValueError('officer identity/profile')
            people.add(officer.person_id)
            for value, low, high in ((officer.health, 0, officer.profile.health_max), (officer.loyalty, 0, 100),
                                     (officer.troops, 0, OFFICER_TROOP_CAP), (officer.weapon_id, 0, len(equipment.WEAPONS)-1), (officer.armor_id, 0, len(equipment.ARMORS)-1),
                                     (officer.experience, 0, 49999), (officer.tier, 0, 7)):
                integer(value, low, high, 'officer state')
            if officer.tier != experience_tier(officer.experience) or type(officer.alive) is not bool:
                raise ValueError('experience/alive')
            if officer.faction_id is not None and officer.faction_id not in {*self.catalog.factions, 'neutral'}:
                raise ValueError('unknown faction')
            if (officer.faction_id is not None
                    and self._runtime_year_state(state, self.person_definition(state, ident))
                    not in {YearState.AVAILABLE, YearState.DEATH_YEAR_REVIEW}):
                raise ValueError('officer annual membership')
            if ident not in seen and (officer.faction_id is not None or officer.troops != 0):
                raise ValueError('unassigned officer ownership/troops')
        current_soldiers = (sum(c.reserves for c in state.cities.values())
            +sum(o.troops for o in state.officers.values())+logistics.in_transit_reserves(state)
            +southern_mission.in_transit_troops(state)
            +sum(p['guard'] for p in state.extension.get('strategy_council',{}).get('road_posts',{}).values())
            +sum(f.get('crew',0) for f in state.extension.get('strategy_council',{}).get('fleets',{}).values()))
        if current_soldiers + state.soldiers['lost'] != state.soldiers['initial'] + state.soldiers['recruited']:
            raise ValueError('soldier conservation')
        for values in (state.settled_battles, state.completed_ai_turns, state.year_events):
            if not isinstance(values, list) or len(values) != len(set(values)) or len(values) > 10000:
                raise ValueError('duplicate event/settlement cursor')
        integer(state.battle_counter, 0, 1000000, 'battle counter')
        if state.completed_ai_turns != list(range(1, state.turn)):
            raise ValueError('AI committed turn cursor')
        expected_events = set()
        for p in self.catalog.definitions.values():
            for kind, year in (('birth', p.birth_year), ('service_eligible', p.service_year)):
                if year is not None and self.catalog.data['start_year'] < year <= state.calendar_cursor:
                    expected_events.add(f'{kind}:{p.person_id}:{year}')
        if state.extension.get('lifespan') != 'none':
            for ident, officer in state.officers.items():
                p = self.person_definition(state, ident)
                if p.death_year is not None and self.catalog.data['start_year'] < p.death_year + 1 <= state.calendar_cursor:
                    expected_events.add(f'remove_after_death_year:{p.person_id}:{p.death_year + 1}')
                    if officer.alive:
                        raise ValueError('historically retired officer revived')
        if set(state.year_events) != expected_events:
            raise ValueError('committed annual event cursor')
        if not isinstance(state.log, list) or len(state.log) > 200 or any(not isinstance(t, str) or len(t) > 500 for t in state.log):
            raise ValueError('log bounds')
        battle = state.battle
        if (state.phase in {'battle', 'result'}) != (battle is not None):
            raise ValueError('battle phase/occupancy')
        receipt_count = state.battle_counter - (1 if battle is not None else 0)
        if state.settled_battles != [f'battle-{i}' for i in range(1, receipt_count + 1)]:
            raise ValueError('settlement receipt sequence')
        if battle:
            base_fields = {'id', 'source', 'target', 'attacker', 'defender', 'attackers', 'defenders', 'used', 'round', 'outcome', 'supply_cost', 'log'}
            if set(battle) != base_fields | {'extended'}:
                raise ValueError('battle fields')
            if battle['id'] != f'battle-{state.battle_counter}' or battle['outcome'] not in {None, 'victory', 'defeat', 'retreat'}:
                raise ValueError('battle identity/outcome')
            integer(battle['round'], 1, 100000, 'battle round')
            integer(battle['supply_cost'], 0, 10000, 'supply cost')
            if not isinstance(battle['log'], list) or len(battle['log']) > 80 or any(not isinstance(t, str) or len(t) > 500 for t in battle['log']):
                raise ValueError('battle log')
            connected = battle['target'] in self._neighbors(battle['source'], state)
            # An arrived column has already paid and traversed the leg. A new
            # closure prevents departure, not the validation of that battle.
            # Retain direction, calendar, discoveries and ice restrictions.
            if not connected and road_disasters.blocked(state) and 'supply' in battle['extended']:
                from . import route_hazards
                a, b = battle['source'], battle['target']
                connected = any({leg['from'], leg['to']} == {a, b}
                                and route_hazards._python_route_allowed(self.catalog.data, leg, a, b)
                                for leg in self._known_routes(state, include_interrupted=True))
            if not connected and battle['extended'].get('runan_columns'):
                connected = all(battle['target'] in self._neighbors(origin, state)
                                for origin in battle['extended']['runan_columns'].values())
            if battle['source'] == battle['target'] or not connected or battle['id'] in state.settled_battles:
                raise ValueError('battle location/receipt')
            if battle['attacker'] not in self.catalog.factions or state.cities[battle['source']].owner != battle['attacker'] or state.cities[battle['target']].owner != battle['defender']:
                raise ValueError('battle faction')
            if (state.phase == 'result') != (battle['outcome'] in {'victory', 'defeat', 'retreat'}):
                raise ValueError('battle outcome')
            all_ids = []
            for key, city_key in (('attackers', 'source'), ('defenders', 'target')):
                units = battle[key]
                if len(units) > 4*self.catalog.rules.battle_officers_per_side:
                    raise ValueError('battle side capacity')
                for unit in units:
                    if set(unit) != {'id', 'troops', 'start', 'martial'}:
                        raise ValueError('battle unit fields')
                    self.catalog.rules.officer_id(unit['id'])
                    integer(unit['start'], 1, OFFICER_TROOP_CAP, 'starting battle troops')
                    officer = state.officers[unit['id']]
                    from .battle_allegiance import home_for
                    home=home_for(battle,unit,key)
                    if unit['id'] not in state.cities[home].roster.officer_ids or unit['start'] != officer.troops or unit['martial'] != officer.profile.martial_strength:
                        raise ValueError('deployed/reserved membership')
                    integer(unit['troops'], 0, unit['start'], 'battle troops')
                    all_ids.append(unit['id'])
            if len(all_ids) != len(set(all_ids)) or len(battle['used']) != len(set(battle['used'])) or not set(battle['used']) <= {u['id'] for u in battle[self._player_sides(state)[0]]}:
                raise ValueError('battle duplicate/turn ownership')
            reinforcements = len(battle_reinforcements.joined(battle))
            if len(all_ids) - reinforcements > 2*self.catalog.rules.battle_officers_per_side:
                raise ValueError('battle total deployment capacity')
            attacking = any(u['troops'] > 0 for u in battle['attackers'])
            defending = any(u['troops'] > 0 for u in battle['defenders'])
            if state.phase == 'battle' and not (attacking and defending):
                raise ValueError('battle without active sides')
            withdrew = battle['extended']['withdrawn'] == 'defenders'
            occupation=battle['extended'].get('occupation')
            occupied=False
            if occupation is not None:
                camp=battle_grid._field(battle)['camp']
                if (not isinstance(occupation,dict) or set(occupation)!={'actor','side','x','y'}
                        or occupation['side']!='attackers' or (occupation['x'],occupation['y'])!=camp
                        or occupation['actor'] not in {u['id'] for u in battle['attackers'] if u['troops']>0}
                        or battle['extended']['tactical']['positions'][str(occupation['actor'])]!=dict(x=camp[0],y=camp[1])
                        or battle['outcome']!='victory'):
                    raise ValueError('invalid enemy castle occupation')
                occupied=True
            if battle['outcome'] == 'victory' and ((defending and not withdrew and not occupied) or not attacking):
                raise ValueError('victory before defenders rout')
            if battle['outcome'] == 'defeat' and (attacking or not defending):
                raise ValueError('defeat before attackers rout')
