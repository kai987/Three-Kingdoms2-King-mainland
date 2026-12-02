"""Replay the actual Wuling order and both advance-provision channels."""
from argparse import ArgumentParser
from contextlib import ExitStack
from copy import deepcopy
import hashlib
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import command_books, route_observation, march_supply, monsoon_cargo, monsoon_followup, staging_supply
from remake import transport_coordination as scheduler
from remake.campaign import digest
from v3081_observe import engine, Recorder
from v3086_results import read
from v308_pairs import write
from v3091_holdouts import PROTOCOL
from v3091_quotes import CITIES, assess


def load_archive(root, path):
    sums = {name:sha for sha, name in (line.split('  ',1) for line in (root/'SHA256SUMS').read_text().splitlines())}
    file = root/path
    assert hashlib.sha256(file.read_bytes()).hexdigest() == sums[path]
    return read(file)


def run(root, out, lane, policy, minimum_turn=113):
    game = engine('208-10')
    game.load_save(load_archive(root,'raw/checkpoints/208-10-890902/release/before-113.json.gz'),0)
    if lane != 'official':
        monsoon_cargo.configure(game.state,3089)
    if lane == '30810':
        monsoon_followup.configure(game.state,30810)
    old = {'official':'release-normal','3089':'candidate-normal','30810':'candidate-followup'}[lane]
    old_turns = load_archive(root, 'raw/fixed/0-'+old+'.json.gz')['turns']
    references = {r['turn']:r for r in old_turns}
    observations, events, turns, transfers, attempts = [], [], [], [], []
    movements = []
    transition = route_observation.march
    def movement(state,row,action,**details):
        outcome = transition(state,row,action,**details)
        if row['kind']=='transfer' and row['source']=='wuling' and row['mission']['target']=='lingling':
            people = details.get('people',row['officers'])
            movements.append(dict(turn=state.turn,id=row['id'],action=action,where=details.get('city'),
                                  people=list(people),troops=sum(state.officers[i].troops for i in people),
                                  bag=row['supply']['remaining'],losses=row['supply']['lost']))
        return outcome
    recorder = Recorder()
    real_run, real_queue = scheduler.run, game._queue_march
    seen = set()
    def inspect(state, phase, crew=(), load=0):
        if not 113 <= state.turn <= 123 or (state.turn,phase) in seen:
            return
        seen.add((state.turn,phase))
        if not all(state.cities[key].owner == 'wei' for key in CITIES):
            observations.append(dict(turn=state.turn,phase=phase,owner_changed=True))
            return
        before = digest(game.to_dict(state))
        record, offers = assess(game,state,phase,crew,load)
        assert before == digest(game.to_dict(state)), 'quote mutated domain or RNG'
        observations.append(deepcopy(dict(record,world=before)))
        if not minimum_turn <= state.turn <= 120 or policy not in offers or any(a['effective'] for a in attempts):
            return
        row = offers[policy]
        cost_before = command_books.remaining(state,'wei')
        city = state.cities[row.source]
        grain, gold = city.grain, city.gold
        ids_before = state.extension['logistics']['next_id']
        scheduler._commit(game,state,row)
        convoy_id = ids_before if state.extension['logistics']['next_id'] > ids_before else None
        spent = cost_before-command_books.remaining(state,'wei')
        attempts.append(dict(turn=state.turn,phase=phase,pre=before,offer=scheduler._row_view(row),
            grain_delta=city.grain-grain,gold_delta=city.gold-gold,books=spent,convoy_id=convoy_id,
            effective=convoy_id is not None or city.grain>grain))
    regular_commit = scheduler._commit
    def commit(game,state,row):
        outcome = regular_commit(game,state,row)
        if row.source == 'nanjun' and row.target == 'nanxiang' and row.mode:
            inspect(state,'after_nanxiang_order')
        return outcome
    def phase(game,state,owner,name):
        if owner=='wei' and state.phase=='ai':
            inspect(state,name)
        return real_run(game,state,owner,name)
    def queue(state, source, dest, ids, kind, mode='fastest', **kwargs):
        match=kind=='transfer' and source.id=='wuling' and dest.id=='lingling'
        if match:
            q=game._travel_path(state,source.id,dest.id,source.owner,mode,officers=ids)
            load=march_supply.estimate(state,ids,q,game=game,ordinary=True,stock=staging_supply.available(state,source))
            inspect(state,'approved_transfer',ids,load)
        result=real_queue(state,source,dest,ids,kind,mode,**kwargs)
        if match:
            row=state.extension['travel']['marches'][-1]
            transfers.append(dict(turn=state.turn,id=row['id'],people=list(ids),soldiers=sum(state.officers[i].troops for i in ids),
                                  load=row['supply']['loaded'],eta=row['arrival_turn']))
        return result
    out.mkdir(parents=True,exist_ok=True)
    with ExitStack() as hooks:
        recorder.install(hooks)
        hooks.enter_context(patch.object(route_observation,'march',movement))
        hooks.enter_context(patch.object(scheduler,'run',phase))
        hooks.enter_context(patch.object(scheduler,'_commit',commit))
        hooks.enter_context(patch.object(game,'_queue_march',queue))
        for turn in range(113, PROTOCOL['fixed']['horizon']+1):
            if turn==119 or turn==120 or turn==122:
                write(out/f'before-{turn}.json.gz',game.export_save(compact=True))
            with recorder.audit.command(game,'observe_turn'):
                game.command('observe_turn',{},game.revision)
            world = game.to_dict()
            actual = digest(world)
            if not any(a['effective'] for a in attempts) and turn in references:
                assert (actual,world['rng'])==(references[turn]['world'],references[turn]['rng']), (turn,lane,policy)
            turns.append(dict(turn=turn,world=actual,rng=world['rng'],
                lingling_received=517 in game.state.cities['lingling'].roster.officer_ids,
                cao_ren_troops=game.state.officers[517].troops))
            for event in sorted(recorder.rows,key=lambda r:r['seq']):
                if event['event']=='posting' and event['city'] not in (*CITIES,'lingling'):
                    continue
                events.append(dict(decision_turn=turn,**event))
            recorder.rows.clear()
    assert not recorder.audit.errors
    to_json(out/'report.json',dict(lane=lane,policy=policy,minimum_turn=minimum_turn,transfers=transfers,
            movements=movements,attempts=attempts,turns=turns))
    write(out/'decisions.json.gz',observations)
    write(out/'events.json.gz',events)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('lane',choices=['official','3089','30810'])
    p.add_argument('policy',choices=['normal','local','shipment'])
    p.add_argument('--minimum-turn',type=int,default=113)
    args=p.parse_args()
    run(args.input,args.out,args.lane,args.policy,args.minimum_turn)
