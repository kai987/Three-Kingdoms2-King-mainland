"""Use the same serialized starts and timing boundaries as Map 2.26."""
from pathlib import Path
import json
import os
import statistics
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = ROOT.parent/'ci-full-226'
BASE = 'e3e4b0fdc2ae88976e14d1f90ce6c0e8ff302eb7'
LAB = ROOT/'build/governance'
SOURCE = HERE.parent/'map-226'
sys.path.insert(0, str(SOURCE))
from turns import CASES, sample

def profile():
    import cProfile, pstats
    sys.path.insert(0, str(Path.cwd()/'source'))
    sys.path.insert(0, str(HERE.parent/'map-225'))
    from check import RULES, SEED, CampaignSession
    p=cProfile.Profile()
    for scenario, full in CASES:
        session=CampaignSession([Path('game/data/campaigns')/(scenario+'.json')], record_journal=False)
        session.command('new',dict(seed=SEED, faction='observer', full_world=full, **RULES),0)
        with p:
            for _ in range(3):
                session.command('observe_turn',{},session.revision)
                session.export_save(compact=True)
    for (path,_,func), v in sorted(pstats.Stats(p).strip_dirs().stats.items()):
        if (path,func) in {
            ('route_network.py','denied'),('route_network.py','attack_denied'),
            ('battle_grid.py','_action_reason'),('battle_grid.py','_unit'),
            ('tactical_ai.py','expected_attack'),('tactical_ai.py','legal_tactics'),
            ('travel.py','_known_routes'), ('military_budget.py','budgets'),
            ('faction_economy.py','plan'), ('travel.py','_resolve_ai_battle'),
            ('logistics.py','_fronts'), ('city_economy.py','absent_troops'),
            ('market_pricing.py','snapshot'), ('facilities.py','_prevention_quote'),
            ('diplomacy_ai.py','_frontiers'), ('strategic_ai.py','run'),('battle_grid.py','_tactic_distances')}:
            print(path,func,v[1],round(v[3],4))

def report(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    python = 'ns' in rows[0]
    cases = [s for s, _ in CASES]
    turns = [2, 3, 4] if python else [1, 2, 3]
    fields = ('view', 'save', 'initial', 'rng', 'world') if python else ('view', 'save')
    seen = {}
    assert len(rows) == 54
    for version in ('base', 'new'):
        for i in range(3):
            for scenario in cases:
                take = [r for r in rows if (r['version'], r['run'], r['scenario']) == (version, i, scenario)]
                assert [r['turn'] for r in take] == turns
                for r in take:
                    key = r['scenario'], r['turn']
                    values = tuple(r[k] for k in fields)
                    assert seen.setdefault(key, values) == values, (key, version, i)
    assert len(seen) == 9
    for field in (['ns'] if python else ['commandMs', 'ms']):
        for group in [*cases, 'first', 'all']:
            def avg(version, run):
                values = [r[field] for r in rows if r['version'] == version and r['run'] == run
                          and (group in ('all', r['scenario']) or (group == 'first' and r['turn'] == turns[0]))]
                assert len(values) == (9 if group == 'all' else 3)
                return statistics.mean(values) / (1e6 if python else 1)
            a, b = (statistics.median(avg(v, i) for i in range(3)) for v in ('base', 'new'))
            print('pythonMs' if python else 'browser-' + field, group, round(a, 2), round(b, 2), round(100*(1-b/a), 2))


if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='profile':
        profile()
    elif mode=='sample':
        sample(LAB,*sys.argv[2:])
    elif mode=='report':
        for name in ('turns','web'):
            report(HERE/(name+'.jsonl'))
    elif mode=='run':
        old=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else OLD
        assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=old).decode().strip()==BASE
        env=dict(os.environ,PYTHONHASHSEED='0',MARCH_CORE_BACKEND='python',PYTHONPATH='')
        LAB.mkdir(parents=True,exist_ok=True)
        output=LAB/'turns.jsonl'
        with output.open('wb') as log:
            for i in range(3):
                versions=[('base',old),('new',ROOT)]
                for v,cwd in (versions[::-1] if i%2 else versions):
                    subprocess.run([sys.executable,'-B',HERE/'measure.py','sample',v,str(i)],
                                   cwd=cwd,env=env,stdout=log,check=True)
        report(output)
    else:
        raise ValueError(mode)
