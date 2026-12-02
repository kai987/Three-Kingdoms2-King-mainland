"""Audit player-visible timings, saved resource holds and optimization parity."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

from common import to_csv
from remake import march_supply, staging_supply, strategic_granary, transport_capacity, transport_emergency
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3085_results import compare, lines, percentile


def snapshots(directory, locks, waits):
    case = directory.name
    scenario = json.loads((directory/'run.json').read_text())['scenario']
    game = engine(scenario)
    terminal_holds = {}
    last_receipt_turn = 0
    turns = iter(lines(directory/'turns.jsonl.gz'))
    for file in sorted(directory.glob('turn-*.json.gz')):
        saved = json.loads(gzip.decompress(file.read_bytes()))
        game.load_save(saved,game.revision)
        state = game.state
        step = state.turn-1
        # Consume only receipts at or before this checkpoint.
        while last_receipt_turn < step:
            row=next(turns)
            for move in row['moves']:
                if move['event']=='terminal' and move['reusable_turn'] is not None:
                    for officer in move['received_officers']:
                        terminal_holds[str(officer)]=move['reusable_turn']
            last_receipt_turn = row['step']
        book=state.extension['logistics']
        cooling={key:until for key,until in book['receipts'].items()
                 if not key.startswith('city:') and until>state.turn}
        unexplained={k:v for k,v in cooling.items() if terminal_holds.get(k)!=v}
        active=list(staging_supply.active(state))
        raw=state.extension.get(staging_supply.FIELD,[])
        assert len(raw)==len(active)
        granary=list(strategic_granary.commitments(state))
        raw_orders=strategic_granary.pool(state)['orders'].values()
        locks.append(dict(case=case,step=step,alive_factions=len({c.owner for c in state.cities.values()}-{'neutral'}),
             grain=sum(c.grain for c in state.cities.values()),gold=sum(c.gold for c in state.cities.values()),
             residents=sum(r.get('population',0) for r in state.extension['city_development']['cities'].values()),
             soldiers=sum(o.troops for o in state.officers.values()),city_reserves=sum(c.reserves for c in state.cities.values()),
             officer_cooldowns=len(cooling),unsupported_officer_cooldowns=unexplained,
             raw_staging=len(raw),effective_staging=len(active),staging_grain=sum(p['reserved'] for p in active),
             raw_granary_reservations=sum(r['status']=='reserved' for r in raw_orders),effective_granary=len(granary),
             granary_grain=sum(r['load']+r['rations'] for r in granary)))
        for convoy in book['convoys']:
            if convoy['status']!='waiting':
                continue
            journey=convoy['journeys'][-1]
            here=march_supply.current_city(journey)
            if here is None:
                continue
            emergency=convoy.get('emergency',{})
            city=state.cities[here]
            source=state.cities[convoy['source']]
            own_slot=(transport_capacity.origin_key(state,source.id,source.owner)==
                      transport_capacity.origin_key(state,source.id,convoy['owner']))
            waits.append(dict(case=case,step=step,convoy=convoy['id'],age=state.turn-convoy['journeys'][0]['departure_turn'],
                 here=here,city_owner=city.owner,owner=convoy['owner'],here_accepts=transport_emergency.can_receive(game,state,convoy,city),
                 officers=convoy['officers'],gold=convoy['cargo']['gold'],grain=convoy['cargo']['grain'],
                 reserves=convoy['cargo']['reserves'],treasure=convoy['cargo']['treasure'],bag=journey['supply']['remaining'],
                 origin=source.id,origin_owner=source.owner,occupies_current_owner_slot=own_slot,
                 origin_active_count=transport_capacity.active_count(state,source),origin_limit=transport_capacity.active_limit(state),
                 granary_order=convoy.get('strategic'),delivered=convoy['delivery_done'],reason=convoy['reason'],emergency=emergency.get('status'),target=emergency.get('target'),
                 last_route_budget=emergency.get('route_budget'),last_local_supply=emergency.get('local_supply')))


def browser(root, output):
    results=[]
    native={}
    matches=[]
    for file in (root/'browser.jsonl',root/'browser-baseline.jsonl'):
        if not file.is_file():
            continue
        groups=defaultdict(list)
        for line in file.read_text().splitlines():
            row=json.loads(line)
            groups[row['case'],row['period'],tuple(row['before'])].append(row)
        for (case,year,date), rows in groups.items():
            assert len({r['checksum'] for r in rows})==1
            turn=rows[0]['turn']
            capture=root/(file.name+f'.after-{case}-{turn}.gz')
            saved=verified_save_content(json.loads(gzip.decompress(capture.read_bytes())))
            stage='screen' if turn-1<=180 else 'long'
            if (case,stage) not in native:
                native[case,stage]={r['step']:r['world'] for r in lines(root/stage/case/'turns.jsonl.gz')}
            domain=digest(saved['state'])
            assert domain==native[case,stage][turn-1], (case,turn,'browser domain differs from native')
            matches.append(dict(file=capture.name,case=case,turn=turn,world=domain))
            result=dict(build='release' if file.name=='browser.jsonl' else 'baseline',case=case,year=year,
                        date=list(date),kind='annual' if date[1:]==(12,21) else 'month' if date[2]==21 else 'normal',
                        samples=len(rows),prior_hash=rows[0]['priorHash'],checksum=rows[0]['checksum'],input_bytes=rows[0]['inputBytes'],
                        export_bytes=rows[0]['exportBytes'])
            for col in ('ms','importMs','exportMs','reloadMs'):
                values=[r[col] for r in rows]
                result.update({col+'_p50':percentile(values,.5),col+'_p95':percentile(values,.95)})
            results.append(result)
    if results:
        to_csv(output/'browser-native-equivalence.csv',matches)
        to_csv(output/'browser-performance.csv',results)
        indexed={(r['case'],r['year'],r['kind']):r for r in results if r['build']=='release'}
        pairs=[]
        for old in (r for r in results if r['build']=='baseline'):
            new=indexed[old['case'],old['year'],old['kind']]
            assert old['checksum']==new['checksum'] and old['samples']==new['samples'] and old['prior_hash']==new['prior_hash']
            pairs.append(dict(case=old['case'],year=old['year'],kind=old['kind'],samples_per_build=old['samples'],
                before_p50=old['ms_p50'],after_p50=new['ms_p50'],before_p95=old['ms_p95'],after_p95=new['ms_p95'],
                checksum=new['checksum']))
        if pairs:
            to_csv(output/'browser-before-after.csv',pairs)


def review(root, output):
    output.mkdir(parents=True,exist_ok=True)
    equivalence=[]
    for stage in ('screen','long'):
        locks,waits=[],[]
        for d in sorted((root/stage).iterdir()):
            snapshots(d,locks,waits)
            n=json.loads((d/'run.json').read_text())['steps']
            new=root/'optimized'/stage/d.name
            assert json.loads((new/'run.json').read_text())['steps']==n
            equivalence.append(dict(stage=stage,**compare(d,new,0,n)))
        to_csv(output/f'{stage}-checkpoint-locks.csv',locks)
        if waits:
            to_csv(output/f'{stage}-waiting-at-checkpoints.csv',waits)
        if any(r['unsupported_officer_cooldowns'] for r in locks):
            raise ValueError('A cooldown was not matched to a real terminal receipt')
    to_csv(output/'optimization-equivalence.csv',equivalence)
    browser(root,output)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    review(args.raw,args.output)
