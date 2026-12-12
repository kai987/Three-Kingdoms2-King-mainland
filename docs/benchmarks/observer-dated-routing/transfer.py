"""Instrument the actual Pyodide caller. Store measurements, never payloads."""
from time import perf_counter
import hashlib
import json
from remake import ai_core as ai, travel

supply = travel.TravelCampaign._python_supply_paths
inside = False
web_call, request = ai._web_call, ai._web_request
native = travel.TravelCampaign._native_supply_quotes
quote = travel.TravelCampaign._quote
calls, batches, paths_ms = [], [], []
active = None


class MeasuredJSON:
    @staticmethod
    def dumps(*args,**kw):
        start = perf_counter()
        raw = json.dumps(*args,**kw)
        span['pack_ms'] = 1000*(perf_counter()-start)
        return raw

    @staticmethod
    def loads(raw):
        start = perf_counter()
        reply = json.loads(raw)
        span['unpack_ms'] = 1000*(perf_counter()-start)
        return reply


def bridge(raw):
    start = perf_counter()
    reply = web_call(raw)
    span['bridge_ms'] = 1000*(perf_counter()-start)
    return reply


def measured(**request_args):
    global span
    op = request_args['op']
    span = dict(op=op)
    start = perf_counter()
    result = request(**request_args)
    span['request_ms'] = 1000*(perf_counter()-start)
    if op == 'supply_forest':
        dated = request_args.get('dated')
        span.update(kind='integrated' if dated is not None else 'dense',
                    solved=len(request_args['sources']), nodes=request_args['nodes'])
        if dated is not None:
            span.update(roads=len(dated), fresh=sum(r[4] is None for r in dated),
                        compact=sum(type(leg) is int for leg in result[1]),
                        full=sum(isinstance(leg, dict) for leg in result[1]),
                        blocked=sum(leg is None for leg in result[1]))
            assert span['fresh']*2 == span['compact']+span['full']+span['blocked']
        else:
            span['edges'] = len(request_args['edges'])
    elif op == 'restore_route_legs':
        span.update(kind='prepare' if inside else 'validation',nested=active is not None,
                    directions=len(request_args['checks']),
                    roads=len(request_args.get('catalog_routes',request_args.get('routes',()))))
    calls.append(span)
    return result


def paths(*args, **kwargs):
    global inside, audit
    assert not inside
    audit=0
    inside=True
    then=perf_counter()
    try:
        return supply(*args, **kwargs)
    finally:
        paths_ms.append(1000*(perf_counter()-then-audit))
        inside=False


def construct(*args,**kwargs):
    if active is None:
        return quote(*args,**kwargs)
    start=perf_counter()
    answer=quote(*args,**kwargs)
    active['quote_ms']+=1000*(perf_counter()-start)
    active['new_quotes']+=1
    return answer


def search(self,trees,graph,access,targets,state,owner):
    global active
    active=dict(opening='forest' not in trees,quote_ms=0,new_quotes=0,
                pairs=sum(map(len,targets.values())),origins=len(targets))
    start=perf_counter()
    try:
        answer=native(self,trees,graph,access,targets,state,owner)
        active['inclusive_ms']=1000*(perf_counter()-start)
        batches.append(active)
    finally:
        active=None
    global audit
    measured_at=perf_counter()
    # Digest the complete directed quotes in a stable order outside the scope timer.
    by_key=[[src,mode,sorted(rows.items())] for (src,mode),rows in sorted(answer.items())]
    digest.update(json.dumps(by_key,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
    audit+=perf_counter()-measured_at
    return answer


ai.json=MeasuredJSON
ai._web_call=bridge
ai._web_request=measured
travel.TravelCampaign._python_supply_paths=paths
travel.TravelCampaign._quote=staticmethod(construct)
travel.TravelCampaign._native_supply_quotes=search


def begin_measurement():
    global digest
    digest=hashlib.sha256()
    calls.clear()
    batches.clear()
    paths_ms.clear()


def finish_measurement():
    return json.dumps(dict(calls=calls, batches=batches, paths_ms=paths_ms, quote_sha256=digest.hexdigest()))
