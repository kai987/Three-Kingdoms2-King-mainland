"""Evaluate rejection boundaries and a failed local trade using the controlled save."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import replace
import gzip
import json
from pathlib import Path

from v3075_controlled import bids, engine
from v3075_screen import write
from remake import command_books, grain_market, grain_units, logistics
from remake import personnel_reservation as rules, transport_coordination

p=ArgumentParser()
p.add_argument('save',type=Path)
p.add_argument('output',type=Path)
args=p.parse_args()
save=json.loads(gzip.decompress(args.save.read_bytes()))
matrix={}
for scenario in ('valid','expired','late_receipt','no_local','underpaid','payroll_gold','physical_grain',
                 'other_urgent_actor','other_urgent_grain','one_book','unsafe_source','insufficient_source_floor',
                 'no_last_slot','well_staffed_front','stale_local_quote'):
    game=engine()
    game.load_save(save,0)
    state=game.state
    rules.configure(state,3075)
    with grain_units.using(state):
        plan,op,choices=bids(game)
        local,regional,peer=choices
        source=state.cities[regional.source]
        target=state.cities[local.target]
        policy=logistics._pool(state)['cities'][source.id]['policy']
        books=command_books.remaining(state,'wei')
        if scenario=='expired':
            late=replace(regional.demand,original=op.now)
            regional,local=replace(regional,demand=late),replace(local,demand=late)
        elif scenario=='late_receipt': local=replace(local,arrival=op.now+10)
        elif scenario=='underpaid': local=replace(local,load=local.load-1)
        elif scenario=='payroll_gold': plan.budgets[target.id]['wage_gold']=target.gold
        elif scenario=='physical_grain': plan.budgets[target.id]['reserved_grain']=target.grain
        elif scenario=='other_urgent_actor': peer=replace(peer,escorts=local.escorts)
        elif scenario=='other_urgent_grain': peer=replace(peer,load=target.grain)
        elif scenario=='one_book': books=1
        elif scenario=='unsafe_source': plan.budgets[source.id]['threatened']=True
        elif scenario=='insufficient_source_floor': policy['reserve_grain']=source.grain
        elif scenario=='no_last_slot': policy['reserve_officers']-=1
        elif scenario=='well_staffed_front': policy['target_city']='wudu'
        elif scenario=='stale_local_quote':
            # A stale offered price is a constructed service failure. The market has not debited anything.
            local=replace(local,gold=local.gold+1)
        choices=[regional,peer] if scenario=='no_local' else [regional,local,peer]
        before=game.export_save(compact=True)
        alt=rules.compare(game,state,regional,choices,plan,op.now,books)
        assert game.export_save(compact=True)==before
        row=dict(eligible=bool(alt),comparison_read_only=True)
        assert bool(alt)==(scenario in ('valid','stale_local_quote'))
        if scenario=='stale_local_quote':
            events=[]
            def observed(name,item):
                if name in ('dispatch','dispatch_failed','personnel_reservation'):
                    events.append(dict(event=name,**item))
            own=target.gold,target.grain,grain_market.row(state,target.id)['stock']
            with transport_coordination.observing(observed):
                assert transport_coordination._try_recovery(game,state,choices,books,0,op,Counter(),set(),plan)
            assert [r['event'] for r in events]==['dispatch_failed','dispatch']
            assert events[0]['books_used']==0 and events[1]['channel']=='regional' and events[1]['books_used']==2
            assert not state.extension['travel']['marches']
            assert own==(target.gold,target.grain,grain_market.row(state,target.id)['stock'])
            game.validate(state)
            row.update(events=events,local_debit=0,transfers=0)
        matrix[scenario]=row
write(args.output,matrix)
