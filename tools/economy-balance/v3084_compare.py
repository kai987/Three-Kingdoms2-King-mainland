"""Match formations by their orders and personnel, then reconcile every loss."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

from v3084_replay import CONFIG
from v3081_analysis import events_at, read, table
from v308_pairs import write


def identity(row):
    owner,turn,source,target,kind,crew=row['formation']
    return owner,turn,source,target,kind,tuple(crew)


class Ledger:
    def __init__(self,path):
        self.run=read(path/'run.json')
        self.decisions=[]
        self.meals=defaultdict(list)
        self.force=defaultdict(list)
        self.lifecycle=defaultdict(list)
        self.orders=[]
        self.battles=[]
        self.changes=[]
        self.dispatches=[]
        with gzip.open(path/'trace.jsonl.gz','rt') as stream:
            for line in stream:
                r=json.loads(line)
                kind=r['event']
                if kind in ('order','dispatch','dispatch_failed','grain_deferred','changed'):
                    self.decisions.append(r)
                if kind=='meal':
                    if r['paid_grain']+r['missing_grain']!=r['required_grain']:
                        raise ValueError('Broken daily meal')
                    self.meals[r['tick']].append(r)
                    self.force[identity(r)].append(r)
                elif kind=='transition':
                    self.lifecycle[r['owner'],r['unit_id']].append(r)
                elif kind=='battle':
                    self.battles.append(r)
                elif kind=='order':
                    self.orders.append(r)
                elif kind=='changed':
                    self.changes.append(r)
                elif kind in ('dispatch','dispatch_failed','grain_deferred'):
                    self.dispatches.append(r)

    def daily(self,tick,measure):
        return sum(r[measure] for r in self.meals.get(tick,()))

    def total(self,measure,start,end):
        return sum(self.daily(t,measure) for t in range(start,end+1))


def first_gap(a,b,start,end,measure):
    return next((t for t in range(start,end+1) if a.daily(t,measure)!=b.daily(t,measure)),None)


def decompose(a,b,start,end):
    groups=Counter()
    for key in a.force.keys()|b.force.keys():
        x=[r for r in a.force.get(key,()) if start<=r['tick']<=end]
        y=[r for r in b.force.get(key,()) if start<=r['tick']<=end]
        totals=[sum(r['losses'] for r in v) for v in (x,y)]
        if not x or not y:
            groups['single_arm_formation']+=totals[1]-totals[0]
            continue
        # Two different field IDs with one birth signature are ambiguous.
        if any(len({r['unit_id'] for r in v})!=1 for v in (x,y)):
            groups['ambiguous']+=totals[1]-totals[0]
            continue
        xt={r['tick']:r for r in x}
        yt={r['tick']:r for r in y}
        for t in xt.keys()|yt.keys():
            if t not in xt or t not in yt:
                groups['different_active_days']+=yt.get(t,{}).get('losses',0)-xt.get(t,{}).get('losses',0)
            else:
                equal_path=(xt[t]['route'],xt[t]['status'],xt[t]['crew'],xt[t]['journey'])==(
                            yt[t]['route'],yt[t]['status'],yt[t]['crew'],yt[t]['journey'])
                if not equal_path:
                    bucket='changed_journey'
                elif (xt[t].get('current_city'),xt[t].get('last_city'))!=(yt[t].get('current_city'),yt[t].get('last_city')):
                    bucket='changed_location'
                elif xt[t].get('city_owner')!=yt[t].get('city_owner'):
                    bucket='changed_node_owner'
                else:
                    bucket='matched_route_day'
                groups[bucket]+=yt[t]['losses']-xt[t]['losses']
    expected=b.total('losses',start,end)-a.total('losses',start,end)
    if sum(groups.values())!=expected:
        raise ValueError('Unreconciled paired exposure')
    return {k:groups[k] for k in ('single_arm_formation','different_active_days','changed_journey','changed_location','changed_node_owner','matched_route_day','ambiguous')}


def alternatives(r,other):
    key=identity(r)
    candidates=[]
    for ident,series in other.force.items():
        common=set(key[-1]) & set(ident[-1])
        if common:
            seen=min(series,key=lambda x:abs(x['tick']-r['tick']))
            candidates.append((ident!=key,-len(common),abs(r['tick']-seen['tick']),str(ident),seen))
    return [dict(formation=z[-1]['formation'],tick=z[-1]['tick'],day_distance=z[2],
                 same_birth=not z[0],shared_crew=-z[1],losses=z[-1]['losses']) for z in sorted(candidates,key=lambda c:c[:4])[:3]]


def focal_meals(a,b,tick):
    if tick is None:
        return []
    result=[]
    for label,arm,other in [('left',a,b),('right',b,a)]:
        for row in arm.meals.get(tick,()):
            if not row['losses']:
                continue
            key=identity(row)
            peer=[r for r in other.force.get(key,()) if r['tick']==tick]
            series=arm.force[key]
            chain=arm.lifecycle[row['owner'],row['unit_id']]
            result.append(dict(arm=label,meal=row, matched_meals=peer,closest_orders=alternatives(row,other),
                first_meal=series[0],last_meal=series[-1],lifecycle=chain,
                endpoint=chain[-1]['action'] if chain else 'unobserved', last_refill=row['last_draw']))
    return result


def matched_loss_receipts(left,right,start,end):
    """All same-birth armies with different casualties on a common date."""
    facts=[]
    for key in sorted(left.force.keys() & right.force.keys()):
        series=[ledger.force[key] for ledger in (left,right)]
        if any(len({r['unit_id'] for r in rows})!=1 for rows in series):
            continue
        x,y=({r['tick']:r for r in rows} for rows in series)
        common=sorted(t for t in x.keys() & y.keys() if start<=t<=end)
        differences=[t for t in common if x[t]['losses']!=y[t]['losses']]
        if not differences:
            continue
        first=differences[0]
        supply_keys=('initial_bag','route','crew','status','city_owner','work','required_grain','paid_grain','received','remaining_rations')
        before=next(t for t in common if t==first or any(x[t][k]!=y[t][k] for k in supply_keys))
        facts.append(dict(formation=x[first]['formation'],first_different_supply_tick=before,
                          differing_loss_days=len(differences),first_loss_tick=first,
                          left_supply=x[before],right_supply=y[before],left_meal=x[first],right_meal=y[first]))
    return facts


def funded_shortfalls(a,b,decision,start,end):
    """Screen suspected direct effects for same formation, location and prior bag.

    A lower draw alone does not prove that the missing grain was legally available.
    Record all comparable underfunded draws at the changed city, including those
    that happen before a later hungry meal on the same mission.
    """
    signals=[]
    cities={decision['source'],decision['target']}
    for key,rows in a.force.items():
        others=b.force.get(key,())
        if not others or any(len({r['unit_id'] for r in arm})!=1 for arm in (rows,others)):
            continue
        by_tick={r['tick']:r for r in others}
        for left in rows:
            t=left['tick']
            right=by_tick.get(t)
            if not (start<=t<=end and right and left['current_city'] in cities and
                    all(left[f]==right[f] for f in ('current_city','status','crew','journey','route','required_grain'))):
                continue
            ref1,ref2=(r['refill'] or {} for r in (left,right))
            draw1,draw2=(x.get('actual_received_grain',0) for x in (ref1,ref2))
            if draw1==draw2:
                continue
            prior=[r['remaining_rations']+r['paid_grain']-n for r,n in [(left,draw1),(right,draw2)]]
            later=[sum(r['losses'] for r in arm if t<=r['tick']<=end) for arm in (rows,others)]
            signals.append(dict(tick=t,formation=left['formation'],city=left['current_city'],
               bags_before=prior,wait_refill=ref1,immediate_refill=ref2,
               subsequent_wait_loss=later[0],subsequent_immediate_loss=later[1],
               same_bag=prior[0]==prior[1],more_draw_and_fewer_losses=draw2>draw1 and later[1]<later[0]))
    return signals


def decision_receipts(ledger,decision,*,changed):
    def match(r):
        if changed:
            return r['event']=='changed' and r['prestate']==decision['prestate']
        return (r['event']=='grain_deferred' and
                all(r[k]==decision[k] for k in ('turn','owner','target','opened','source','channel')))
    index=next(i for i,r in enumerate(ledger.decisions) if match(r))
    return [r for r in ledger.decisions[index+1:] if r['turn']==decision['turn'] and r['owner']==decision['owner']]


def compare(raw,archive,out):
    out.mkdir(parents=True,exist_ok=True)
    pairs,interventions,screen,isolated,receipts,matched=[],[],[],[],[],[]
    for sc,owner in CONFIG['cases'].items():
        folder=raw/f"{sc}-{CONFIG['seed']}"
        off,on=Ledger(folder/'0'),Ledger(folder/'3083')
        city_by_turn=Counter()
        with events_at(archive/'raw/holdout'/folder.name/'3083') as stream:
            for line in stream:
                if b'"event":"city_meal_settled"' in line:
                    r=json.loads(line)['data']
                    city_by_turn[r['settlement_tick']//10]+=r['missing_grain']
        assert sum(city_by_turn.values())==on.run['totals']['city_missing']
        end=CONFIG['turns']*10
        first=first_gap(off,on,1,end,'losses')
        if first is None:
            raise ValueError('Fixed owner loss did not reproduce')
        bills=focal_meals(off,on,first)
        facts=dict(scenario=sc,owner=owner,first_loss_tick=first,first_shortfall_tick=first_gap(off,on,1,end,'missing_grain'),
                   off_first=off.daily(first,'losses'),on_first=on.daily(first,'losses'),
                   first_domain_turn=next((a['turn'] for a,b in zip(off.run['turns'],on.run['turns']) if a!=b),None),
                   off_losses=off.total('losses',1,end),on_losses=on.total('losses',1,end),
                   **decompose(off,on,1,end))
        for tag,arm in [('off',off),('on',on)]:
            days=sum(map(len,arm.meals.values()))
            hungry=arm.total('hunger_day',1,end)
            facts.update({tag+'_unit_days':days,tag+'_hungry_unit_days':hungry,
                          tag+'_hungry_days_per_100':100*hungry/days,tag+'_due':arm.total('required_grain',1,end),
                          tag+'_paid':arm.total('paid_grain',1,end),tag+'_missing':arm.total('missing_grain',1,end)})
        pairs.append(facts)
        matched.extend(dict(case=sc,mode='natural',index=None,**r) for r in matched_loss_receipts(off,on,1,end))
        write(out/(sc+'-first-meals.json'),bills)
        for i,d in enumerate(on.run['decisions']):
            other=Ledger(folder/f'single-{i:02}')
            start=(other.run['start']-1)*10+1
            assert other.run['prestate']==d['prestate'] and other.run['veto_calls']>=1
            receipts.append(dict(scenario=sc,index=i,turn=d['turn'],actor=d['owner'],target=d['target'],
                                 waiting=decision_receipts(on,d,changed=False),
                                 immediate=decision_receipts(other,d,changed=True)))
            gd=first_gap(on,other,start,end,'losses')
            matched.extend(dict(case=sc,mode='single',index=i,**r) for r in matched_loss_receipts(on,other,start,end))
            signals=funded_shortfalls(on,other,d,start,end)
            screen.extend(dict(scenario=sc,intervention=i,**r) for r in signals)
            interventions.append(dict(scenario=sc,owner=owner,index=i,turn=d['turn'],actor=d['owner'],source=d['source'],
                 target=d['target'],opened=d['opened'],prestate=d['prestate'],first_owner_loss_change=gd,
                 first_tick=first, wait_first=on.daily(first,'losses'),
                 immediate_first=other.daily(first,'losses') if first>=start else on.daily(first,'losses'),
                 first_tick_in_fork=first>=start,owner_delta=other.total('losses',start,end)-on.total('losses',start,end),
                 city_delta=other.run['totals']['city_missing']-sum(n for t,n in city_by_turn.items() if t>=d['turn']),
                 **decompose(on,other,start,end)))
            if start<=first:
                pair=[Ledger(folder/f'isolated-{v}-{i:02}') for v in ('wait','now')]
                assert all(arm.run['prestate']==d['prestate'] and arm.run['opening']==other.run['opening'] for arm in pair)
                wait,now=pair
                row=dict(scenario=sc,index=i,turn=d['turn'],actor=d['owner'],city=d['target'],
                         first_tick=first, wait_at_first=wait.daily(first,'losses'), now_at_first=now.daily(first,'losses'),
                         first_loss_delta_tick=first_gap(wait,now,start,end,'losses'),
                         city_delta=now.run['totals']['city_missing']-wait.run['totals']['city_missing'],
                         owner_delta=now.total('losses',start,end)-wait.total('losses',start,end),
                         **decompose(wait,now,start,end))
                isolated.append(row)
                matched.extend(dict(case=sc,mode='isolated',index=i,**r) for r in matched_loss_receipts(wait,now,start,end))
                for sig in funded_shortfalls(wait,now,d,start,end):
                    screen.append(dict(scenario=sc,intervention=i,isolated=True,**sig))
    write(out/'matched-loss-receipts.json',matched)
    write(out/'decision-actions.json.gz',receipts)
    table(out/'isolated-decisions.csv',isolated,list(isolated[0]))
    table(out/'natural-pairs.csv',pairs,list(pairs[0]))
    table(out/'single-decisions.csv',interventions,list(interventions[0]))
    write(out/'comparable-draws.json',screen)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path);p.add_argument('archive',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();compare(a.raw,a.archive,a.out)
