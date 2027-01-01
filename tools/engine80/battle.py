"""Time the complete ordered AI candidate list, including prices and legal actions."""
import hashlib
import json
import sys
from pathlib import Path
from time import perf_counter_ns

import remake
from remake import tactical_ai, march_core
from test_remake_battle_grid import fixture, position, grid, TACTICS

arm=sys.argv[1]
root=Path('build/engine80/base') if arm=='control' else Path('.')
assert Path(tactical_ai.__file__).resolve().is_relative_to(root.resolve()/'source')
assert march_core.enabled()
_, state, battle=fixture(8,6)
row=battle['extended']['tactical']
row['map_id']='gis-0'
for i in range(5):
    for own,foe in (grid.SIDES,grid.SIDES[::-1]):
        row['side']=own
        for points in (1,13,30):
            row['points'][own]=points
            position(battle,101,15+points%3,10)
            battle['attackers'][1]['troops']=599+int(points>1)
            start=perf_counter_ns()
            choices=tactical_ai.candidates(state,battle,own,foe,'water',TACTICS,depth=0)
            elapsed=perf_counter_ns()-start
            digest=hashlib.sha256(json.dumps(choices,sort_keys=True).encode()).hexdigest()
            print(json.dumps(dict(arm=arm,trial=i,side=own,points=points,
                                  count=len(choices),digest=digest,ns=elapsed)))
