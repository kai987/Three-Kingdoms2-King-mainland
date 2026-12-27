"""Post-hoc diagnostic only. Do not pool these cases with the prespecified gate."""
import csv
from pathlib import Path
import io
import json
import sys

from compare import PLAN, examine, read


def main(root,report):
    cases = json.loads((report/'14-15.json').read_text())
    results = {}
    for row in cases:
        if not row['violations']:
            continue
        key = row['key']
        stages = {s:read((root/'followup' if s==4 else root)/str(s)/(key+'.json.gz'),
                         s,key,PLAN['turns']) for s in (2,4,5)}
        prefix = read(root/'4'/(key+'.json.gz'),4,key,12)
        assert stages[4]['rows'][:13]==prefix['rows']
        for a,b in [(2,4),(4,5)]:
            c = examine(key,stages[a],stages[b],PLAN['turns'],csv.writer(io.StringIO()))
            results.setdefault(key,{})[f'{12+a}-{12+b}'] = c
            print(key,a,b,c['peak']['world'],c['first'])
    (report/'followup.json').write_text(json.dumps(results,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
