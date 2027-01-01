"""Compare internal snapshots of the exact same immutable roads and directed legs."""
import json
import pickle
from time import perf_counter_ns as ns

from inputs import session
from remake import ai_core
from remake.view_transport import copy_json

s = session(1)
data = s.game.catalog.data
routes = s.game._known_routes(s.game.state)
legs = ai_core.invoke('restore_route_legs', data=data, routes=routes, both_directions_month=1)
for name,values in [('roads',routes), ('legs',legs)]:
    for i in range(6):
        for op in (('recursive','bulk') if i%2 else ('bulk','recursive')):
            start=ns()
            clone = copy_json(values) if op=='recursive' else pickle.loads(pickle.dumps(values,protocol=5))
            elapsed=ns()-start
            assert clone == values and clone is not values
            print(json.dumps(dict(data=name,trial=i,method=op,ns=elapsed)))
