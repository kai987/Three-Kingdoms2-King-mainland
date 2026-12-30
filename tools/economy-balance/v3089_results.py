"""Regenerate the Xuantu decision table and paired outcomes from the published primary ledgers."""
import argparse
import gzip
import hashlib
from pathlib import Path
from unittest.mock import patch

from common import to_csv, to_json
from remake.campaign import verified_save_content
from v3081_analysis import PROTOCOL as prior, summarize
from v3086_results import read
from v3089_natural import SPEC


def fixed(raw,out):
    cases={p.stem:read(p) for p in (raw/'fixed').glob('*.json')}
    assert set(cases)=={'original','high','low','candidate'}
    daily=[]
    actions=[]
    for mode,turns in cases.items():
        assert [r['step'] for r in turns]==list(range(126,133))
        for step in turns:
            after=step['after']
            order=next(o for o in after['orders'] if o['id']==289)
            events=step['events']
            meal,=[e['row'] for e in events if e['event']=='city_meal_settled']
            assert meal['required_grain']==meal['paid_grain']+meal['missing_grain']
            receipt=next((r for r in after['receipts'] if r['convoy']==260),None)
            buys=[e['row'] for e in events if e['event']=='stock_flow' and e['row']['kind']=='buy']
            dispatched=[e['row'] for e in events if e['event']=='departure']
            unloaded=[e['row'] for e in events if e['event']=='delivery']
            daily.append(dict(arm=mode,completed=step['step'],before=step['before']['stock'],after=after['stock'],
                order_forecast=order['expected_grain'],original_eta=order['expected_turn'],deadline=order['deadline'],
                actual_delivery_turn=order['delivered_turn'],posted=order['delivered_grain'],
                remaining_eta=receipt['eta'] if receipt else None,inbound_260=receipt['net'] if receipt else None,
                local_purchases=sum(r['grain'] for r in buys if r['city']=='xuantu' and r.get('payer') in ('xuantu',None)),
                local_gold=sum(r.get('gold') or 0 for r in buys if r['city']=='xuantu' and r.get('payer') in ('xuantu',None)),
                dispatch_ids=[r['id'] for r in dispatched],physical_received=sum(r['cargo']['grain'] for r in unloaded),
                other_received=sum(r['cargo']['grain'] for r in unloaded if r['id']!=260),
                required=meal['required_grain'],paid=meal['paid_grain'],missing=meal['missing_grain'],
                projected_shortage=sum(n for _,n in after['missing']),world=step['world']))
            for e in events:
                if e['event']=='actual_decision':
                    actions.append(dict(arm=mode,completed=step['step'],**e['row']))
    def commits(arm):
        return [r for r in actions if r['arm']==arm and r['completed']==126 and r['accepted']]
    base=commits('original')
    low=commits('low')
    high=commits('high')
    for rows in (low,high,commits('candidate')):
        assert [(r['sha_before'],r['rng_before'],r['source'],r['load']) for r in rows[:2]]==[
            (r['sha_before'],r['rng_before'],r['source'],r['load']) for r in base]
    assert len(base)==2 and low[2]['source']=='donglai'
    for rows in (low,high):
        assert rows[2]['books_before']-rows[2]['books_after']==1
        assert rows[2]['buyer_grain_before']-rows[2]['buyer_grain_after']>=rows[2]['load']
    assert all(r['posted']==536 and r['actual_delivery_turn']==129 for r in daily if r['completed']>=128)
    assert [r['inbound_260'] for r in daily if r['arm']=='original' and r['completed'] in (126,127)]==[4876,4876]
    assert [r['inbound_260'] for r in daily if r['arm']=='candidate' and r['completed'] in (126,127)]==[487,487]
    assert all(r['matched'] for r in cases['original'])
    to_csv(out/'xuantu-turns.csv',daily)
    to_csv(out/'xuantu-decisions.csv',actions)
    to_json(out/'fixed-decision.json',dict(same_prefix=[r['sha_before'] for r in base],
        additional_load_lower=low[2]['load'],additional_load_upper=high[2]['load'],
        original_meals_unpaid=sum(r['missing'] for r in daily if r['arm']=='original'),
        candidate_meals_unpaid=sum(r['missing'] for r in daily if r['arm']=='candidate')))


def uncompressed_hash(path):
    key=hashlib.sha256()
    with gzip.open(path,'rb') as stream:
        for chunk in iter(lambda:stream.read(1<<20),b''):
            key.update(chunk)
    return key.hexdigest()


def natural(raw,out):
    metrics=('shortage_turns','due','paid','missing','confirmed_repeat_shipments','confirmed_repeat_local_buys',
             'confirmed_duplicates','overlaps','convoy_rations','convoy_rationed_person_days',
             'convoy_hunger_losses','convoy_books','city_grain_security_books','battles')
    rows=[]; checks=[]
    for case in SPEC['holdouts']:
        name=f"{case['scenario']}-{case['seed']}"
        results={}
        fingerprints={}
        for arm in ('control','release','candidate'):
            folder=raw/'paired'/arm/name
            with patch.dict(prior,turn_limit=case['turns']):
                values,dupes,_,_,turns=summarize(folder/'observation')
            assert values==read(folder/'costs.json') and dupes==read(folder/'overlaps.json')
            book_lane='release' if arm=='control' else arm
            books=read(raw/'books'/book_lane/name/'totals.json')
            assert books['matched']==len(turns)==case['turns']
            results[arm]={k:values.get(k,0) for k in metrics}
            results[arm].update(support_books=books['support_books'],all_books=books['all_books'])
            fingerprints[arm]=uncompressed_hash(folder/'observation/events.jsonl.gz')
        assert results['release']==results['control'] and fingerprints['release']==fingerprints['control']
        for f in ('opening.json.gz','observation/terminal.json.gz'):
            assert read(raw/'paired/control'/name/f)==read(raw/'paired/release'/name/f)
        base=verified_save_content(read(raw/'paired/release'/name/'opening.json.gz'))['state']
        test=verified_save_content(read(raw/'paired/candidate'/name/'opening.json.gz'))['state']
        assert test['extension'].pop('monsoon_cargo_rules_version')==3089 and base==test
        for key,baseline in results['release'].items():
            treatment=results['candidate'][key]
            rows.append(dict(scenario=case['scenario'],seed=case['seed'],turns=case['turns'],metric=key,
                original=results['control'][key],default_off=baseline,candidate=treatment,delta=treatment-baseline))
        checks.append(dict(case=name,raw_event_sha256=fingerprints))
    to_csv(out/'holdout-comparison.csv',rows)
    to_json(out/'holdout-verification.json',checks)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    fixed(a.raw,a.output);natural(a.raw,a.output)
