"""Same-seed diagnostic bounds for a single staging decision, outside the game runtime."""
import argparse
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import ai_rally, march_supply, staging_supply, winter_travel
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v309_observe import Ledger, metrics
from v309_replay import projected_meal, quote_city


class Replace(Exception):
    pass


def run(folder, out, policy):
    opening=read(folder/'opening.json.gz')
    game=engine(opening['scenario'].removeprefix('mainland'))
    game.load_save(opening,0)
    expected=read(folder/'worlds.json')
    ledger=Ledger()
    rows,decisions,worlds=[],[],[]
    override=None
    active=None
    real_queue=game._queue_march
    with ExitStack() as hooks:
        ledger.install(hooks)
        original=ai_rally.stage
        def dispatch(state,source,target,ids,kind,mode='fastest',**kwargs):
            nonlocal override
            if active is None or kind!='transfer' or override is not None:
                return real_queue(state,source,target,ids,kind,mode,**kwargs)
            ai,front,opponent,gap,holdings,marching=active
            route=game._travel_path(state,source.id,target.id,source.owner,mode,officers=ids)
            stock=staging_supply.available(state,source)
            load=march_supply.estimate(state,ids,route,game=game,ordinary=True,stock=stock)
            budget=projected_meal(game,state,source,ids,load)
            stay=projected_meal(game,state,source,[],0)
            if budget['projected_gap'] <= stay['projected_gap']:
                return real_queue(state,source,target,ids,kind,mode,**kwargs)
            options=[]
            soldiers=sum(state.officers[i].troops for i in ids)
            eta=state.turn+winter_travel.quote_turns(game,state,route)
            for city in holdings:
                if city.owner!=source.owner or city.id in (source.id,front.id): continue
                quoted=quote_city(ai,front,opponent,gap,city,marching,original)
                pick=quoted['selected']
                if pick:
                    alternative=projected_meal(game,state,city,pick['people'],pick['load'])
                    equivalent=(len(pick['people'])>=len(ids) and pick['troops']>=soldiers
                                and pick['eta']<=eta and alternative['projected_gap']==0
                                and not (ai.threat(city,marching=marching) and not ai.threat(source,marching=marching)))
                    options.append(dict(city=city.id,quote=pick,budget=alternative,equivalent=equivalent))
            better=[r for r in options if r['equivalent']]
            fact=dict(turn=state.turn,city=source.id,target=front.id,owner=source.owner,crew=ids,
                      soldiers=soldiers,eta=eta,budget=budget,stay=stay,options=options,
                      world=digest(game.to_dict(state)),rng=game.to_dict(state)['rng'])
            decisions.append(fact)
            if policy=='delay' or policy=='other' and better:
                override=dict(fact,substitute=min(better,key=lambda r:(r['quote']['eta'],r['city']))['city']
                              if policy=='other' else None)
                raise Replace
            return real_queue(state,source,target,ids,kind,mode,**kwargs)
        def stage(ai,front,opponent,gap,holdings,marching):
            nonlocal active
            if override and policy=='delay' and override['turn']==ai.state.turn and override['target']==front.id:
                return original(ai,front,opponent,gap,[c for c in holdings if c.id!=override['city']],marching)
            active=(ai,front,opponent,gap,holdings,marching)
            try:
                return original(*active)
            except Replace:
                target=override['substitute']
                if target is None:return False
                return original(ai,front,opponent,gap,[ai.state.cities[target]],marching)
            finally:
                active=None
        hooks.enter_context(patch.object(ai_rally,'stage',stage))
        hooks.enter_context(patch.object(game,'_queue_march',dispatch))
        for sample in expected:
            game.command('observe_turn',{},game.revision)
            world=game.to_dict()
            value=[game.state.turn,digest(world),world['rng']]
            if override is None:
                assert value==sample
            worlds.append(value)
            rows.extend(ledger.rows)
            ledger.rows.clear()
    result,trips=metrics(rows,game.state.turn)
    if override is None:
        assert game.export_save(compact=True)==read(folder/'terminal.json.gz')
    out.mkdir(parents=True,exist_ok=True)
    write(out/'terminal.json.gz',game.export_save(compact=True))
    write(out/'events.json.gz',rows)
    write(out/'trips.json.gz',trips)
    write(out/'worlds.json.gz',worlds)
    to_json(out/'result.json',dict(policy=policy,screen=decisions,override=override,
        metrics=result,battles=game.state.battle_counter,turns=len(worlds)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('out',type=Path)
    p.add_argument('policy',choices=['normal','delay','other'])
    a=p.parse_args()
    run(a.folder,a.out,a.policy)
