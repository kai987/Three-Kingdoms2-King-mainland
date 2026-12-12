"""Capture the actual identifier stream in a separate disposable worker.
No identifiers leave this worker. Time the stream separately after each turn.
"""
import json
import sys
from collections import Counter
from time import perf_counter
from remake import officers

original = officers.is_generated_ref
original_sort = officers.ref_sort_key
stream = []
keys = []
origins = Counter()

def traced(value):
    if sys._getframe(1).f_code is original_sort.__code__:
        return original(value)
    stream.append(value)
    frame = sys._getframe(1)
    origins[(frame.f_code.co_filename.rsplit('/',1)[-1], frame.f_code.co_qualname)] += 1
    return original(value)

def traced_sort(value):
    keys.append(value)
    return original_sort(value)

def start_probe():
    keys.clear()
    stream.clear()
    origins.clear()
    for name, module in tuple(sys.modules.items()):
        if name.startswith('remake.') and module is not None:
            for attr, obj in tuple(vars(module).items()):
                if obj is original:
                    setattr(module, attr, traced)
                elif obj is original_sort:
                    setattr(module, attr, traced_sort)

def stop_probe():
    identifiers = Counter(x for x in stream + keys if type(x) is str and original(x))
    expected = sum(identifiers.values())
    times = []
    for _ in range(5):
        start = perf_counter()
        actual = sum(map(original, stream))
        actual += sum(key[0] for key in map(original_sort,keys))
        times.append(round(1000*(perf_counter()-start),3))
        assert actual == expected
    return json.dumps(dict(checks=len(stream)+len(keys),sorts=len(keys), generated=expected, distinct=len(identifiers),
                           replay_ms=times, callers=[[*k,v] for k,v in origins.most_common(15)]))
