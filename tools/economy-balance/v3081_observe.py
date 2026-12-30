"""Paired, unassisted campaign observations for the V3.0.8.1 default decision."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, nullcontext
from functools import partial
import gzip
from itertools import count
import json
import os
from pathlib import Path
from unittest.mock import patch

from common import Catalog, HeadlessCampaign, ROOT
from remake import grain_timing, logistics, logistics_strategy, march_supply, transport_capacity
from remake import transport_coordination as scheduler, transport_infrastructure as wharf
from remake.campaign import digest
from remake.march_core import backend_status
from v302_audit import Audit
from v308_pairs import write

PROTOCOL = json.loads((ROOT/'docs/natural-wharf-v3081/protocol.json').read_text())


class Recorder:
    def __init__(self):
        self.sequence = count(1)
        self.rows = []
        self.demand = None
        self.unit = None
        self.audit = Audit(self, channels=True, ordered=True, stamp=self.stamp)

    def stamp(self):
        return next(self.sequence)

    def writerow(self, row):
        seq = row.pop('_sequence', None)
        self.rows.append(dict(stream='city', event='posting', seq=seq, **row))

    def append(self, stream, event, row):
        self.rows.append(dict(stream=stream, event=event, seq=self.stamp(), data=row))

    def record(self, stream, event, row):
        if stream == 'schedule':
            if event not in ('dispatch','dispatch_failed','receipt','grain_deferred'):
                return
            if event == 'dispatch' and self.demand is not None:
                row = dict(row, installments=self.demand.installments, remaining=self.demand.remaining,
                           current_deadline=self.demand.deadline)
        elif stream == 'logistics':
            if event not in ('city_meal_settled','unit_meal_settled'):
                return
            if event == 'unit_meal_settled':
                row = {k:row[k] for k in ('tick','unit_kind','unit_id','owner','required_grain',
                       'paid_grain','missing_grain','losses','hunger_day','retreat_requested')}
                if self.unit is None or self.unit['id'] != row['unit_id']:
                    raise ValueError('Meal has no active unit')
                row['escorts'] = len(self.unit['officers'])
        elif stream == 'ordinary' and event not in ('departure','delivery','terminal'):
            return
        self.append(stream,event,row)

    def install(self, stack):
        commit = scheduler._commit
        advance = march_supply.advance_unit

        def observed_commit(game, state, candidate):
            previous,self.demand = self.demand,candidate.demand
            try:
                return commit(game,state,candidate)
            finally:
                self.demand = previous

        def observed_day(game, state, unit, *args, **kwargs):
            previous,self.unit = self.unit,unit
            try:
                return advance(game,state,unit,*args,**kwargs)
            finally:
                self.unit = previous

        stack.enter_context(patch.object(scheduler,'_commit',observed_commit))
        stack.enter_context(patch.object(march_supply,'advance_unit',observed_day))
        stack.enter_context(self.audit.install())
        for module,name in ((wharf,'wharf'),(scheduler,'schedule'),(logistics_strategy,'logistics'),
                            (transport_capacity,'ordinary')):
            stack.enter_context(module.observing(partial(self.record,name)))

    def flush(self, output):
        for row in sorted(self.rows,key=lambda r:r['seq']):
            output.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
        self.rows.clear()


def engine(scenario):
    return HeadlessCampaign(Catalog(ROOT/f'game/data/campaigns/{scenario}.json'),record_journal=False)


def opening(scenario, seed):
    game = engine(scenario)
    rules = json.loads((ROOT/PROTOCOL['opening']).read_text())
    game.command('new',dict(rules,seed=seed,transport_infrastructure_rules_version=0),0)
    return game.export_save(compact=True)


def run(scenario, saved, version, directory, *, turns, capture=True, timing=0):
    game=engine(scenario)
    game.load_save(saved,0)
    wharf.initialize(game,game.state,version)
    if timing:
        grain_timing.configure(game.state, timing)
    game.validate(game.state)
    extension=game.state.extension
    assert extension[scheduler.FIELD]==30412 and extension['ai_logistics_strategy_version']==212
    assert transport_capacity.enabled(game.state,'double_dispatch') and 'personnel_reservation_rules_version' not in extension
    directory.mkdir(parents=True,exist_ok=False)
    recorder=Recorder()
    normalized=game.to_dict()
    normalized['extension'].pop(wharf.FIELD)
    if timing:
        del normalized['extension'][grain_timing.FIELD], normalized['extension'][grain_timing.POOL]
    initial=digest(normalized)
    completed=0
    with (ExitStack() as stack, gzip.open(directory/'events.jsonl.gz','wt',encoding='utf-8',compresslevel=3) as output):
        if capture:
            recorder.install(stack)
        for _ in range(turns):
            if game.state.phase=='finished':
                break
            with recorder.audit.command(game,'observe_turn') if capture else nullcontext():
                game.command('observe_turn',{},game.revision)
            completed+=1
            if recorder.audit.errors:
                raise ValueError('City ledger disagrees with a committed command')
            state=game.state
            # Exclude only the wharf rule selector when comparing campaign domains.
            domain=game.to_dict()
            domain['extension'].pop(wharf.FIELD)
            if timing:
                domain['extension'].pop(grain_timing.FIELD)
                domain['extension'].pop(grain_timing.POOL)
            recorder.append('run','turn',dict(turn=state.turn,year=state.year,month=state.month,day=state.day,
                            world=digest(domain),rng=domain['rng'],battles=state.battle_counter))
            recorder.flush(output)
    write(directory/'terminal.json.gz',game.export_save(compact=True))
    write(directory/'run.json',dict(scenario=scenario,seed=game.state.seed,version=version,
            opening_checksum=saved['checksum'],initial_world=initial,turns=completed,terminal_phase=game.state.phase,
            **({'grain_timing':timing} if timing else {}), catalog_sha256=game.catalog.sha256,backend=backend_status()['engine'],audit=recorder.audit.metrics()))


def pair(arguments):
    scenario,seed,root=arguments
    directory=root/f'{scenario}-{seed}'
    directory.mkdir(parents=True,exist_ok=False)
    saved=opening(scenario,seed)
    write(directory/'opening.json.gz',saved)
    for version in PROTOCOL['versions']:
        run(scenario,saved,version,directory/str(version),turns=PROTOCOL['turn_limit'])
    return directory.name


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['discovery','holdout'])
    p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,default=5)
    args=p.parse_args()
    if os.environ.get('PYTHONHASHSEED')!='0' or backend_status()['engine']!='rust':
        p.error('Use PYTHONHASHSEED=0 and MARCH_CORE_BACKEND=rust for the registered matrix')
    tasks=[(scenario,seed,args.output) for seed in PROTOCOL[args.stage+'_seeds'] for scenario in PROTOCOL['scenarios']]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for finished in pool.map(pair,tasks):
            print(finished,flush=True)


if __name__=='__main__':
    main()
