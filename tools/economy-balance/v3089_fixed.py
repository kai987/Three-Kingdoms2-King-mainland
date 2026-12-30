"""Same-save isolated inbound-credit intervention for the original Xuantu order."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import (command_books, faction_economy, grain_market, grain_units, granary_demand,
                    logistics, logistics_strategy, market_pricing, strategic_granary, transport_capacity,
                    transport_coordination)
from remake.campaign import digest
from remake.monsoon_cargo import arrival_range
from v3081_observe import engine
from v3086_results import read
from v3089_natural import SPEC


def authentic(root, filename):
    path=root/'raw/input'/filename
    sums=dict(line.split('  ',1)[::-1] for line in (root/'SHA256SUMS').read_text().splitlines())
    assert hashlib.sha256(path.read_bytes()).hexdigest()==sums[path.relative_to(root).as_posix()]
    return read(path)


def trial(root, out, bound, start, end):
    game=engine('227-02')
    game.load_save(authentic(root,f'turn-{start}.json.gz'),0)
    if bound=='candidate':
        from remake import monsoon_cargo
        monsoon_cargo.configure(game.state,monsoon_cargo.VERSION)
        game.validate(game.state)
    reference={r['step']:r for r in authentic(root,'matched.json')}
    def record_city(state):
        city=state.cities['xuantu']
        plan=faction_economy.plan(game,state,city.owner,granary=True,coordinated=True)
        forecast=plan.cities[city.id]
        return dict(turn=state.turn,stock=city.grain,gold=city.gold,owner=city.owner,
            market=deepcopy(grain_market.row(state,city.id)),books=command_books.remaining(state,city.owner),
            orders=[deepcopy(r) for r in strategic_granary.pool(state)['orders'].values() if r['target']==city.id],
            timeline=forecast.timeline,receipts=forecast.convoy_receipts,missing=forecast.gaps)
    steps=[]
    real=logistics.inbound_grain

    def credit(g,row,state=None):
        amount=real(g,row,state)
        if row.get('strategic')==289 and row['id']==260 and row['target']=='xuantu' and not row['delivery_done']:
            voyage=row['journeys'][-1]
            if not logistics._arrived(voyage):
                interval=arrival_range(voyage['quote'],amount)
                if interval and bound in ('low','high'):
                    return interval[bound]
        return amount

    with patch.object(logistics,'inbound_grain',credit):
        for step in range(start+1,end+1):
            events=[]
            def append(kind,r):
                if kind=='city_meal_settled' and r['city']=='xuantu' or kind=='stock_flow' and (
                    r.get('city')=='xuantu' or r.get('payer')=='xuantu') or kind in (
                    'departure','delivery','demand','dispatch','dispatch_failed','candidate','receipt') and (
                    r.get('target')=='xuantu' or r.get('demand_target')=='xuantu'):
                    item=dict(event=kind,row=deepcopy(r))
                    events.append(item)
            with grain_units.using(game.state):
                before=record_city(game.state)
            commit=transport_coordination._commit
            def decision(g,state,row):
                relevant=row.target=='xuantu' or row.demand.target=='xuantu'
                if relevant:
                    payer=state.cities[row.source]
                    domain=g.to_dict(state)
                    domain['extension'].pop('monsoon_cargo_rules_version',None)
                    detail=dict(turn=state.turn,sha_before=digest(domain),rng_before=domain['rng'],
                        source=row.source,target=row.target,channel=row.channel,escort=row.escorts,load=row.load,
                        buyer_grain_before=payer.grain,buyer_gold_before=payer.gold,
                        books_before=command_books.remaining(state,row.demand.owner))
                result=commit(g,state,row)
                if relevant:
                    detail.update(accepted=result[0],posted_reason=result[2],buyer_grain_after=payer.grain,
                        buyer_gold_after=payer.gold,books_after=command_books.remaining(state,row.demand.owner))
                    events.append(dict(event='actual_decision',row=detail))
                return result
            with ExitStack() as stack:
                stack.enter_context(patch.object(transport_coordination,'_commit',decision))
                for module in (logistics_strategy,market_pricing,transport_capacity,transport_coordination):
                    stack.enter_context(module.observing(append))
                game.command('observe_turn',{},game.revision)
            world=game.to_dict()
            matched=(digest(world),world['rng'])==(reference[step]['world'],reference[step]['rng'])
            if bound=='original':assert matched,step
            with grain_units.using(game.state):
                after=record_city(game.state)
            steps.append(dict(step=step,matched=matched,world=digest(world),rng=world['rng'],
                before=before,after=after,events=events))
    to_json(out,steps)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('out',type=Path)
    p.add_argument('bound',choices=['original','low','high','candidate'])
    p.add_argument('--start',type=int,default=SPEC['case']['start'])
    p.add_argument('--end',type=int,default=SPEC['case']['end'])
    a=p.parse_args();trial(a.root,a.out,a.bound,a.start,a.end)
