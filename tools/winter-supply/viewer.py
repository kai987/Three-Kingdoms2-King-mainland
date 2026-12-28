"""Generate the compact, offline scenario comparison from audited rows."""
import csv
import json
from pathlib import Path
import sys


def render(folder, dest):
    cases = {}
    summary = json.loads((folder/'summary.json').read_text())
    assert summary['technical']
    def read(name):
        with (folder/name).open() as f:
            yield from csv.DictReader(f)
    for row in read('cases.csv'):
        arm = row['arm']
        if not arm.startswith(('new','old')):
            continue
        key = row['case']
        if key not in cases:
            source = Path('game/data')/('supplements' if key=='279-11' else 'campaigns')/(key+'.json')
            cases[key] = dict(title=json.loads(source.read_text())['title'])
        fields = ('persons unpaid grainGap goldGap hungryCities winterCities lost small peak '
                  'shipped spring retained payCredit relocations credit').split()
        cases[key].setdefault(row['seed'],{})[arm] = {k:int(row[k]) for k in fields if row[k]}
    for r in read('pairs.csv'):
        if r['pair'] in ('old22-new23','old22-new22','old23-new23','old24-new24','new22-new23','new23-new24'):
            cases[r['case']][r['seed']][r['pair']]=r['fail'].split(',') if r['fail'] else []
    assert len(cases)==30
    data = dict(cases=cases,checks=summary['checks'],admitted=summary['admitted'])
    html = Path(__file__).with_suffix('.html').read_text()
    dest.write_text(html.replace('/*DATA*/',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')))


if __name__ == '__main__':
    render(*map(Path,sys.argv[1:]))
