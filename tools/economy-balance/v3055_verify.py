"""Independent checks over frozen replay inputs and ordered diagnostic records."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from hashlib import file_digest, sha256
import gzip
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile


def read(path):
    return json.loads(path.read_bytes())


def check(ok, detail):
    if not ok:
        raise ValueError(f'Decision audit: {detail}')


def path_sha(path):
    with path.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()


def rounded(numerator, denominator):
    return (max(0,numerator)+denominator-1)//denominator


def audit_refill(before, allowance, meal):
    """Rebuild the actual quote and debit using only observed pre-operation inputs."""
    divisor = before['divisor']
    old = before['supply']
    # Credit and the previous bag must match across the quote and live availability check.
    check(old==allowance['supply'],('pre-debit bag changed',before['tick']))
    wanted=max(0,rounded(before['units']*before['budget']-old['credit_units'],divisor)-old['remaining'])
    allowed=min(wanted,allowance['stock'],100_000_000-old['remaining'])
    check((wanted,allowed)==(allowance['wanted'],allowance['amount']) and
          meal['supply']['remaining']==old['remaining']+allowed,
          ('refill cap or debit',before['tick'],wanted,allowed))
    return wanted,allowed


def audit_meal(before, after, original):
    old,new = before['supply'],after['supply']
    charge=before['units']*before['rate']
    divisor=before['divisor']
    due=rounded(charge-old['credit_units'],divisor)
    paid=min(old['remaining'],due)
    entitled=old['credit_units']+paid*divisor-charge
    missing=max(0,-entitled)
    check((due,paid,missing,max(0,entitled),old['remaining']-paid)==
          (after['required'],after['used'],after['missing'],new['credit_units'],new['remaining']),
          ('physical meal integers',original['sequence'],due,paid))
    check((due,paid,due-paid,after['lost'],new['remaining'],missing)==
          tuple(original[k] for k in ('required_grain','paid_grain','missing_grain','losses','remaining_rations','unserved_scaled')),
          ('legacy meal projection',original['sequence']))
    return dict(required=due,paid=paid,missing=due-paid,losses=after['lost'],work_before=before['position'],
                work_advanced=after['moved'],units=before['units'],rate=before['rate'],credit_before=old['credit_units'],
                credit_after=new['credit_units'],bag_before=old['remaining'],bag_after=new['remaining'])


def need_channel(event):
    site,stack = event['site'],event['stack']
    if site=='route_safety.Planner.offers':
        return 'road_rescue'
    if (site in ('army_relief.requirement','army_relief.windows','army_relief.Planner.__init__',
                 'army_relief.Planner.candidates','army_relief.Planner.estimates','army_relief.Planner.source_reason')):
        if any('PublishedMeasurements.before_meal' in site or 'Measurements.before_meal' in site for site in stack):
            return 'observer_calculation'
        if site.startswith('army_relief.Planner.') or 'army_relief.Planner.__init__' in stack:
            return 'actual_ordinary_relief'
    return 'other'


def raw_arm(validation,plan,arm):
    """Read the committed archive, uniquely validating the consumed members."""
    package=plan['input_packs'][arm]
    path=validation/package['path']
    manifest_path=validation/package['manifest']
    check(path_sha(path)==package['sha256'] and path_sha(manifest_path)==package['manifest_sha256'],path)
    member='matrix/'+package['replay_case']+'/'
    manifest=read(manifest_path)['members']
    values={}
    with ZipFile(path) as archive:
        for name in ('events.jsonl.gz','command-hashes.json','opening.save.json.gz','terminal.save.json.gz'):
            inner=member+name
            check(archive.namelist().count(inner)==1,inner)
            item=archive.read(inner)
            check(len(item)==manifest[inner]['bytes'] and sha256(item).hexdigest()==manifest[inner]['sha256'],inner)
            values[name]=item
    return values


def decision_stream(path, arm, terminal_counts):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        records=list(map(json.loads,stream))
    check(records and len(records)==terminal_counts,('new records',arm))
    active={}
    seen={}
    command=42
    event_sequence=0
    cursor=0
    for rec in records:
        sequence, next_command=rec['sequence'],rec['command']
        check(sequence==event_sequence+1 and rec['arm']==arm and next_command>=command
              and 43<=next_command<=72 and rec['ledger_cursor']>=cursor,('decision sequence',rec))
        event_sequence=sequence
        cursor=rec['ledger_cursor']
        command=next_command
        key=command,rec['call']
        if rec['event']=='enter':
            check(key not in seen,('duplicate call',key))
            seen[key]=active[key]=rec
        else:
            check(key in active and active[key]['site']==rec['site'],('unbegun call',key,rec['event']))
            if rec['event']=='return':
                active.pop(key)
    # A generator that is not fully consumed may never emit PY_RETURN.
    check(all(row['site']=='army_relief.Planner.estimates' for row in active.values()),('incomplete call',list(active)))
    return records,seen


def keep_original(row):
    """Keep only the raw rows used by focused checks after auditing every row."""
    if row['commit'] < 43:
        return False
    kind=row['kind']
    if kind=='warehouse_posting':
        return (row['site']=='march_supply.advance_unit' or row['city'] in ('jiujiang','danyang','xindu'))
    if kind in ('unit_meal_settled','road_march_transition'):
        return row['unit_id'] in (190,219,222,240,241,242)
    if kind.startswith('military_'):
        return row.get('army') in (190,219)
    if kind in ('book_spend','city_meal_settled'):
        return row['city'] in ('jiujiang','danyang','xindu')
    return kind in ('convoy_departure','convoy_delivery') and row['id']==42


def original_stream_audit(payload, receipts):
    """Recompute ordered receipt digests without storing the whole decompressed history."""
    from itertools import groupby

    archived, semantic = sha256(),sha256()
    focus=[]
    total=0
    with gzip.GzipFile(fileobj=BytesIO(payload)) as stream:
        def records():
            for line in stream:
                archived.update(line)
                yield json.loads(line)
        for (command, group), receipt in zip(groupby(records(),key=lambda row:row['commit']),receipts,strict=True):
            wanted=receipt['legacy']
            digest=sha256()
            kinds=Counter()
            for row in group:
                # The replay certificate separates objects with literal backslash-n bytes.
                encoded=(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':'))+r'\n').encode()
                digest.update(encoded)
                semantic.update(encoded)
                kinds[row['kind']]+=1
                total+=1
                if keep_original(row):
                    focus.append(row)
            check(command==receipt['command'] and digest.hexdigest()==wanted['sha256'] and
                  sum(kinds.values())==wanted['events'] and kinds==wanted['kinds'],(command,'original ordered records'))
    return focus, (archived.hexdigest(),semantic.hexdigest(),total)


def audit_historical_pair(directory, plan, validation, arm):
    replay=directory/'replays'
    off,on=[read(replay/f'{arm}-{mode}.json') for mode in ('off','on')]
    expected_rules=raw_arm(validation,plan,arm)
    expected_commands=json.loads(expected_rules['command-hashes.json'])
    check([r['actual'] for r in on['commands']]==[r['actual'] for r in off['commands']]==expected_commands,
          (arm,'every command state and RNG'))
    check(on['boundaries']==off['boundaries'] and [r['command'] for r in on['boundaries']]==[42,51,61],
          (arm,'load boundaries'))
    check(on['actual_commands']==off['actual_commands']==on['actual_turns']==off['actual_turns']==72,arm)
    check(on['decision_logging'] and not off['decision_logging'] and off['evidence_count']==0,arm)
    check(on['commands']==off['commands'],(arm,'rule calls, anchored original events and actual action sequence'))
    original, certificate = original_stream_audit(expected_rules['events.jsonl.gz'], on['commands'])
    for report in (on,off):
        check(certificate==(report['historical_decompressed_sha256'],report['exact_ordered_event_identity_sha256'],
                           report['historical_event_count']),(arm,'full stream hashes and row counts'))
    check(on['native_library']==off['native_library'] and on['protocol']==off['protocol'],(arm,'replay provenance'))
    decision,calls=decision_stream(replay/f'{arm}-decision-events.jsonl.gz',arm,on['evidence_count'])
    return on,off,decision,calls,original


def unit_rows(arm, decisions, entries, raw, unit, owner, ticks):
    actual=[e for e in raw if e['kind']=='unit_meal_settled' and
            (e['unit_kind'],e['unit_id'],e['owner'])==('march',unit,owner) and e['tick'] in ticks]
    meals,refills=[],[]
    captured=defaultdict(dict)
    for event in decisions:
        if event['site']!='march_supply.advance_unit' or event.get('tick') not in ticks:
            continue
        entry=entries[event['command'],event['call']]
        if (entry['army'],entry['owner'])==(unit,owner):
            captured[event['tick']][event['event']]=event
    check(len(actual)==sum('after_unit_meal' in v for v in captured.values()),(arm,unit,'unit meals'))
    for original in actual:
        d=captured[original['tick']]
        before,after=d['before_unit_meal'],d['after_unit_meal']
        check(before['ledger_cursor']<original['sequence']<=after['ledger_cursor'],('meal cursor',original['sequence']))
        amounts=audit_meal(before,after,original)
        meals.append(dict(arm=arm,march=unit,tick=original['tick'],commit=original['commit'],
                    source=original['source'],target=original['target'],node=original['current_city'],
                    historical_sequence=original['sequence'],capture_sequence=after['sequence'],**amounts))
        if original['refill'] is not None:
            allow=d['actual_refill_allowance']
            wanted,amount=audit_refill(d['before_refill'],allow,before)
            legacy=original['refill']
            check((wanted,amount,allow['city_stock']['grain'])==(legacy['requested_refill'],
                  legacy['actual_received_grain'],legacy['warehouse_before']),('physical city refill',unit,original['tick']))
            postings=[r for r in raw if r['kind']=='warehouse_posting' and
                      allow['ledger_cursor']<r['sequence']<original['sequence'] and
                      r['site']=='march_supply.advance_unit' and r['city']==original['current_city'] and
                      r['owner']==owner and r['resource']=='grain' and r['event_tick']==original['tick']]
            check(len(postings)==bool(amount),('unique matching debit when paid',unit,original['tick'],postings))
            delta=postings[0] if amount else None
            if delta:
                check((delta['balance_before'],delta['delta'],delta['balance_after'])==
                      (legacy['warehouse_before'],-amount,legacy['warehouse_after']),('warehouse debit',unit,original['tick']))
            else:
                check(legacy['warehouse_before']==legacy['warehouse_after'],('denied refill',unit,original['tick']))
            refills.append(dict(tick=original['tick'],commit=original['commit'],node=original['current_city'],
                        legacy_sequence=original['sequence'],debit_sequence=delta['sequence'] if delta else None,
                        quote_sequence=allow['sequence'],wanted=wanted,allowed=amount,received=amount,
                        own_booking=legacy['own_reserved_grain'],other_booking=legacy['other_reserved_grain'],
                        warehouse_before=legacy['warehouse_before'],warehouse_after=legacy['warehouse_after'],
                        city_meals_protected=allow['shared_meals'],booking_service_active=allow['has_staging'],
                        effective_leg_weight=allow['budget'],scaled_divisor=allow['divisor'],
                        units=allow['units'],work=allow['position'],route_days=allow['progress'],
                        budget_span=allow['distance'],credit_before=allow['supply']['credit_units'],
                        bag_before=allow['supply']['remaining']))
    return meals,refills


def inspect_a(decisions,calls,raw):
    order=next(r for r in decisions if r['site']=='logistics.dispatch' and r['event']=='return'
               and r.get('convoy',{}).get('id')==42 and r['command']==52)
    dispatch_start=calls[52,order['call']]
    provider=next(r for r in decisions if r['site']=='logistics.dispatch_ai_supply' and r['event']=='return'
                   and r.get('key')=='xindu' and r['command']==52 and r.get('result'))
    start=calls[52,provider['call']]
    check('strategic_ai.StrategicAI.support_frontline' in start['stack'] and start['plan_ref']==provider['plan_ref'],
          'Actual frontend trigger or planning instance changed')
    plan=next(r for r in decisions if r['site']=='faction_economy.plan' and r['event']=='return'
               and r['command']==52 and r['plan_ref']==start['plan_ref'])
    stale=any(plan['budget'][k]['stock']!=start['warehouses'][k]['grain'] for k in ('jiujiang','xindu'))
    check(not stale and start['relevant_budgets']==plan['budget'],'Donor planning warehouse snapshot')
    donor,receiver=(plan['budget'][k] for k in ('jiujiang','xindu'))
    selection=next(r for r in decisions if r['site']==provider['site'] and r['event']=='selected_supply'
                    and r['command']==52 and r['call']==provider['call'])
    check(start['convoys_in_scope']==[] and provider['grain_need']==30000-receiver['stock']==14606 and
          provider['gold_need']==1500-receiver['gold']==188, 'Front request after real inventory and inbound')
    check(start['commitments']==plan['commitments'] and
          [(r['source_city_id'],r['target_city_id'],r['amount']) for r in start['commitments']]==[('xindu','poyang',7111)],
          'Reservation and beneficiary')
    cargo=order['convoy']['cargo']
    live_before=dispatch_start['source_before']
    actual_policy=order['policy']
    actual_floor=max(donor['safety_reserve'],donor['minimum_export_floor'],actual_policy['reserve_grain'])+donor['reserved_grain']
    check(provider['floor']==actual_floor==11586 and provider['ceiling']==live_before['grain']-actual_floor-provider['prepaid']==32175,
          'Source export allowance and independent ration reserve')
    rank=provider['candidates']
    check(len(rank)==1 and rank[0][4:7]==['jiujiang','land',27], ('Complete ranked options',rank))
    check((cargo['grain'],cargo['gold'],order['grain'],order['source']['grain'])==(16688,188,152,27073),
          'Real dispatch accounting')
    check(live_before['grain']-cargo['grain']-order['grain']==27073 and
          live_before['gold']-cargo['gold']==order['source']['gold'], 'Source grain and gold conservation')
    shipment=next(r for r in raw if r['kind']=='convoy_departure' and r['id']==42)
    delivery=next(r for r in raw if r['kind']=='convoy_delivery' and r['id']==42)
    spend=next(r for r in raw if r['sequence']==shipment['sequence']-3)
    sortie=next(r for r in raw if r['kind']=='road_march_transition' and r['unit_id']==222 and r['action']=='departed')
    check(spend['kind']=='book_spend' and spend['amount']==1 and spend['city']=='jiujiang',spend)
    check(shipment['sequence']<=order['ledger_cursor']<sortie['sequence'] and
          shipment['commit']==sortie['commit']==52<delivery['commit'] and sortie['bag']==7111,
          'Physical availability versus later same-command sortie')
    details = [r for r in decisions if r['command']==52 and r['site']==provider['site'] and r['call']==provider['call']]
    return dict(arm='B1', dispatch_capture=order['sequence'], actual_dispatch=shipment['sequence'],
                original_delivery=delivery, original_sortie=sortie, actual_book=spend,
                source_budget=donor, target_budget=receiver, plan_sequence=plan['sequence'], reused_plan=start['plan_ref'],
                forecast_turns=plan['turns'], donor_forecast=plan['forecasts']['jiujiang'],
                target_forecast=plan['forecasts']['xindu'], source_export_floor=actual_floor,
                source_export_ceiling=provider['ceiling'], supply_need={'gold':provider['gold_need'],'grain':provider['grain_need']},
                escort_selected=rank[0][6], eligible_ranked=[r[:9] for r in rank],
                evaluated_filter_lines=dict(Counter(str(r['line']) for r in details if r['event']=='short_circuit')),
                received_grain_at_selection=0, preselected_plan_stock_matched=True,
                protected_officers=start['protected_officers'], outbound=provider['outbound_quote'], returning=provider['selected'][1],
                selection_sequence=selection['sequence'], commitment=start['commitments'],
                prepaid_bag=provider['prepaid'], estimated_net=provider['wanted'],
                resource_postings=[r for r in raw if r['kind']=='warehouse_posting' and r['sequence'] in (68403,68404,68406,68413)],
                target_uses_original_stock_before_arrival=True)


def inspect_city(decisions,raw,refills):
    refill=next(r for r in refills if r['tick']==620)
    city=next(r for r in raw if r['kind']=='city_meal_settled' and r['city']=='danyang' and r['settlement_tick']==620)
    booked=next(r for r in decisions if r['sequence']==refill['quote_sequence'])
    inputs=next(r for r in decisions if r['command']==62 and r['event']=='before_city_meal'
                and r['city']['id']=='danyang' and r['tick']==620)
    after=next(r for r in decisions if r['command']==62 and r['event']=='after_city_meal'
                and r['city']['id']=='danyang' and r['tick']==620)
    expected=((inputs['residents']+inputs['garrison'])*inputs['installment']//3 -
              (inputs['residents']+inputs['garrison'])*(inputs['installment']-1)//3)
    check((refill['wanted'],refill['allowed'],refill['warehouse_before'],refill['warehouse_after'])==(1828,1828,1992,164),
          'Danyang actual debit')
    check(not refill['city_meals_protected'] and not refill['own_booking'] and not refill['other_booking'],
          'Available, reserved and protecting are separate')
    known_stock=booked['city_stock']
    check(known_stock['reserves']==inputs['city']['reserves'] and
          known_stock['development']['population']==inputs['population'] and
          known_stock['roster']['officer_ids']==inputs['city']['roster']['officer_ids'],
          'City roster, reserve count and population joined at the two actual call sites')
    check((expected,after['paid'],after['missing'])==(819,164,655) and
          actual_city_meal(city,inputs,after,refill), ('Danyang chronology and actual due',city))
    return dict(refill=refill, actual_city_meal=city, city_known_inputs=inputs,
                city_at_refill=known_stock, owner_policy='no_transit_protection',
                protection_was_called=False, city_duty=819)


def actual_city_meal(city,before,after,refill):
    return (refill['legacy_sequence']<=before['ledger_cursor']<city['sequence']<=after['ledger_cursor'] and
            before['city']['grain']==city['grain_before_settlement']==refill['warehouse_after'] and
            after['city']['grain']==city['grain_after_settlement'] and
            before['required']==city['required_grain']==city['paid_grain']+city['missing_grain'])


def inspect_military(arm,unit,decisions,calls,raw,meals,refills):
    expected={190:([43,44,45,46,47],439,440,448,450,'190:3',23,24,12),
              219:([51,52,53,54],516,517,528,530,'219:2',373,207,199)}[unit]
    turns,prev,stop,last,ends,episode,unmet,gap,losses=expected
    prefix=next(r for r in raw if r['kind']=='road_march_transition' and r['owner']=='liu_zhang'
                and r['unit_id']==unit and r['action']=='departed')
    planner=[dict(command=r['command'],capture=r['sequence'],cursor=r['ledger_cursor'],
                  need=r['actual_needs'].get(str(unit)),windows=r['node_windows'].get(str(unit),[]),
                  visible=sorted(int(i) for i in r['actual_needs']))
             for r in decisions if r['site']=='army_relief.Planner.__init__' and r['event']=='return'
             and r['owner']=='liu_zhang' and r['command'] in turns]
    actual_needest=[r for r in decisions if r['site']=='army_relief.requirement' and r['event']=='return' and
                    r['army']==unit and r['command'] in turns]
    role_totals=dict(Counter(need_channel(r) for r in actual_needest))
    check(role_totals.get('actual_ordinary_relief',0)>0 and role_totals.get('observer_calculation',0)>0,(arm,unit,'separate need call origins'))
    early_road=[dict(command=r['command'],capture=r['sequence'],cursor=r['ledger_cursor'],column_visible=any(x['id']==unit for x in r['marches_visible']))
           for r in decisions if r['site']=='route_safety.open_ai' and r['event']=='enter' and r['owner']=='liu_zhang'
           and r['command'] in turns]
    roads=[r for r in decisions if r['site']=='route_safety.Planner.offers' and r['event']=='return' and
           r['army']==unit and r['owner']=='liu_zhang' and r['command'] in turns]
    options=[r for r in decisions if r['site']=='army_relief.Planner.candidates' and r['event']=='return' and
             r['owner']=='liu_zhang' and r['command'] in turns]
    order_options=[o for r in options for o in r['result'][0] if o['march_id']==unit]
    check(not early_road if arm=='B1' else bool(early_road), (arm,unit,'road planner scope'))
    evidence=[r for r in raw if r.get('episode')==episode and r.get('owner')=='liu_zhang'
              and r['kind'].startswith('military_')]
    first=next(r for r in evidence if r['kind']=='military_request_opened')
    close=next(r for r in evidence if r['kind']=='military_request_closed')
    check(close['tick']==ends and not any(r['kind']=='military_receipt' for r in evidence)
          and close['unmet']==unmet, (arm,episode,'observer request'))
    refill=next(r for r in refills if r['tick']==stop)
    effective=[row for row in meals if stop<=row['tick']<=last]
    check(effective[0]['tick']==stop and effective[-1]['tick']==last and refill['wanted']==refill['received'] and
          sum(r['missing'] for r in effective)==gap and sum(r['losses'] for r in effective)==losses,(arm,unit,'actual cost'))
    check(sum(r['paid'] for r in effective)==refill['received']+refill['bag_before'],(arm,unit,'bag conservation'))
    if unit==190:
        later=next(r for r in refills if r['tick']==459)
        new_road=next(r for r in raw if r['kind']=='road_march_transition' and r['unit_id']==190
                      and r['owner']=='liu_zhang' and r['action']=='return_successor' and r['tick']==450)
        check(new_road['sequence']>close['sequence'] or new_road['tick']==close['tick'],new_road)
        check(later['received']==96 and later['tick']>close['tick'] and new_road['sequence']<later['debit_sequence'],
              'Return refills belong to the successor')
    else:
        later=None
        new_road=None
    climate=[]
    forecast_calls=[]
    advance=None
    for event in decisions:
        if event['site']=='march_supply.advance_unit':
            if event['event']=='enter':
                advance=event
            elif event['event']=='return':
                advance=None
        if (advance is None or event['event']!='return' or advance['army']!=unit
                or advance['owner']!='liu_zhang'):
            continue
        day=advance['column']['supply']['clock_tick']+1
        if (event['site']=='winter_travel.forecast' and day==stop
                and 'winter_travel.ration_weight' in event['stack']):
            forecast_calls.append(event)
        if event['site']=='winter_travel.medium' and stop<=day<=last:
            climate.append(dict(tick=day,capture=event['sequence'],mode=event['part'][0],
                region=event['part'][2],road=event['road'],snow=event['snow'],
                speed=event['speed'],ration=event['ration']))
    check(len(forecast_calls)==1,('exact complete node forecast call',arm,unit))
    simple=forecast_calls[0]
    check(simple['result'][1]==refill['effective_leg_weight'] and simple['result'][0]<len(effective) and
          simple['result'][3] is None and sum(r['rate'] for r in effective)>simple['result'][1],
          ('observed physical weather increased cost/days',arm,unit,simple['result']))
    return dict(arm=arm,march=unit,departure=prefix,ordinary_planner=planner,ordinary_option_sets=len(options),
                ordinary_viable_options=order_options, road_planner=early_road,
                road_target_reviews=[{k:r.get(k) for k in ('sequence','command','evidence','result','condition_counts_before',
                    'condition_counts_after','searches_before','searches_after')} for r in roads],
                requirement_call_namespaces=role_totals,original_request_events=evidence,original_open=first,original_close=close,
                full_previous_refill=refill,after_refill_required=sum(r['required'] for r in effective),
                after_refill_paid=sum(r['paid'] for r in effective),after_refill_missing=gap,after_refill_losses=losses,
                actual_units_days=len(effective),actual_weight=sum(r['rate'] for r in effective),
                original_refill_forecast=dict(sequence=simple['sequence'],days=simple['result'][0],
                    weight=simple['result'][1],start_work=simple['position'],stop_work=simple['stop']),
                departure_window_closes_before_next_ai=True, next_journey_return=new_road,next_journey_refill=later,
                weather_execution=climate)


def expectations(directory, validation):
    plan=read(directory/'checks/diagnostic-plan.json')
    audits={}
    metrics={}
    all_meals=[]
    for arm in ('B1','B2'):
        on,off,decisions,calls,raw=audit_historical_pair(directory,plan,validation,arm)
        audits[arm]={}
        metrics[arm]=dict(verified_commands=on['actual_commands'],legacy_rows=on['historical_event_count'],
                    new_rows=on['evidence_count'],state_rng_actions_and_actual_calls_equal=True,
                    mapping_encoding_differences={'on':on['mapping_key_order_differences'],
                                                  'off':off['mapping_key_order_differences']},
                    native_library=on['native_library'],boundaries=on['boundaries'])
        for unit,owner,ticks in ((190,'liu_zhang',range(421,471)),(219,'liu_zhang',range(511,641)),
                                 (222,'wei',range(511,571)),(242,'wei',range(611,721)),
                                 (240,'wei',range(611,671)),(241,'wei',range(611,671))):
            meals,refills=unit_rows(arm,decisions,calls,raw,unit,owner,ticks)
            all_meals.extend(meals)
            if unit in (190,219):
                audits[arm][str(unit)]=inspect_military(arm,unit,decisions,calls,raw,meals,refills)
            if unit==242:
                audits[arm]['B']=inspect_city(decisions,raw,refills)
        audits[arm]['A']=inspect_a(decisions,calls,raw) if arm=='B1' else 'see B1 active target; independent B2 evidence retained'
    return dict(schema='tk2-v3055-independent-decision-audit-v1',purity=metrics,decisions=audits),all_meals


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('summary',type=Path)
    p.add_argument('historical_validation',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    result,meals=expectations(a.summary,a.historical_validation)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'independent-decision-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    with (a.output/'verified-daily-meals.csv').open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,list(meals[0]))
        writer.writeheader()
        writer.writerows(meals)
    print(json.dumps({arm:{k:v for k,v in row.items() if k not in ('boundaries','native_library')}
                      for arm,row in result['purity'].items()},ensure_ascii=False))
    print(f'{len(meals)} actual meals independently reconciled')


if __name__=='__main__':
    main()
