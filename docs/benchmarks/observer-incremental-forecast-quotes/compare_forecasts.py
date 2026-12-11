"""Reference-only shadow. No shadow work in the timing export."""
import copy
from time import perf_counter
from functools import wraps
from remake import ai_core, faction_economy as fe, transport_coordination as tc
from remake import transport_demands


class RecoveryProfile:
    def __init__(self):
        self.reset()
        run=tc._run_recovery
        @wraps(run)
        def phase(game,state,owner,stage):
            self.stage=stage;self.generation=0
            try:return run(game,state,owner,stage)
            finally:self.stage=None
        tc._run_recovery=phase
        plan=fe.plan
        @wraps(plan)
        def check(game,state,owner,**kw):
            if self.stage is None or kw.get('economy_memo') is None:return plan(game,state,owner,**kw)
            self.generation+=1
            start=perf_counter()
            result=plan(game,state,owner,**kw)
            real=(perf_counter()-start)*1000
            clone=copy.copy(game);clone._ai_routes=None
            rng=state.rng.state,state.rng.draws
            clean={k:v for k,v in kw.items() if k not in ('forecast_memo','budget_memo','roster_memo','economy_memo')}
            callback=ai_core._web_call
            try:
                ai_core.install_web(None)
                start=perf_counter()
                expect=plan(clone,state,owner,**clean)
                full=(perf_counter()-start)*1000
            finally:ai_core.install_web(callback)
            assert rng==(state.rng.state,state.rng.draws)
            assert list(result.cities)==list(expect.cities) and list(result.budgets)==list(expect.budgets)
            assert result==expect,(owner,self.stage,self.generation)
            self.rows.append(dict(owner=owner,phase=self.stage,generation=self.generation,cities=len(result.cities),
                                  live_ms=real,full_scalar_ms=full))
            return result
        fe.plan=check
        if hasattr(transport_demands,'city_shortages'):
            previous=transport_demands.city_shortages
            @wraps(previous)
            def demands(g,s,plan):
                actual=list(previous(g,s,plan))
                start=perf_counter()
                expect=[d for key in plan.cities if (d:=transport_demands.city_shortage(g,s,plan,key)) is not None]
                self.rows[-1]['full_shortages_ms']=(perf_counter()-start)*1000
                assert expect==actual
                yield from actual
            transport_demands.city_shortages=demands
    def reset(self):
        self.stage=None;self.rows=[]
    def finish(self):return dict(generations=self.rows)
