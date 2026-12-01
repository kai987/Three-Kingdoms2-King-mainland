"""Join production-call and custody identities from immutable receipts without starting a campaign."""
from collections import Counter
from v3074_protocol import get, require
from remake.campaign import verified_save_content
from common import to_json


def join(raw,out):
    h=raw/'history/attempt-1'
    pts=get(h/'points.json.gz')
    tr=get(h/'sidecar.json.gz')
    links=[]
    for x,kind in zip(pts,('line','call','return','call'),strict=True):
        p=x['point']
        hits=[r for r in tr if r['line']==p['line'] and r['event']==kind
              and r['function'].split('.')[-1]==p['function'] and r['legacy_anchor']==p['anchor']
              and r['owner']==p['owner'] and r['source'] in (None,p['source'])]
        if len(hits)>1: hits=[r for r in hits if r['source']==p['source']]
        event,=hits
        links.append(dict(stage=p['stage'],actual_function=event['function'],caller=p['caller'],
            caller_line=p['caller_line'],call_id=event['call_id'],parent=event['parent'],
            trace_sequence=event['sequence'],formal_anchor=p['anchor']))
    require(links[1]['parent']==links[2]['call_id'] and links[2]['parent']==links[0]['call_id'],'actual parents')
    end=verified_save_content(get(h/'save.json.gz'))['state']
    item=pts[2]['point']['data']['order']
    convoy,=[c for c in end['extension']['logistics']['convoys'] if c['id']==item['convoy']]
    q=pts[0]['shadow']['result']
    require(end['extension']['regional_market']['orders'][str(item['id'])]['convoy']==convoy['id']
            and convoy['officers']==[item['actor']] and not convoy['delivery_done'],'open custody identity')
    account=dict(convoy=convoy['id'],order=item['id'],end_status=convoy['status'],crew=convoy['officers'],
                 cargo=convoy['cargo'],initial=convoy['initial_cargo'],delivered=convoy['delivered'],
                 cargo_ledger=convoy['cargo_ledger'],journey_accounts=[j['supply'] for j in convoy['journeys']],
                 transfer=dict(actual='not_created',conditional_cities=q['service_route']['path'],
                               quoted_days=q['service_route']['days'],selected=q['chosen'],troops=q['troops']))
    core=[]
    for f in sorted((raw/'controlled').glob('*.json.gz')):
        receipt=get(f);marches=receipt['marches']
        for march in marches:
            if march['kind']!='transfer':continue
            sides=[r for r in receipt['old_spans'] if r['function'].endswith('._queue_march') and
                   r['source']==march['source'] and r['event'] in ('call','return')]
            if not sides:continue
            a,b=sides
            require(a['call_id']==b['call_id'] and b['outcome']=='normal','purchase/transfer service boundary')
            before=a['raw']['cities'][march['source']]['city'];after=b['raw']['cities'][march['source']]['city']
            require(before['grain']-after['grain']==march['supply']['loaded'] and before['gold']==after['gold'],
                    'transfer actual warehouse posting')
            core.append(dict(receipt=f.name,crew=march['officers'],march_id=march['id'],
                       grain=[before['grain'],after['grain']],gold=[before['gold'],after['gold']],
                       actual_loaded=march['supply']['loaded'],span=a['call_id'],created=True))
    require(len(core)>=3,'missing paid transfer evidence')
    return dict(linked_stages=links,history_close=account,controlled_transfers=core,
                query_counts=dict(Counter(name for row in pts for name in row['shadow']['queries'])),
                historical_live_service_counts=dict(Counter(r['function'] for r in tr if r['event']=='call')))
