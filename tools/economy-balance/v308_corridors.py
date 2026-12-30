"""Fixed 227 corridor comparisons. Discretionary actions outside the studied services are paused."""
from argparse import ArgumentParser
from contextlib import ExitStack
from pathlib import Path

from v308_pairs import LINES, opening, restore, write
from remake import command_books, domestic, faction_economy, grain_units, logistics, logistics_strategy, treasures
from remake import transport_capacity, transport_coordination as scheduler, transport_demands, transport_infrastructure as wharf
from remake.campaign import digest


def prepare(line):
    origin, target = line
    owner = {'fuling':'shu','cangwu':'wu','wei':'wei'}[origin]
    g = opening('observer')
    s = g.state
    city, end = (s.cities[k] for k in line)
    assert city.owner == end.owner == owner
    moved = []
    # Two historical origins have an empty roster. Label preparation explicitly:
    # transfer existing allied personnel on the opening fixture without changing troop totals.
    for donor in sorted(s.cities.values(), key=lambda c: (-len(c.roster.officer_ids), c.id)):
        if len(city.roster.officer_ids) >= 5:
            break
        if donor.owner != owner or donor.id in line:
            continue
        for person in logistics._eligible(g,s,donor,automatic=True):
            if len(city.roster.officer_ids) >= 5:
                break
            donor.roster.officer_ids.remove(person)
            city.roster.officer_ids.append(person)
            moved.append([person,donor.id,city.id])
    domestic.synchronize(g,s)
    treasures.synchronize(g,s)
    with grain_units.using(s):
        logistics.prepare_ai(g,s,owner)
        policy=logistics._pool(s)['cities'][origin]['policy']
        policy['enabled']=True
        plan=faction_economy.plan(g,s,owner,granary=True,coordinated=True)
        due=plan.cities[target].timeline[0][1]
    initial=end.grain
    end.grain=due+45
    city.grain+=initial-end.grain
    g.validate(s)
    return g.export_save(compact=True),dict(owner=owner,people=moved,source=origin,target=target,
            target_opening=initial,target_prepared=end.grain,transferred_grain=initial-end.grain)


def advance(g):
    s=g.state
    with grain_units.using(s):
        g._complete_turn(s)
        g._reconcile_factions(s)
        wharf.synchronize(g,s)
        if s.phase=='arrivals':
            g._arrivals(s,{})
        # The observer's externally committed boundary is the strategy menu.
        s.phase='city'
    g.validate(s)


def quotes(g, facts):
    s=g.state
    owner, target=facts['owner'],facts['target']
    p=faction_economy.plan(g,s,owner,coordinated=True,granary=True)
    f=p.cities[target]
    return dict(turn=s.turn,gaps=f.gaps,receipts=getattr(f,'wharf_receipts',{}),ordinary=f.receipts,
                first=f.first_missing,stock=s.cities[target].grain)


def paired(saved, facts, version, out, *, scheduled):
    g=restore(saved,version)
    s=g.state
    owner,a,b=facts['owner'],facts['source'],facts['target']
    route=f'{a}:{b}:river'
    rows=[]

    def event(channel):
        def record(kind,row):
            if channel=='meal' and (kind!='city_meal_settled' or row['city'] not in (a,b)):
                return
            if channel=='scheduler' and (kind not in ('dispatch','dispatch_failed','receipt')
                    or row.get('target')!=b): return
            rows.append(dict(stream=channel,event=kind,**row))
        return record

    with ExitStack() as ctx:
        for service,channel in ((wharf,'wharf'),(scheduler,'scheduler'),(transport_capacity,'convoy'),
                                (logistics_strategy,'meal')):
            ctx.enter_context(service.observing(event(channel)))
        s.phase='ai'
        with grain_units.using(s):
            rows.append(dict(event='before',**quotes(g,facts)))
            if scheduled:
                scheduler.run(g,s,owner,'urgent')
                wharf.consider_ai(g,s,owner)
            else:
                # Study a genuine shipment already ordered, then re-enter 30412.
                amount=810
                if version:
                    q=wharf.quote(g,s,owner,route,a,[amount],90,automatic=True)
                    assert not q['blocked'],q
                    wharf.execute(g,s,dict(action='dispatch',id=1,route=route,source=a,
                                          batches=[amount],deadline=90,escort=q['escort']),owner)
                else:
                    src=s.cities[a]
                    pol=logistics._pool(s)['cities'][a]['policy']
                    who=wharf._people(g,s,src,pol,g._march_ids(s),automatic=True)[0]
                    logistics.dispatch(g,s,dict(source=a,target=b,officers=[who],route_mode='river',
                        cargo=dict(logistics._empty_cargo(),grain=amount)),owner)
                rows.append(dict(event='after_dispatch',**quotes(g,facts)))
                scheduler.run(g,s,owner,'urgent')
        s.phase='city'
        g.validate(s)
        branch=None
        def next_turn(game, index):
            if index:
                state=game.state
                state.phase='ai'
                with grain_units.using(state):
                    scheduler.run(game,state,owner,'urgent')
                    wharf.consider_ai(game,state,owner)
                state.phase='city'
            advance(game)

        for step in range(12):
            next_turn(g,step)
            if branch is not None:
                # A second, silent run from the compact checkpoint must exactly converge.
                with wharf.observing(None),scheduler.observing(None),transport_capacity.observing(None),logistics_strategy.observing(None):
                    next_turn(branch,step)
                assert digest(branch.to_dict())==digest(g.to_dict())
            if step==0:
                mid=g.export_save(compact=True)
                write(out/'mid.json.gz',mid)
                branch=restore(mid,0)
        rows.append(dict(event='closing',turn=s.turn,world=digest(g.to_dict()),rng=g.to_dict()['rng'],
            open_wharves=[j['id'] for j in wharf.jobs(s)],
            open_convoys=[c['id'] for c in logistics._pool(s)['convoys']],restored_turns=step))
    write(out/'events.json.gz',rows)
    write(out/'terminal.json.gz',g.export_save(compact=True))
    return rows


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('origin',choices=[a for a,_ in LINES])
    parser.add_argument('versions',nargs='+',type=int)
    args=parser.parse_args()
    saved,facts=prepare(next(line for line in LINES if line[0]==args.origin))
    base=args.output/args.origin
    base.mkdir(parents=True,exist_ok=True)
    write(base/'opening.json.gz',saved)
    write(base/'fixture.json',facts)
    for mode in ('scheduled','ordered'):
        for version in args.versions:
            out=base/f'{mode}-{version}'
            out.mkdir(exist_ok=False)
            paired(saved,facts,version,out,scheduled=mode=='scheduled')
