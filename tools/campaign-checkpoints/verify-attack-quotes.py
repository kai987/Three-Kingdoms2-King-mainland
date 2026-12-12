"""Capture ordered attack decisions, including rejected groups, from an actual replay."""
import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

from remake import army_ration_budget, strategic_ai, winter_travel
from remake.campaign import digest

spec=importlib.util.spec_from_file_location('pages',Path(__file__).with_name('verify-recovery-planning.py'))
pages=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pages)


def verify(path):
    cls=strategic_ai.StrategicAI
    original=cls.attack_option
    comparisons=[]
    active=[]
    physical=Counter()
    tool=sys.monitoring.PROFILER_ID

    def returned(code,offset,result):
        frame=sys._getframe(1)
        if code is original.__code__:
            active[-1]['options']=frame.f_locals.get('options',[])
        elif active:
            if code is army_ration_budget._quote_segment.__code__:
                physical['scalar_segments']+=1
            elif code is army_ration_budget.segment.__code__:
                active[-1]['steps'].append(['segment',asdict(result) if result is not None else None])
            elif code is winter_travel._planning_forecasts.__code__:
                physical['forecast_scope_miss' if result is None else 'forecast_scope_present']+=1
        return None

    def attack(ai,city,target,*,require_grain=True):
        state=ai.state
        row=dict(source=city.id,target=target.id,require_grain=require_grain,
                 state=digest(ai.game.to_dict(state)),steps=[])
        active.append(row)
        before=state.rng.state,state.rng.draws
        try:
            selected=original(ai,city,target,require_grain=require_grain)
            row['selected']=selected
            assert before==(state.rng.state,state.rng.draws)
            row['after_state']=digest(ai.game.to_dict(state))
            comparisons.append(row)
            return selected
        finally:
            active.pop()

    def wrap(name,method):
        def call(ai,*args,**kwargs):
            result=method(ai,*args,**kwargs)
            if active:
                if name in ('quote','war_budget'):
                    value=digest(result) if result is not None else None
                else:
                    value=result
                inputs=[list(arg) for arg in args if isinstance(arg,(tuple,list))]
                active[-1]['steps'].append([name,inputs,value])
            return result
        return call

    watched=(original,army_ration_budget._quote_segment,army_ration_budget.segment,
             winter_travel._planning_forecasts)
    sys.monitoring.use_tool_id(tool,'attack option receipts')
    try:
        sys.monitoring.register_callback(tool,sys.monitoring.events.PY_RETURN,returned)
        for function in watched:
            sys.monitoring.set_local_events(tool,function.__code__,sys.monitoring.events.PY_RETURN)
        with ExitStack() as hooks:
            hooks.enter_context(patch.object(cls,'attack_option',attack))
            for name in ('army','quote','safe','survivors','provisioned','war_budget','affordable_sortie'):
                hooks.enter_context(patch.object(cls,name,wrap(name,getattr(cls,name))))
            results=pages.page_receipts(path,1)
    finally:
        for function in watched:
            sys.monitoring.set_local_events(tool,function.__code__,0)
        sys.monitoring.register_callback(tool,sys.monitoring.events.PY_RETURN,None)
        sys.monitoring.free_tool_id(tool)
    return dict(attack=comparisons,work=physical,**results)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('save',type=Path)
    print(json.dumps(verify(parser.parse_args().save),ensure_ascii=False,separators=(',',':')))
