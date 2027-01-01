from inputs import session
from remake import ai_core
from collections import Counter
from time import perf_counter_ns
import json
import sys

invoke = ai_core.invoke
keys = dict(restore_route_legs='routes', city_grain_forecasts='cities',
            supply_forest='sources', supply_weather='routes', survey_paths='actors')
def monitor(op, **kw):
    key = keys.get(op)
    n = len(kw[key]) if key else 0
    start = perf_counter_ns()
    try:
        return invoke(op, **kw)
    finally:
        counts[op, n] += 1
        timings[op,n] += perf_counter_ns() - start
ai_core.invoke = monitor
for index in (0, 1):
    counts, timings = Counter(), Counter()
    s = session(index)
    for _ in range(int(sys.argv[1])):
        s.command('observe_turn', {}, s.revision)
    print(json.dumps([[op,n,c,timings[op,n]] for (op,n),c in sorted(counts.items())]), flush=True)
