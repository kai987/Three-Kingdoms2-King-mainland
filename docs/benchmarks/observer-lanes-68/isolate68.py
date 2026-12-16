"""Separate, unscored same-host comparison of the candidate with source reuse alone."""
from pathlib import Path
import json
import sys
from urllib.request import urlopen

from study68 import HERE, RAW, ISOLATED, REVS, digest, read
from timing import collect, compare, distribution, samples

LOG=RAW/'isolation.jsonl'
PLAN=[('restore',736,i,order) for i,order in enumerate('PQ QP QP PQ PQ QP'.split())]


def statistics(pairs):
    if not pairs:
        return None
    seq={arm:[] for arm in 'PQ'}
    for key in sorted(pairs):
        for row in pairs[key]:
            seq[row['arm']].append(samples(row))
    data={a:distribution(rows) for a,rows in seq.items()}
    return dict(builds=data,change=compare(data,'Q','P'))


def isolated():
    primary=json.loads((RAW/'sessions.jsonl').read_text().splitlines()[-1])
    rows=list(map(json.loads,LOG.read_text().splitlines()))
    assert rows and all(a['host']['end']['ns']<=b['preflight'][0]['start']['ns']
                        for a,b in zip([primary]+rows,rows))
    stream=iter(rows)
    blocks,first,qualified=collect(PLAN,lambda *args:next(stream))
    assert next(stream,None) is None
    return dict(blocks=blocks,first=statistics(first),quiet=statistics(qualified),
                complete=len(qualified)==len(PLAN),sessions=len(rows),
                commands=sum(len(samples(row)) for row in rows))


def acquire(out,base):
    from driver68 import trial
    urls={'P':'http://127.0.0.1:18982/','Q':'http://127.0.0.1:18981/'}
    assert read('results')['screen']['complete']
    files={736:base/'735.json'}
    assert digest(files[736])==read('736-K',RAW)['input']
    for arm,url in urls.items():
        meta=json.load(urlopen(url+'runtime/build.json'))
        assert meta['commit']==(ISOLATED | REVS)[arm]
        assert meta['content_sha256']==read('exports')[arm]['content']
        assert meta==read('runtime/build',out/('site-'+arm))
    with LOG.open('x') as stream:
        collect(PLAN,trial(stream,urls,files))
    (HERE/'isolation.json').write_text(json.dumps(isolated(),indent=2)+'\n')


if __name__=='__main__':
    if sys.argv[1:]:
        assert sys.argv[1]=='collect'
        acquire(*map(Path,sys.argv[2:]))
    else:
        print(json.dumps(isolated(),indent=2))
