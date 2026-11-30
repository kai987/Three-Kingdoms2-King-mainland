"""Independent opening/terminal people, soldiers and scaled-credit check."""
import argparse
from pathlib import Path
import sys
import json

cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('engine',type=Path)
cli.add_argument('--output',type=Path)
opts=cli.parse_args()
sys.path.insert(0,str(opts.engine/'tools/economy-balance'))
from v305_verify import read_save, content_hash

root=Path(__file__).resolve().parents[2]
output={}


def audit(path):
    state, save_hash, _=read_save(path)
    ext=state['extension']
    cities=state['cities']
    people=state['officers']
    rosters={}
    for key,city in cities.items():
        for officer in city['roster']['officer_ids']:
            officer=str(officer)
            assert officer not in rosters, (path,key,officer)
            rosters[officer]=key
    shipments=ext['logistics']['convoys']
    columns=ext['travel']['marches']
    moving=set()
    for unit in [*shipments,*columns]:
        for officer in map(str,unit['officers']):
            assert officer not in moving and people[officer]['alive'] and people[officer]['faction_id']==unit['owner']
            assert rosters[officer]==unit['source']
            moving.add(officer)
    ship=ext.get('southern_mission',{})
    fleet=ship['troops'] if ship.get('stage') in ('sailing','building') else 0
    carried=sum(unit['cargo']['reserves'] for unit in shipments)
    reserves=sum(c['reserves'] for c in cities.values())
    soldiers=sum(o['troops'] for o in people.values())
    total=fleet+carried+reserves+soldiers
    ledger=state['soldiers']
    assert total+ledger['lost']==ledger['initial']+ledger['recruited']
    book_count=charged_days=0
    divider=50 if ext.get('grain_rations')==2 else 1000//ext.get('grain_scale',1)
    for unit in [*shipments,*columns]:
        stages=unit['journeys'] if 'journeys' in unit else [*unit['history'],unit]
        old_credit=None
        for stage in stages:
            book=stage['supply']
            weighted=book['schema']=='tk2-segment-supply-v3'
            credit=book.get('initial_credit',0)
            if weighted and old_credit is not None:
                assert credit==old_credit  # Real contiguous return inherited fractional funding.
            divisor=divider*(100_000 if weighted else 1)
            for period in book['periods']:
                for meal in period['days']:
                    if meal is None:
                        continue
                    units,used,_,unpaid,*rates=meal
                    if weighted:
                        if not rates:
                            raise ValueError(f'Missing actual dynamic rate in {path}')
                        rate=rates[0]
                    else:
                        rate=1
                    payment=credit+used*divisor-units*rate
                    assert unpaid==max(0,-payment)
                    credit=max(0,payment)
                    charged_days+=1
            assert credit==book['credit_units']
            assert book['loaded']+book['received']==book['consumed']+book['remaining']+book['returned_to_cargo']
            old_credit=credit
            book_count+=1
    return dict(save_checksum=save_hash,canonical_state=content_hash(state),soldiers=ledger,total=total,
                in_transport=carried,reserves=reserves,officer_troops=soldiers,luzon_expedition=fleet,
                assigned_people=len(rosters),moving_people=len(moving),ration_books=book_count,charged_days=charged_days)


for p in sorted((root/'raw/local').rglob('*.save.json.gz')):
    output[str(p.relative_to(root))]=audit(p)
assert len(output)==12
out=opts.output or root/'summary/checks/soldier-and-credit-accounts.json'
out.write_text(json.dumps(output,indent=2)+'\n')
