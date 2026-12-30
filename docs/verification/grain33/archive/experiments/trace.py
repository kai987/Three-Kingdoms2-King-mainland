import runpy, sys, traceback
from remake import grain_rotation as r, campaign
orig=campaign.City.__setattr__
def trace(self,k,v):
    if k=='grain' and self.id=='nanyang':
        print('city',id(self),getattr(self,k,None),v,' '.join(f.name+':'+str(f.lineno) for f in traceback.extract_stack()[-6:-1]),flush=True)
    orig(self,k,v)
campaign.City.__setattr__=trace
s=r.sync
def track(state,c):
    if c.id=='nanyang':
        print('lot',id(c),r.ledger(state)['cities'][c.id]['lots'],c.grain,' '.join(f.name+':'+str(f.lineno) for f in traceback.extract_stack()[-7:-1]),flush=True)
    return s(state,c)
r.sync=track
runpy.run_path('tools/grain33/run.py')['one']('build/grain33/trace', 'rotation', '184-02',18402)
