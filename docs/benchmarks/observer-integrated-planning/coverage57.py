"""Complete missing blocks using only environment counters. Never change the selection."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from experiment import HERE,RAW,check,read
from blocks import analyze,extract,screen,table,ARMS,ready,matched,verify_sample


def key(row):
    return row['kind'],row['turn'],row['block']


def audit(run=None):
    primary=RAW/'sessions.jsonl'
    digest=sha256(b''.join(primary.read_bytes().splitlines(keepends=True)[:20])).hexdigest()
    assert digest==(HERE/'diagnostic-coverage.md').read_text().split()[-1]
    frozen=analyze()
    check(frozen,'results')
    assert not frozen['screen']['complete'] and frozen['retained']=='A'
    assert frozen['screen']['blocks'][0]['accepted'] is None
    plan=list(screen())
    accepted={}
    first={}
    last=0
    parts=[]
    for i in range(4):
        missing=[block for block in plan if block[:3] not in accepted]
        path=RAW/f'supplement-{i}.jsonl' if i else primary
        if not missing:
            assert not path.exists()
            continue
        if not path.exists():
            if run is None:
                assert not any((RAW/f'supplement-{j}.jsonl').exists() for j in range(i+1,4))
                break
            run(path,missing)
        rows=list(map(json.loads,path.read_text().splitlines()))
        assert rows and rows[0]['preflight'][0]['start']['ns']>=last
        for a,b in zip(rows,rows[1:]):
            assert a['host']['end']['ns']<=b['preflight'][0]['start']['ns']
        last=rows[-1]['host']['end']['ns'] if 'host' in rows[-1] else rows[-1]['preflight'][-1]['end']['ns']
        stream=iter(rows)
        initial,kept,blocks=extract(stream,missing)
        assert next(stream,None) is None
        part=dict(file=path.name,sha256=sha256(path.read_bytes()).hexdigest(),attempted_blocks=len(blocks),
                  accepted_blocks=len(kept)//4,sessions=sum('data' in r for r in rows),
                  commands=sum(len(verify_sample(r)) for r in rows if 'data' in r))
        if i:
            part['telemetry']=blocks
        parts.append(part)
        for row in initial:
            first.setdefault((key(row),row['arm']),row)
        for row in kept:
            accepted.setdefault(key(row),[]).append(row)
    selected=[v for entry in plan for v in accepted.get(entry[:3],[])]
    assert all(len(rows)==4 for rows in accepted.values())
    commands=sum(len(verify_sample(r)) for r in selected)
    complete=len(accepted)==len(plan)
    if complete:
        assert len(selected)==192 and commands==704
    return dict(primary_sha256=parts[0]['sha256'],retained='A',complete=complete,parts=parts,
                selected_commands=commands,matched=len(accepted),selected_sessions=len(selected),
                first=table(list(first.values()),ARMS),quiet=table(selected,ARMS))


def main(out,base):
    import driver
    from experiment import workers,campaigns,REVS,memory
    check(memory(),'memory')
    measure=driver.measure
    measure.ARMS,measure.REVS,measure.RAW=ARMS,REVS,RAW
    measure.check,measure.read,measure.verify_workers,measure.campaigns=check,read,workers,campaigns
    urls,files=measure.verify(out,base,18870)
    def collect(path,plan):
        print('Diagnostic coverage',path.name,len(plan),'blocks',flush=True)
        with path.open('x') as stream:
            measure.run(stream,plan,urls,files,before=ready,accept=matched)
    result=audit(collect)
    assert result==audit()
    (HERE/'coverage.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Coverage',result['matched'],result['selected_commands'],flush=True)


if __name__=='__main__':
    if len(sys.argv)==1:
        print(json.dumps(audit(),indent=2))
    else:
        main(Path(sys.argv[1]),Path(sys.argv[2]))
