"""Create a portable, offline scenario explorer from the validated raw files."""
import gzip
import json
from pathlib import Path
import sys

from report import CASES, PLAN, charges, economic_pair, family_pair, percent, world


def annual(doc):
    panel = 'income' in doc
    duration = 12 if panel else 36
    result=[]
    for n in range(0,len(doc['rows']),duration):
        r = doc['rows'][n]
        year = doc['rows'][n-duration+1:n+1] if n else [r]
        peak,city = max(p['peak'] for p in year)
        b=charges(year)
        result.append([world(r)[5],peak,r['serving'],r['births'],max(p['waiting'] for p in year),
                       round(percent(b['unpaid'],b['persons']),3) if n else None,
                       round(percent(b['gold'],doc['income']*12),3) if panel and n else None,
                       None if panel or not n else round(percent(sum(world(p)[4] for p in year),
                                                                sum(world(p)[0] for p in year)),3),
                       None if panel else world(r)[1],None if panel else world(r)[2],
                       None if panel else world(r)[3],city,r['internal'],r['seek'],r['secondary'],
                       b['unpaid'],b['persons']])
    return result


def render(raw, target):
    data={}
    for case in CASES:
        data[case]={}
        for seed in PLAN['seeds']:
            series, gates = {}, []
            for group,arms in [('panel',PLAN['longArms']),('extended',PLAN['longArms']),('observe',PLAN['stages'])]:
                previous, pairs = None, []
                for arm in arms:
                    path=raw/group/str(seed)/str(arm)/(case+'.json.gz')
                    if path.exists():
                        doc=json.loads(gzip.decompress(path.read_bytes()))
                        if doc['status']=='complete':
                            series['extended-'+arm if group=='extended' else arm]=annual(doc)
                            if previous:
                                pair = economic_pair if group=='observe' else family_pair
                                pairs.append(pair(previous,doc))
                            previous = doc
                gates.append(pairs)
            if len(series)==8:
                data[case][str(seed)]=dict(series,gates=gates)
    html=Path(__file__).with_name('viewer.html').read_text()
    target.write_text(html.replace('/*DATA*/{}',json.dumps(data,separators=(',',':'))))


if __name__=='__main__':
    render(Path(sys.argv[1]),Path(sys.argv[2]))
