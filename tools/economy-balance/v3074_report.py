"""Verify an existing V3074 archive and regenerate decision tables without a game or simulator."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from common import to_csv, to_json
from v3074_protocol import DOC, file_identity, get, read, read_rows, require
from v3074_reader import audit_history, preflight, read_points, validate_movement


def controlled(root):
    folder=root/'controlled'
    receipts=read(DOC/'controlled-receipts.json')
    require({p.name:file_identity(p) for p in folder.iterdir()}==receipts,'controlled manifest mismatch')
    rows={}
    services=[]
    for name in receipts:
        data=get(folder/name)
        if name.endswith('failure.gz'):
            services.append(dict(file=name,classification='fixture assertion failure',calls=data['calls'],
                                 scope='partial',observed={},shadow_queries=[]))
            continue
        calls=data['calls']
        label=data['label']
        mismatch=label.endswith('move3') and '_auto_transfer_city' not in calls
        observed=Counter()
        # Transaction traces span two commands. old_spans alone would miss the first one.
        for group in data.get('legacy',[dict(rows=data['old_spans'])]):
            observed.update(row['function'] for row in group['rows'] if row['event']=='call')
        services.append(dict(file=name,classification='incorrect original label' if mismatch else 'actual',
                             calls=calls,scope='rollback' if label=='rollback' else 'observed',
                             observed=dict(observed),shadow_queries=[
                                 s['shadow']['queries'] for s in data.get('snapshots',[])]))
        if not mismatch:
            require(label not in rows,'duplicate runner')
            rows[label]=data
    pairs=[]
    for backend in ('python','rust'):
        buy=rows[backend+'-buy3']
        move=rows[backend+'-move3']
        s0=buy['snapshots'][0]
        require(s0['world']==move['snapshots'][0]['world'] and s0['point']['data']==move['snapshots'][0]['point']['data']
                and s0['shadow']==move['snapshots'][0]['shadow'],'different S0')
        actual=read_points(buy['snapshots'],'xiangyang')
        march,=move['marches']
        executed=validate_movement(s0['shadow']['result'],march)
        require(not buy['marches'] and not move['orders'] and not move['requoted'] and move['review_blocked']
                and move['rejections'].get('no_escorts') and move['books']['used']==1,'wrong execution after transfer')
        pairs.append(dict(backend=backend,s0=s0['point']['world_hash'],selection=executed,
                          paid_gold=actual['gold'],purchased=actual['cargo'],escort_bag=actual['bag'],
                          escort=actual['escort'],buy_first_books=buy['books']['used'],
                          move_first_books=move['books']['used'],requote_rejections=move['rejections']))
    require({k:v for k,v in pairs[0].items() if k!='backend'}==
            {k:v for k,v in pairs[1].items() if k!='backend'},'different backend results')
    f=rows['buy4']
    a=read_points(f['snapshots'],'xiangyang')
    crew=validate_movement(f['snapshots'][3]['shadow']['result'],f['marches'][0])
    require(f['books']['used']==3 and a['escort'] not in crew['crew'],'missing independent headroom')
    error=read_points(rows['dispatch-error']['snapshots'],'xiangyang')
    require(error['bag'] is None,'failed dispatch created convoy')
    quiet,traced=rows['quiet'],rows['traced']
    for key in ('domain','save','rng','events','legacy','coverage','meals','calls'):
        require(quiet[key]==traced[key],('observer changed',key))
    failed=rows['rollback']
    require(not failed['events'] and failed['unsealed'] and failed['failure']['buffers_cleared']
            and any(p['stage']=='S2' for p in failed['failed_points']),'rollback')
    return dict(paired=pairs,four_person=dict(escort=a['escort'],cargo=a['cargo'],bag=a['bag'],transfer=crew,books=3),
                failed_dispatch=dict(paid=error['gold'],warehouse_grain=error['cargo'],books=1,order_convoy=None),
                transparency=dict(domain=quiet['domain'],save=quiet['save'],rng=quiet['rng'],events=len(quiet['events']),
                                  meal_rows=len(quiet['meals'])),rollback=failed['failure']),services


def report(root, output):
    prefix=preflight()
    history=root/'history/attempt-1'
    result,journal=audit_history(history)
    controls,services=controlled(root)
    budget={}
    for group in ('controlled','history'):
        rows=read_rows(root/(group+'.jsonl'))
        require([r['seq'] for r in rows]==list(range(1,len(rows)+1)),'ledger sequence')
        budget[group]=dict(Counter(r['event'] for r in rows))
    require(budget['controlled']==dict(runner=12,entered=5,committed=4,failed=1,rolled_back=1)
            and budget['history']==dict(entered=1,committed=1,sealed=1),'incomplete budget')
    pts=get(history/'points.json.gz');s0=pts[0]['point']['data']
    rows=[]
    for snapshot in pts:
        p,world,q=snapshot['point'],snapshot['world'],snapshot['shadow']['result']
        city=world['cities'][p['source']]
        rows.append(dict(stage=p['stage'],formal_anchor=p['anchor'],reference_anchor=p['anchor']+5173,
            current=q['present'],retain=q['retention'],slots=q['slots'],target=q['target'],wanted=q['wanted'],
            room=q['room'],inbound=q['inbound'],books=q['books'],gold=city['gold'],grain=city['grain'],
            roster=city['roster']['officer_ids'],absent=q['absent'],candidate=q['chosen'],
            selection_estimate=q['selection_grain'],service_estimate=q['service_grain'],
            shadow_status=q['status'],actual_transfer_load=None,world_sha256=p['world_hash']))
    to_csv(output/'four-stages.csv',rows)
    to_csv(output/'controlled-service-invocations.csv',services)
    to_json(output/'synthetic-controls.json',controls)
    to_json(output/'actual-postings.json',journal)
    to_json(output/'procurement-alternatives.json',s0)
    to_json(output/'transfer-comparison.json',result)
    to_json(output/'execution-counts.json',dict(local=budget,prefix=prefix,history_retry=0,unrun=[
        'historical counterfactual','natural observation','performance benchmark']))
    return rows


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True,help='validation/v3074/raw or original evidence root')
    parser.add_argument('--output',type=Path,required=True,help='separate derived output directory')
    args=parser.parse_args()
    report(args.archive,args.output)
