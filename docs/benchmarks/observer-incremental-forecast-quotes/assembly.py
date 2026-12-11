"""Split the accepted hit assembly and ordinary kernel request/reconstruction at their true branches."""
from collections import Counter
from functools import wraps
from inspect import getsource
from time import perf_counter
from remake import faction_economy as fe,transport_coordination as tc

class RecoveryProfile:
    def __init__(self):
        self.reset()
        fe.__dict__['_assembly_probe']=self
        def insert(fun,pairs):
            s=getsource(getattr(fe,fun))
            for a,b in pairs:
                assert s.count(a)==1,a
                s=s.replace(a,b)
            exec(compile(s,'<assembly-observation>','exec'),fe.__dict__)
        insert('plan',[
          ('            base_row =', '            _sig_clock = _assembly_probe.clock()\n            base_row ='),
          ('                budgets[key], forecast[key] =', "                _assembly_probe.stop('signature_hit',_sig_clock)\n                _copy_clock=_assembly_probe.clock()\n                budgets[key], forecast[key] ="),
          ('                continue\n            updated[key]', "                _assembly_probe.stop('complete_row_copy',_copy_clock)\n                continue\n            _assembly_probe.stop('signature_miss',_sig_clock)\n            updated[key]"),
          ('    for key, row in (updated', '    _assembly_clock=_assembly_probe.clock()\n    for key, row in (updated'),
          ('    return FactionEconomyPlan(owner, budgets, forecast,', "    _assembly_probe.stop('refreshed_output_and_capacity',_assembly_clock)\n    return FactionEconomyPlan(owner, budgets, forecast,")
        ])
        insert('_forecast_batch',[
          ('        signature =','        _sig_clock=_assembly_probe.clock()\n        signature ='),
          ('            prior = cached[1]',"            _assembly_probe.stop('numeric_signature_hit',_sig_clock)\n            _copy_clock=_assembly_probe.clock()\n            prior = cached[1]"),
          ('        else:\n            signatures[key]',"            _assembly_probe.stop('numeric_hit_copy',_copy_clock)\n        else:\n            _assembly_probe.stop('numeric_signature_miss',_sig_clock)\n            signatures[key]"),
          ('        quotes = ai_core.invoke','        _call_clock=_assembly_probe.clock()\n        quotes = ai_core.invoke'),
          ('    for (key, inputs), quote', "        _assembly_probe.stop('actual_batch_rpc',_call_clock)\n    _materialize_clock=_assembly_probe.clock()\n    for (key, inputs), quote"),
          ('    return forecasts', "    _assembly_probe.stop('kernel_output_and_cache',_materialize_clock)\n    return forecasts")
        ])
        run=tc._run_recovery
        @wraps(run)
        def phase(g,s,o,p):
            self.phase=p;self.gen=0;self.previous={}
            try:return run(g,s,o,p)
            finally:self.phase=None;self.row=None;self.previous={}
        tc._run_recovery=phase
        plan=fe.plan
        @wraps(plan)
        def observed(g,s,o,**kw):
            active=self.phase is not None and kw.get('economy_memo') is not None
            if not active:return plan(g,s,o,**kw)
            self.gen+=1
            self.row=dict(owner=o,phase=self.phase,generation=self.gen,ms=Counter(),counts=Counter())
            self.rows.append(self.row)
            value=plan(g,s,o,**kw)
            self.row['unchanged_forecasts']=[k for k in value.cities if k in self.previous and value.cities[k]==self.previous[k][0]]
            self.row['unchanged_budgets']=[k for k in value.cities if k in self.previous and value.budgets[k]==self.previous[k][1]]
            self.previous={k:(v,value.budgets[k]) for k,v in value.cities.items()}
            return value
        fe.plan=observed

    def reset(self):self.phase=None;self.row=None;self.rows=[]
    def clock(self):return perf_counter() if self.row is not None else 0
    def stop(self,k,t):
        if self.row is not None:
            self.row['ms'][k]+=(perf_counter()-t)*1000
            self.row['counts'][k]+=1
    def finish(self):return dict(generations=self.rows)
