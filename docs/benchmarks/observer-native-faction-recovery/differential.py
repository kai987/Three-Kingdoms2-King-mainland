"""Untimed trace. Compare separate stock and experimental processes at every decision."""
from collections import Counter
from dataclasses import fields, is_dataclass
from fractions import Fraction
from functools import wraps
from hashlib import sha256
import json
import sys
from remake import army_relief, convoy_relief, transport_coordination as tc, transport_candidates as candidates
from remake import transport_allocation as allocation, command_books


def recordable(x):
    if isinstance(x, (army_relief.Planner,convoy_relief.Planner)):
        return type(x).__name__
    if isinstance(x, Fraction):return [x.numerator,x.denominator]
    if is_dataclass(x):return [(f.name,recordable(getattr(x,f.name))) for f in fields(x)]
    if isinstance(x, dict):return [[recordable(k),recordable(v)] for k,v in x.items()]
    if isinstance(x, (set,frozenset)):return sorted((recordable(y) for y in x),key=repr)
    if isinstance(x, (list,tuple)):return [recordable(y) for y in x]
    return x


def digest(x):
    return sha256(json.dumps(recordable(x),separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def resources(s):
    return digest([[(k,c.owner,c.grain,c.gold,c.roster.officer_ids) for k,c in s.cities.items()],
                   [(str(k),o.faction_id,o.health,o.alive) for k,o in s.officers.items()],
                   s.soldiers,s.rng.state,s.rng.draws,
                   [s.extension.get(k) for k in ('command_books','officer_actions','travel','logistics',
                    'grain_market','regional_market','strategic_granary','transport_capacity','ai_strategy')]])


class RecoveryProfile:
    def __init__(self):
        self.reset()
        self.patch(tc,'_run_recovery',self.phase)
        self.patch(tc,'_discover',self.discovery)
        self.patch(candidates.Pass,'build',self.page)
        self.patch(tc,'_commit',self.commit)
        self.patch(tc,'observe',self.observe)
        self.patch(tc,'select',self.selection)
        try:from remake import resident_recovery as resident
        except ImportError:return
        self.patch(resident.Context,'page',self.native_keys)
        self.patch(resident.Context,'select',self.native_select)

    def reset(self):
        self.log=[]
        self.inside=False
        self.verified_keys=0

    def patch(self,obj,name,wrapper):
        original=getattr(obj,name)
        setattr(obj,name,wraps(original)(wrapper(original)))

    def phase(self,fn):
        def run(g,s,o,p):
            self.inside=True
            self.log.append(['phase',o,p,s.rng.state,s.rng.draws])
            try:return fn(g,s,o,p)
            finally:self.inside=False
        return run

    def discovery(self,fn):
        def run(g,s,o,plan,*args):
            result=fn(g,s,o,plan,*args)
            if self.inside:
                self.log.append(['discover',digest(plan.budgets),digest(plan.cities),digest(plan.commitments),
                                 digest(result[0]),s.rng.state,s.rng.draws])
            return result
        return run

    def selection(self,fn):
        def run(choices,books,**kw):
            winner=fn(choices,books,**kw)
            if self.inside:self.log.append(['select',books,kw['reserve_for_orders'],digest(choices),digest(winner)])
            return winner
        return run

    def native_select(self,fn):
        def run(ctx,choices,books,reserve):
            winner=fn(ctx,choices,books,reserve)
            if winner is not NotImplemented:
                self.log.append(['select',books,reserve,digest(choices),digest(winner)])
            return winner
        return run

    def native_keys(self,fn):
        def run(ctx,groups):
            result=fn(ctx,groups)
            if result is not None:
                rows=[r for group in groups.values() for r in group]
                data=ctx.call('inspect',ids=[ctx.known[id(r)] for r in rows])
                for actual,row in zip(data['ranks'],rows,strict=True):
                    for pos in (4,5,6):actual[pos]=Fraction(*actual[pos])
                    assert recordable(actual)==recordable(allocation.order(row,efficient=True))
                self.verified_keys+=len(rows)
            return result
        return run

    def page(self,fn):
        def run(op,demands,plan,army,convoys,refused):
            result=fn(op,demands,plan,army,convoys,refused)
            if self.inside:self.log.append(['page',digest(demands),digest(result),digest(op.failures),digest(refused)])
            return result
        return run

    def commit(self,fn):
        def run(game,state,row):
            before=resources(state)
            result=fn(game,state,row)
            self.log.append(['order',row.channel,digest(row),before,list(result),resources(state)])
            return result
        return run

    def observe(self,fn):
        def record(event,state,**data):
            if event=='scheduler' and self.inside:
                frame=sys._getframe(1).f_locals
                self.log.append(['end',frame['outcome'] or ('pages_exhausted' if frame['actionable'] else 'no_actionable_demand'),
                    digest(state.extension[tc.POOL]['summaries'][data['owner']]),state.rng.state,state.rng.draws])
            return fn(event,state,**data)
        return record

    def finish(self):
        return dict(boundaries=self.log,rank_checks=self.verified_keys)
