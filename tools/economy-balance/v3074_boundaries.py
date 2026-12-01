"""Additional synthetic, read-only boundary probes. No calendar or service execution."""
from copy import deepcopy
from dataclasses import replace
from unittest.mock import patch

from remake import army_ration_budget as budget, command_books, logistics_rules
from remake.campaign import CampaignState, City, SeedRng
from remake.officers import CityRoster, GameRules, OfficerProfile, RuntimeOfficer
from v3074_protocol import require
from v3074_quote import shadow


def fixture_state(raw):
    """Rehydrate only the registered synthetic DTO for quotation. Never load a campaign."""
    data = deepcopy(raw)
    require((data['player'], data['seed'], data['phase']) == ('shu', 4059, 'city')
            and data['cities']['xiangyang']['roster']['officer_ids'] == [951, 146, 999, 439],
            'requires four-person synthetic S0')
    data['rng'] = SeedRng(**data['rng'])
    data['officers'] = {o['runtime_id']: RuntimeOfficer(**dict(o, profile=OfficerProfile(**o['profile'])))
                        for o in data['officers'].values()}
    for key, city in data['cities'].items():
        roster = city['roster']
        city['roster'] = CityRoster(key, roster['officer_ids'], GameRules(**roster['rules']))
        data['cities'][key] = City(**city)
    return CampaignState(**data)


def evaluate(snapshot, catalog):
    state = fixture_state(snapshot['world'])
    source = 'xiangyang'
    target = 'nanjun'
    def condition(name, adjust, expected, context=catalog):
        probe = deepcopy(state)
        adjust(probe)
        result = shadow(context, probe, source)
        require(result['result']['first_block'] == expected, (name, result['result']['first_block']))
        return dict(block=expected, queries=result['queries'], slots=result['result'].get('slots'),
                    chosen=result['result']['chosen'], selector=result['result']['selection_grain'],
                    service=result['result']['service_grain'])
    def policy(s):
        return s.extension['logistics']['cities'][source]['policy']
    def books(s, n):
        row = s.extension['command_books']['factions']['shu']
        row['used'] = row['total'] - n
    purchase = command_books.cost('trade_grain') + command_books.cost('dispatch_transport')
    move = command_books.cost('transfer')
    rows = {}
    for n in (0, 1, 2, 3):
        probe = deepcopy(state)
        books(probe, n)
        rows[f'books-{n}'] = dict(
            purchase=command_books.can_spend(probe, 'shu', purchase),
            move=command_books.can_spend(probe, 'shu', move),
            both=command_books.can_spend(probe, 'shu', purchase+move))
    rows['no-books'] = condition('no-books', lambda s: books(s, 0), 'books')
    rows['no-target'] = condition('target', lambda s: policy(s).update(target_city='missing'), 'target')
    rows['no-demand'] = condition('demand', lambda s: policy(s).update(target_officers=0), 'slots')
    capacity = deepcopy(catalog)
    occupancy = len(state.cities[target].roster.officer_ids)
    capacity.rules = replace(capacity.rules, city_officer_capacity=occupancy)
    rows['full-target'] = condition('full-target', lambda s: None, 'slots', capacity)
    rows['protected-grain'] = condition('grain', lambda s: policy(s).update(reserve_grain=s.cities[source].grain),
                                        'crew_or_rations')
    with patch('remake.logistics._safe_quote', return_value=None):
        rows['no-safe-route'] = condition('unavailable route response', lambda s: None, 'safe_route')
    rows['valid'] = condition('unchanged', lambda s: None, None)
    # Inject a bounded published segment into the actual 306 estimator. Only its input is synthetic.
    scale = logistics_rules.RATION_SCALE
    segment = budget.Segment(0, 100, target, 1, 1, 2, 3*scale, 4*scale, 'synthetic_tail')
    with patch.object(budget, 'supported', return_value=True), patch.object(budget, 'segment', return_value=segment):
        rows['distinct-estimators'] = condition('service estimate', lambda s: None, None)
    require(rows['distinct-estimators']['selector'] != rows['distinct-estimators']['service'],
            'expected distinct selector and service quotes')
    require(rows['books-2'] == dict(purchase=True, move=True, both=False)
            and rows['books-1'] == dict(purchase=False, move=True, both=False)
            and rows['no-books']['queries'] == [] and rows['full-target']['queries'] == ['_target']
            and 'estimate:ordinary' not in rows['protected-grain']['queries'], 'short circuit or common books')
    return rows
