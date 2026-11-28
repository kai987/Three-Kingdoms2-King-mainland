"""Reconcile initial B0 identity and retain actual losses across a journal reset."""
from collections import Counter
from pathlib import Path
import sys

from common import to_json
from remake.campaign import digest, verified_save_content
from v305_observe import cases, prepare, strategy, read
from v305_verify import check, events, read_json, read_save, sha
from v3051_validation import plan


def main(work,history):
    ref=work/'reference/raw/matrix'
    live=work/'evidence/matrix'
    baseline={}
    for case in cases('matrix',None):
        if case['group']!='B0':
            continue
        with strategy(case['strategy']):
            game,_=prepare(case)
        label=case['id']
        old,_,catalog=read_save(ref/label/'opening.save.json.gz')
        current=game.to_dict()
        check(digest(current)==digest(old) and game.catalog.sha256==catalog,label)
        baseline[label]=dict(state=digest(current),initial_rng=current['rng'],catalog_sha256=catalog,
            measured_source=read_json(ref/label/'identity.json')['source']['source'],settings=case)
    to_json(work/'original-baseline-check.json',baseline)

    endpoint={}
    for key,scenario,seed in (('wu:march:165','184-02',2026),('wei:march:213','207-09',2034)):
        owner,kind,ident=key.split(':')
        ident=int(ident)
        label=f'B2-{scenario}-{seed}-211'
        endpoint[key]={}
        for name,root in (('v305',ref),('v3051',live)):
            path=root/label
            rows=(row for row in events(path/'events.jsonl.gz') if row.get('owner')==owner
                  and row.get('unit_kind')==kind and row.get('unit_id')==ident)
            first=None
            losses=Counter()
            receipts=[]
            for event in rows:
                if event['kind']=='road_request':
                    first=event
                if event['kind']=='unit_meal_settled':
                    losses[event['unit_status']]+=event['losses']
                    refill=event.get('refill')
                    if refill and refill.get('actual_received_grain',0):
                        receipts.append(dict(tick=event['tick'],**refill))
            terminal,_,_=read_save(path/'terminal.save.json.gz')
            road=terminal['extension']['route_safety']['episodes'][key]
            live_unit=next(row for row in terminal['extension']['travel']['marches']
                           if row['id']==ident and row['owner']==owner)
            check(first and first['required']==road['required'] and first['deadline']==road['deadline'],key)
            endpoint[key][name]=dict(actual_last_tick=(terminal['turn']-1)*10,first=first,
                persistent_episode=road,by_status_actual_losses=dict(losses),current_bag=live_unit['supply']['remaining'],
                status=live_unit['status'],route=live_unit['quote']['path'],
                current_journey_losses=live_unit['supply']['lost'],refill_receipts=receipts)
    runs=[]
    for scenario,seed,ai in plan()['natural']['cases']:
        arms=[]
        for name in ('B1','B2'):
            path=live/f'{name}-{scenario}-{seed}-{ai}'/'terminal.save.json.gz'
            state,_,_=read_save(path)
            mode=state['extension'].pop('route_safety_mode')
            account=state['extension'].pop('route_safety')
            arms.append((state,dict(mode=mode,account=account,terminal_sha256=sha(path))))
        basic,complete=arms
        for state,meta in arms:
            account=meta['account']
            check(not account['missions'] and not account['history'] and account['next_id']==1,meta)
        check(basic[0]==complete[0],('B1/B2 differ outside experimental mode and individually audited episodes',scenario,ai))
        runs.append(dict(scenario=scenario,seed=seed,ai=ai,common_state=digest(basic[0]),
                         common_rng=basic[0]['rng'],B1=basic[1],B2=complete[1]))
    replay=work/'evidence/history/B0-1860'
    original=Path(read_json(replay/'identity.json')['case']['input'])
    check(original.is_relative_to(history),original)
    old=verified_save_content(read(original))['state']
    current,_,_=read_save(replay/'opening.save.json.gz')
    changed_office=[]
    for section,key,office_fields in (
        ('treasury','cities',('governor',)),('domestic','factions',('civil','military','manual_offices')),
    ):
        before=old['extension'][section][key]
        after=current['extension'][section][key]
        changed_office.extend(dict(scope=key,unit=ident,field=field,before=before[ident].get(field),after=row[field])
                              for ident,row in after.items() for field in office_fields
                              if before[ident].get(field)!=row[field])
    to_json(work/'case-endpoint-details.json',dict(open_original_demands=endpoint,
        arm_equivalence=runs,existing_office_load_changes_1860=changed_office))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
