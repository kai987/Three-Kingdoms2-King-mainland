"""Rebuild the CSV tables using only the archived saves, events and state digests."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
RAW = BASE/'raw'
OUTPUT = BASE/'summary/data'


def read(path):
    payload = path.read_bytes()
    return json.loads(gzip.decompress(payload) if path.suffix == '.gz' else payload)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_output(name, records):
    with (OUTPUT/(name+'.csv')).open('w',newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def main():
    scenarios, cases, payments, controlled = [], [], [], []
    for path in sorted((RAW/'natural').iterdir()):
        spec = read(path/'result.json')
        events = read(path/'orders.json.gz')
        turns = read(path/'turns.json')
        on = read(RAW/'equivalence'/(path.name+'.json'))
        assert len(turns)==spec['turns']==len(on['turns'])
        matched = sum(all(b[k]==a[k] for k in ('turn','rng','world')) for a,b in zip(turns,on['turns']))
        assert matched == sum(x['equal'] for x in on['turns'])
        hits = [r for r in events if r['convoy'] and 'transfer' in r and r['post_present']==r['retained']]
        scenarios.append(dict(scenario=path.name,seed=spec['seed'],turns=len(turns),selected=len(events),
                              conflicts=len(hits),urgent=sum(r['urgent'] for r in hits),
                              actual_substitutions=len(on['decisions']),equal_domain_and_rng=matched))
        for r in hits:
            cases.append({k:r[k] for k in ('turn','source','grain_city','front','convoy','load','present',
                'post_present','retained','transfer','troops','urgent','days','free','bills','local','original_deadline')})
    for name in ('competition','urgent'):
        source=RAW/'natural/227-02'
        facts=read(source/(name+'.json'))
        original=source/(name+'.save.json.gz')
        baseline=read(source/'turns.json')
        timeline={r['turn']:r for r in baseline}
        for backend in ('python','rust'):
            for arm in ('control','candidate'):
                folder=RAW/'paired'/(backend+'-'+arm)
                rows=read(folder/(name+'.events.json.gz'))
                snapshots=read(folder/(name+'.turns.json'))
                report=next(r for r in read(folder/'report.json') if r['case']==name)
                assert sha(original)==report['save_sha256'] and read(original)['checksum']==report['save_checksum']
                assert all(all(s[k]==timeline[s['turn']][k] for k in ('world','rng')) for s in snapshots)
                assert report['events_digest']==hashlib.sha256(json.dumps(
                    rows,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                meals=[r for r in rows if r['event']=='city_meal_settled' and r['city']==facts['grain_city']]
                receipts=[r for r in rows if r['event']=='receipt' and r.get('convoy')==facts['convoy']]
                assert len(receipts)==1 and len(meals)==len(snapshots)
                assert all(r['required_grain']==r['paid_grain']+r['missing_grain'] for r in meals)
                payments.append(dict(case=name,start_turn=facts['turn'],backend=backend,arm=arm,meals=len(meals),
                    due=sum(r['required_grain'] for r in meals),paid=sum(r['paid_grain'] for r in meals),
                    missing=sum(r['missing_grain'] for r in meals),received=receipts[0]['received'],
                    receipt_tick=receipts[0]['tick'],current_deadline=receipts[0]['current_deadline'],
                    original_deadline_status='already elapsed at checkpoint',
                    substitutions=sum(r['event']=='personnel_reservation' for r in rows),
                    actual_front_receipts_for_proposed_officer=sum(r['event']=='road_march_transition' and
                        r['action']=='city_received' and r['city']==facts['front'] for r in rows),
                    same_state_turns=len(snapshots),final_state=report['final_domain'],events_hash=report['events_digest']))
        subgroup=[r for r in payments if r['case']==name]
        assert len({(r['final_state'],r['events_hash']) for r in subgroup})==1
    for backend in ('python','rust'):
        folder=RAW/'controlled'/('controlled-'+backend)
        for arm in ('disabled','enabled'):
            case=read(folder/(arm+'.json'))
            opening,chosen,close=(case[k] for k in ('opening','after_dispatch','after_deadline'))
            records=case['events']
            assert read(folder/'input.save.json.gz')['checksum']==case['save_checksum']
            city_meals=[x for x in records if x['kind']=='city_meal_settled']
            arrivals=[p for x in records if x['kind']=='road_march_transition' and x['action']=='city_received'
                      and x['city']=='hefei' for p in x['people']]
            receipts=[x for x in records if x['kind']=='receipt']
            assert sum(x['received'] for x in receipts)+opening['food']-sum(x['paid_grain'] for x in city_meals)==close['food']
            controlled.append(dict(backend=backend,arm=arm,channel=receipts[0]['channel'],
                actual_food_receipt=receipts[0]['received'],purchase_cost_gold=
                    opening['gold']-chosen['gold']+opening['source_gold']-chosen['source_gold'],
                books=opening['books']-chosen['books'],source_officers=chosen['source_present'],
                meals=len(city_meals),due=sum(x['required_grain'] for x in city_meals),
                paid=sum(x['paid_grain'] for x in city_meals),opening_grain=opening['food'],closing_grain=close['food'],
                front_officers_received=len(arrivals),front_troops_received=sum(p['troops'] for p in arrivals)))
    csv_output('natural-screen',scenarios)
    csv_output('last-slot-competition',cases)
    csv_output('same-save-consumption',payments)
    csv_output('controlled-services',controlled)


if __name__ == '__main__':
    main()
