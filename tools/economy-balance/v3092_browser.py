"""Generate and verify genuine regular/compact browser return-march windows."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from common import to_json
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3086_results import read
from v3092_inputs import SPEC


def snapshot(payload, sample):
    s=verified_save_content(payload)['state']
    cities=s['cities']
    row=next((r for r in s['extension']['travel']['marches'] if r['id']==sample['march']),None)
    watch=sample['returning']
    return dict(turn=s['turn'],rng=s['rng'],world=digest(s),
        stores={key:[cities[key]['owner'],cities[key]['grain']] for key in sample['cities']},
        crew=[[i,s['officers'][str(i)]['troops'],i in cities[watch['home']]['roster']['officer_ids']]
              for i in watch['people']],
        march=None if row is None else dict(status=row['status'],path=row['quote']['path'],eta=row['arrival_turn'],
             remaining=row['supply']['remaining'],lost=row['supply']['lost'],life=len(row['history'])))


def fixtures(root,out):
    samples=[]
    for case in SPEC['cases']:
        source=root/'fixed'/case['name']/'normal'
        report=read(source/'run.json')
        inp=root/'checkpoints'/case['name']/'checkpoint.json.gz'
        g=engine(case['scenario'])
        g.load_save(read(inp),0)
        folder=out/case['name']
        folder.mkdir(parents=True,exist_ok=True)
        before=g.export_save(compact=case['lane']=='advance')
        file=folder/'before.json.gz'
        file.write_bytes(gzip.compress(json.dumps(before,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
        g.load_save(read(file),g.revision)
        order,=read(source/'quotes.json.gz')
        received,=[r for r in read(source/'events.json.gz') if r['event']=='movement'
              and r['action'] in ('city_received','retreat_received') and r['event_turn']>=case['decision']]
        sample=dict(name=case['name'],march=case['id'],cities=order['primary']['path'],
                    returning=dict(people=order['crew'],home=order['destination']),input_version=before['version'])
        expected=[snapshot(read(file),sample)]
        for ref in report['turns']:
            g.command('observe_turn',{},g.revision)
            save=g.export_save(compact=True)
            current=snapshot(save,sample)
            assert (current['world'],current['rng'])==(ref['world'],ref['rng'])
            expected.append(current)
            g.load_save(save,g.revision)
            if current['turn']==received['event_turn']:break
        # Settlement can redistribute city troops after the return receipt in this turn.
        assert expected[-2]['march']['status']=='returning' and expected[-1]['march'] is None
        assert all(r[2] for r in expected[-1]['crew'])
        assert [(r[0],r[1]) for r in expected[-2]['crew']]==[(p['id'],p['troops']) for p in received['people']]
        sample['return_receipt']=dict(turn=received['event_turn'],people=received['people'],
                                      post_allocation=expected[-1]['crew'])
        samples.append(dict(sample,expected=expected))
    to_json(out/'samples.json',samples)


def verify(suite,output):
    samples=read(suite/'samples.json')
    checks=read(output/'checks.json')
    assert len(checks)==len(samples)==3
    receipts=[]
    for sample,r in zip(samples,checks):
        assert r['name']==sample['name'] and not r['errors']
        for expected in sample['expected'][1:]:
            p=output/f"{sample['name']}-{expected['turn']}.json"
            result=snapshot(read(p),sample)
            assert result==expected,(sample['name'],result['turn'],[k for k in result if result[k]!=expected[k]])
            receipts.append(dict(case=sample['name'],download=hashlib.sha256(p.read_bytes()).hexdigest(),**result))
    assert len(receipts)==41
    to_json(output/'native-readback.json',receipts)
    print('Validated three returns and',len(receipts),'complete downloaded states')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['make','verify'])
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    if a.action=='make':fixtures(a.source,a.output)
    else:verify(a.source,a.output)
