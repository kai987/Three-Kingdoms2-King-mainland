"""Post-decision diagnostics only. Cannot qualify a candidate or change results.json."""
import json
from pathlib import Path
import sys

from study59 import ARMS, TURNS, HERE, RAW, REVS, check, read, campaigns, workers
from timing import analyze, eligible_preflight, ready, matched, samples, group_table, host_summary
from driver59 import trial, measure

LOG=RAW/'postdecision.jsonl'


def plan():
    for i in (0,1):
        for j,turn in enumerate(TURNS):
            yield 'window',turn,i,'EF' if (i+j)%2==0 else 'FE'


def assess(run):
    decisions={}
    previous=None
    for key in plan():
        _,turn,index,order=key
        pair=[]
        row=dict(order=order,index=index,qualified=False,host={},ms={})
        decisions.setdefault(turn,dict(pairs=[]))['pairs'].append(row)
        for arm in order:
            data=run(key,0,0,arm)
            assert (data['kind'],data['turn'],data['block'],data['arm'],data['attempt'],data['cycle'])==(
                'window',turn,index,arm,0,0)
            assert previous is None or previous<=data['preflight'][0]['start']['ns']
            if not eligible_preflight(data,ready):
                row['timeout']=arm
                return decisions
            previous=data['host']['end']['ns']
            row['ms'][arm]=samples(data)
            row['host'][arm]=host_summary(data['host'])
            pair.append(data['host'])
        row['qualified']=matched(pair)
        records=decisions[turn]['pairs']
        if len(records)==2 and all(x['qualified'] for x in records):
            assert records[0]['order']==records[1]['order'][::-1]
            decisions[turn]['commands']=group_table({a:[x['ms'][a] for x in records] for a in ARMS})
            decisions[turn]['total']=group_table({a:[[sum(x['ms'][a])] for x in records] for a in ARMS})
    return decisions


def verify():
    stream=iter(map(json.loads,LOG.read_text().splitlines()))
    result=assess(lambda *args:next(stream))
    assert next(stream,None) is None
    return result


def main(out,base):
    # Predetermined two reversed pairs per checkpoint, no retries or reselection.
    decision=analyze()
    check(decision,'results')
    assert decision['retained']=='E' and not decision['screen']['complete']
    assert read('retained')['arm']=='E'
    measure.ARMS,measure.REVS,measure.RAW=ARMS,REVS,RAW
    measure.check,measure.read,measure.verify_workers,measure.campaigns=check,read,workers,campaigns
    urls,files=measure.verify(out,base,18890)
    with LOG.open('x') as stream:
        result=assess(trial(stream,urls,files))
    assert result==verify()
    check(analyze(),'results')
    (HERE/'postdecision.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    if len(sys.argv)==1:
        check(verify(),'postdecision')
        print('Post-decision session checksums, order and telemetry verified.')
    else:
        main(*map(Path,sys.argv[1:]))
