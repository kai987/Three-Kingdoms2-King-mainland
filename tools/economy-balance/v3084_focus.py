"""Trace legal node access, garrisons, officers and dated relief for the first loss."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack

from v3084_compare import Ledger, first_gap, focal_meals
from v3084_replay import CONFIG, Path, engine, read, write, wharf, grain_timing, normalize
from remake import command_books, historical_campaigns, logistics_strategy, transport_coordination


def observe(task):
    archive,raw,out,sc,version,first,subjects=task
    case=f"{sc}-{CONFIG['seed']}"
    game=engine(sc)
    game.load_save(read(archive/'raw/holdout'/case/'opening.json.gz'),0)
    wharf.initialize(game,game.state,3043)
    if version:
        grain_timing.configure(game.state,version)
    owner=CONFIG['cases'][sc]
    ids={k for s in subjects for k in s['meal']['crew']}
    routes={k for s in subjects for k in s['meal']['route']}
    beginning=min(s['meal']['formation'][1] for s in subjects)
    end=min(CONFIG['turns']+1,max([first//10+3]+[s['last_meal']['event_turn']+2 for s in subjects]))
    references=read(raw/case/str(version)/'run.json')['turns']
    tracked={s['meal']['unit_id'] for s in subjects if s['arm']==('right' if version else 'left')}
    attempts,steps=[],[]
    def observe_relief(kind,r):
        key=r.get('demand_target',r.get('target'))
        if r.get('target_kind')=='march' and r.get('owner')==owner and key in tracked:
            attempts.append(dict(kind=kind,**r))
        if kind.startswith('relief_') and r.get('army') in tracked:
            attempts.append(dict(event=kind,**r))
    def snapshot():
        state=game.state
        field=state.extension['travel']['marches']
        people=[]
        for ident,off in state.officers.items():
            if str(ident) in ids:
                home=next((c.id for c in state.cities.values() if ident in c.roster.officer_ids),None)
                people.append(dict(id=ident,name=game.person_name(state,ident),faction=off.faction_id,
                    alive=off.alive,roster=home,troops=off.troops,
                    marches=[u['id'] for u in field if ident in u['officers']]))
        cities={}
        for key in sorted(routes):
            c=state.cities.get(key)
            if c:
                cities[key]=dict(owner=c.owner,grain=c.grain,transit=historical_campaigns.transit_allowed(state,owner,c.owner),
                    own_refill=c.owner==owner,books=command_books.remaining(state,c.owner))
        return dict(turn=state.turn,cities=cities,people=people)
    with ExitStack() as stack:
        for module in (logistics_strategy,transport_coordination):
            stack.enter_context(module.observing(observe_relief))
        while game.state.turn<end:
            if game.state.turn>=beginning-2:
                steps.append(snapshot())
            game.command('observe_turn',{},game.revision)
            exp=references[game.state.turn-2]
            assert normalize(game)==(exp['world'],exp['rng'])
        steps.append(snapshot())
    write(out/(case+f'-{version}.json.gz'),dict(first=first,tracked_actual_ids=sorted(tracked),
                                                steps=steps,relief=attempts))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','raw','out'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    jobs=[]
    for sc in CONFIG['cases']:
        folder=a.raw/f"{sc}-{CONFIG['seed']}"
        off,on=Ledger(folder/'0'),Ledger(folder/'3083')
        tick=first_gap(off,on,1,CONFIG['turns']*10,'losses')
        subjects=focal_meals(off,on,tick)
        jobs.extend((a.archive,a.raw,a.out,sc,v,tick,subjects) for v in (0,3083))
    with ProcessPoolExecutor(max_workers=5) as pool:
        list(pool.map(observe,jobs))
