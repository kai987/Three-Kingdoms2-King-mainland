"""Controlled five-city inputs and receipts for V3.0.7."""
from collections import Counter
from copy import deepcopy
from functools import lru_cache
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from browser_resupply_fixture import resupply_catalog
from node_refill_affordability_fixture import ROOT, signature
from test_remake_winter_weather import Headless
from remake import grain_units, logistics, logistics_strategy, march_supply, node_refill, node_wait, winter_travel, winter_weather
from remake.campaign import Catalog, digest

HOME, RELAY, TARGET, DONOR, ENEMY = 'nanyang','nanjun','bajun','jiangxia','xiangyang'
SEED = 2026
COUNTS = Counter()
LOG = os.environ.get('TK2_NODE_WAIT_TEST_TRACE')


def record(kind, **row):
    COUNTS[kind] += 1
    if LOG:
        with open(LOG,'a',encoding='utf-8') as file:
            file.write(json.dumps(dict(kind=kind,**row),ensure_ascii=False,separators=(',',':'))+'\n')


@lru_cache(maxsize=12)
def catalog(home_days=10, *, competition=False, alternative=False):
    data = deepcopy(resupply_catalog().data)
    data.update(id=f'controlled-node-wait-{home_days}-{int(competition)}-{int(alternative)}',
                start_month=7)
    coords = {city:[120+i*.1,40] for i,city in enumerate((HOME,RELAY,TARGET,DONOR))}
    data['city_coordinates'].update(coords)
    for city in (HOME,DONOR):
        data['initial_city_resources'][city]['grain'] = 30_000
    links = [(HOME,RELAY,home_days),(RELAY,TARGET,40 if home_days==11 else 20),(DONOR,RELAY,4 if alternative else 10)]
    if competition:
        data['rules']['city_officer_capacity'] = 3
        couriers = [p for p in data['initial_officers'] if p['city']==DONOR]
        for person in couriers[:2]:
            person['city'] = RELAY
            data['appearance_locations'][person['person_id']] = RELAY
    data['travel_routes'] = [dict(id=f'fixture:{a}:{b}', **{'from':a,'to':b}, mode='land',
                                    terrain='plain', distance_km=30*n,land_km=30*n,sea_km=0,days=n)
                             for a,b,n in links]
    data['links'] = [[a,b] for a,b,_ in links]
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'catalog.json'
        path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
        return Catalog(path)


def issue(game, action, **params):
    state = game.state
    turn = state.turn if state else None
    before = digest(game.to_dict()) if state is not None else None
    rev = game.revision
    record('entered',fixture=game.catalog.data['id'],action=action,turn=turn,revision=rev,
           state=before,params=params)
    try:
        result = game.command(action,params,rev)
    except BaseException as error:
        unchanged = game.revision==rev and game.state is state
        record('rolled_back' if unchanged else 'unsealed',fixture=game.catalog.data['id'],action=action,
               turn=turn,revision=rev,error=type(error).__name__,message=str(error))
        raise
    record('committed',fixture=game.catalog.data['id'],action=action,turn=game.state.turn,
           calendar_days=10*(game.state.turn-turn) if turn is not None and action!='new' else 0,
           revision=game.revision,state=digest(game.to_dict()))
    return result


def opening(*, home_days=10, policy=307, weather=23, ration=306, node=3062,
            competition=False, alternative=False, forecast=False):
    game = Headless(catalog(home_days,competition=competition,alternative=alternative))
    params = dict(faction='shu',seed=SEED,weather_rules_version=weather,army_ration_budget_rules_version=ration,
                  node_refill_rules_version=node)
    if policy is not None:
        params[node_wait.FIELD] = policy
    if forecast:
        params['weather_forecast_version'] = 231
    issue(game,'new',**params)
    # Controlled storage policies keep automatic city relief from preempting
    # the named rescue or refilling the relay during these input windows.
    for city in (HOME,DONOR,TARGET):
        logistics.set_policy(game,game.state,dict(city=city,policy={'reserve_grain':logistics.LIMIT}),'shu')
    return game


def restore(game, *, compact, state_change=None, expected_failure=False):
    # Test fixture mutations are authorized inputs. Normal production save decoding
    # and state validation must accept them before any execution evidence.
    payload = game.export_save(compact=compact and state_change is None)
    if state_change:
        state_change(payload['state'])
        payload['checksum'] = digest({k:v for k,v in payload.items() if k!='checksum'})
    restored = Headless(game.catalog)
    record('load_entered',fixture=game.catalog.data['id'],compact=payload['version']==3,checksum=payload['checksum'])
    try:
        restored.load_save(payload,0)
    except BaseException as error:
        record('load_rejected',fixture=game.catalog.data['id'],error=type(error).__name__,expected=expected_failure)
        raise
    record('load_committed',fixture=game.catalog.data['id'],revision=restored.revision,
           state=digest(restored.to_dict()))
    return restored


def march(game, roster_offset=1, extra=0):
    state=game.state
    ids=[state.cities[HOME].roster.officer_ids[roster_offset]]
    issue(game,'transfer',source=HOME,target=TARGET,officers=ids,route_mode='land')
    row=game.state.extension['travel']['marches'][-1]
    if extra:
        # Start-of-journey fixture funding with real backing. Withdrawal,
        # cargo transfer and all meals are left to the normal engine.
        state=game.state
        city=state.cities[HOME]
        before=city.grain
        city.grain-=extra
        march_supply.receive(row['supply'],extra,'city',HOME,state.turn)
        game.validate(state)
        record('controlled_origin_funding',unit=row['id'],before=before,after=city.grain,
               receipt=row['supply']['refills'][-1],book={k:row['supply'][k] for k in ('loaded','received','remaining')})
    return row['id']


def turn(game, *, observer=False, watch=None, pending_ai=False):
    def collect(kind,row):
        if watch is not None:
            watch.append((kind,deepcopy(row)))
    with logistics_strategy.observing(collect):
        if observer:
            issue(game,'observe_turn')
        else:
            if not pending_ai:
                arrival(game)
                issue(game,'end_turn')
            issue(game,'ai',turn=game.state.turn)


def arrival(game):
    if game.state.phase=='arrivals':
        issue(game,'arrivals')


def column(game, ident=1):
    return next(row for row in game.state.extension['travel']['marches'] if row['id']==ident)


def courier(game, ident, cargo):
    arrival(game)
    state=game.state
    officer=logistics._eligible(game,state,state.cities[DONOR])[0]
    issue(game,'set_logistics',city=DONOR,policy={'reserve_grain':500})
    issue(game,'dispatch_transport',source=DONOR,target=RELAY,target_march=ident,
          officers=[officer],route_mode='land',cargo=dict(grain=cargo,gold=0,reserves=0))
    issue(game,'set_logistics',city=DONOR,policy={'reserve_grain':logistics.LIMIT})
    return logistics._pool(game.state)['convoys'][-1]


def inspect_army(game, ident=1):
    with grain_units.using(game.state):
        batch = node_wait.Batch(game,game.state)
        row=column(game,ident)
        relay,reason=batch.relay(row)
    return batch,row,relay,reason


def depth_at_boundary(game, depth=20):
    pool=game.state.extension[winter_weather.POOL]
    place=game.catalog.climate.cities[RELAY]['climate_region_id']
    pool['regions'][place].update(depth=depth,snow_cover_run=1)
    record('controlled_public_weather',region=place,tick=pool['tick'],depth=depth,
           routes=[(row['id'], [p.region for p in winter_travel.plan(game,game._quote(
                    [row['from'],row['to']],[row]))]) for row in game.catalog.data['travel_routes']])
    for row in game.state.extension['travel']['marches']:
        winter_travel.set_eta(game,game.state,row)
    for row in logistics._pool(game.state)['convoys']:
        winter_travel.set_eta(game,game.state,row['journeys'][-1])
    game.validate(game.state)
