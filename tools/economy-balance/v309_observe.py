"""Record real city meals, paid march food and receipts at the original destination."""
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import argparse
import gzip
import json
from unittest.mock import patch

from common import TOOL_ROOT, to_json
from remake import ai_rally, logistics_strategy, route_observation, strategic_ai
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write

SPEC = read(TOOL_ROOT/'docs/transfer-city-rations-v309/protocol.json')


class Ledger:
    def __init__(self):
        self.rows = []
        self.purpose = None

    def meal(self, name, row):
        if name == 'city_meal_settled':
            self.rows.append(dict(event='city_meal', **row))
        elif name == 'unit_meal_settled' and row['unit_kind'] == 'march':
            self.rows.append(dict(event='march_meal', **row))

    def install(self, stack):
        stack.enter_context(logistics_strategy.observing(self.meal))
        original = route_observation.march
        def transition(state, row, action, **details):
            original(state, row, action, **details)
            crew = details.get('people', row['officers'])
            self.rows.append(dict(event='march', action=action, turn=state.turn, id=row['id'],
                owner=row['owner'], kind=row['kind'], purpose=self.purpose, source=row['source'],
                target=row['mission']['target'], eta=row['mission']['arrival_turn'],
                declared_eta=row['arrival_turn'], city=details.get('city'), people=list(crew),
                troops=sum(state.officers[i].troops for i in crew), days=row['quote']['days'],
                bag=row['supply']['remaining'], lost=row['supply']['lost']))
        stack.enter_context(patch.object(route_observation,'march',transition))
        for module, name, purpose in [(ai_rally,'stage','offensive_staging'),(ai_rally,'reinforce','front_reinforcement'),
                                      (strategic_ai.StrategicAI,'reinforce','strategic_reinforcement')]:
            fn=getattr(module,name)
            def marked(*args, fn=fn, purpose=purpose, **kwargs):
                prev=self.purpose
                self.purpose=purpose
                try:
                    return fn(*args,**kwargs)
                finally:
                    self.purpose=prev
            stack.enter_context(patch.object(module,name,marked))


def metrics(rows, last_turn):
    totals=Counter()
    transfers={}
    for row in rows:
        event=row['event']
        if event=='city_meal':
            assert row['required_grain']==row['paid_grain']+row['missing_grain']
            totals.update(due=row['required_grain'],paid=row['paid_grain'],missing=row['missing_grain'],
                          short_city_turns=int(row['missing_grain']>0))
        elif event=='march_meal':
            totals.update(march_due=row['required_grain'],march_paid=row['paid_grain'],
                          march_hunger_losses=row['losses'],march_hungry_days=int(row['hunger_day']))
        elif event=='march':
            ident=row['id']
            if row['action']=='departed':
                totals[row['kind']+'_departures']+=1
                if row['kind']=='transfer':
                    assert ident not in transfers
                    transfers[ident]=dict(id=ident,owner=row['owner'],source=row['source'],target=row['target'],
                        purpose=row['purpose'],start=row['turn'],people=row['people'],troops=row['troops'],
                        eta=row['declared_eta'],arrival=None,received_troops=None,last_action='departed')
            elif ident in transfers:
                trip=transfers[ident]
                trip['last_action']=row['action']
                if row['action']=='city_received' and row['city']==trip['target'] and trip['arrival'] is None:
                    trip.update(arrival=row['turn'],received_troops=row['troops'])
    for trip in transfers.values():
        if trip['purpose'] is None:
            continue
        totals['reinforcements']+=1
        if trip['arrival'] is not None:
            totals['received']+=1
            totals['on_time']+=int(trip['arrival']<=trip['eta'])
            totals['late']+=int(trip['arrival']>trip['eta'])
        elif trip['eta']>last_turn:
            totals['not_yet_due']+=1
        else:
            totals['due_unreceived']+=1
    return dict(totals), list(transfers.values())


def natural(out,index,mode, plain=False):
    case=SPEC['holdouts'][index]
    g=engine(case['scenario'])
    rules=read(TOOL_ROOT/'docs/personnel-competition-v3075/opening.json')
    options={}
    if mode!='official': options['monsoon_cargo_rules_version']=3089
    if mode=='30810': options['monsoon_followup_rules_version']=30810
    g.command('new',dict(rules,seed=case['seed'],**options),0)
    folder=out/f"{case['scenario']}-{case['seed']}"/mode
    folder.mkdir(parents=True,exist_ok=True)
    if plain:
        reference=read(folder/'worlds.json')
        for expected in reference:
            g.command('observe_turn',{},g.revision)
            world=g.to_dict()
            assert [g.state.turn,digest(world),world['rng']]==expected
        assert g.export_save(compact=True)==read(folder/'terminal.json.gz')
        to_json(folder/'parity.json',dict(turns=len(reference),identical=True))
        return
    write(folder/'opening.json.gz',g.export_save(compact=True))
    ledger=Ledger()
    worlds=[]
    with ExitStack() as stack:
        ledger.install(stack)
        stream=stack.enter_context(gzip.open(folder/'events.jsonl.gz','wt',encoding='utf8',compresslevel=2))
        for _ in range(case['turns']):
            g.command('observe_turn',{},g.revision)
            world=g.to_dict()
            worlds.append([g.state.turn,digest(world),world['rng']])
            for row in ledger.rows:
                stream.write(json.dumps(row,separators=(',',':'))+'\n')
            ledger.rows.clear()
            if g.state.phase=='finished':break
    write(folder/'terminal.json.gz',g.export_save(compact=True))
    to_json(folder/'worlds.json',worlds)
    with gzip.open(folder/'events.jsonl.gz','rt') as stream:
        measured,trips=metrics(map(json.loads,stream),g.state.turn)
    to_json(folder/'result.json',dict(case,mode=mode,actual_turns=len(worlds),battles=g.state.battle_counter,**measured))
    write(folder/'transfers.json.gz',trips)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('index',type=int,choices=[0,1])
    p.add_argument('mode',choices=['official','3089','30810'])
    p.add_argument('--plain',action='store_true')
    a=p.parse_args()
    natural(a.out,a.index,a.mode,a.plain)
