"""Recompute the archived pilot. Replay against its own source snapshot."""
import sys
from pathlib import Path
from report import compare, DOC, END, STAGE, TINY, write


def main(folder):
    checks = []
    for arm in ('budget','books','candidate'):
        n = END if arm=='candidate' else TINY['turns']
        for key in (['184-02','208-10'] if n==END else TINY['keys']):
            path = folder/arm/(key+'.json.gz')
            doc = compare.read(path,STAGE,key,n)
            assert doc['status']=='complete'
            base = compare.read(compare.DOC/'raw'/str(STAGE)/path.name,STAGE,key,END)
            assert [r[:3] for r in doc['rows']]==[r[:3] for r in base['rows'][:n+1]]
            assert doc['rows'][0]==base['rows'][0]
            def total(data):
                frames = data['rows'][1:n+1]
                small = {k for k,v in data['rows'][0][-1].items() if v[0]<=2}
                rows = [compare.world(r[-1]) for r in frames]
                return dict(cities=sum(r[0] for r in rows),arrears=sum(r[5] for r in rows),
                            hungry=sum(r[4] for r in rows),small=len(small),lost=len(small-frames[-1][-1].keys()))
            checks.append(dict(key=key,arm=arm,n=n,save=doc['save'],base=total(base),trial=total(doc)))
    write(folder/'report.json',checks)


if __name__=='__main__':
    main(Path(sys.argv[1]))
