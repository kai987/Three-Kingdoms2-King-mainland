"""Create a portable, self-contained viewer from the audited world totals."""
from pathlib import Path
import gzip
import json
import sys


def build(root,report,html):
    worlds = []
    for c in json.loads((report/'14-17.json').read_text()):
        key = c['key']
        series = []
        for stage in (2,5):
            data = json.loads(gzip.decompress((root/str(stage)/(key+'.json.gz')).read_bytes()))
            series.append([[sum(col) for col in list(zip(*r[-1].values()))[1:4]] for r in data['rows']])
        worlds.append([key,series,c['rates'],c['first'],c['peak']['world'],c['violations']])
    template = Path(__file__).with_name('chart.html').read_text()
    html.write_text(template.replace('/*DATA*/[]',json.dumps(worlds,separators=(',',':'))))


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
