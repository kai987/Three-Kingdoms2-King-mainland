"""Small controlled current-rule fixtures, never playable historical chapters."""
from copy import deepcopy
from functools import lru_cache
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from remake.campaign import Campaign, Catalog
from remake import officer_relations, city_development, battle_supply, battle_grid, civil_staff, grain_units, capital_openings, city_economy
from remake.officers import OfficerProfile, appearance_values
from remake.session import CampaignSession

ROOT = Path(__file__).resolve().parents[1]


class CompiledRoadSession(CampaignSession):
    """Replay historical pre-survey itineraries with their compiled distances."""
    def surveyed_catalog(self, base):
        return base


def deferred_posts(catalog):
    """Apply the age rule to authored posts without consulting live service rosters."""
    from remake.households import WOMEN
    data = catalog.data
    return {r['person_id']: data['initial_owners'][r['city']] for r in data['initial_officers']
            if r['person_id'] in WOMEN and catalog.definitions[r['person_id']].birth_year is not None
            and data['start_year'] - catalog.definitions[r['person_id']].birth_year < 15}


def compiled_abilities(catalog):
    """Pin serialized input profiles for frozen pre-5.46 save digests."""
    changed = set()
    for ident, person in catalog.by_id.items():
        original = OfficerProfile(**person['profile'])
        if original != catalog.profiles[ident]:
            changed.add(person['name'])
            catalog.profiles[ident] = original
    if not changed <= {'诸葛亮', '吕布'}:
        raise AssertionError(f'Unexpected historical ability corrections: {changed}')
    return changed


@contextmanager
def record_garrison_charges(*, include_payroll=False):
    """Include actual new city bills in pre-existing conservation assertions."""
    from collections import Counter
    paid = Counter()
    settle = city_economy.settle_turn_grain
    def receipt(game, state):
        before = {key: city.grain for key, city in state.cities.items()}
        settle(game, state)
        paid.update({key: stock - state.cities[key].grain for key, stock in before.items()})
    with patch.object(city_economy, 'settle_turn_grain', side_effect=receipt):
        if not include_payroll:
            yield paid
            return
        from remake import payroll
        pay_city = payroll.pay_city
        def payroll_receipt(state, city, previous, shortfalls):
            result = pay_city(state, city, previous, shortfalls)
            paid[city.id] += sum(row['grain_paid'] for row in result.values())
            return result
        with patch.object(payroll, 'pay_city', side_effect=payroll_receipt):
            yield paid


@contextmanager
def legacy_grain_campaign():
    """Exercise pre-denomination saves with their original provision receipts.

    New-campaign scale, production and tactical/march charges have separate
    current-unit acceptance tests in test_remake_grain_economy.
    """
    current = Campaign._new

    def retained(game, *args, **kwargs):
        with grain_units.using({}):
            state = current(game, *args, **kwargs)
        state.extension.pop(grain_units.FIELD)
        return state

    with patch.object(grain_units, 'CURRENT', 1), grain_units.using({}), \
            patch.object(Campaign, '_new', retained):
        yield


@contextmanager
def archived_staff_opening():
    """Create v1 staff only in fixtures whose full save hashes predate regional portraits."""
    empty, candidate = civil_staff.empty, civil_staff.new_candidate

    def initial(*args, **kwargs):
        return dict(empty(*args, **kwargs), schema=civil_staff.SCHEMA)

    def original(*args, **kwargs):
        person = candidate(*args, **kwargs)
        if person is not None:
            if person.pop('life_version') != 2:
                raise AssertionError('Unexpected generated clerk lifetime schema')
            person['profile'].pop('leadership', None)
        return person

    # Archived city offers expired locally. They did not enter faction shelves.
    with (patch.object(civil_staff, 'empty', initial), patch.object(civil_staff, 'new_candidate', original),
          patch.object(civil_staff.clerk_pool, 'file', lambda pool, owner, site, person: None),
          patch.object(civil_staff.clerk_pool, 'LIMIT', 115)):
        yield


@contextmanager
def pre_civil_staff_profile():
    """Retain the generated-person inputs of the immutable march corpus."""
    generate = civil_staff._immutable_record

    def retained(game, state, number, *, legacy=False):
        return generate(game, state, number, legacy=True)

    with archived_staff_opening(), patch.object(civil_staff, '_immutable_record', side_effect=retained):
        yield


@contextmanager
def pre_city_development_opening():
    """Construct the declared old input schema for immutable historical oracles.

    Only new opening construction and automatic addition of this new extension
    are isolated. Complete runtime state/save hashes, validators, march rules,
    stocks and RNG remain unmodified. Current gameplay tests never enter here.
    """
    current = Campaign._new

    def retained(game, *args, **kwargs):
        with grain_units.using({}):
            state = current(game, *args, **kwargs)
        stocks = {key: (city.gold, city.grain, city.reserves) for key, city in state.cities.items()}
        rng = deepcopy(state.rng)
        if state.extension.get('city_development') != city_development.empty(game, state):
            raise AssertionError('Historical fixture may omit only pristine opening development')
        state.extension.pop('city_development')
        state.extension.pop(grain_units.FIELD)
        if (stocks != {key: (city.gold, city.grain, city.reserves) for key, city in state.cities.items()}
                or state.rng != rng):
            raise AssertionError('Historical opening isolation changed city stocks or RNG')
        return state

    def unchanged(game, state):
        if 'city_development' in state.extension:
            raise AssertionError('Historical march/duel fixture unexpectedly developed a city')

    with patch.object(grain_units, 'CURRENT', 1), grain_units.using({}), \
            patch.object(Campaign, '_new', retained), patch.object(city_development, 'synchronize', unchanged), \
            patch.object(capital_openings, 'opening', return_value={}), \
            patch.object(city_economy, 'settle_turn_grain', return_value=None):
        yield


@contextmanager
def pre_battle_provisions():
    """Only the frozen old duel artifact predates carried battle provisions.

    Its real original stock inputs and complete effect/RNG receipts stay pinned;
    no current battle test or runtime path uses this context. Completing a macro
    battle day is outside this one-exchange corpus and fails explicitly.
    """
    def no_bags(state, battle, **kwargs):
        if 'supply' in battle['extended']:
            raise AssertionError('Historical single-exchange duel already has provisions')
        return None

    def no_day(*args, **kwargs):
        raise AssertionError('Historical single-exchange duel must not advance a battle day')

    with patch.object(battle_supply, 'initialize', no_bags), \
            patch.object(battle_supply, 'ensure', no_bags), \
            patch.object(battle_supply, 'end_day', no_day):
        yield


@contextmanager
def pre_directional_deployment():
    """Build only the old duel corpus with its declared pre-direction inputs.

    Do not erase a new receipt from the acceptance projection or rewrite the
    immutable complete state/save hashes. Current battles never enter here.
    """
    current=battle_grid.initialize

    def retained(game,state,battle,**options):
        options['directional']=False
        row=current(game,state,battle,**options)
        if 'deployment' in battle['extended']:
            raise AssertionError('Historical duel corpus unexpectedly has arrival deployment')
        return row

    with patch.object(battle_grid,'initialize',retained):
        yield


@contextmanager
def pre_relationship_opening():
    """Retain historical golden inputs; all later allegiance rules stay active.

    Only first-appearance loyalty differs from the current opening helper. The
    complete frozen state/save hashes remain the acceptance oracle, rather than
    removing loyalty fields from their outputs or refreshing old evidence.
    """
    current = officer_relations.opening_values
    changes = []

    def retained(catalog, ident, **options):
        baseline = appearance_values(catalog.profiles[ident],
            catalog.by_id[ident].get('initialization'), **options)
        actual = current(catalog, ident, **options)
        differences = {key for key in baseline.keys() | actual.keys()
                       if baseline.get(key) != actual.get(key)}
        if differences - {'loyalty'}:
            raise AssertionError('Historical relationship fixture changed more than initial loyalty')
        if differences:
            if not baseline['loyalty'] < actual['loyalty'] <= 99:
                raise AssertionError('Historical fixture may remove only a positive ordinary-officer floor')
            changes.append(dict(person_id=catalog.by_id[ident]['person_id'],
                                previous=baseline['loyalty'], current=actual['loyalty']))
        return baseline

    with patch.object(officer_relations, 'opening_values', side_effect=retained):
        yield changes


@lru_cache(maxsize=1)
def _controlled_input(source):
    # Cache only immutable fixture bytes. A changed source invalidates the
    # entry, and every test still runs the actual loader on a fresh file.
    data = json.loads(source)
    # Keep the actual current identities, profiles, geography and travel/hazard
    # schema. Four controlled cities isolate transactions and battle receipts.
    active = ['nanyang', 'xiangyang', 'nanjun', 'jiangxia']
    data.update(id='controlled-current-rules', start_month=11,
                title='受控規則測試', active_cities=active, city_foundings={},
                initial_owners=dict(zip(active, ['wei', 'shu', 'neutral', 'wu'])))
    data['rules']['ai_max_attacks_per_turn'] = 0
    # These small legacy fixtures isolate battle/calendar rules. Seasonal
    # disasters and autonomous town visits have their own real-campaign tests.
    data['facility_rules']['disasters_enabled'] = False
    data['facility_ai_default'] = False
    # Keep the established isolated battle/march oracles independent of the
    # weighted equipment exchanges. Real catalogs and the equipment suite use
    # actual source/signature loadouts with weighted combat enabled.
    data['equipment_rules']['combat_enabled'] = False
    data['equipment_initial'] = {person['person_id']:dict(weapon_id=0,armor_id=0,
        basis='controlled_transaction_starter') for person in data['people']}
    data['factions'] = [dict(id=key, name=key, captain=name, city=city, color='#ff0000')
        for key, name, city in [('wei', '夏侯惇', 'nanyang'), ('shu', '刘备', 'xiangyang'), ('wu', '甘宁', 'jiangxia')]]
    rows = [('san14-candidate-0124', 'nanyang', 480, True),
            ('san14-candidate-0952', 'xiangyang', 180, True),
            ('san14-candidate-0147', 'xiangyang', 180, False),
            ('san14-candidate-0005', 'xiangyang', 80, False),
            ('san14-candidate-0440', 'xiangyang', 120, False),
            ('san14-candidate-0179', 'jiangxia', 560, True),
            ('san14-candidate-0001', 'nanjun', 120, False)]
    data['initial_officers'] = [dict(person_id=p, city=c, troops=t, ruler=r) for p, c, t, r in rows]
    people = {p['person_id']: p for p in data['people']}
    data['faction_rulers'] = {side: people[pid]['runtime_id'] for side, pid in [
        ('wei', rows[0][0]), ('shu', rows[1][0]), ('wu', rows[5][0]) ]}
    data['initial_free_officers'] = []
    data['appearance_locations'] = {p: c for p, c, _, _ in rows}
    data['appearance_windows'] = {p: [] for p in people}
    data['era_assignments'] = {}
    data['historical_successions'] = {}
    data['initial_resources'] = dict(gold=1200, grain=3800, reserves=1200)
    data['initial_city_resources'] = {c: deepcopy(data['initial_resources']) for c in active}
    data['city_income'] = {c: dict(gold=35, grain=90, reserves=0) for c in active}
    pairs = [('nanyang', 'xiangyang'), ('xiangyang', 'nanjun'), ('nanjun', 'jiangxia')]
    data['links'] = [list(pair) for pair in pairs]
    data['travel_routes'] = [dict(id=f'controlled:{a}:{b}', **{'from': a, 'to': b},
        mode='land', terrain='plain', distance_km=30, land_km=30, sea_km=0, days=1)
        for a, b in pairs]
    data['exploration_routes'] = []
    return (json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')


def controlled_catalog():
    source = (ROOT / 'game/data/campaigns/217-07.json').read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'controlled.json'
        path.write_bytes(_controlled_input(source))
        return Catalog(path)


def confirm_default_placement(game):
    """Explicitly accept each real default for tests of post-placement rules.

    This never removes the phase, edits its counter or bypasses the public
    command. Tests of placement itself must not call this convenience helper.
    """
    from remake import battle_placement
    while game.state.battle and battle_placement.pending(game.state.battle):
        row=game.view()['catalog']['battle_tactical']['placement']
        point=game.state.battle['extended']['tactical']['positions'][str(row['actor'])]
        game.command('battle_place',dict(battle_id=game.state.battle['id'],actor=row['actor'],**point),game.revision)


def reach_battle(game):
    """Advance the real calendar and arrival handler for a queued test army."""
    marches = game.state.extension['travel']['marches']
    arrival = max(row['arrival_turn'] for row in marches)
    while game.state.turn < arrival:
        game._complete_turn(game.state)
        game._spawn_eligible(game.state)
        game._reconcile_factions(game.state)
    game.state.phase = 'arrivals'
    game.command('arrivals', {}, game.revision)
    assert game.state.phase == 'battle'
    confirm_default_placement(game)
    return game.state.battle['id']


def advance_month(game):
    """Exercise all three real ten-day services for one calendar month."""
    month = game.state.year, game.state.month
    while (game.state.year, game.state.month) == month:
        game._complete_turn(game.state)


def stage_battle_troops(battle, unit, troops):
    """Stage prior unattributed losses without forgetting them in the XP journal."""
    from remake.battle_experience_v1 import record
    lost = unit['troops'] - troops
    unit['troops'] = troops
    if lost:
        record(battle, 'loss', target=unit['id'], amount=lost, cause='fixture')


def arrange_contact(game, battle=None, actor=None, target=None):
    """Stage a legal native-grid contact for isolated effect/receipt fixtures.

    This is explicit test setup, not a playable movement shortcut. Real march
    and battle-flow tests must issue battle_move/battle_wait. Positions remain
    authoritative and all tactical rules stay enabled; no RNG/resources change.
    """
    from remake import battle_grid
    battle = battle or game.state.battle
    actor = battle['attackers'][0] if actor is None else actor
    target = battle['defenders'][0] if target is None else target
    actor = actor['id'] if isinstance(actor, dict) else actor
    target = target['id'] if isinstance(target, dict) else target
    field = battle_grid._field(battle)
    pairs = [((x, y), (nx, ny)) for y in range(battle_grid.ROWS)
             for x in range(battle_grid.COLUMNS) if field['classes'][y][x] == 2
             for nx, ny in ((x+1, y), (x, y+1))
             if 0 <= nx < battle_grid.COLUMNS and 0 <= ny < battle_grid.ROWS
             and field['classes'][ny][nx] == 2]
    if not pairs:
        raise AssertionError('Native field has no plain contact pair for this fixture')
    first, second = pairs[0]
    positions = battle['extended']['tactical']['positions']
    positions[str(actor)] = dict(x=first[0], y=first[1])
    positions[str(target)] = dict(x=second[0], y=second[1])
    occupied = {first, second}
    for side in battle_grid.SIDES:
        for unit in battle[side]:
            if unit['id'] in (actor, target):
                continue
            key = str(unit['id'])
            point = positions[key]
            original = (point['x'], point['y'])
            if original in occupied:
                candidates = [(x, y) for y in range(battle_grid.ROWS)
                    for x in range(battle_grid.COLUMNS) if (x, y) not in occupied]
                original = min(candidates, key=lambda p: (abs(p[0]-point['x'])+abs(p[1]-point['y']), p[1], p[0]))
                positions[key] = dict(x=original[0], y=original[1])
            occupied.add(original)
    return actor, target


def arrange_tactic(game, tactic, actor=None, target=None):
    """Explicit legal native cells for one isolated, already-unlocked effect.

    Selects actual terrain cells and neighboring enemy units; it never edits
    the field, removes tactical state or bypasses command validation.
    """
    from remake import battle_grid
    battle = game.state.battle
    actor = battle['attackers'][0] if actor is None else actor
    target = battle['defenders'][0] if target is None else target
    own, actor = battle_grid._unit(battle, actor)
    foe, target = battle_grid._unit(battle, target)
    field = battle_grid._field(battle)
    ac = 4 if tactic == 9 else 5 if tactic == 13 else 0 if tactic == 11 else 2
    tc = 0 if tactic in (1, 2, 3, 7) else 3 if tactic in (4, 10, 12) else 5 if tactic == 6 else 2
    others = [u for u in battle[foe] if u['id'] != target['id']]
    neighbor_class = 3 if tactic in (10, 12) else None
    layout = None
    for y in range(battle_grid.ROWS):
        for x in range(battle_grid.COLUMNS):
            if field['classes'][y][x] != tc:
                continue
            neighbors = [(nx, ny) for nx, ny in ((x-1, y), (x+1, y), (x, y-1), (x, y+1))
                if 0 <= nx < battle_grid.COLUMNS and 0 <= ny < battle_grid.ROWS]
            for source in neighbors:
                if field['classes'][source[1]][source[0]] != ac:
                    continue
                free = [p for p in neighbors if p != source and (neighbor_class is None
                    or field['classes'][p[1]][p[0]] == neighbor_class)
                    and (tactic != 14 or field['classes'][p[1]][p[0]] != 5)]
                if len(free) >= len(others):
                    layout = source, (x, y), free
                    break
            if layout:
                break
        if layout:
            break
    if layout is None:
        raise AssertionError(f'No native legal layout for tactic{tactic} on {battle["target"]}')
    source, center, extra = layout
    positions = battle['extended']['tactical']['positions']
    occupied = set()
    for unit, point in [(actor, source), (target, center), *zip(others, extra)]:
        positions[str(unit['id'])] = dict(x=point[0], y=point[1])
        occupied.add(point)
    assigned = {actor['id'], target['id'], *(u['id'] for u in others)}
    for side in battle_grid.SIDES:
        for unit in battle[side]:
            if unit['id'] in assigned:
                continue
            point = next((x, y) for y in range(battle_grid.ROWS)
                         for x in range(battle_grid.COLUMNS) if (x, y) not in occupied)
            positions[str(unit['id'])] = dict(x=point[0], y=point[1])
            occupied.add(point)
    tactical = battle['extended']['tactical']
    tactical['side'] = own
    tactical['passed'] = {side: False for side in battle_grid.SIDES}
    tactical['points'][own] = battle_grid.point_cap(battle_grid._troops(battle, own))


def soldier_encounter_step(game, *, formation=3, orders=None):
    """Submit one real public command for a pending controlled soldier scene."""
    battle=game.state.battle
    row=(battle or {}).get('extended',{}).get('siege')
    if game.state.phase!='battle' or row is None:
        return None
    if battle['extended']['duel']:
        kind,payload='duel_action',dict(move='strike')
    elif row['stage']=='formation':
        kind,payload='siege_form',dict(formation=formation)
    elif row['stage']=='orders':
        kind,payload='siege_orders',dict(orders=orders or {key:'advance'for key in ('infantry','archer','cavalry','general')})
    else:
        kind,payload='siege_step',{}
    return game.command(kind,dict(battle_id=battle['id'],**payload),game.revision)


def finish_soldier_encounter(game, *, formation=3, orders=None, limit=260):
    """Run formation/orders/steps/duel through the real bounded public API.

    No HP, troops, damage, RNG, side or AP is injected by this driver. Any next
    AI encounter opened as the old one returns is another real pending scene.
    The caller can use this helper again; a natural200-round bound is retained.
    """
    receipts=[]
    for _ in range(limit):
        before=game.state.battle
        old=(before or {}).get('extended',{}).get('siege')
        if game.state.phase!='battle' or old is None:
            return receipts
        fingerprint=(old['actor'],old['target'],old.get('mode','siege'))
        old_round=old['round']
        receipts.append(soldier_encounter_step(game,formation=formation,orders=orders))
        new=(game.state.battle or {}).get('extended',{}).get('siege')
        if new is not None and ((new['actor'],new['target'],new.get('mode','siege'))!=fingerprint or new['round']<old_round):
            return receipts
    raise AssertionError('Real soldier encounter did not finish inside its public command bound')
