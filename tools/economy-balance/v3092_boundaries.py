"""Cross-check first and later payable routes and real relief quotes at their legal boundaries."""
import argparse
from pathlib import Path
from unittest.mock import patch
from common import to_json
from remake import army_relief, faction_economy, staging_supply, strategic_granary
from remake import transport_coordination
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v3092_inputs import SPEC
from v3092_quotes import ReturnQuotes


def relief(game,state,row):
    owner=row['owner']
    planner=army_relief.Planner(game,state,owner,coordinated=True)
    need=planner.demands[row['id']]
    plan=faction_economy.plan(game,state,owner,granary=strategic_granary.enabled(state),coordinated=True)
    quotes=[]
    failures={}
    for key,budget in plan.budgets.items():
        if not state.extension['logistics']['cities'][key]['policy']['enabled']:
            failures[key]='disabled'
            continue
        choices,why=planner.candidates(state.cities[key],budget=budget,targets={row['id']})
        failures[key]=why
        for c in choices:
            k=c['relief']
            quotes.append(dict(source=key,city=c['city'],escorts=c['officers'],load=c['max_grain'],
                               estimated=k['estimated_net'],meeting=k['eta_tick'],
                               conservative=c.get('conservative_eta',k['eta_tick']),rations=c['cost_grain']))
    return dict(turn=state.turn,phase=state.phase,deadline=need.deadline,required=need.required,
                existing=list(planner.estimates(row['id'])),offers=quotes,blocked=failures)


def run(root,folder,case):
    inputs=root/'checkpoints'/case['name']
    g=engine(case['scenario'])
    g.load_save(read(inputs/'checkpoint.json.gz'),0)
    summary=read(root/'fixed'/case['name']/'normal/run.json')
    ref={t['turn']:t for t in summary['turns']}
    original_offer=staging_supply.refill_budget
    original_return=g._execute_supply_retreat
    original_turn=transport_coordination.run
    seen=set()
    details=[]
    focused=False
    def at_node(s,row,key,whole,when):
        pos=whole['path'].index(key)
        if key==whole['path'][-1]:return
        q=g._quote(whole['path'][pos:],whole['routes'][pos:])
        checker=ReturnQuotes(g,s,row,key,q['path'][-1])
        out,alt=checker.compare(q,detailed=True)
        details.append(dict(stage=when,**out))
    def returning(s,row,here,dest,q,reason):
        nonlocal focused
        watch=row['id']==case['id'] and s.turn==case['decision']
        if watch:
            pre=digest(g.to_dict(s))
            # A later node can be inspected using the original, known strength.
            # With a first segment already unfunded, no leftover integer grain is promised.
            hypothetical={**row,'supply':dict(row['supply'],remaining=0,credit_units=0)}
            for key in q['path'][1:-1]:
                if s.cities[key].owner==row['owner']:at_node(s,hypothetical,key,q,'departure_suffix')
            assert pre==digest(g.to_dict(s))
        result=original_return(s,row,here,dest,q,reason)
        if watch:
            focused=True
            pre=digest(g.to_dict(s))
            details.append(dict(stage='successor_relief',**relief(g,s,row)))
            assert pre==digest(g.to_dict(s))
        return result
    def allowance(game,s,city,army,route_day,stock,meals,**kwargs):
        result=original_offer(game,s,city,army,route_day,stock,meals,**kwargs)
        if focused and army==case['id'] and city.id not in seen:
            row=next((m for m in s.extension['travel']['marches'] if m['id']==army),None)
            if row and row['status']=='returning' and city.id in row['quote']['path'][1:-1]:
                seen.add(city.id)
                pre=digest(g.to_dict(s))
                at_node(s,row,city.id,row['quote'],'actual_relay')
                details[-1]['actual_allowed_stock']=result[0]
                assert pre==digest(g.to_dict(s))
        return result
    def scheduler(game,s,owner,phase):
        if focused and phase=='urgent' and 'urgent' not in seen:
            row=next((m for m in s.extension['travel']['marches'] if m['id']==case['id'] and m['owner']==owner),None)
            if row and row['status']=='returning':
                seen.add('urgent')
                pre=digest(g.to_dict(s))
                details.append(dict(stage='next_legal_AI_pass',**relief(g,s,row)))
                assert pre==digest(g.to_dict(s))
        return original_turn(game,s,owner,phase)
    with patch.object(g,'_execute_supply_retreat',returning),patch.object(staging_supply,'refill_budget',allowance),patch.object(transport_coordination,'run',scheduler):
        while g.state.turn<=case['end']:
            g.command('observe_turn',{},g.revision)
            world=g.to_dict()
            assert digest(world)==ref[g.state.turn]['world'] and world['rng']==ref[g.state.turn]['rng']
    to_json(folder/(case['name']+'.json'),details)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('case',choices=[r['name'] for r in SPEC['cases']])
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    run(a.root,a.output,next(r for r in SPEC['cases'] if r['name']==a.case))
