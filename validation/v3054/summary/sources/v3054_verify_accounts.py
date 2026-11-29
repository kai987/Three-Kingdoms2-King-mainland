"""Cross-check late allocations with the older ordered ledger, independently of their reporter."""

from collections import Counter
import csv

from v305_verify import MilitaryRequests, check, events, read_json, read_save

CASE='208-10-2026-211'


def table(path):
    with path.open(newline='',encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def verify(prior,fresh,outputs):
    files=outputs/'city-account-checkpoints.csv'
    anchors={(r['layer'],r['city'],int(r['tick'])):r for r in table(files)}
    categories={(r['city'],int(r['tick']),r['resource'],r['category']):
                  (int(r['prior']),int(r['new']),int(r['delta']))
                for r in table(outputs/'city-difference-by-posting.csv')}
    receipts={(r['layer'],int(r['sequence'])):r for r in table(outputs/'military-request-events-in-order.csv')
              if r['kind']=='military_receipt'}
    winter=read_json(outputs/'military-summary.json')['winter']
    city_stats={}
    checked=Counter()
    sets=(
        ('V3052',prior/'matrix'/('B1-'+CASE)),
        ('V3053-B1',fresh/'matrix'/('B1-'+CASE)),
        ('V3053-B2',fresh/'matrix'/('B2-'+CASE)),
    )
    for layer, path in sets:
        state,_,_=read_save(path/'opening.save.json.gz')
        military=MilitaryRequests(state['month'])
        balances=Counter()
        for raw in events(path/'events.jsonl.gz'):
            event=raw['kind']
            if event.startswith(('military_request_','military_receipt')):
                military.record(raw)
            if event=='warehouse_posting' and raw['city'] in ('danyang','jiujiang') and raw['resource']!='ownership':
                balances[raw['city'],raw['resource'],raw['category']]+=raw['delta']
            if event!='city_meal_settled':
                continue
            ident=layer,raw['city'],raw['settlement_tick']
            if ident not in anchors:
                continue
            city,tick=ident[1:]
            target=anchors[ident]
            # The real charge has already posted before the meal notification.
            # Add it back only for the pre-meal snapshot, then restore the ledger.
            key=(city,'grain','city_consumption')
            balances[key]+=raw['paid_grain']
            for resource in ('grain','gold'):
                delta=sum(value for (c,t,_),value in balances.items() if (c,t)==(city,resource))
                check(state['cities'][city][resource]+delta==int(target[resource]),(ident,resource))
            city_stats[ident]=Counter({(resource,cat):value for (c,resource,cat),value in balances.items() if c==city})
            balances[key]-=raw['paid_grain']
            checked['city_checkpoints']+=1
        score,_=military.summary(72,{},set())
        mapping={'winter_requests':'count','requested_grain':'requested','timely_received_grain':'current_timely',
                 'timely_at_original_deadline':'original_timely','late_received_grain':'current_late',
                 'unresolved_grain':'unresolved','cancelled_grain':'cancelled'}
        check(all(score[a]==winter[layer][b] for a,b in mapping.items()),layer)
        for r in military.receipts:
            saved=receipts.pop((layer,r['sequence']))
            check((saved['current_timely'],saved['original_timely'],int(saved['credited']))==
                  (str(r['timely']),str(r['original_timely']),r['credited']),(layer,r))
            checked['military_receipts']+=1
    check(not receipts,'extra receipt entries')
    for (city,tick,resource,category), reported in categories.items():
        sides=[city_stats[layer,city,tick][resource,category] for layer in ('V3052','V3053-B1')]
        check((*sides,sides[1]-sides[0])==reported,(city,tick,resource,category))
        checked['city_category_differences']+=1
    check(checked['city_checkpoints']==len(anchors)==8,checked)
    return dict(checked,independent='Retained prior MilitaryRequests fold and post-debit reversal from ordered raw records.')
