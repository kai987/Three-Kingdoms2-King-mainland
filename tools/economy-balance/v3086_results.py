"""Independently reconcile archived releases, payments, blocked quotes and reloads."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path

from common import to_csv, to_json
from remake.campaign import digest, verified_save_content
from remake.route_hazards import evaluate_leg
from v3081_observe import engine
from v3085_results import lines
from v3086_fixed import simulate
from v3086_replay import PROTOCOL


def read(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix=='.gz' else raw)


def fixed(raw,out):
    rows=[]
    for directory in sorted((raw/'fixed/release').iterdir()):
        old=read(raw/'fixed/control'/directory.name/'result.json')
        new=read(directory/'result.json')
        assert old['initial']==new['initial']
        posts=new['posted']; state=new['initial']
        if posts:
            assert len(posts)==len(new['terminals'])==1 and len(old['terminals'])==0
            p=posts[0]; t=new['terminals'][0]
            assert p['physical']==p['physical_after'] and p['slots']-p['slots_after']==1
            assert t['outcome']=='empty_closed' and not t['received_officers'] and t['city'] is None
            assert t['delivered']['grain']==p['order_after']['delivered_grain']
        else:
            assert old['worlds']==new['worlds'] and old['rng']==new['rng']
        rows.append(dict(case=new['case'],checkpoint=new['step'],convoy=int(directory.name.split('-')[0]),
            steps=len(new['worlds']),delivered=state['delivered']['grain'],terminals_before=len(old['terminals']),
            terminals_after=len(new['terminals']),source_slots_before=posts[0]['slots'] if posts else None,
            source_slots_after=posts[0]['slots_after'] if posts else None,initial_crew=state['officers'],
            initial_cargo=state['cargo'],initial_bag=state['bag'],held_in_control=old['after'][-1] is not None,
            held_in_release=new['after'][-1] is not None,formats=new['formats']))
    to_csv(out/'closure-comparison.csv',rows)


def rescue(raw,out):
    merged={}
    for folder in sorted((raw/'original').glob('1638-*')):
        for row in read(folder/'review.json.gz'):
            key=row['clock'],row['phase']
            if key in merged:assert merged[key]==row
            merged[key]=row
    totals=Counter(); windows=[]; roadrows=[]; requotes=[]
    for (clock,phase),row in sorted(merged.items()):
        if row['status']!='waiting':continue
        reasons=Counter(c['result'] for c in row['road_review']['corridor_entries'])
        windows.append(dict(clock=clock,decision_phase=phase,here=row['here'],owner=row['owner'],city_owner=row['city_owner'],
            officers=row['officers'],bag=row['bag'],books=row['books'],ordinary_request=row['ordinary_request'],
            road_eligible=row['actual_road_eligible'],eligible_roads=len(row['receiver_half_road']),quotes=len(row['viable']),
            last_exit_budget=row['last_exit']['route_budget'],last_legal_local_stock=row['last_exit']['local_supply'],
            donor_candidates=len(row['road_review']['donors']),reasons=dict(reasons)))
        if 'direct_requote' in row:
            requotes.append(dict(clock=clock,phase=phase,**row['direct_requote']))
        if phase=='settled':
            totals.update(reasons)
            for entry in row['road_review']['corridor_entries']:
                roadrows.append(dict(clock=clock,road=entry['road'],origin=entry['origin'],home=entry['home'],result=entry['result']))
    end=[r for r in windows if r['decision_phase']=='settled']
    assert [r['clock'] for r in end]==list(range(4100,7201,10))
    assert all(r['owner']!=r['city_owner'] and not r['ordinary_request'] and not r['quotes'] for r in windows)
    game=engine('227-02')
    game.load_save(read(raw/'original/1638-713/turn-720.json.gz'),0)
    known={r['id']:r for r in game._known_routes(game.state)}
    odd=sorted({r['road'] for r in roadrows if r['result']=='not_legal_symmetric_road'})
    days=[]
    for ident in odd:
        link=known[ident]
        for month in range(1,13):
            forward,back=[evaluate_leg(game.catalog.data,link,a,b,month) for a,b in
                          [('yiyang','nanjun'),('nanjun','yiyang')]]
            assert forward['days']==back['days']==13
            days.append(dict(road=ident,month=month,out_days=forward['days'],back_days=back['days'],
                             halfway_days=6.5,whole_day_midpoint=False))
    to_csv(out/'rescue-windows.csv',windows);to_csv(out/'neighbour-roads.csv',roadrows)
    assert len(requotes)==621 and all(not r['funded'] and not r['staged'] for r in requotes)
    to_csv(out/'direct-exit-requotes.csv',requotes)
    to_csv(out/'road-days.csv',days)
    to_json(out/'rescue-summary.json',dict(wait_ticks=len(end),unique_observations=len(windows),
        phases=dict(Counter(r['decision_phase'] for r in windows)),city_owners=dict(Counter(r['city_owner'] for r in end)),
        settled_reasons=dict(totals),direct_requotes=len(requotes),viable=sum(r['quotes'] for r in windows),last=end[-1]))


def independent(raw,out,key):
    folder=raw/key
    old=read(folder/'control/run.json');new=read(folder/'release/run.json')
    assert old['seed']==new['seed'] and old['scenario']==new['scenario']
    assert read(folder/'control/opening.json.gz')==read(folder/'release/opening.json.gz')
    n=min(old['steps'],new['steps'])
    assert n>=min(new['steps'],PROTOCOL['independent']['turns'])
    identical=0;first=None;closures=[];prepositive=None
    for a,b in zip(lines(folder/'control/turns.jsonl.gz'),lines(folder/'release/turns.jsonl.gz')):
        assert a['step']==b['step']
        posted=[m for m in b['moves'] if m.get('outcome')=='empty_closed']
        for m in posted:
            assert m['city'] is None and not m['received_officers'] and m['id'] not in b['active']
            closures.append(dict(step=b['step'],convoy=m['id'],grain=m['delivered']['grain'],outcome=m['outcome']))
        if a['world']==b['world']:
            identical+=1
            assert a['rng']==b['rng'] and a['moves']==b['moves']
        elif first is None:first=b['step']
    if new['first_empty'] is None:
        assert n==new['steps'] and identical==n and not closures
    else:
        assert first==new['first_empty']==closures[0]['step']
        case=closures[0]
        prepositive=simulate(read(folder/'release/before-first.json.gz'),case['convoy'],2,'compact')
        assert len(prepositive['posted'])==1 and len(prepositive['terminals'])==1
    to_json(out/(key+'.json'),dict(seed=new['seed'],scenario=new['scenario'],control_completed=old['steps'],
            release_completed=new['steps'],paired_turns=n,identical=identical,first_difference=first,
            closures=closures,replay=prepositive))


def browser(suite,local):
    checks=read(local/'checks.json')
    assert len(checks)==5
    for item in checks:
        result=read(suite/item['name']/'result.json')
        for i,row in enumerate(item['steps'],1):
            blob=read(local/f"{item['name']}-step-{i}.json")
            assert digest(verified_save_content(blob)['state'])==result['worlds'][i-1]
            assert row['rng']==result['rng'][i-1] and not item['errors']
    return checks


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path);p.add_argument('output',type=Path)
    o=p.parse_args();o.output.mkdir(parents=True,exist_ok=True)
    fixed(o.raw,o.output);rescue(o.raw,o.output)
    for key in ('independent','supplement'):independent(o.raw,o.output,key)
    to_json(o.output/'browser-local.json',browser(o.raw/'fixed/release',o.raw/'browser-local'))
