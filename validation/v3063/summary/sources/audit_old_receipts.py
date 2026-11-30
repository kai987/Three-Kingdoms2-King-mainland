"""Check the pinned V3062 records without loading a campaign or advancing time."""
from argparse import ArgumentParser
import base64
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import zlib


ARCHIVE = 'aa923a0079f868a727b3d679e2ba5380ab63d753'
MANIFEST = '778e1c29eb848f0e8afbfdd12e5e91325e287e6321e925cff07c3e17cc3ab1a8'
OLD_SOURCE = '1e56aea46c376693008e5d3aac3d9f1b08ce28a6'


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as source:
        yield from map(json.loads,source)


def one(items):
    row, = items
    return row


def contents(path):
    with gzip.open(path, 'rt', encoding='utf-8') as source:
        payload = json.load(source)
    checksum = payload.pop('checksum')
    assert digest(json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()) == checksum
    assert payload['version'] == 3
    return json.loads(zlib.decompress(base64.b64decode(payload['deflate'],validate=True)))


def arrivals(old):
    events = {r['sequence']:r for r in rows(old/'raw/N3/C-window/events.jsonl.gz')}
    for tick, seq, due, before, after in ((690,97538,527,1674,1147),(700,99275,526,1206,680)):
        meal = events[seq]
        debit = events[seq-1]
        assert (meal['kind'],meal['city'],meal['settlement_tick'],meal['required_grain'],meal['paid_grain'],
                meal['grain_before_settlement'],meal['grain_after_settlement']) == (
            'city_meal_settled','jiameng',tick,due,due,before,after)
        assert (debit['category'],debit['balance_before'],debit['balance_after'],debit['delta'],
                debit['event_tick'],debit['phase']) == ('city_consumption',before,after,-due,tick,'ai')
    receipts = []
    for number, post, grain in ((91,97664,556),(94,97681,284)):
        item, cargo = events[post], events[post+1]
        assert (item['city'],item['site'],item['phase'],item['convoy_id'],item['delta']) == (
            'jiameng','logistics._unload','arrivals',number,grain)
        assert (cargo['kind'],cargo['operation'],cargo['convoy'],cargo['tick'],cargo['reference'],
                cargo['before']['grain']-cargo['after']['grain']) == (
            'cargo_posting','delivered',number,690,{'city':'jiameng'},grain)
        receipts.append(dict(convoy=number,warehouse_sequence=post,cargo_sequence=post+1,quantity=grain,tick=690))
    posts = []
    total = Counter()
    balance = 1674
    for seq in range(97537,99275):
        r = events[seq]
        if r['kind'] != 'warehouse_posting' or r['city']!='jiameng' or r['resource']!='grain':
            continue
        assert r['balance_before']==balance and r['balance_after']==balance+r['delta']
        total[r['category']] += r['delta']
        balance = r['balance_after']
        posts.append({k:r.get(k) for k in ('sequence','owner','phase','event_tick','event_year','event_month','event_day',
                                          'category','convoy_id','balance_before','delta','balance_after')})
    assert balance==680
    assert dict(total)=={'city_consumption':-1053,'convoy_delivery':840,'payroll.pay_city':-42,
                         'market_exchange':1000,'march_supply.advance_unit':-1739}
    march_event = events[98517]
    idx = one(r for r in rows(old/'raw/N3/C-window/actual-meals.jsonl.gz')
              if r['kind']=='actual_unit_meal' and r['unit_kind']=='march' and r['unit']==160 and r['tick']==691)
    refill = march_event['refill']
    assert (march_event['current_city'],march_event['unit_id'],march_event['tick'])==('jiameng',160,691)
    assert idx['ledger_anchor']==98516 and idx['refill']==refill
    assert idx['node']['available']==2945-526==2419 and idx['node']['basic_deficit']==3912
    assert (refill['warehouse_before'],refill['warehouse_after'],refill['actual_received_grain'],
            refill['city_essential_rations'],march_event['paid_grain'],idx['moved'])==(2945,2771,174,526,174,0)
    target = {
        '159:2':(95578,680,4367),
        '161:4':(95579,680,4357),
        '160:5':(102808,720,3873),
    }
    failed = []
    for episode,(seq,tick,missing) in target.items():
        r = events[seq]
        assert (r['kind'],r['episode'],r['tick'],r['status'],r['unmet'])==(
            'military_request_closed',episode,tick,'failed',missing)
        found = [t for t in events.values() if t.get('unit_id')==r['army'] and t['kind']=='road_march_transition'
                 and t['action'] in ('return_successor','retreat_received','city_received')]
        failed.append(dict(closed=r,actual_delivery_receipts=[
            t for t in events.values() if t.get('episode')==episode and t['kind']=='military_receipt'],
                           journey_events=found))
    terminal = read(old/'raw/N3/C-window/terminal-assets.json')
    returning = one(u for u in terminal['units'] if u['id']==160 and u['kind']=='march')
    last, = returning['journeys']
    assert terminal['observed_open_requests']=={} and returning['returning'] and not last['reached']
    assert last['start']==720 and last['target']=='qianwei'
    rules = read(old/'raw/N3/C-window/receipt.json')['rules']
    assert rules=={'army_ration_budget_rules_version':306,'node_refill_rules_version':3062}
    return dict(rules=rules,credit_690=receipts,warehouse_delta_totals=dict(total),closing_city_grain=balance,
                meal_690=events[97538],army_691=dict(original=march_event,measurements=idx),
                meal_700=events[99275],closed_failed_requests=failed,still_open_return_160=returning),posts


def return_190(old, arm):
    directory = old/'raw/190'/arm
    records = [r for r in rows(directory/'events.jsonl.gz') if r.get('unit_id')==190 and r.get('unit_kind')=='march']
    paid = [r for r in records if r['kind']=='unit_meal_settled']
    end = one(r for r in paid if r['tick']==448)
    assert end['reached_route_endpoint'] and end['unit_status']=='outbound'
    returned = one(r for r in records if r.get('action')=='return_successor')
    assert (returned['tick'],returned['bag'],returned['target'])==(450,0,'nanjun')
    back = [r for r in paid if r['unit_status']=='returning']
    empty, receipt, last = back[:-2],back[-2],back[-1]
    assert [r['tick'] for r in empty]==list(range(451,459))
    assert all(r['hunger_day'] and not r['paid_grain'] for r in empty)
    assert sum(r['losses'] for r in empty)==48
    assert (receipt['tick'],receipt['sequence'],receipt['current_city'],receipt['refill']['actual_received_grain'],
            receipt['paid_grain'],receipt['remaining_rations'])==(459,4766,'nanyang',109,16,93)
    assert (last['tick'],last['sequence'],last['paid_grain'],last['remaining_rations'])==(460,4792,16,77)
    state = contents(directory/'terminal.save.json.gz')
    live = one(u for u in state['extension']['travel']['marches'] if u['id']==190)
    book = live['supply']
    saved_probe = one(u for u in read(directory/'terminal-assets.json')['units'] if u['kind']=='march' and u['id']==190)
    assert live['status']=='returning' and saved_probe['returning'] and not saved_probe['journeys'][-1]['reached']
    assert book['refills'][-1]=={'tick':458,'turn':46,'kind':'city','source':'nanyang','grain':109}
    assert (book['loaded'],book['received'],book['remaining'],book['consumed'],book['clock_tick'])==(0,109,77,32,460)

    def cost(meals):
        return [sum(r[field] for r in meals) for field in ('missing_grain','losses')]

    focus = cost([r for r in paid if 440<=r['tick']<=448])
    whole, returning = cost(paid),cost(back)
    assert (focus,whole,returning)==([9,6],[147,54],[138,48])
    return dict(arm=arm,tracked_outbound=focus,full_window=whole,returning=returning,physical_end=end,
                return_successor=returned,first_empty_tick=451,last_empty_tick=458,actual_receipt=receipt,
                last_meal=last,old_clock_at_receipt=book['refills'][-1],terminal=saved_probe)


def audit(old, output):
    order = [('first',46305197646),('second',46305788488),('third',46306817970),('final',46307445807)]
    paths = ['summary/checks/stage-status.json','summary/checks/effects.json','summary/checks/protocol.json',
             'summary/checks/verified-candidate.json','summary/checks/source-identities.json',
             'summary/docs/effects.md','summary/docs/mechanism.md','summary/docs/technical.md',
             'summary/checks/github-ci.json','raw/N2/C-window/receipt.json','raw/219/B/receipt.json',
             'raw/N3/C-window/events.jsonl.gz','raw/N3/C-window/actual-meals.jsonl.gz',
             'raw/N3/C-window/terminal-assets.json','raw/N3/C-window/receipt.json']
    paths += [f'raw/190/{arm}/{name}' for arm in ('B','C-window')
              for name in ('events.jsonl.gz','terminal-assets.json','terminal.save.json.gz')]
    paths += [f'summary/attempts/github-{k}-jobs.json' for k,n in order[:-1]]
    paths += [f'raw/{case}/performance-{case}-{arm}.json' for case in ('N2','N3') for arm in ('B','C')]
    paths += ['raw/entered-advances.jsonl','summary/browser/browser-proof.json','summary/checks/observer-transaction.json']
    manifest = (old/'SHA256SUMS.txt').read_bytes()
    assert digest(manifest)==MANIFEST
    all_paths = {name:h for h,name in (line.split('  ',1) for line in manifest.decode().splitlines())}
    selected = {k:all_paths[k] for k in paths}
    assert all(digest((old/k).read_bytes())==h for k,h in selected.items())
    status = read(old/'summary/checks/stage-status.json')
    assert status['local_effect']=='rejected' and status['bounded_natural_screen']=='not_run'
    assert status['original_v306_admission']=='rejected' and status['full_economic_admission']=='not_evaluated'
    ci_runs = []
    for key,run_id in order:
        path = 'summary/checks/github-ci.json' if key=='final' else f'summary/attempts/github-{key}-jobs.json'
        r = read(old/path)
        assert r['url'].endswith('/'+str(run_id)) and r['status']=='completed'
        counts = Counter(j['conclusion'] for j in r['jobs'])
        assert (r['conclusion']=='success' and not counts['failure']) if key=='final' else (
            r['conclusion']=='cancelled' and counts['failure']>0)
        ci_runs.append(dict(run=run_id,attempt=r['attempt'],head=r['headSha'],
                            conclusion=r['conclusion'],jobs=dict(counts),member=path))
    log, postings = arrivals(old)
    output.mkdir(parents=True,exist_ok=True)
    values = dict(archive=ARCHIVE,source=OLD_SOURCE,pinned_manifest_sha256=MANIFEST,pinned_members=selected,
                  jiameng=log,march_190=[return_190(old,a) for a in ('B','C-window')],
                  original_workflows=ci_runs,old_effect_blocks=status['local_effect_blocks'],
                  historical_advances_this_audit=0)
    (output/'old-receipts.json').write_text(json.dumps(values,indent=2,ensure_ascii=False)+'\n')
    with (output/'jiameng-warehouse.csv').open('w',newline='',encoding='utf-8') as out:
        writer=csv.DictWriter(out,fieldnames=postings[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(postings)
    print(json.dumps(dict(pinned_members=len(selected),jiameng_postings=len(postings),
                         real_convoy_grain=840,receipt_190=459,terminal_rations_190=77,prior_workflows=len(ci_runs))))


if __name__=='__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('old',type=Path,help='validation/v3062 at the pinned archive commit')
    cli.add_argument('output',type=Path)
    args = cli.parse_args()
    audit(args.old,args.output)
