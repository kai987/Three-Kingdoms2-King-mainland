"""Isolated native attribution and checkpoints for economic planning only."""
from collections import Counter, defaultdict
import cProfile
from functools import wraps
from hashlib import sha256
import json
from pathlib import Path
import pstats
import sys

from remake import ai_core, faction_economy as economy, march_core, military_budget
from remake.campaign import Campaign, Catalog

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parent / 'observer-supply-isolation' / 'raw'


def run(root, steps):
    profiler = cProfile.Profile()
    planning = economy.plan
    budget = military_budget.budgets
    forecasts = economy._forecast_batch
    callers = defaultdict(Counter)
    plans = []
    depth = 0

    @wraps(planning)
    def profile_plan(game, state, owner, *args, **kw):
        nonlocal depth
        caller = sys._getframe(1)
        name = caller.f_globals['__name__'].split('.')[-1]+'.'+caller.f_code.co_name
        if not depth:
            profiler.enable()
        depth += 1
        try:
            output = planning(game,state,owner,*args,**kw)
        finally:
            depth -= 1
            if not depth:
                profiler.disable()
        callers[name].update(plans=1,cities=len(output.cities))
        plans.append((name,owner,len(output.cities),sha256(repr(output).encode()).hexdigest()))
        return output

    @wraps(budget)
    def profile_budget(*args, **kw):
        if depth:
            return budget(*args,**kw)
        profiler.enable()
        try:
            result = budget(*args,**kw)
        finally:
            profiler.disable()
        callers['standalone_budget'].update(plans=1,cities=len(result))
        return result

    @wraps(forecasts)
    def profile_batch(game,state,jobs,turns):
        callers['numerical_requests'].update(plans=1,cities=len(jobs))
        return forecasts(game,state,jobs,turns)

    economy.plan = profile_plan
    economy._forecast_batch = profile_batch
    military_budget.budgets = profile_budget
    lib = march_core._load()
    ai_core.install_web(lambda raw:march_core._call_bytes(lib,raw.encode()).decode())
    result = []
    with march_core.using_backend('python'):
        for t in (736,721,181,1):
            reference=json.loads((CONTROL/f'{t}-A.json').read_bytes())
            raw=(root/('735.json' if t==736 else f'inputs/{t-1:03d}.json')).read_bytes()
            assert sha256(raw).hexdigest()==reference['input']
            data = json.loads(raw)
            campaign = Campaign(Catalog(Path('game/data/campaigns')/(data['scenario'][8:]+'.json')),record_journal=False)
            campaign.load_save(data,0)
            for ref in reference['views'][:steps]:
                callers.clear()
                plans.clear()
                profiler.clear()
                campaign.command('observe_turn',{},campaign.revision)
                saved = campaign.export_save()
                assert (saved['checksum'],saved['state']['rng'])==(ref['save'],ref['rng'])
                stats = []
                rows = pstats.Stats(profiler).stats if profiler.getstats() else {}
                for (path,line,func),(_,n,own,total,_) in rows.items():
                    if '/remake/' in path:
                        stats.append([Path(path).stem+'.'+func,n,round(own*1e6),round(total*1e6)])
                result.append(dict(turn=ref['turn'],save=ref['save'],rng=ref['rng'],callers=dict(callers),
                    plans=plans.copy(),calls_own_total_us=sorted(stats,key=lambda r:-r[2])))
    return result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use assertions')
    print(json.dumps(run(Path(sys.argv[1]),int(sys.argv[2])),separators=(',',':')))
