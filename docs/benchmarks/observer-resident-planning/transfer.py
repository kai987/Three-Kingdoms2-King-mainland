"""Instrument the actual Pyodide caller. Store measurements, never payloads."""
from time import perf_counter
import hashlib
import json
from remake import ai_core as ai, travel

web_call, request = ai._web_call, ai._web_request
native = travel.TravelCampaign._native_supply_quotes
quote = travel.TravelCampaign._quote
calls, batches = [], []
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
    if op in ('supply_forest','supply_paths'):
        span['nodes'] = request_args.get('nodes',0)
        span['edges'] = len(request_args.get('edges',()))
        if 'sources' in request_args:
            span['kind'] = 'dense'
            span['solved'] = len(request_args['sources'])
        else:
            span['pairs'] = len(request_args['pairs'])
            if op=='supply_forest':
                if result is None:
                    span['kind'] = 'unavailable'
                    calls.append(span)
                    return result
                span['kind'] = 'open'
                span['ticket'], answer = result
            else:
                span['kind'] = 'extend'
                span['ticket'], answer = request_args['ticket'], result
            span['solved'] = answer[0]
            span['edge_ids'] = sum(map(len,answer[1]))
            span['origins'] = len({a for a,b in request_args['pairs']})
    elif op=='supply_close':
        span.update(kind='close',ticket=request_args['ticket'],released=result)
    calls.append(span)
    return result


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
    # Digest the complete directed quotes in a stable order outside the scope timer.
    by_key=[[src,mode,sorted(rows.items())] for (src,mode),rows in sorted(answer.items())]
    digest.update(json.dumps(by_key,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
    return answer


ai.json=MeasuredJSON
ai._web_call=bridge
ai._web_request=measured
travel.TravelCampaign._quote=staticmethod(construct)
travel.TravelCampaign._native_supply_quotes=search


def begin_measurement():
    global digest
    digest=hashlib.sha256()
    calls.clear()
    batches.clear()


def finish_measurement():
    return json.dumps(dict(calls=calls, batches=batches, quote_sha256=digest.hexdigest()))
