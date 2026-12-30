"""Replay the Wuling dispatch from its original opening, using real AI transfer quotes."""
import argparse
import hashlib
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import ai_rally, city_economy, command_books, domestic, logistics_strategy, march_supply
from remake import monsoon_cargo, monsoon_followup, staging_supply, strategic_ai, winter_travel
from remake.campaign import digest, verified_save_content
from v302_audit import Audit
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v309_observe import Ledger, metrics


class Selected(Exception):
    """A validation-only quote stops immediately before the live dispatch."""


def quote_city(ai, front, opponent, gap, city, marching, original):
    probe = strategic_ai.StrategicAI(ai.game,ai.state)
    eligible = probe.army(city,transfer=True,marching=marching)
    ruler = ai.state.extension['leaders'].get(city.owner)
    crew = [i for i in eligible if i != ruler]
    result = dict(source=city.id,eligible=crew,troops=sum(ai.state.officers[i].troops for i in crew),
                  route_tests=[],selected=None)
    if not crew:
        result['reason']='no_transferable_troops_after_duties_and_guard'
        return result
    real_quote, real_safe, real_food = probe.quote, probe.safe, probe.provisioned
    def quote(donor,target,mode,**kwargs):
        q=real_quote(donor,target,mode,**kwargs)
        result['route_tests'].append(dict(mode=mode,path=q['path'] if q else None,
             hazardous=any(l.get('hazard') for l in q['routes']) if q else None,
             days=winter_travel.quote_days(probe.game,probe.state,q) if q else None))
        return q
    def safe(q,ids):
        ok=real_safe(q,ids)
        result['route_tests'].append(dict(check='safety',crew=list(ids),passes=ok))
        return ok
    def provisioned(donor,ids,q):
        ok=real_food(donor,ids,q)
        fact=dict(check='supply',crew=list(ids),passes=ok)
        if not ok and logistics_strategy.staging(probe.state):
            stock=staging_supply.available(probe.state,donor)
            if len(q['routes'])>1:
                load, stops=staging_supply.assess(probe.game,probe.state,donor,ids,q,probe.economy_plan(donor.owner).budgets)
            else:
                load=march_supply.estimate(probe.state,ids,q,game=probe.game,ordinary=True,stock=stock)
                stops=[]
            fact.update(stock=stock,load=load,missing_at_source=max(0,load-stock),
                        unpaid_stops=[r for r in stops if r['required']>r['reserved']])
        result['route_tests'].append(fact)
        return ok
    def selected(state,source,target,ids,kind,mode='fastest',**kwargs):
        q=probe.game._travel_path(state,source.id,target.id,source.owner,mode,officers=ids)
        days=winter_travel.quote_days(probe.game,state,q)
        stock=staging_supply.available(state,source)
        load=march_supply.estimate(state,ids,q,game=probe.game,ordinary=True,stock=stock)
        result['selected']=dict(people=list(ids),troops=sum(state.officers[i].troops for i in ids),
                                route=q['path'],mode=mode,days=days,eta=state.turn+(days+9)//10,load=load)
        raise Selected
    with patch.object(probe,'quote',quote),patch.object(probe,'safe',safe),patch.object(probe,'provisioned',provisioned),patch.object(ai.game,'_queue_march',selected):
        try:
            original(probe,front,opponent,gap,[city],marching)
        except Selected:
            pass
    result['reason']='eligible' if result['selected'] else 'no_executable_stage_quote'
    return result


def restored(archive,lane):
    raw=archive/'raw'
    manifest=dict(line.split('  ',1)[::-1] for line in (archive/'SHA256SUMS').read_text().splitlines())
    def authentic(path):
        assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest[path.relative_to(archive).as_posix()]
        return read(path)
    root=authentic(raw/'checkpoints/208-10-890902/release/before-113.json.gz')
    game=engine('208-10')
    game.load_save(root,0)
    if lane!='official':monsoon_cargo.configure(game.state,3089)
    if lane=='30810':monsoon_followup.configure(game.state,30810)
    expected={'official':'0-release-normal','3089':'0-candidate-normal','30810':'0-candidate-followup'}[lane]
    turns={r['turn']:r for r in authentic(raw/'fixed'/f'{expected}.json.gz')['turns']}
    for step in range(113,120):
        game.command('observe_turn',{},game.revision)
        assert digest(game.to_dict())==turns[step]['world'] and game.to_dict()['rng']==turns[step]['rng']
    file=raw/('checkpoints/208-10-890902/release/before-120.json.gz' if lane=='official' else
              f'browser-inputs/wuling-{lane}/before.json.gz')
    assert game.to_dict()==verified_save_content(authentic(file))['state']
    return game,turns


def projected_meal(game,state,source,ids,load):
    key=source.id
    active=city_economy.stationed_troops(game,state,cities={key:source})[key]
    remaining=active-sum(state.officers[i].troops for i in ids)
    installment=(state.day-1)//10+1
    year,month=state.year,state.month
    reserves=source.reserves
    production=bonus=0
    if installment==3:
        year,mon0=divmod(year*12+month,12)
        month=mon0+1
        income=city_economy.monthly_income(game,key,state,date=(year,month))
        production=income['grain']
        bonus=domestic.earned_grain(state,key,income)
        reserves+=income['reserves']
    population=state.extension['city_development']['cities'][key]['population']
    civilian=city_economy.civilian_grain(population,city_economy.town_level(game,state,key),state=state)
    garrison=city_economy.garrison_grain_cost(game.catalog.data,key,year,month,remaining,reserves)
    due=city_economy.turn_rations(civilian+garrison,installment)
    held=staging_supply.held(state,key)
    return dict(before=source.grain,held=held,load=load,after=source.grain-load,
        active_before=active,active_after=remaining,population=population,reserves=source.reserves,
        projected_reserves=reserves,projected_production=production,earned_bonus=bonus,
        projected_due=due,projected_uncommitted=source.grain-load-held+production+bonus,
        projected_gap=max(0,due-(source.grain-load-held+production+bonus)))


class Postings:
    def __init__(self):
        self.rows=[]
    def writerow(self,row):
        if row.get('city') in ('wuling','lingling') and row.get('resource') in ('grain','ownership'):
            self.rows.append(row)


def fixed(archive,out,lane,policy,stop=127):
    game,reference=restored(archive,lane)
    out.mkdir(parents=True,exist_ok=True)
    write(out/'before.json.gz',game.export_save(compact=True))
    ledger=Ledger()
    postings=Postings()
    audit=Audit(postings,channels=True,ordered=True)
    worlds=[];events=[];opportunities=[];decisions=[]
    choices={}
    real_queue=game._queue_march
    def queue(state,src,target,ids,kind,mode='fastest',**opts):
        capture=(kind=='transfer' and src.id=='wuling' and target.id=='lingling'
                 and state.turn in (120,121))
        if capture:
            stock=src.grain
            before=digest(game.to_dict(state))
            rng=dict(game.to_dict(state)['rng'])
            q=game._travel_path(state,src.id,target.id,src.owner,mode,officers=ids)
            load=march_supply.estimate(state,ids,q,game=game,ordinary=True,stock=staging_supply.available(state,src))
            estimate=projected_meal(game,state,src,ids,load)
            books=command_books.remaining(state,src.owner)
        result=real_queue(state,src,target,ids,kind,mode,**opts)
        if capture:
            row=state.extension['travel']['marches'][-1]
            assert stock-src.grain==load
            decisions.append(dict(turn=state.turn,world=before,rng=rng,crew=list(ids),march=row['id'],
                destination=target.id,books_before=books,books_after=command_books.remaining(state,src.owner),
                budget=estimate,officers=row['departure_troops'],eta=row['arrival_turn'],route=q['path']))
        return result

    with ExitStack() as stack:
        ledger.install(stack)
        stage=ai_rally.stage
        def decide(ai,front,opponent,gap,holdings,marching):
            state=ai.state
            if front.id!='lingling' or front.owner!='wei' or state.turn not in (120,121):
                return stage(ai,front,opponent,gap,holdings,marching)
            eligible=[c for c in holdings if c.owner==front.owner and c.id!=front.id]
            potential=[quote_city(ai,front,opponent,gap,c,marching,stage) for c in eligible]
            assert {c.id for c in eligible}=={c.id for c in state.cities.values() if c.owner==front.owner and c.id!=front.id}
            row=dict(turn=state.turn, opponent=opponent, gap=gap, world=digest(game.to_dict(state)),
                     rng=game.to_dict(state)['rng'],donors=potential)
            opportunities.append(row)
            if state.turn==120 and opponent=='shi_xie' and any(q['source']=='wuling' and q['selected'] for q in potential):
                choices.setdefault('first',row['world'])
                if policy in ('delay','delay-same'):
                    return False
                if policy=='other':
                    others=[c for c in eligible if c.id!='wuling']
                    if any(q['selected'] for q in potential if q['source']!='wuling'):
                        return stage(ai,front,opponent,gap,others,marching)
            if (policy=='delay-same' and state.turn==121 and choices.get('first') and
                    not choices.get('reordered') and opponent=='shi_xie'):
                first, = [q['selected'] for q in opportunities[0]['donors'] if q['source']=='wuling']
                original_army=ai.army
                def same_crew(city, *args, **kwargs):
                    qualified=original_army(city,*args,**kwargs)
                    return [i for i in first['people'] if i in qualified] if city.id=='wuling' else qualified
                if all(i in ai.army(state.cities['wuling'],transfer=True,marching=marching) for i in first['people']):
                    with patch.object(ai,'army',same_crew):
                        result=stage(ai,front,opponent,gap,[state.cities['wuling']],marching)
                    choices['reordered']=result
                    return result
            return stage(ai,front,opponent,gap,holdings,marching)
        stack.enter_context(patch.object(ai_rally,'stage',decide))
        stack.enter_context(patch.object(game,'_queue_march',queue))
        stack.enter_context(audit.install())
        for turn in range(120,stop+1):
            with audit.command(game,'observe_turn'):
                game.command('observe_turn',{},game.revision)
            world=game.to_dict()
            world_hash=digest(world)
            if (policy=='normal' or policy=='other' and not any(
                    d['selected'] for hit in opportunities if hit['turn']==120 for d in hit['donors'] if d['source']!='wuling')) and turn in reference:
                assert world_hash==reference[turn]['world'] and world['rng']==reference[turn]['rng'],turn
            worlds.append(dict(turn=turn,world=world_hash,rng=world['rng'],battles=game.state.battle_counter))
            events.extend(ledger.rows)
            ledger.rows.clear()
            if turn in (120,121,122,123):
                write(out/f'after-{turn}.json.gz',game.export_save(compact=True))
    assert choices and not audit.errors
    measured,transfers=metrics(events,game.state.turn)
    write(out/'events.json.gz',events)
    write(out/'postings.json.gz',postings.rows)
    to_json(out/'result.json',dict(lane=lane,policy=policy,worlds=worlds,opportunities=opportunities,
        decisions=decisions,transfers=transfers,summary=measured,audit=audit.metrics()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('out',type=Path)
    p.add_argument('lane',choices=['official','3089','30810'])
    p.add_argument('policy',choices=['normal','other','delay','delay-same'])
    args=p.parse_args()
    fixed(args.archive,args.out,args.lane,args.policy)
