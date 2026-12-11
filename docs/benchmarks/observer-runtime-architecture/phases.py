"""Diagnostic-only nested accounting around normal observer command boundaries."""
from collections import Counter, defaultdict
from functools import wraps
import sys
from time import perf_counter
from remake import ai_core, march_core, browser_runtime as br, campaign, session
from remake import transport_coordination, faction_economy
from remake.view_transport import ViewTransport

class Phases:
    def __init__(self):
        self.active = False
        self.reset()
        for obj,name,label in [
            (br.BrowserRuntime,'dispatch_shared_bytes','wire_glue'),
            (br.BrowserRuntime,'_dispatch','request_dispatch'),
            (session.CampaignSession,'command','session'),
            (campaign.Campaign,'command','game_other'),
            (campaign.pickle,'dumps','snapshot_dump'),(campaign.pickle,'loads','snapshot_load'),
            (campaign.Campaign,'_ai','strategic_other'),
            (transport_coordination,'run','transport'),(faction_economy,'plan','economy'),
            (campaign.Campaign,'validate','validation'),
            (campaign.Campaign,'view','view'),(session.CampaignSession,'_decorate_view','view'),
            (ViewTransport,'pack','pack'),(br,'_encode','encode')
        ]:
            self.wrap(obj,name,label)
        self.calls(ai_core,'invoke','ai')
        self.calls(march_core,'invoke','march')
        self.cross(march_core,'_call_bytes',1)
        if ai_core._web_call is not None:
            self.cross(ai_core,'_web_call',0)

    def reset(self):
        self.parts=Counter()
        self.inc=Counter()
        self.counts=Counter()
        self.stack=[]
        self.ops=defaultdict(lambda:[0,0.])
        self.abi=[0,0.,0,0]
        self.active=True

    def wrap(self,obj,name,label):
        fn=getattr(obj,name)
        @wraps(fn)
        def timed(*a,**kw):
            if not self.active:return fn(*a,**kw)
            start=perf_counter()
            frame=[label,0.]
            self.stack.append(frame)
            try:return fn(*a,**kw)
            finally:
                elapsed=perf_counter()-start
                self.stack.pop()
                self.parts[label]+=1000*(elapsed-frame[1])
                self.inc[label]+=1000*elapsed
                self.counts[label]+=1
                if self.stack:self.stack[-1][1]+=elapsed
        setattr(obj,name,timed)

    def calls(self,obj,name,family):
        fn=getattr(obj,name)
        @wraps(fn)
        def counted(op,*args,**kw):
            if not self.active:return fn(op,*args,**kw)
            start=perf_counter()
            try:return fn(op,*args,**kw)
            finally:
                rec=self.ops[family+'.'+op]
                rec[0]+=1
                rec[1]+=(perf_counter()-start)*1000
        setattr(obj,name,counted)

    def cross(self,obj,name,index):
        fn=getattr(obj,name)
        def counted(*args):
            if not self.active:return fn(*args)
            start=perf_counter()
            result=fn(*args)
            self.abi[1]+=(perf_counter()-start)*1000
            self.abi[0]+=1
            self.abi[2]+=len(args[index])
            self.abi[3]+=len(result)
            return result
        setattr(obj,name,counted)

    def stop(self):
        self.active=False
        assert not self.stack
        return dict(exclusive_ms=dict(self.parts),inclusive_ms=dict(self.inc),calls=dict(self.counts),
                    operation_inclusive=self.ops,abi=self.abi)
