"""Compare daily historical charges and real receipt records with their signed upstream files."""
import argparse
from pathlib import Path
from common import to_json
from v3086_results import read
from v3092_inputs import SPEC, authentic


def verify(archive, raw, out):
    checks=[]
    for case in SPEC['cases']:
        name=case['name']
        path=f"raw/holdouts/{case['scenario']}-{case['seed']}/"+('advance/' if case['lane']=='advance' else '')+'events.json.gz'
        originals=authentic(archive,path)
        observed=read(raw/'fixed'/name/'normal/events.json.gz')
        ident=case['id']
        old=[r for r in originals if r['event']=='march_meal' and r['unit_id']==ident and
             r['unit_status']=='returning' and r['event_turn']>=case['decision']]
        new=[r for r in observed if r['event']=='ration' and r['unit_status']=='returning']
        assert len(old)==len(new)>0
        for a,b in zip(old,new):
            assert all(a[k]==b[k] for k in a if k!='event'),(name,a['tick'])
        old_receipts=[r for r in originals if r['event']=='march' and r['id']==ident
             and r['action'] in ('city_received','retreat_received') and r['turn']>=case['decision']]
        new_receipts=[r for r in observed if r['event']=='movement' and r['action'] in ('city_received','retreat_received')]
        before,=old_receipts
        after,=new_receipts
        assert (before['turn'],before['troops'],before['city'],before['people'])==(
            after['event_turn'],sum(p['troops'] for p in after['people']),after['city'],[p['id'] for p in after['people']])
        checks.append(dict(case=name,archive=SPEC['archive'],file=path,matched_daily_meals=len(old),
            matched_final_troops=before['troops'],arrival=before['turn'],city=before['city']))
    out.parent.mkdir(parents=True,exist_ok=True)
    to_json(out,checks)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('raw',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    verify(a.archive,a.raw,a.out)
