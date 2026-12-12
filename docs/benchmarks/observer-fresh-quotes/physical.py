"""Replay directed catalog routes under matched public weather in both committed builds."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from random import Random
from subprocess import check_output
import sys
from types import ModuleType

from differential import BUILDS, ROOT
from test_remake_winter_forecast import WinterForecastTests
from remake import route_hazards, winter_weather


def module(arm, name):
    path = 'source/remake/' + name + '.py'
    code = check_output(['git','show',BUILDS[arm]['commit']+':'+path], cwd=ROOT)
    key = 'remake.compare_' + arm + '_' + name
    obj = sys.modules[key] = ModuleType(key)
    obj.__package__ = 'remake'
    exec(compile(code, path, 'exec'), obj.__dict__)
    return obj


def version(arm):
    forecast = module(arm, 'winter_forecast')
    forecast.travel = module(arm, 'winter_travel')
    forecast.rules = forecast.travel.rules = module(arm, 'logistics_rules')
    return forecast


def check():
    seed = 480508
    random = Random(seed)
    reference, candidate = map(version, 'AB')
    WinterForecastTests.setUpClass()
    game = WinterForecastTests().campaign()
    state = game.state
    state.phase = 'ai'
    weather = state.extension[winter_weather.POOL]
    roads = sorted(game._known_routes(None),key=lambda r:r['id'])
    catalog = game.catalog.data
    totals, digest = Counter(), sha256()
    for month in (7, 12, 2, 4):
        state.month = month
        # Deliberately keep the tick fixed across distinct observations.
        for r in weather['ice'].values():
            ice = random.randrange(4) if month in (2,12) else 0
            r.update(state=ice,index=ice*2000)
        for r in weather['regions'].values():
            snow = random.randrange(3) if month in (2,12) else 0
            r.update(depth=10*snow, severity=snow)
        with game._strategy_routes(), candidate.travel.candidate_quotes(game,state):
            for road in roads:
                for a,b in ((road['from'],road['to']),(road['to'],road['from'])):
                    if not route_hazards.route_allowed(catalog,road,a,b):
                        continue
                    leg=route_hazards.evaluate_leg(catalog,road,a,b,month)
                    quote=game._quote([a,b],[leg])
                    length=leg['days']*candidate.travel.QUANTA
                    for position,stop in ((0,None),(length//3, length-1)):
                        delay=random.choice((0,1,9,10,19,20,30,80))
                        grain=random.choice((1,37,200,9000,100000))
                        carry=random.randrange(candidate.rules.LOSS_SCALE)
                        def results(f, q):
                            limits=dict(position=position,stop=stop)
                            expected=f.estimate(game,state,q,**limits)
                            pressure=f.estimate(game,state,q,**limits,start_in=delay,conservative=True)
                            daily=f.ration_profile(game,state,q,ordinal=(month-1)*30,start_in=delay,**limits)
                            arrived=f.net_cargo(grain,pressure,remainder=carry)
                            current=f.travel.checkpoint_forecast(game,state,q,**limits)
                            return expected, pressure, daily, arrived, current
                        # A computes directly outside its own quotation context.
                        left=results(reference,quote)
                        right=results(candidate,deepcopy(quote))
                        assert left == right, (month,a,b,position)
                        totals['cases'] += 1
                        totals['clipped'] += position > 0
                        totals['delayed'] += bool(delay)
                        totals['blocked'] += bool(left[0]['currently_blocked'])
                        totals['cumulative_meals'] += len(left[2][1])
                        digest.update(json.dumps(left,sort_keys=True,separators=(',',':')).encode())
    for _ in range(4096):
        n=random.choice((0,1,9,37,90,180,720))
        cargo=random.randrange(100000)
        carry=random.randrange(candidate.rules.LOSS_SCALE)
        rates=tuple(random.randrange(0,300001) for _ in range(n))
        if n and _ % 13 == 0:
            rates=(candidate.rules.LOSS_SCALE+1,)+rates[1:]
        values=[v.rules._apply_weights(cargo,carry,rates) for v in (reference,candidate)]
        assert values[0]==values[1]==candidate.travel._cached_cargo(cargo,carry,rates)
        totals['loss_profiles'] += 1
        totals['days'] += n
        digest.update(json.dumps(values[0]).encode())
    assert totals['blocked'] and totals['clipped']
    return dict(seed=seed, totals=totals, matched_sha256=digest.hexdigest())


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
