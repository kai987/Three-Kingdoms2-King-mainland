"""Compare the complete trip tuple in independent workers at real physical boundaries."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
from unittest.mock import patch
from remake import grain_units, transport_candidates as tc, winter_forecast as f, winter_travel as t, winter_weather as w
from remake.campaign import digest, Campaign, Catalog

saved=json.loads(Path('/tmp/pilot.json').read_bytes())
game=Campaign(Catalog(Path('/tk2/game/data/campaigns/227-02.json')),record_journal=False)
game.load_save(saved,0)
state=game.state
state.phase='ai'
game._ai_routes=(game.catalog.data,{})
routes=runpy.run_path('/tmp/probes/compare-seasonal-projections.py')['examples'](game)
actor=next(iter(state.officers))
owner=state.officers[actor].faction_id
results={}
flags=set()
def pair(label, a, b, strict):
    planner=tc.Pass(game,state,owner,efficient=True,features={'route_reuse':True})
    x=planner.trip(a,b,[actor],strict=strict)
    assert planner.trip(a,b,[actor],strict=strict) is x
    results[label]=x
    if x is not None:
        assert isinstance(x,tuple) and isinstance(x[4]['reaches'],tuple)
        x[4]['test_mutation']=True
        assert 'test_mutation' not in f.estimate(game,state,a)
        del x[4]['test_mutation']
    return x

with grain_units.using(state):
    rng=state.rng.state,state.rng.draws
    for season,month in [('summer',7),('winter',1)]:
        state.month=month
        with t.candidate_quotes(game,state):
            for mode,(a,b) in sorted(routes.items()):
                for q in (a,b):
                    for leg in q['routes']:
                        flags.update(part.mode for part in t._parts_for_leg(game,leg))
                for strict in (False,True):
                    pair(f'{season}:{mode}:{strict}',a,b,strict)
                    pair(f'{season}:{mode}:reverse:{strict}',b,a,strict)
    a,b=routes['land']
    with t.candidate_quotes(game,state):
        small=pair('before_troop_change',a,b,True)
        state.officers[actor].troops=2**90
        large=pair('after_troop_change',a,b,True)
        assert large[3]>2**63 and large[3]>small[3]
        repeat=f.MAX_DAYS//a['days']+2
        long=game._quote(a['path'][:1]+a['path'][1:]*repeat,a['routes']*repeat)
        assert pair('bounded',long,b,True) is None
    pool=state.extension[w.POOL]
    icy,returning=routes['freeze']
    for key in pool['ice']:
        pool['ice'][key]['state']=3
        pool['ice'][key]['index']=99
    for region in pool['regions'].values():
        region['depth']=8;region['severity']=2
    with t.candidate_quotes(game,state):
        # Start exactly at the frozen reach, including embarkation when present.
        frozen_leg=next(leg for leg in icy['routes'] if any(
            part.reach in pool['ice'] for part in t._parts_for_leg(game,leg)))
        q=game._quote([frozen_leg['from'],frozen_leg['to']],[frozen_leg])
        assert pair('blocked_ice',q,returning,True) is None
        pair('changed_snow',a,b,True)
    pool['ice'].update({k:dict(v,state=0,index=0) for k,v in pool['ice'].items()})
    with t.candidate_quotes(game,state):
        assert pair('ice_reopened',q,returning,False) is not None
        # A failure must leave neither a public result nor an active projection hook.
        planner=tc.Pass(game,state,owner,efficient=True,features={'route_reuse':True})
        t._quote_window.get()[3].clear()
        t._quote_window.get()[2].clear()
        with patch.object(f,'_route',side_effect=RuntimeError('interrupt trip')):
            try:planner.trip(a,b,[actor],strict=True)
            except RuntimeError as exc:assert str(exc)=='interrupt trip'
            else:raise AssertionError('interruption was swallowed')
        assert not planner.trips
        assert not hasattr(f,'_trip_projection') or f._trip_projection.get() is None
        assert planner.trip(a,b,[actor],strict=True) is not None
    assert (state.rng.state,state.rng.draws)==rng
json.dumps(dict(cases=len(results),results=digest(results),modes=sorted(flags),protected_large=str(large[3]),interrupt=True,
                blocked=results['blocked_ice'] is None,bounded=results['bounded'] is None))
