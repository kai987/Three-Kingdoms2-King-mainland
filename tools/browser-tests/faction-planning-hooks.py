"""Diagnostic worker only. Classify time by the innermost monitored interval."""
import ast
from collections import Counter
from contextlib import contextmanager
import inspect
import json
import textwrap
from time import perf_counter
from remake import faction_economy as economy, military_budget as military
from remake import transport_candidates, transport_coordination, transport_offer_cache, supply_sources

_times, _calls = Counter(), Counter()
_stack, _phases = [], []
_scope = 'other'

@contextmanager
def _span(label):
    key = _scope + '/' + label
    start = perf_counter()
    _stack.append(0.0)
    try:
        yield
    finally:
        elapsed = perf_counter()-start
        _times[key] += elapsed-_stack.pop()
        _calls[key] += 1
        if _stack:
            _stack[-1] += elapsed


def _wrap(obj, name, label):
    original = getattr(obj,name)
    def wrapped(*args,**kwargs):
        with _span(label):
            return original(*args,**kwargs)
    setattr(obj,name,wrapped)


def _with(label, statements):
    scope = ast.parse('with _measure('+repr(label)+'): pass').body[0]
    scope.body = statements
    return ast.copy_location(scope, statements[0])


def _section(stmts, first, last, label):
    # Match the production syntax to reject accidental shifted timing boundaries.
    start = next(i for i,node in enumerate(stmts) if ast.unparse(node).startswith(first))
    end = next((i for i,node in enumerate(stmts[start+1:],start+1) if last and ast.unparse(node).startswith(last)),len(stmts))
    if last and end==len(stmts):
        raise ValueError('Missing end of '+label)
    stmts[start:end]=[_with(label,stmts[start:end])]


def _install(module, name):
    function = getattr(module,name)
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    body = tree.body[0].body
    if name=='budgets':
        loop = next(n for n in body if isinstance(n,ast.For) and 'key, city' in ast.unparse(n.target))
        for assignment in ast.walk(loop):
            if isinstance(assignment,ast.If) and 'cached is not None and cached[0] == signature' == ast.unparse(assignment.test):
                assignment.body = [_with('copy base budget',assignment.body)]
        _section(loop.body,'if roster_memo is None','income =','base signatures and roster lookup')
        _section(loop.body,'income =',None,'build base row')
        _section(body,'cities =','result =','base faction aggregates')
    else:
        loop = next(n for n in body if isinstance(n,ast.For) and ast.unparse(n.iter)=='budgets.items()')
        for node in ast.walk(loop):
            if isinstance(node,ast.If) and 'prior[0] is base_row' in ast.unparse(node.test):
                node.body = [_with('copy enriched records',node.body)]
        _section(loop.body,'if economy_memo is not None','minimum =','enriched signatures')
        _section(body,'candidate =','forecast =','dated flows and commitments')
        _section(body,'for key, row in (updated', 'return FactionEconomyPlan','finish city rows')
    env = dict(vars(module),_measure=_span)
    exec(compile(ast.fix_missing_locations(tree),'<planning attribution>','exec'),env)
    setattr(module,name,env[name])


_install(military,'budgets')
for name in ('_forecast_batch','_staffed_budget'):
    if name=='_forecast_batch':
        _wrap(economy,name,'forecast evaluation')
    else:
        _wrap(military,name,'calculate staffing')
_install(economy,'plan')
_wrap(economy,'plan','other planning')
_wrap(transport_offer_cache.CityOfferCache,'refresh','compare plans and invalidate lanes')
_wrap(supply_sources.SupplySources,'__init__','prepare sources')
_wrap(transport_candidates.Pass,'build','candidate evaluation')
_original_after = transport_offer_cache.CityOfferCache.after_order
def _after(self,row,success):
    _phases[-1]['orders'].append((row.channel,success))
    with _span('mutation handling'):
        return _original_after(self,row,success)
transport_offer_cache.CityOfferCache.after_order=_after

_recovery = transport_coordination._run_recovery
def _run(game,state,owner,phase):
    global _scope
    _scope='recovery'
    _phases.append(dict(owner=owner,phase=phase,cities=sum(c.owner==owner for c in state.cities.values()),
                         convoys=len(state.extension['logistics']['convoys']),
                         marches=len(state.extension['travel']['marches']),orders=[]))
    try:
        return _recovery(game,state,owner,phase)
    finally:
        _scope='other'
transport_coordination._run_recovery=_run

def _read():
    return dict(functions={},owners_ms={},exclusive_ms={k:v*1000 for k,v in _times.items()},
                calls=dict(_calls),phases=_phases)

# Count logical visits at the planner interface. Fleet/march counts refer to the
# explicit budgets and plan loops, excluding independent personnel/market helpers.
from remake import city_economy
import gc
_work = Counter()
_real_budget=military.budgets
def _count_budget(game,state,owner,**kwargs):
    inputs=kwargs.get('_inputs')
    result=_real_budget(game,state,owner,**kwargs)
    if _scope=='recovery':
        _work['base_city_visits'] += len(result)
        if result:
            _work['base_convoy_visits'] += len(inputs.convoys if inputs else state.extension['logistics']['convoys'])
            _work['base_march_visits'] += len(inputs.marches if inputs else state.extension['travel']['marches'])
    return result
military.budgets=_count_budget
_real_plan=economy.plan
def _count_plan(game,state,owner,**kwargs):
    inputs=kwargs.get('_inputs')
    result=_real_plan(game,state,owner,**kwargs)
    if _scope=='recovery' and result.budgets:
        _work['economic_city_visits'] += len(result.budgets)
        _work['economic_convoy_visits'] += len(inputs.convoys if inputs else state.extension['logistics']['convoys'])
        _work['economic_march_visits'] += 0 if inputs else len(state.extension['travel']['marches'])
    return result
economy.plan=_count_plan
try:
    from remake.recovery_planning import RecoveryPlanning
except ImportError:
    RecoveryPlanning=None
if RecoveryPlanning is not None:
    old_open=RecoveryPlanning._open
    def _count_open(self, obligations):
        _work['phase_index_convoy_visits']+=len(self.state.extension['logistics']['convoys'])
        _work['phase_index_march_visits']+=len(self.state.extension['travel']['marches'])
        with _span('build phase aggregates'):
            return old_open(self,obligations)
    RecoveryPlanning._open=_count_open
    old_replan=RecoveryPlanning.replan
    def _measure_context(self):
        previous=self.previous
        with _span('maintain planning context'):
            result=old_replan(self)
        if previous is not None:
            _work['carried_budget_and_forecast_pairs']+=sum(result.budgets[k] is previous.budgets[k] for k in result.budgets)
        _work['maximum_cities']=max(_work['maximum_cities'],len(result.budgets))
        _work['maximum_convoy_index_entries']=max(_work['maximum_convoy_index_entries'],sum(map(len,self.by_city.values())))
        return result
    RecoveryPlanning.replan=_measure_context
    _wrap(economy,'_obligations','read live obligations')
saved_read=_read
def _read():
    report=saved_read()
    report.update(work=dict(_work),retained_contexts=sum(type(obj) is RecoveryPlanning for obj in gc.get_objects()))
    return report
