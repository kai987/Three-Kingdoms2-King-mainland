"""Generate the local Chinese results page from independently recalculated CSVs."""
from pathlib import Path
import csv
import json
import sys


def render(src, dst):
    with (src/'cases.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    summary = json.loads((src/'summary.json').read_text())
    family = json.loads((src/'family.json').read_text())
    assert summary['technical'] and not family['unpaired']
    data = {}
    fields = 'persons unpaid goldGap grainGap lost small hungryCities winterCities peak emergencyGold splits'.split()
    for row in rows:
        key = row['case']
        if key not in data:
            folder = 'supplements' if key=='279-11' else 'campaigns'
            title = json.loads((Path('game/data')/folder/(key+'.json')).read_text())['title']
            data[key] = dict(title=title)
        if row['arm'].startswith(('old','new')):
            entry={k:int(row[k]) for k in fields}
            entry['city']=row['city']
            data[key].setdefault(row['seed'],{})[row['arm']]=entry
    payload = dict(data=data,checks=summary['checks'],family={
        k:{a:{name:v[a][name] for name in ['lastPayrollPct','peak','maxWaiting','unpaid','births','serving']}
           for a in ['passive','active']} for k,v in family.items() if k.isdigit()})
    template = Path(__file__).with_name('viewer.html').read_text()
    dst.write_text(template.replace('/*RESULTS*/',json.dumps(payload,ensure_ascii=False,
                                                      separators=(',',':')).replace('<','\\u003c')))


if __name__=='__main__':
    render(*map(Path,sys.argv[1:]))
