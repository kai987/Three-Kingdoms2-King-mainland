"""One diagnostic worker. No changes to production, thresholds or simulation data."""
import gc
import json
import sys
from time import perf_counter
from functools import wraps
from remake import browser_runtime, campaign, session, view_transport

_stats = {}
_collections = []


def callback(event, info):
    global _start
    if event == 'start':
        _start = perf_counter()
    else:
        _collections.append([info['generation'], info['collected'], (perf_counter()-_start)*1000])


def watch(obj, key):
    method = getattr(obj, key)
    @wraps(method)
    def wrapped(*args, **kwargs):
        start = perf_counter()
        try:
            return method(*args, **kwargs)
        finally:
            _stats[key] = _stats.get(key, 0) + (perf_counter()-start)*1000
    setattr(obj, key, wrapped)


def collect():
    result = dict(phases=dict(_stats), gc_count=list(gc.get_count()),
                  thresholds=list(gc.get_threshold()), blocks=sys.getallocatedblocks(),
                  python_gc_ms=sum(row[2] for row in _collections),
                  collections=[sum(r[0]==i for r in _collections) for i in range(3)],
                  collected=sum(r[1] for r in _collections))
    _collections.clear()
    _stats.clear()
    return json.dumps(result)


for obj, names in [(browser_runtime.BrowserRuntime, ('_dispatch',)),
                   (browser_runtime, ('_encode',)),
                   (campaign.Campaign, ('_observe_turn', '_ai', 'view', 'validate')),
                   (session.CampaignSession, ('_decorate_view',)),
                   (view_transport.ViewTransport, ('pack',))]:
    for name in names:
        watch(obj, name)
gc.callbacks.append(callback)
