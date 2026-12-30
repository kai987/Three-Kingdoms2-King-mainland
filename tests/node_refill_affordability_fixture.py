"""Reproduce the real cold-route quote on either the pinned engine or the repair."""
from argparse import ArgumentParser
from copy import copy, deepcopy
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


ROOT = Path(os.environ.get('TK2_REFILL_ENGINE', Path(__file__).resolve().parents[1])).resolve()
sys.path[:0] = [str(ROOT/'source'), str(ROOT/'tests')]
from browser_resupply_fixture import resupply_catalog
from test_remake_winter_weather import Headless
from remake import (army_ration_budget, army_relief, city_economy, grain_units, logistics_strategy,
                    march_supply, node_refill, winter_travel, winter_weather)
from remake.campaign import Catalog, digest
from remake.march_core import backend_status
from remake.session import CampaignSession
import remake.session as sessions
from remake.strategic_ai import StrategicAI


SOURCE, RELAY, TARGET, FAR = 'nanyang', 'nanjun', 'bajun', 'jiangxia'
ARMS = ((0, 0), (0, 3062), (306, 0), (306, 3062))
CLIMATE = dict(depth=8, cold=2, severity=0, snow_seen=True, snow_cover_run=4)
# Keep the original catalog identity for the historical engine arm.
CATALOG_567 = '65145851fa56201d8735217944698b16445dc9c8da433d0eafb41e8fa470335f'
STATE_567 = '10a825bc134f8adb08ced41a910d95d79d0de2c18ef8ba5b965a1f52be54be5e'
M1_CATALOG = ('14bffc33be4a3e37e7b48a645b69567ac52a8c11026b817a3330d0c4d4bc7c7f'
              if os.environ.get('TK2_REFILL_ENGINE') else
              '255c82034084e3027906467fb69025c5466c84739a9dd6271bca54db4636dfeb')
# The 5.46 control is replayed separately. The current input carries the
# approved profiles and v2 governors. Keep the original engine arm intact.
STATE_546 = '6177569af386cf6310f89fcdda770ed29a944bf11121981ca782b5c55bdbc23d'
# The cold fixture has no career adjustments. Retain the previous digest
# and test that the sole change to this opening is its school version.
STATE_566 = '0eb67787168bc5fb7d14a16d95b92de3ec0c3bda744a61dd538a448751d14bb3'
M1_STATE = ('028f9555e6e392a9a79f6785cdeb9fe770abcb1281a032031463cfbecc7b526c'
            if os.environ.get('TK2_REFILL_ENGINE') else
            '999ef8e11fb5681b9617d429a74d491d6d624a5ea3d49eec4abd468c5f37d29e')
CASE = 'controlled-node-refill-cold-affordability'


def emit(kind, **data):
    if file := os.environ.get('TK2_REFILL_TRACE'):
        row = dict(kind=kind, process=os.getpid(), **data)
        with open(file, 'a', encoding='utf-8') as out:
            out.write(json.dumps(row, ensure_ascii=False, separators=(',', ':'))+'\n')


def run_action(game, kind, inputs, invoke):
    if not os.environ.get('TK2_REFILL_TRACE'):
        return invoke()
    before = digest(game.to_dict()) if game.state is not None else None
    revision = game.revision
    details = dict(fixture=game.catalog.data['id'], catalog_sha256=game.catalog.sha256, action=kind, inputs=inputs,
                   before=before, revision_before=revision)
    emit('entered', **details)
    try:
        result = invoke()
    except Exception as exc:
        after = digest(game.to_dict()) if game.state is not None else None
        emit('failed', **details, after=after, revision_after=game.revision, error=type(exc).__name__,
             state_preserved=before==after and revision==game.revision)
        raise
    emit('committed', **details, after=digest(game.to_dict()), revision_after=game.revision)
    return result


def command(game, kind, payload):
    return run_action(game, kind, payload, lambda: game.command(kind, payload, game.revision))


def cold_catalog(*, through=False, rounding_variant=False, passage_owner=None):
    data = deepcopy(resupply_catalog().data)
    data['id'] = CASE
    coords = {SOURCE: [120.0, 40.0], RELAY: [120.2, 40.0], TARGET: [120.4, 40.0]}
    if through:
        data['id'] += '-through'
        coords[FAR] = [120.6, 40.0]
        data['links'] = [[SOURCE, RELAY], [RELAY, TARGET], [TARGET, FAR]]
        data['travel_routes'] = [dict(id=f'fixture:{a}:{b}', **{'from': a, 'to': b}, mode='land',
                                      terrain='plain', distance_km=30*days, land_km=30*days, sea_km=0, days=days)
                                 for (a,b),days in zip(data['links'], (10,20,20), strict=True)]
    if rounding_variant:
        data['id'] += '-rounding'
        # Neither leg after the relay consumes an integral number of cold days.
        for leg in data['travel_routes'][1:]:
            leg.update(days=18, distance_km=540, land_km=540)
    if passage_owner is not None:
        data['id'] += f'-passage-{passage_owner}'
        data['initial_owners'][TARGET] = passage_owner
    data['city_coordinates'].update(coords)
    for row in data['initial_city_resources'].values():
        row['grain'] = 10000
    with TemporaryDirectory() as directory:
        file = Path(directory)/'catalog.json'
        file.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        return Catalog(file)


def opening(*, through=False, rounding_variant=False, passage_owner=None, weather=23, extra=None):
    game = Headless(cold_catalog(through=through, rounding_variant=rounding_variant, passage_owner=passage_owner))
    command(game, 'new', dict(faction='shu', seed=2026, weather_rules_version=weather, **(extra or {})))
    if weather:
        with patch.object(game, '_ai', side_effect=lambda state,payload: game._complete_turn(state)):
            command(game, 'end_turn', {})
            command(game, 'ai', {'turn':game.state.turn})
        state = game.state
        pool = state.extension[winter_weather.POOL]
        assert (state.year,state.month,state.day,state.turn,pool['tick'])==(217,11,11,2,10)
        assert {key:pool['regions']['liaodong'][key] for key in CLIMATE}==CLIMATE
    game.state.cities[SOURCE].grain = 10000
    game.state.cities[RELAY].grain = 460
    game.validate(game.state)
    return game


def arm(game, budget, node):
    fork = copy(game)
    fork.state = deepcopy(game.state)
    fork.journal = deepcopy(game.journal)
    army_ration_budget.configure(fork.state,budget)
    node_refill.configure(fork.state,node)
    fork.validate(fork.state)
    return fork


def source_ids(game):
    return [game.state.cities[SOURCE].roster.officer_ids[1]]


def route(game, target=TARGET):
    state = game.state
    return game._travel_path(state,SOURCE,target,state.player,'land',officers=source_ids(game))


def provisioned(game, quote, ids=None):
    state = game.state
    with grain_units.using(state):
        return StrategicAI(game,state).provisioned(state.cities[SOURCE],ids or source_ids(game),quote)


def signature(game):
    state = game.to_dict()
    return dict(save=game.export_save(),compact=game.export_save(compact=True),revision=game.revision,
                journal=deepcopy(game.journal),rng=deepcopy(state['rng']),
                events={k:len(v) for k,v in state['extension'].items() if 'event' in k and isinstance(v,(dict,list))})


def session_for(game):
    with patch.object(sessions, 'Catalog', return_value=game.catalog):
        session = CampaignSession([ROOT/'controlled-node-refill-cold-affordability.json'])
    payload = game.export_save(compact=True)
    run_action(session.game,'session_load',dict(checksum=payload['checksum']),
               lambda:session.load_save(payload,0))
    return session


def preview(session, ids, target=TARGET):
    return session.preview_logistics(dict(source=SOURCE,target=target,officers=ids,route_mode='land',
                                          purpose='transfer',cargo=0,reserves=0,revision=session.revision))


def transfer(game, source, target, ids):
    command(game,'transfer',dict(source=source,target=target,officers=ids,route_mode='land'))
    return game.state.extension['travel']['marches'][-1]


def advance(game, unit, tick):
    book = unit['supply']
    state = game.state
    events = []
    with grain_units.using(state), logistics_strategy.observing(lambda kind,row: events.append((kind,row))):
        run_action(game, 'march_days', dict(unit=unit['id'], start=book['clock_tick'], end=tick,
                   days=tick-book['clock_tick']), lambda:
                   march_supply.advance_unit(game,state,unit,unit,absolute_tick=tick))
    return [row for kind,row in events if kind=='unit_meal_settled']


def supply_numbers(book):
    return {key:book[key] for key in ('loaded','received','consumed','remaining','credit_units','clock_tick')}


def record_boundary(name, game, **facts):
    emit('boundary', name=name, fixture=game.catalog.data['id'], sha256=digest(game.to_dict()), **facts)


def primary(*, expect):
    base = opening()
    def signed_hash(snapshot):
        if not os.environ.get('TK2_REFILL_ENGINE'):
            assert snapshot['extension'].pop('women_debut') == {}
        return digest(snapshot)
    state_sha = signed_hash(base.to_dict())
    assert (base.catalog.sha256,state_sha)==(M1_CATALOG,M1_STATE)
    stock = base.state.cities[RELAY].grain
    with grain_units.using(base.state):
        pool = node_refill.Protection(base,base.state).allowance(base.state.cities[RELAY])
    assert (stock,pool.meal.grain,pool.free)==(460,320,140)
    rows = []
    for (rule, node), prediction in zip(ARMS, expect, strict=True):
        game = arm(base,rule,node)
        state = game.state
        comparable = game.to_dict()
        comparable['extension'].pop(army_ration_budget.FIELD,None)
        comparable['extension'].pop(node_refill.FIELD,None)
        assert signed_hash(comparable)==state_sha and game.revision==base.revision and game.journal==base.journal
        ids = source_ids(game)
        quote = route(game)
        assert quote['path']==[SOURCE,RELAY,TARGET] and [leg['days'] for leg in quote['routes']]==[10,20]
        original = signature(game)
        with (patch.object(winter_travel,'ration_weight',wraps=winter_travel.ration_weight) as weights,
              patch.object(city_economy,'absent_troops',wraps=city_economy.absent_troops) as absent):
            predicted = provisioned(game,quote,ids)
            calls = dict(weights=[[c.kwargs['position']//winter_travel.QUANTA,
                                   c.kwargs['stop']//winter_travel.QUANTA] for c in weights.call_args_list],
                         absent=absent.call_count)
        assert predicted is prediction,(rule,node,predicted,prediction)
        assert signature(game)==original
        session = session_for(game)
        same_session = signature(session.game)
        api = preview(session,ids)
        assert preview(session,ids)==api and signature(session.game)==same_session
        log = api['primary']['logistics']
        stop, = log['refills']
        emit('preview', budget=rule,node=node,initial=log['initial_grain'],stop=stop)
        assert log['initial_grain']==108 and (stop['stock'],stop['required'],stop['shortfall'])==(
            (140,216,76) if node else (460,216,0)),(rule,node,log['initial_grain'],stop)
        with grain_units.using(state):
            units = march_supply.ration_units(state,ids)
            divisor = grain_units.denominator()*100000
            actual_weights = [march_supply.quoted_weight(game,state,quote,d,offset=p) for p,d in ((0,10),(10,20))]
        assert (units,divisor,actual_weights)==(280,5_000_000,[1_925_000,3_850_000])
        funds = 108*5_000_000-280*1_925_000
        assert funds==1_000_000 and (280*3_850_000-funds+4_999_999)//5_000_000==216
        unit = transfer(game,SOURCE,TARGET,ids)
        assert unit['supply']['loaded']==108
        first_segment = advance(game,unit,24)
        book = unit['supply']
        assert len(first_segment)==14 and march_supply.current_city(unit)==RELAY
        assert (book['remaining'],book['credit_units'])==(0,1_000_000)
        boundary = supply_numbers(book)
        before = signature(game)
        with grain_units.using(game.state):
            relief = army_relief.requirement(game,game.state,unit)
        assert signature(game)==before
        if node:
            assert (relief.required,relief.stopped,relief.urgent,relief.deadline)==(216,True,True,25)
        position = winter_travel.work(book)
        day, = advance(game,unit,25)
        receipt = day['refill']
        used = receipt['actual_received_grain']
        if node:
            assert (used,day['paid_grain'],day['missing_grain'],receipt['warehouse_after'])==(6,6,0,454)
            assert (book['remaining'],book['credit_units'],winter_travel.work(book))==(0,3_000_000,position)
        else:
            assert used==216 and winter_travel.work(book)>position
        row = dict(budget=rule,node=node,ai=predicted,api=dict(initial=log['initial_grain'],stop=stop),
                   units=units,divisor=divisor,current_weights=actual_weights,after_first_leg=boundary,
                   relief=asdict(relief) if relief else None,actual_day=day,actual_book=supply_numbers(book),
                   motion=winter_travel.work(book)-position,query_counts=calls)
        record_boundary('M1',game,**row)
        rows.append(row)
    return dict(catalog_sha256=base.catalog.sha256,normalized_state_sha256=state_sha,
                expected_catalog_sha256=M1_CATALOG,expected_state_sha256=M1_STATE,
                date=[base.state.year,base.state.month,base.state.day],weather_tick=10,climate=CLIMATE,
                opening_protection=asdict(pool.meal),arms=rows)


if __name__=='__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--expect', choices=('baseline','fixed'), required=True)
    args = cli.parse_args()
    expected = (True,True,True,False) if args.expect=='baseline' else (True,False,True,False)
    head, tree = subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD','HEAD:source'],text=True).splitlines()
    print(json.dumps(dict(commit=head,source_tree=tree,backend=backend_status()['engine'],
                          outcome='baseline_defect_reproduced' if args.expect=='baseline' else 'repair_verified',
                          **primary(expect=expected)),indent=2,ensure_ascii=False))
