"""Diagnostic counters outside acceptance timing; distinguishes native work from host work."""
from collections import Counter
from functools import wraps
from time import perf_counter
from remake import ai_core, resident_recovery as rr, transport_coordination as tc


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.wrap(tc,'_run_recovery',self.phase)
        self.wrap(rr.Context,'close',self.close)
        for method in ('__init__','shortages','page','select','verify','ack'):
            self.wrap(rr.Context,method,lambda f,key=method:self.measured(f,key))
        self.wrap(ai_core,'_web_request',self.requested)
        self.wrap(ai_core,'_web_call',self.cross)

    def reset(self):
        self.row=None
        self.rows=[]
        self.action=None
        self.stack=[]

    def wrap(self,obj,name,adapt):
        f=getattr(obj,name)
        setattr(obj,name,wraps(f)(adapt(f)))

    def phase(self,fn):
        def run(g,s,owner,phase):
            self.row=dict(owner=owner,phase=phase,calls=Counter(),ms=Counter(),abi_ms=Counter(),
                          wire_ms=Counter(),bytes_in=Counter(),bytes_out=Counter(),audit=[])
            try:return fn(g,s,owner,phase)
            finally:
                self.rows.append(self.row)
                self.row=None
        return run

    def measured(self,fn,key):
        def timed(*args,**kwargs):
            start=perf_counter()
            self.stack.append(0.)
            try:return fn(*args,**kwargs)
            finally:
                ms=(perf_counter()-start)*1000
                self.row['ms'][key]+=ms-self.stack.pop()
                if self.stack:self.stack[-1]+=ms
        return timed

    def requested(self,fn):
        def run(**payload):
            if payload.get('op')!='faction_recovery_v1' or payload.get('action')=='inspect':
                return fn(**payload)
            name=payload['action']
            self.action=name
            try:
                start=perf_counter()
                result=fn(**payload)
                self.row['wire_ms'][name]+=(perf_counter()-start)*1000
                self.row['calls'][name]+=1
                return result
            finally:self.action=None
        return run

    def cross(self,fn):
        def run(raw):
            start=perf_counter()
            ans=fn(raw)
            if self.action:
                name=self.action
                self.row['abi_ms'][name]+=(perf_counter()-start)*1000
                self.row['bytes_in'][name]+=len(raw.encode())
                self.row['bytes_out'][name]+=len(ans.encode())
            return ans
        return run

    def close(self,fn):
        def run(ctx):
            if ctx.handle is None:return fn(ctx)
            info=ctx.call('inspect',ids=[])
            released=self.measured(fn,'close')(ctx)
            self.row['audit'].append(info)
            return released
        return run

    def finish(self):
        return dict(phases=self.rows)
