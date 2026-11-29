"""Rebuild every Red Cliffs AI211 field meal and strict departure pair from raw records."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path

from v3051_verify import save
from v3054_journeys import BIRTH, Journeys, pair_identities, reference
from v305_verify import check, csv_file, events, read_json, read_save, sha

CASE = '208-10-2026-211'
HISTORICAL_GRAINS = dict(B0=15998, V305=44761, V3051=37191, V3052=44761)
FIELDS = ('meal_days', 'required', 'paid', 'missing', 'hunger_days', 'losses', 'refill_requested', 'refill_received')
FOCUS = {'guangling', 'henan', 'xiapi', 'pengcheng', 'donghai', 'qiao', 'chenliu', 'henei',
         'hefei', 'jiujiang', 'lujiang', 'wujun'}


def people(event):
    return tuple((p['id'], p['owner'], p['alive'], p['troops']) for p in event['people'])


def capture(folder, label):
    path = folder / 'events.jsonl.gz'
    transitions = {}
    graph = Journeys(label, folder.name)
    records = 0
    active = {}
    legacy_segments = Counter()
    previous_legacy_route = {}
    latest = None
    sorties = []
    outcomes = defaultdict(list)
    activity = defaultdict(list)
    postings = defaultdict(list)
    local = []
    daily = defaultdict(Counter)
    statistics = defaultdict(Counter)
    origins = {}
    settlements = []
    convoy = []
    for event in events(path):
        graph.record(event)
        records += 1
        role = event['kind']
        ref = (event.get('commit'), event.get('sequence'))
        if role == 'road_battle_route_settled':
            for line in event['settlement']:
                check(line['grain'] == line['stored']+line['lost']+line.get('in_transit',0), event)
                settlements.append(dict(layer=label,battle_id=event['battle_id'],tick=event['tick'],
                    source=event["source"],battle_city=event["city"],outcome=event['outcome'],days=event['days'],
                    actual_battle_consumption=event['consumed'][line['side']],commit=ref[0],
                    sequence=ref[1], **line))
        if role == 'road_march_transition':
            ident = (event['owner'], event['unit_id'])
            leg = (ident, 'journey', event['journey_index'])
            action = event['action']
            if action in BIRTH:
                transitions[leg] = event
                active[ident] = leg
                latest = event
            else:
                outcomes[leg].append((action, event['city'], event['tick'], ref[0], ref[1]))
        if role == 'unit_meal_settled' and event['unit_kind'] == 'march':
            ident = (event['owner'], event['unit_id'])
            leg = active.get(ident)
            if leg is None:
                route = (event['source'], event['target'], tuple(event['route']))
                if previous_legacy_route.get(ident) != route:
                    legacy_segments[ident] += 1
                    previous_legacy_route[ident] = route
                leg = (ident, 'observed-segment', legacy_segments[ident])
            refill = event.get('refill') or {}
            row = dict(meal_days=1, required=event['required_grain'], paid=event['paid_grain'],
                       missing=event['missing_grain'], hunger_days=int(event['hunger_day']), losses=event['losses'],
                       refill_requested=refill.get('requested_refill', 0),
                       refill_received=refill.get('actual_received_grain', 0))
            check(row['required'] == row['paid'] + row['missing'], event)
            phase = event['unit_status']
            statistics[leg,phase].update(row)
            daily[event['tick']].update(row)
            origin = (event['tick'], ref[0], ref[1], event['source'], event['target'], event['route'])
            origins.setdefault((leg,phase), [origin,origin])[1] = origin
        if role == 'warehouse_posting':
            key = event['command_seq'],event['city'],event['resource']
            values = {k:event[k] for k in ('owner','balance_before','balance_after','delta','category','event_turn')}
            postings[key].append((values,ref))
            if event['command_seq'] in range(11,18) and event['city'] in FOCUS:
                local.append(dict(layer=label,**event))
        if role in ('convoy_reroute','convoy_delivery','convoy_terminal','road_safety_decision','convoy_departure'):
            convoy_id = event.get('unit_id',event.get('id'))
            if convoy_id in (2,34):
                convoy.append(event)
        if role == 'command_assets' and event['turn'] in range(11,19):
            convoy.append(dict(event,units=[u for u in event['units'] if
               (u['unit_kind']=='convoy' and u['unit_id']==2) or 769 in u['officers']]))
        if role in ('ai_sortie','battle_settled','military_receipt','book_spend','city_meal_settled','convoy_reroute'):
            values = {k:v for k,v in event.items() if k not in ('commit','sequence')}
            activity[role].append((values,ref))
        if role == 'ai_sortie':
            matching = latest and (latest['event_turn'], latest['owner'], latest['source'], latest['target']) == (
                          event['turn'], event['owner'], event['source'], event['target'])
            sorties.append(dict(layer=label, **event, birth_sequence=latest['sequence'] if matching else None,
                                 officers=people(latest) if matching else None, bag=latest['bag'] if matching else None))
    signatures, reasons, edges = graph.resolve()
    rows = []
    totals = Counter()
    for (leg, phase), stats in sorted(statistics.items(),key=lambda item:repr(item[0])):
        first,last = origins[leg,phase]
        birth = transitions.get(leg)
        rows.append(dict(layer=label, owner=leg[0][0], unit=leg[0][1], evidence=leg[1], leg=leg[2],
            phase=phase, first_tick=first[0], last_tick=last[0], first_commit=first[1], last_commit=last[1],
            first_sequence=first[2], last_sequence=last[2], source=first[3], target=first[4], first_route=first[5],
            last_route=last[5], birth_sequence=birth['sequence'] if birth else None,
            birth_people=people(birth) if birth else None, opening_bag=birth['bag'] if birth else None,
            predecessor=birth['predecessor'] if birth else None, battle=birth['battle_id'] if birth else None,
            observed_terminal_events=outcomes[leg], **stats))
        totals.update(stats)
    check(sum(row['missing'] for row in rows) == sum(line['missing'] for line in daily.values()),label)
    if label in HISTORICAL_GRAINS:
        check(totals['missing'] == HISTORICAL_GRAINS[label], (label,totals))
    exposed = {leg for leg, _ in statistics}
    all_births = {((key[0], key[1]), 'journey', key[2]) for key in graph.births}

    def journey_key(leg):
        return (*leg[0], leg[2]) if leg[1]=='journey' else None
    def evidence(leg):
        key = journey_key(leg)
        birth = graph.births.get(key)
        settlement = graph.battles.get(birth['battle_id']) if birth and birth['battle_id'] is not None else None
        return dict(layer=label,run=folder.name,owner=leg[0][0],unit=leg[0][1],leg=leg[2],kind=leg[1], exposed=leg in exposed,
                    identity=signatures.get(key), reason=reasons.get(key) or
                    (None if key in signatures else 'birth_event_not_recorded'),
                    birth=reference(birth) if birth else None, action=birth['action'] if birth else None,
                    settlement=reference(settlement) if settlement else None,
                    predecessors=edges.get(key, ()))
    return dict(path=path, run=folder.name, records=records, rows=rows, totals=totals, daily=daily, metrics=statistics,
                identity_rows=[evidence(leg) for leg in sorted(exposed | all_births, key=repr)],
                identities={leg:signatures[journey_key(leg)] for leg in all_births if journey_key(leg) in signatures},
                postings=postings, focus_postings=local, activity=activity, sorties=sorties,
                battle_settlements=settlements, convoy=convoy)


def sum_metrics(record):
    totals = defaultdict(Counter)
    for (leg,_),stats in record['metrics'].items():
        totals[leg].update(stats)
    return totals


def pairs(old,new,left,right):
    a,b=map(sum_metrics,(left,right))
    matches, amb_left, amb_right = pair_identities(left['identities'], right['identities'], a, b)
    rows=[]
    remaining=set(b)
    for leg, stats in a.items():
        other=matches.get(leg)
        if other is not None:
            remaining.remove(other)
        result=b[other] if other is not None else Counter()
        evidence=('same_departure' if other is not None else
                  'prior_ambiguous_identity' if leg in amb_left else
                  'prior_unresolved_identity' if leg not in left['identities'] else 'prior_no_equal_exposure')
        rows.append((leg,other,evidence,stats,result))
    for other in sorted(remaining,key=repr):
        evidence=('candidate_ambiguous_identity' if other in amb_right else
                  'candidate_unresolved_identity' if other not in right['identities'] else 'candidate_no_equal_exposure')
        rows.append((None,other,evidence,Counter(),b[other]))
    out_left=[row[0] for row in rows if row[0] is not None]
    out_right=[row[1] for row in rows if row[1] is not None]
    check(len(out_left)==len(a) and set(out_left)==set(a) and len(out_right)==len(b)
          and set(out_right)==set(b), ('journey partition',old,new))
    result=[]
    for leg,other,evidence,x,y in rows:
        result.append(dict(prior=old,later=new,prior_run=left['run'],later_run=right['run'],classification=evidence,
            prior_unit=leg[0] if leg else None,prior_leg=leg[2] if leg else None,
            later_unit=other[0] if other else None,later_leg=other[2] if other else None,
            **{f'{metric}_{side}':v for metric in FIELDS
               for side,v in (('prior',x[metric]),('later',y[metric]),('delta',y[metric]-x[metric]))}))
    for field in FIELDS:
        check(sum(x[f'{field}_delta'] for x in result) == right['totals'][field]-left['totals'][field],(field,old,new))
    return result


def first_difference(a, b):
    count=max(len(a),len(b))
    for index in range(count):
        before=a[index] if index < len(a) else (None,None)
        after=b[index] if index < len(b) else (None,None)
        if before[0] != after[0]:
            return dict(matching_prefix=index,before=before,after=after)
    return None


def comparison(name, a, b, fields):
    postings={}
    for key in sorted(a['postings'].keys()|b['postings'].keys()):
        rise=first_difference(a['postings'].get(key,[]),b['postings'].get(key,[]))
        if rise:
            postings[':'.join(map(str,key))]=rise
    first_postings={key: row for key,row in postings.items() if key.split(':')[0]==next(iter(postings)).split(':')[0]}
    daily={}
    for field in fields:
        for tick in sorted(a['daily'].keys()|b['daily'].keys()):
            x,y=a['daily'][tick][field],b['daily'][tick][field]
            if x!=y:
                daily[field]=dict(tick=tick,prior=x,later=y)
                break
    return dict(comparison=name,first_changed_postings=first_postings,first_field_tick=daily,
                first_activity={key:first_difference(a['activity'][key],b['activity'][key])
                                for key in sorted(a['activity'].keys()|b['activity'].keys())})


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('historical',type=Path)
    cli.add_argument('fresh',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--history-only',action='store_true')
    args=cli.parse_args()
    raw,fresh=args.historical,args.fresh
    stable=raw/'references/v305/raw/matrix'/('B0-'+CASE)
    stable_new=fresh/'supplement'/('B0-'+CASE)
    archived=read_json(stable/'command-hashes.json')
    resampled=read_json(stable_new/'command-hashes.json')
    check(len(archived)==len(resampled)==72 and all({k:x[k] for k in y}==y for x,y in zip(resampled,archived)),
          'The B0 supplement must reproduce every complete command hash and RNG')
    for name in ('opening.save.json.gz','terminal.save.json.gz'):
        check(read_save(stable/name)==read_save(stable_new/name),name)
    paths={'B0':stable_new,'V305':raw/'references/v305/raw/matrix'/('B1-'+CASE),
           'V3051':raw/'references/v3051/raw/matrix'/('B1-'+CASE),'V3052':raw/'matrix'/('B1-'+CASE)}
    if not args.history_only:
        for group in ('B1','B2'):
            paths['V3053-'+group]=fresh/'matrix'/(group+'-'+CASE)
    snapshots={name:capture(folder,name) for name,folder in paths.items()}
    forms=[]
    details=[]
    presets=(('B0','V3052'),('V305','V3052'),('V3051','V3052'))
    if not args.history_only:
        presets+=tuple((before,after) for before in ('B0','V3052') for after in ('V3053-B1','V3053-B2'))
    for before,after in presets:
        a,b=snapshots[before],snapshots[after]
        details.append(comparison(before+' to '+after,a,b,FIELDS))
        if before!='V305' and before!='V3051':
            forms.extend(pairs(before,after,a,b))
    groups=defaultdict(Counter)
    for row in forms:
        tag=(row['prior'],row['later'],row['classification'])
        groups[tag].update(rows=1,**{k:row[k] for k in row if k.endswith(('_delta','_prior','_later'))})
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    csv_file(out/'march-journey-phase-meals.csv',[r for v in snapshots.values() for r in v['rows']])
    csv_file(out/'strict-journey-pairs-and-residual.csv',forms)
    csv_file(out/'strict-journey-accounting.csv',[dict(before=a,after=b,classification=c,**v)
              for (a,b,c),v in sorted(groups.items())])
    csv_file(out/'daily-actual-field-meals.csv',[dict(layer=label,tick=t,**v) for label,record in snapshots.items()
             for t,v in sorted(record['daily'].items())])
    csv_file(out/'related-warehouse-postings.csv',[r for v in snapshots.values() for r in v['focus_postings']])
    csv_file(out/'linked-ai-sorties.csv',[r for v in snapshots.values() for r in v['sorties']])
    csv_file(out/'battle-grain-and-return-ledger.csv',[r for v in snapshots.values() for r in v['battle_settlements']])
    save(out/'first-divergences.json',details)
    save(out/'early-convoy-commitments.json',{k:v['convoy'] for k,v in snapshots.items()})
    save(out/'identity-resolution.json', {name: dict(
        event_records=value['records'], run=value['run'], journeys=value['identity_rows'])
        for name,value in snapshots.items()})
    save(out/'field-exposure.json',{k:dict(metrics=dict(v['totals']),events_sha256=sha(v['path'])) for k,v in snapshots.items()})


if __name__=='__main__':
    main()
