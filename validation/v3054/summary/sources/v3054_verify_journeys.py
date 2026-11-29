"""Independently join the signed history, then check every exposed journey and pair."""

from argparse import ArgumentParser
from ast import literal_eval
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from v305_verify import check, events, sha

CASE = '208-10-2026-211'
BASELINE_COLUMNS = ('meal_days','required','paid','missing','hunger_days','losses','refill_requested','refill_received')
PAIRS = (('B0','V3052'),('B0','V3053-B1'),('B0','V3053-B2'),
         ('V3052','V3053-B1'),('V3052','V3053-B2'))
SAME_OUTPUTS = (
    'march-journey-phase-meals.csv','daily-actual-field-meals.csv','battle-grain-and-return-ledger.csv',
    'related-warehouse-postings.csv','linked-ai-sorties.csv','first-divergences.json',
    'early-convoy-commitments.json','field-exposure.json',
)


def read_meals(event):
    refill = event.get('refill') or {}
    values = 1, event['required_grain'], event['paid_grain'], event['missing_grain'], int(event['hunger_day']), (
        event['losses']), refill.get('requested_refill',0), refill.get('actual_received_grain',0)
    check(values[1]==values[2]+values[3],event)
    return Counter(dict(zip(BASELINE_COLUMNS,values,strict=True)))


def oracle(folder, equivalence_classes):
    indexed = defaultdict(list)
    outbound = {}
    continuation = {}
    arrivals = defaultdict(list)
    battles = {}
    sequence = 0
    for event in events(folder/'events.jsonl.gz'):
        sequence += 1
        check(event.get('sequence',sequence)==sequence,(folder,sequence,event.get('sequence')))
        kind = event['kind']
        if kind=='unit_meal_settled' and event['unit_kind']=='march':
            indexed[event['owner'],event['unit_id']].append(event)
        if kind=='road_march_transition':
            address = (event['owner'],event['unit_id'],event['journey_index'])
            if event['action']=='entered_battle':
                arrivals[event['battle_id']].append(address)
            elif event['action'] in {'departed','return_successor','battle_return_departed'}:
                check(address not in outbound,address)
                outbound[address]=event
                if event['action']=='return_successor':
                    before=event['predecessor']
                    continuation[address]=(event['owner'],before['unit_id'],before['journey_index'])
        elif kind=='road_battle_route_settled':
            key=(event['battle_id'], event['tick'], event['commit'])
            check(key not in battles,key)
            battles[key]=event
    # Raw observer sequence orders every actual departure preceding its ingress;
    # join on explicit settlement references, which may arrive later in that stream.
    # Use shared integer equivalence classes rather than implementation hashes.
    tokens = {}
    lookup = defaultdict(list)
    for address, row in sorted(outbound.items(),key=lambda x:x[1]['sequence']):
        parent = None
        if row['battle_id'] is not None:
            ident=(row['battle_id'],row['tick'],row['commit'])
            b=battles[ident]
            crew={p['id'] for p in b['people'] if p['successor_march']==row['unit_id']}
            check(crew=={p['id'] for p in row['people']},(ident,address))
            check(arrivals[row['battle_id']],(ident,address))
            parent=(b['tick'],b['source'],b['city'],b['outcome'],
                tuple(tuple(p[c] for c in ('id','owner','troops','alive')) for p in b['people']),
                tuple(sorted(tokens[e] for e in arrivals[row['battle_id']])))
        elif address in continuation:
            ref=continuation[address]
            check(address[:2]==ref[:2] and address[2]-1==ref[2],address)
            parent=tokens[ref]
        key=((row['action'],row['owner'],row['tick'],row['birth_turn'],row['departure_turn']),
             tuple(row[field] for field in ('source','original_target','journey_source','target')),
             tuple(row['path']),tuple(tuple(p[c] for c in ('id','owner','troops','alive')) for p in row['people']),
             row['bag'],row['credit_units'],parent)
        tokens[address]=equivalence_classes.setdefault(key,len(equivalence_classes))
        lookup[address[:2]].append((row['sequence'],address))
    totals=defaultdict(Counter)
    for crew, rows in indexed.items():
        birth_sequences, addresses = zip(*lookup[crew])
        for row in rows:
            offset=bisect_right(birth_sequences,row['sequence'])-1
            check(offset>=0,('meal without birth in schema 2 fixture',crew,row['sequence']))
            totals[addresses[offset]].update(read_meals(row))
    by_token=defaultdict(list)
    for key,token in tokens.items():
        by_token[token].append(key)
    return by_token, totals


def archive_rows(path):
    with path.open(newline='',encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def address(unit,leg):
    if not unit:
        return None
    # Historical CSV uses the inherited JSON representation.
    return (*literal_eval(unit),int(leg))


def verify(prior, fresh, original, published):
    tokens={}
    inputs=dict(B0=fresh/'supplement'/('B0-'+CASE),V3052=prior/'matrix'/('B1-'+CASE),
                **{'V3053-'+arm:fresh/'matrix'/(arm+'-'+CASE) for arm in ('B1','B2')})
    expected={label:oracle(path,tokens) for label,path in inputs.items()}
    output=archive_rows(published/'strict-journey-pairs-and-residual.csv')
    report={}
    for old,new in PAIRS:
        a, amounts_old=expected[old]
        b, amounts_new=expected[new]
        matched={(a[k][0],b[k][0]) for k in a.keys() & b.keys() if len(a[k])==len(b[k])==1
                 and a[k][0] in amounts_old and b[k][0] in amounts_new}
        rows=[x for x in output if (x['prior'],x['later'])==(old,new)]
        seen_left,seen_right,paired=set(),set(),set()
        summary=Counter()
        for row in rows:
            left=address(row['prior_unit'],row['prior_leg'])
            right=address(row['later_unit'],row['later_leg'])
            check(left is not None or right is not None,row)
            check(left not in seen_left and right not in seen_right,row)
            if left is not None:
                seen_left.add(left)
            if right is not None:
                seen_right.add(right)
            if left is not None and right is not None:
                check(row['classification']=='same_departure',row)
                paired.add((left,right))
            for metric in BASELINE_COLUMNS:
                before=amounts_old[left][metric] if left else 0
                after=amounts_new[right][metric] if right else 0
                for side, value in (('prior',before),('later',after),('delta',after-before)):
                    check(int(row[f'{metric}_{side}'])==value,(row,metric,side,value))
            summary.update({row['classification']:1})
        check(seen_left==amounts_old.keys() and seen_right==amounts_new.keys()
              and paired==matched and len(rows)==len(seen_left)+len(seen_right)-len(matched),(old,new))
        report[old+' to '+new]=dict(left=len(seen_left),right=len(seen_right),paired=len(matched),rows=len(rows),
            classification=dict(summary), prior_missing=sum(x['missing'] for x in amounts_old.values()),
            later_missing=sum(x['missing'] for x in amounts_new.values()))
        if (old,new)==PAIRS[0]:
            check((('han_xuan',27,0),('han_xuan',27,0)) in matched,'missing actual Han Xuan receipt')
            check(tuple(amounts_old['han_xuan',27,0][f] for f in BASELINE_COLUMNS[:4])==(10,25,25,0),
                  'real fixture count or grain changed')
            check((len(matched),len(rows),len(seen_left),len(seen_right))==(102,368,226,244),report)
            check(summary==Counter(same_departure=102,prior_no_equal_exposure=124,
                                   candidate_no_equal_exposure=142),summary)
    check(sum(v['rows'] for v in report.values())==len(output),'unexpected comparison group')
    unchanged={}
    for file in SAME_OUTPUTS:
        a,b=original/file,published/file
        check(sha(a)==sha(b),('unrelated derived evidence changed',a,b))
        unchanged[file]=sha(a)
    return dict(pairings=report,unchanged=unchanged,
                semantics='Independent raw event joins and integer equivalence classes; whole raw meals and all five partitions checked.')


def main():
    parser=ArgumentParser(description=__doc__)
    for field in ('historical','fresh','original','recomputed'):
        parser.add_argument(field,type=Path)
    args=parser.parse_args()
    print(json.dumps(verify(args.historical,args.fresh,args.original,args.recomputed),indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
