"""Recompute from the two independent games and the frozen complete-turn rubric."""
from collections import Counter
from importlib.util import module_from_spec,spec_from_file_location
import json
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
def load(name):
    return json.loads((HERE/name).read_bytes())
def totals(rows,key):
    result=Counter()
    for row in rows:result.update(row[key])
    return result
def med_dict(rows):
    return {k:median(r.get(k,0) for r in rows) for k in sorted(set().union(*rows))}
def paired_rows(samples,ref):
    assert len(samples)==3
    for row in samples:
        assert row['rng']==ref['rng'] and row['save']==ref['save']
def compute():
    spec=spec_from_file_location('frozen_gate',HERE.parent/'observer-prepared-cargo-evaluation/recompute.py')
    rubric=module_from_spec(spec);spec.loader.exec_module(rubric)
    ref=json.loads((HERE.parent/'observer-runtime-architecture/receipts-736-1-A.json').read_bytes())
    freeze=load('freeze.json')
    c=load('candidate-receipts.json')
    assert ref['receipts']==c['receipts'] and ref['input']==c['input']==freeze['july_input']
    logical=ref['receipts']['receipts']['rows'][0]
    assert (logical['considered'],logical['reused'],len(ref['receipts']['pages']),logical['order_entries'])==(1910,1470,70,107)
    result=dict(receipt=logical,phases=[],attribution={})
    configs={}
    for kind in ('browser','native'):
        src=load(kind+'-phases.json');assert src['input']==freeze['july_input']
        samples=src['samples'];paired_rows(samples,logical)
        result['attribution'][kind]=dict(inclusive=median(sum(r['inclusive'] for r in s['phases']) for s in samples),
            exclusive_ms=med_dict([totals(s['phases'],'ms') for s in samples]),
            bypasses=sum(r['calls'] for r in samples[0]['guards']),
            guard_ms=median(sum(r['ms'] for r in s['guards']) for s in samples))
        configs[kind]=samples
        for sample in samples:
            phase=sample['phases']
            assert len(phase)==12 and sum(r['counts'].get('candidate_count',0) for r in phase)==1910
            assert sum(r['counts'].get('reused_city_candidates',0) for r in phase)==1470
            assert sum(len(r['pages']) for r in phase)==70 and sum(len(r['orders']) for r in phase)==22
        sr=load(kind+'-services.json')['samples'];paired_rows(sr,logical)
        result['attribution'][kind]['service_exclusive_ms']=med_dict([totals(s['phases'],'ms') for s in sr])
    for index,r in enumerate(configs['browser'][0]['phases']):
        counts=r['counts']
        row=dict(owner=r['owner'],phase=r['phase'],plans=counts['economic_plans'],pages=len(r['pages']),
                 offers=counts.get('candidate_count',0),reuse=counts.get('reused_city_candidates',0),
                 orders=len(r['orders']),failed=sum(bool(x['reason']) for x in r['orders']),
                 partial=sum(bool(x['retained_purchase']) for x in r['orders']),stop=r['termination'])
        for kind,ss in configs.items():
            for s in ss:
                q=s['phases'][index]
                assert (q['owner'],q['phase'],q['pages'],q['orders'],q['termination'])==(r['owner'],r['phase'],r['pages'],r['orders'],r['termination'])
            row[kind+'_ms']=median(s['phases'][index]['inclusive'] for s in ss)
        result['phases'].append(row)
    cut=[]
    for s in load('browser-cut.json')['samples']:
        p=s['phases'];t=sum(r['inclusive'] for r in p)
        retained=sum(totals(p,'services').values());packet=totals(p,'packet')
        glue=sum(v for k,v in packet.items() if k.endswith('_ms'))
        cut.append(dict(total_ms=t,retained_ms=retained,packet_ms=glue,residual_ms=t-retained-glue,
                        budget_after_packet_ms=t-retained-2*glue,packet=packet))
    result['service_preserving_cut']=cut
    refdiff,newdiff=[load(n+'-differential.json')['samples'][0] for n in ('control','candidate')]
    assert refdiff['boundaries']==newdiff['boundaries'] and refdiff['rng']==newdiff['rng']==logical['rng']
    assert refdiff['save']==newdiff['save']==logical['save']
    result['differential']=dict(events=Counter(r[0] for r in newdiff['boundaries']),exact_keys=newdiff['rank_checks'])
    coverage=load('candidate-coverage.json')['samples'];paired_rows(coverage,logical)
    result['coverage']={k:med_dict([totals(s['phases'],k) for s in coverage])
                        for k in ('calls','abi_ms','wire_ms','ms','bytes_in','bytes_out')}
    result['coverage']['peak_owned_bytes']=max(obs['retained_bytes'] for s in coverage for r in s['phases'] for obs in r['audit'])
    result['coverage']['peak_bids']=max(obs['bids'] for s in coverage for r in s['phases'] for obs in r['audit'])
    assert result['coverage']['calls']['open']==result['coverage']['calls']['close']==4
    assert result['coverage']['calls']['ack']==18
    k=load('kernel.json')['samples'];assert all(r['save']==logical['save'] for r in k)
    result['core_ms']=median(sum(v[1] for v in s['ops'].values()) for s in k)
    for name,probe in load('fault-cases.json')['cases'].items():
        for key in ('actions','save','rng'):assert probe['reference'][key]==probe['candidate'][key],name
    for label in ('control','candidate'):
        lifecycle=load('lifecycle-'+label+'.json')
        assert lifecycle['first']==lifecycle['recovered'] and lifecycle['recovered']['save']==logical['save'] and lifecycle['workers']==2
    for stage in ('screen','confirm'):
        if stage=='confirm' and not result['screen']['passed']:
            assert not (HERE/'confirm.json').exists()
            break
        scored=rubric.evaluate(HERE,stage)
        assert scored==load(stage+'.json');result[stage]=scored
    return result
if __name__=='__main__':print(json.dumps(compute(),indent=2))
