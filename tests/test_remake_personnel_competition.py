"""Synthetic V3074 service calibration; the historical runner is never invoked here."""
from contextlib import ExitStack, nullcontext
from copy import deepcopy
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools/economy-balance'),str(ROOT/'source')]
from campaign_fixtures import controlled_catalog
from common import Catalog, HeadlessCampaign
from remake import command_books, domestic, domestic_transfer, faction_economy, facilities, grain_units, logistics
from remake import market_pricing as pricing, regional_market as market
from remake.campaign import digest
from remake.errors import GameError
from remake.march_core import backend_status
from test_remake_regional_market import fill_market
from v3055_capture import Capture
from v3056_observation import ObservationAttempt
from v3072_run import PreservedRecorder
from v3073_protocol import config
from v3073_trace import EligibilityTrace
from v3074_protocol import log, put, require
from v3074_trace import DecisionTrace

SOURCE,TARGET,OWNER='xiangyang','nanjun','shu'
SCOPE=dict(owner=OWNER,source=SOURCE,target=TARGET,purchase_target=TARGET,officers=[])


def fixture_catalog(people):
    data=controlled_catalog().data
    data['initial_owners'][TARGET]=OWNER
    if people==3:
        data['initial_officers']=[r for r in data['initial_officers'] if r['person_id']!='san14-candidate-0440']
    data['initial_city_resources'][SOURCE].update(gold=1200,grain=50000)
    data['initial_city_resources'][TARGET].update(grain=0)
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'catalog.json'
        path.write_text(json.dumps(data))
        return Catalog(path)


def setup(label,people):
    directory,number=log('controlled','runner',label)
    game=HeadlessCampaign(fixture_catalog(people),record_journal=False)
    game.command('new',dict(faction=OWNER,seed=4059,regional_market_rules_version=301,
                            domestic_transfer_rules_version=3073),0)
    state=game.state
    game.command('set_logistics',dict(city=SOURCE,policy=dict(target_city=TARGET,enabled=True,reserve_officers=2,
        reserve_gold=0,reserve_grain=500,reserve_reserves=0,max_grain=20000,
        target_officers=game._city_occupancy(state,state.cities[TARGET])+1)),game.revision)
    state=game.state
    posts=domestic.appointments(state,OWNER)
    posts.update(civil=None,military=None,manual_offices=['civil','military'])
    state.cities[SOURCE].grain=50000
    state.cities[TARGET].grain=0
    for key,stock in ((SOURCE,25000),(TARGET,0)):
        fill_market(state,key,stock)
    pricing.pool(state)['turn']=0
    pricing.refresh(state)
    return directory/'controlled'/f'{number:03}-{label}.json.gz',game


def demand(game,state):
    plan=faction_economy.plan(game,state,OWNER)
    for key,row in plan.cities.items():
        plan.cities[key]=replace(row,monthly=3000,zero_in=3 if key==TARGET else None,
                                gaps=[(3,3000)] if key==TARGET else [],agricultural_risk=None)
        plan.budgets[key].update(market_affordable=False,threatened=False,
            minimum_export_floor=0,reserved_grain=0,next_installment=0)
    return plan


class InterruptPurchase(Exception):
    pass


def run_case(label,*,people=3,move=False,fail=False,transaction=False,quiet=False,rollback=False):
    dest,game=setup(label,people)
    before=game.export_save()
    stream=StringIO()
    rec=PreservedRecorder(stream,0)
    rec.unsealed=[]
    cap=Capture(probes={})
    trace=(EligibilityTrace(config()[2],scope=SCOPE,anchor=lambda:rec.sequence) if quiet else
           DecisionTrace(SCOPE,lambda:rec.sequence))
    facts={}
    service_calls=[]
    initial_revision=game.revision
    def work(state):
        plan=demand(game,state)
        def order():
            return market.procure(game,state,OWNER,plan)
        with grain_units.using(state):
            service_calls.append('procure')
            if move:
                with patch.object(market,'start',side_effect=InterruptPurchase):
                    try:order()
                    except InterruptPurchase:pass
                    else:raise AssertionError('selection never reached S0')
                require(pricing.pool(state)['reviews'][OWNER]==state.turn,'missing actual review')
                service_calls.append('_auto_transfer_city')
                require(logistics._auto_transfer_city(game,state,SOURCE),'controlled transfer refused')
                fresh=demand(game,state)
                quotes,reason=market.Planner(game,state,OWNER,decision=fresh,automatic=True).options(
                    state.cities[TARGET],3000,deadline=30)
                facts.update(requoted=quotes,rejections=reason,review_blocked=pricing.pool(state)['reviews'][OWNER]==state.turn)
            else:
                if fail:
                    # Real dispatch is entered after purchase. Inject its checked admissibility error before writes.
                    original=command_books.require
                    def refuse(s,owner,kind):
                        if kind=='dispatch_transport':raise GameError('controlled dispatch rejection')
                        return original(s,owner,kind)
                    injected=patch.object(command_books,'require',refuse)
                else:injected=nullcontext()
                with injected:
                    require(order(),'no procurement selected')
                service_calls.append('auto_dispatch_city')
                facts['auto']=logistics.auto_dispatch_city(game,state,SOURCE)
            facts['convoys']=deepcopy(state.extension['logistics']['convoys'])
            facts['marches']=deepcopy(state.extension['travel']['marches'])
            facts['orders']=deepcopy(pricing.pool(state)['orders'])
            facts['books']=deepcopy(state.extension['command_books']['factions'][OWNER])
            if rollback:raise GameError('controlled abort after procurement')
    attempt=ObservationAttempt(rec,cap)
    try:
        with ExitStack() as stack:
            stack.enter_context(rec.installed());stack.enter_context(cap.installed());stack.enter_context(trace.installed())
            if transaction:
                original=game._end_turn
                def staged(s,payload):
                    work(s)
                    original(s,payload)
                stack.enter_context(patch.object(game,'_end_turn',staged))
                for act in ('end_turn','ai'):
                    log('controlled','entered',label,action=act)
                    def begin(n):trace.begin('controlled','pair',n)
                    def commit(n,meals):
                        coverage=trace.end()
                        facts.setdefault('coverage',[]).append(coverage)
                        facts.setdefault('legacy',[]).append(dict(rows=deepcopy(trace.rows),calls=deepcopy(trace.calls)))
                        facts.setdefault('meals',[]).extend(meals)
                    try:attempt.command(game,act,{'turn':game.state.turn} if act=='ai' else {},begin=begin,commit=commit)
                    except GameError as exc:
                        if not rollback or str(exc)!='controlled abort after procurement':raise
                        require(before==game.export_save() and initial_revision==game.revision and not stream.getvalue()
                                and attempt.failure['buffers_cleared'] and rec.unsealed,'rollback incomplete')
                        log('controlled','rolled_back',label)
                        facts.update(failure=attempt.failure,unsealed=rec.unsealed,failed_points=trace.discard())
                        break
                    log('controlled','committed',label,action=act)
            else:
                trace.begin('controlled',label,1)
                work(game.state)
                facts['coverage']=[trace.end()]
        facts['domain']=digest(game.to_dict())
        facts['save']=game.export_save()['checksum']
        facts['events']=list(map(json.loads,stream.getvalue().splitlines()))
        facts['rng']=game.to_dict()['rng']
        facts['calls']=service_calls
        if not rollback and not quiet:
            facts['snapshots']=trace.materialize(game)
        facts['old_spans']=trace.rows
        facts['eligibility']=trace.calls
        facts['label']=label
        if rollback:
            require(any(p['stage']=='S2' for p in facts['failed_points']), 'no actual purchase before rollback')
        elif not quiet:
            stages=[d['point']['stage'] for d in facts['snapshots']]
            require(stages[:1]==['S0'],stages)
            so=facts['snapshots'][0]['shadow']['result']
            require(so['status']=='feasible',so)
            if move:
                m,=facts['marches']
                require(so['chosen']==m['officers'] and m['supply']['loaded']==so['service_grain']
                        and so['service_route']==m['quote'],'official transfer calibration')
            else:
                require(stages[:4]==['S0','S1','S2','S3'],stages)
                item,=facts['orders'].values()
                require((item['status']=='failed')==fail and len( facts['snapshots'][2]['world']['extension']['logistics']['convoys'])==int(not fail),item)
                if not fail:
                    require(facts['auto']==(people==4),facts['auto'])
                if people==4:
                    m,=facts['marches']
                    require(not set(m['officers']).intersection(facts['convoys'][0]['officers']) and
                            facts['books']['used']==3 and len(m['officers'])==1,'shared budget')
        put(dest,facts)
        return facts
    except BaseException as exc:
        log('controlled','failed',label,error=str(exc))
        put(dest.with_name(dest.name+'.failure.gz'),dict(error=repr(exc),facts=facts,
            points=getattr(trace,'points',[]),calls=service_calls,unsealed=rec.unsealed))
        raise


class CompetitionTests(TestCase):
    def test_purchase_first(self):
        run_case(backend_status()['engine']+'-buy3')

    def test_transfer_first(self):
        run_case(backend_status()['engine']+'-move3',move=True)
