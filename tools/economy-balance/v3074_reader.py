"""Offline comparison of sealed receipts; never starts a campaign."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from v3074_protocol import P, file_identity, get, old, require

OFFSET=5173


def translate(stream,row,sign):
    """Only declared top-level numeric identities are transformed."""
    r=deepcopy(row)
    if stream=='events':
        r['sequence']+=sign*OFFSET
        if r['kind']=='issued_command':r['revision']+=sign*3
        if r['kind']=='warehouse_posting':r['posting_seq']+=sign*2045
        if r['kind']=='committed_command':r['postings']+=sign*2045
    elif stream=='meals':r['ledger_anchor']+=sign*OFFSET
    elif stream=='sidecar':
        r['legacy_anchor']+=sign*OFFSET
        for k in ('sequence','call_id','parent'):
            if r[k] is not None:r[k]+=sign*27435
    else:raise ValueError(stream)
    return r


def eligibility(rows,sign):
    result=deepcopy(rows)
    for r in result:
        r['entry_anchor']+=sign*OFFSET
        for entry in [r['result'],*r['preview']]:entry['anchor']+=sign*OFFSET
        if candidate:=r.get('candidate'):
            candidate['anchor']+=sign*OFFSET
            if 'passed_floors' in candidate:candidate['passed_floors']['anchor']+=sign*OFFSET
        for check in r['transfers']:
            check['entry_anchor']+=sign*OFFSET
            for x in [check['result'],*check['marks'].values(),*check['calculations']]:
                x['anchor']+=sign*OFFSET
            if 'created' in check:check['created']['anchor']+=sign*OFFSET
    return result


def preflight():
    active=set(); serial=Counter(); winters=[]; counter=0
    for n in (65,66,67,68):
        rows=old(n,'events.jsonl.gz')
        if n==68:
            require(not active and counter==5173,'T67 recorder position')
            break
        for e in rows:
            counter+=1
            require(e['sequence']==counter and e['commit']==n,'prefix identity')
            if e['kind']=='v307_window_request':
                if e['event']=='military_request_opened':
                    active.add(e['army']);serial[e['army']]+=1
                elif e['event']=='military_request_closed':active.remove(e['army'])
            if e['kind']=='army_convoy' and e['month'] in (11,12,1,2,3) and e['event']=='transport_departed':
                winters.append(e['convoy'])
        if n==67:require(next(e for e in rows if e['kind']=='committed_command')['postings']==2045,'prefix postings')
    require(not winters,'winter transport cache must be recovered')
    refs=dict(events=rows,meals=old(68,'actual-meals.jsonl.gz'),sidecar=old(68,'sidecar.jsonl.gz'))
    require([e['sequence'] for e in rows]==list(range(5174,6587)) and len(refs['meals'])==222 and
            [e['posting_seq'] for e in rows if e['kind']=='warehouse_posting']==list(range(2046,2406)) and
            rows[0]['revision']==4 and refs['sidecar'][0]['sequence']==27436,'mapping domain')
    require(set(e['army'] for e in rows if e['kind']=='v307_window_request')=={168,169} and
            not any(e['kind']=='winter_army_supply' for e in rows),'unrecovered observer state')
    for stream,values in refs.items():
        for r in values: require(translate(stream,translate(stream,r,-1),1)==r,'not invertible')
    ref=old(68,'eligibility.json')
    require(eligibility(eligibility(ref,-1),1)==ref,'eligibility inversion')
    return dict(open_episodes=[],serial=dict(serial),winter_transports=winters,
                planning_seen='cleared by after_command',new_requests=[168,169],events=len(rows),meals=len(refs['meals']))


def read_points(points,source='bajun'):
    require(len(points)==4,'four observations required')
    functions=[('procure',310),('dispatch',943),('start',112),('auto_dispatch_city',1157)]
    for i,(x,stage) in enumerate(zip(points,['S0','S1','S2','S3'],strict=True)):
        p,w,quote=x['point'],x['world'],x['shadow']
        require(p['kind']=='actual' and p['stage']==stage and p['ordinal']==i+1 and
                p['source']==source and p['turn']==w['turn'] and p['phase']==w['phase'] and
                p['command']==points[0]['point']['command'] and p['owner']==w['cities'][source]['owner']
                and (not i or p['anchor']>=points[i-1]['point']['anchor']),('wrong point',stage))
        require((p['function'],p['line'])==functions[i] and p['target']==points[0]['point']['target'],
                'incorrect service boundary')
        if i in (1,2):
            require(p['caller']==('start' if i==1 else 'procure'), 'incorrect purchase parent')
        q=quote['result']
        if q['status']=='infeasible' and q['first_block'] in ('target','phase','slots','books'):
            require(q['selection_grain'] is None and q['service_grain'] is None and q['route'] is None
                    and not q['chosen'] and '_rations' not in quote['queries'], 'short circuit marked evaluated')
        canonical=json.dumps(w,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
        require(p['world_hash']==sha256(canonical.encode()).hexdigest()==quote['before']['world']
                and quote['before']==quote['after'],'detached world')
        require(quote['result']['kind']=='shadow' and quote['result']['actual_creation']=='not_executed','fact/quote mixed')
    order=points[0]['point']['data']['order'];item=points[2]['point']['data']['order']
    require(order in points[0]['point']['data']['quotes'] and
            (order['owner'],order['source'],order['target'])==(item['owner'],item['source'],item['target'])
            and points[1]['point']['data']['order_id']==item['id'],'purchase binding')
    w=[p['world'] for p in points]
    wallet=[v['cities'][source] for v in w]
    books=[v['extension']['command_books']['factions'][order['owner']]['used'] for v in w]
    require(wallet[0]['gold']-wallet[1]['gold']==item['purchase_gold']==order['gold'] and
            wallet[1]['grain']-wallet[0]['grain']==item['purchased']==order['cargo'] and
            books[1]-books[0]==1,'actual purchase')
    require(w[0]['extension']['regional_market']['orders'].get(str(item['id'])) is None and
            all(not any(c.get('regional_order')==item['id'] for c in v['extension']['logistics']['convoys'])
                for v in w[:2]), 'wrong order chronology')
    require(w[1]['extension']['regional_market']['orders'][str(item['id'])]['status']=='purchased','S1 order')
    if item['status']=='failed':
        require(wallet[2]==wallet[1] and books[2]==books[1] and item['convoy'] is None,'failed dispatch custody')
        bag=None
    else:
        require(item['status']=='dispatched','unknown order outcome')
        convoy,=[c for c in w[2]['extension']['logistics']['convoys'] if c['id']==item['convoy']]
        bag=convoy['journeys'][0]['supply']['loaded']
        require(convoy['officers']==[order['actor']] and
                wallet[1]['grain']-wallet[2]['grain']==item['purchased']+bag and
                books[2]-books[1]==1,'actual shipping')
    return dict(order=item['id'],escort=order['actor'],source=source,target=order['target'],
        gold=item['purchase_gold'],cargo=item['purchased'],bag=bag,books=books,
        estimated_net=item['estimated_net'],eta=order['arrival_turn'],quoted_days=[order['days'],order['return_days']],
        source_balances=[[c['gold'],c['grain']] for c in wallet],
        conditions=[p['shadow']['result'] for p in points],final_benefit='not_evaluated')


FILES=('receipt','events','meals','sidecar','eligibility','coverage','save','points','opening','environment')


def verify(folder):
    from v3072_evidence import spans
    from v3073_results import checked_entries
    seal=get(folder/'seal.json')
    require(seal['command']==68 and seal['kind']=='actual' and set(seal['files'])==set(FILES),'seal identity')
    def load(k):
        path=folder/(k+'.json.gz');require(file_identity(path)==seal['files'][k],k);return get(path)
    a={k:load(k) for k in FILES}
    receipt=a['receipt'];reference=old(68,'actual-receipt.json')
    require(a['opening']==old(67,'state.save.json.gz') and a['save']==old(68,'state.save.json.gz') and
            receipt['actual']==reference['actual'] and receipt['revision']==[1,2] and
            reference['before_revision']==4 and reference['after_revision']==5 and
            seal['producer']==a['environment']['commit']==receipt['producer'],'opening, final state or revision')
    require(a['environment']['source']==P['source'] and a['environment']['game']==P['game'] and
            a['environment']['backend']=='rust','engine')
    for k,name in [('events','events.jsonl.gz'),('meals','actual-meals.jsonl.gz'),('sidecar','sidecar.jsonl.gz')]:
        ref=old(68,name)
        require(len(ref)==len(a[k]),('stream length',k,len(a[k]),len(ref)))
        for i,(r,expected) in enumerate(zip(a[k],ref)):
            require(translate(k,r,1)==expected,('stream mismatch',k,i))
    require(a['coverage']==old(68,'coverage.json') and eligibility(a['eligibility'],1)==old(68,'eligibility.json'),'call coverage')
    spans(a['sidecar'],a['coverage'])
    checked_entries(a['eligibility'],a['coverage'],a['events'])
    require(all(r['point']['command']==68 and r['point']['working_copy'] for r in a['points']),'command scope')
    return read_points(a['points'])


def validate_movement(quote, march):
    require(quote['kind']=='shadow' and quote['actual_creation']=='not_executed'
            and quote['status']=='feasible' and march['kind']=='transfer'
            and quote['chosen']==march['officers'] and quote['service_route']==march['quote']
            and quote['service_grain']==march['supply']['loaded'], 'actual service receipt differs from quote')
    return dict(selection_gate=quote['selection_grain'], estimated_load=quote['service_grain'],
                actual_load=march['supply']['loaded'], crew=march['officers'])


def audit_history(folder):
    """Join the four snapshots to the actual journals and the fixed collector identity."""
    producer='afff0fe5558a3ef9948b7769a3283d42a1951fc1'
    require(file_identity(folder/'seal.json')['sha256']==
            '51f1e0bb39f1c244359b1641ba82eeeb348256a4106fa0211d1089405dab0e1f','unexpected historical seal')
    from v3074_protocol import git, identity
    result=verify(folder)
    env=get(folder/'environment.json.gz')
    require(env['commit']==producer and env['hash_seed']=='0' and env['native_sha256']==P['native']['sha256'],
            'unexpected execution provenance')
    for path,receipt in env['files'].items():
        require(identity(git('show',producer+':'+path))==receipt,('module identity',path))
    snapshots=get(folder/'points.json.gz')
    events=get(folder/'events.json.gz')
    points=[row['point'] for row in snapshots]
    anchors=[p['anchor'] for p in points]
    formal=[e for e in events if anchors[0]<e['sequence']<=anchors[2]]
    item=points[2]['data']['order']
    departure,=[e for e in formal if e['kind']=='convoy_departure']
    postings=[(e['resource'],e['delta']) for e in formal if e['kind']=='warehouse_posting']
    require(postings==[('gold',-result['gold']),('grain',result['cargo']),('grain',-result['cargo']),
                       ('grain',-result['bag'])] and departure['id']==item['convoy']
            and departure['officers']==[result['escort']] and departure['target']==result['target']
            and departure['cargo']['grain']==result['cargo'] and departure['rations']==result['bag'],
            'actual posting and departure identity')
    others=[e for e in events if anchors[2]<e['sequence']<=anchors[3] and e['kind']=='book_spend'
            and e['owner']==item['owner']]
    require(sum(e['amount'] for e in others)==result['books'][3]-result['books'][2],'unattributed book')
    checks=[r for r in get(folder/'eligibility.json.gz') if r['city']==item['source'] and r['entry_anchor']==anchors[3]]
    later,=checks
    transfer,=later['transfers']
    require(later['parent']['name']=='run_automatic' and transfer['result']['value'] is False
            and transfer['marks']['slots']['slots']==0 and transfer['result']['line']==1492,'S3 actual short circuit')
    return result, dict(anchors=anchors,old_anchors=[a+OFFSET for a in anchors],confirmed_postings=formal,
                        later_orders=others,actual_s3=later,producer=producer)
