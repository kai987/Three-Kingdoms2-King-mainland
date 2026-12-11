"""Retrospective equality against earlier fresh service bids in the same turn."""
from collections import Counter
from dataclasses import fields,is_dataclass
from hashlib import sha256
from functools import wraps
import json
from remake import transport_candidates as bids, transport_coordination as tc

def ordered(x):
    if is_dataclass(x):return [ordered(getattr(x,f.name)) for f in fields(x)]
    if isinstance(x,dict):return [[k,ordered(v)] for k,v in x.items()]
    if isinstance(x,(tuple,list)):return [ordered(v) for v in x]
    return x

def digest(x):return sha256(json.dumps(ordered(x),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
class RecoveryProfile:
    def __init__(self):
        self.reset()
        original=tc._run_recovery
        @wraps(original)
        def phase(g,s,o,p):
            self.phase=p
            try:return original(g,s,o,p)
            finally:self.phase=None
        tc._run_recovery=phase
        old=bids.Pass._city_routes
        @wraps(old)
        def capture(op,*a,**kw):
            for row in old(op,*a,**kw):
                if self.phase:
                    h=digest(row)
                    prior=self.seen.get(row.key)
                    self.records.append(dict(owner=op.owner,phase=self.phase,channel=row.channel,source=row.source,
                        target=row.target,prior_phase=prior[0] if prior else None,exact=prior[1]==h if prior else None,
                        offer_digest=h))
                    self.seen[row.key]=self.phase,h
                yield row
        bids.Pass._city_routes=capture
    def reset(self):self.seen={};self.records=[];self.phase=None
    def finish(self):return dict(offers=self.records)
