"""Alternate paired grid previews, excluding setup, telemetry and warm-up."""
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
import time
from unittest.mock import patch

from checks import fresh
from test_remake_battle_grid import fixture
from remake import battle_allegiance, battle_grid as grid, tactical_ai

BASE='e97d8d07d61c2ce0ea218ff2413715f777c5c101'
N=40


def baseline(module):
    path=Path(module.__file__)
    src=subprocess.check_output(['git','show',BASE+':source/remake/'+path.name])
    ns=dict(__package__='remake',__name__='remake.baseline',__file__=str(path))
    exec(compile(src,str(path),'exec'),ns)
    print(path.name,sha256(src).hexdigest())
    return ns


old=baseline(grid)
previous=baseline(battle_allegiance)['reason']


def run(label,args):
    game,state,battle=args
    original=deepcopy(battle)
    current=grid.view(*args)
    digest=sha256(json.dumps(current,sort_keys=True).encode()).hexdigest()
    print(label,'view',digest)
    timings=[[],[]]
    for trial in range(3):
        for which in ((0,1) if trial%2==0 else (1,0)):
            with (nullcontext() if which else patch.object(battle_allegiance,'reason',previous)):
                project=grid.view if which else old['view']
                assert current==project(*args)
                if trial==0:
                    with patch.object(tactical_ai,'_caster_target_reason',wraps=tactical_ai._caster_target_reason) as cast, \
                            patch.object(grid,'_tactic_distances',wraps=grid._tactic_distances) as dist:
                        assert current==project(*args)
                        print(['before','after'][which],'eligibility',cast.call_count,'distance',dist.call_count)
                start=time.perf_counter_ns()
                for _ in range(N):
                    observed=project(*args)
                elapsed=time.perf_counter_ns()-start
                assert current==observed and battle==original
                print(trial,['before','after'][which],N,elapsed,'ns')
                timings[which].append(elapsed)
    a,b=[statistics.median(t)/N for t in timings]
    print('median_us',round(a/1000,2),round(b/1000,2),'reduction_pct',round(100*(1-b/a),2))


session=fresh()
before=session.export_save()
run('GIS 2026',(session,session.state,session.state.battle))
assert session.export_save()==before
run('original 10x10',fixture(10,10))
