"""Extend the existing single Trace, without writing into the formal recorder."""
from copy import deepcopy
from contextlib import contextmanager
from v3072_trace import project
from v3073_protocol import config
from v3073_trace import EligibilityTrace
from remake import regional_market, regional_procurement, logistics
from remake.campaign import digest
from v3074_protocol import bindings, require
from v3074_quote import shadow

PROC=regional_market.procure.__code__
START=regional_market.start.__code__
SHIP=logistics.dispatch.__code__
AUTO=logistics.auto_dispatch_city.__code__
ENTITY=regional_procurement._entity.__code__


class DecisionTrace(EligibilityTrace):
    def __init__(self,scope,anchor):
        bindings()
        super().__init__(config()[2],scope=scope,anchor=anchor)
        self.points=[]
        self.images=[]
        self.actual_entities=[]
        self.reviews=[]
        self.purchase=None
        self.ordinal=0

    def point(self,frame,name,state,extra):
        self.ordinal+=1
        game=frame.f_locals['game']
        image=deepcopy(state)
        world=game.to_dict(image)
        self.images.append(image)
        self.points.append(dict(kind='actual',stage=name,ordinal=self.ordinal,command=self.command,
            owner=self.scope['owner'],source=self.scope['source'],target=self.scope['purchase_target'],
            turn=state.turn,phase=state.phase,working_copy=state is not game.state,
            line=frame.f_lineno,function=frame.f_code.co_qualname,caller=frame.f_back.f_code.co_qualname,
            caller_line=frame.f_back.f_lineno,anchor=self.anchor(),world_hash=digest(world),
            data=deepcopy(extra)))

    def _capture(self,frame,event,value):
        code=frame.f_code
        if code not in (START,PROC,SHIP,AUTO,ENTITY):return False
        loc=frame.f_locals
        if code is ENTITY and loc['owner']==self.scope['owner'] and loc['source'].id==self.scope['source']:
            if event=='return' and isinstance(value,tuple):
                self.actual_entities.append(dict(line=frame.f_lineno,reason=value[1],
                    selected=value[0][2] if value[0] else None,locals={k:project(loc[k])
                        for k in ('officers','eligible','locked','posts','floor','ration_stock') if k in loc}))
            return True
        if code is PROC and loc['owner']==self.scope['owner']:
            if event=='line' and frame.f_lineno==308 and 'quotes' in loc:
                self.reviews.append({k:project(loc[k]) for k in ('key','quotes','rejections','best','local','requested')})
            if event=='line' and frame.f_lineno==310:
                order=loc['best']
                if (order['source'],order['target'])==(self.scope['source'],self.scope['purchase_target']):
                    self.point(frame,'S0',loc['state'],dict(order=order,keys=loc['keys'],local=loc['local'],
                        attempts=loc['attempts'],quotes=loc['quotes'],rejections=loc['rejections'],
                        forecast=project(loc['row']),budget=loc['plan'].budgets,entities=self.actual_entities,
                        prior_reviews=self.reviews,needed=loc['needed'],due=loc['due'],requested=loc['requested']))
            return True
        if code is START and event=='call' and frame.f_back.f_code is PROC:
            order=loc['order']
            if (order['source'],order['target'],order['owner'])!=(self.scope['source'],self.scope['purchase_target'],self.scope['owner']):return False
            self.purchase=frame
            return True
        if code is SHIP and event=='call' and frame.f_back is self.purchase:
            self.point(frame,'S1',loc['state'],dict(order_id=loc['regional_order'],payload=loc['payload']))
        if frame is self.purchase and event=='return':
            if isinstance(value,dict):
                self.point(frame,'S2',loc['state'],dict(order=value))
            self.purchase=None
        if code is AUTO and event=='call' and loc['city_id']==self.scope['source'] and self.points and self.points[-1]['stage']=='S2':
            self.point(frame,'S3',loc['state'],dict(non_grain=loc['non_grain']))
        return frame is self.purchase

    def _trace(self,frame,event,value):
        if self.command is None:return None
        extra=self._capture(frame,event,value)
        inherited=super()._trace(frame,event,value)
        return self._trace if extra or inherited else None

    def discard(self):
        """Keep failed provenance separately; release uncommitted detached states."""
        points, self.points = self.points, []
        self.images.clear()
        self.actual_entities.clear()
        self.reviews.clear()
        self.purchase = None
        self.command = None
        return points

    def materialize(self,game):
        require(self.command is None,'shadow before seal')
        result=[]
        for point,image in zip(self.points,self.images,strict=True):
            world=game.to_dict(image)
            require(digest(world)==point['world_hash'],'mutated snapshot')
            result.append(dict(point=point,world=world,shadow=shadow(game.catalog,image,self.scope['source'])))
        return result

    @contextmanager
    def installed(self):
        try:
            with super().installed():
                yield self
        finally:
            self.purchase=None
