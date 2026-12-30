"""Reduce the four measured stages without counting repeated scenarios as unique bridges."""
import json
from pathlib import Path

base = Path('build/m314')
final, first = [json.loads((base/p/'verified.json').read_bytes()) for p in ('.','first-scan')]
assert final['openings'].keys()==first['openings'].keys()
for title,report,key in [('overview',final,'atlas'),('close',final,'close'),
                         ('approaches',first,'shared'),('handoffs',final,'shared')]:
    rows = [scene[key] for scene in report['openings'].values()]
    print(title, len(rows), 'openings')
    for k in ['median','parallel','max_road_gap','max_land','dry_spans']:
        vals = [r[k] for r in rows]
        print(k,min(vals),max(vals))
    vals = [100*r['near']/r['clear'] for r in rows]
    print('near %',round(min(vals),2),round(max(vals),2))
    sample = report['openings']['mainland208-10-1'][key]
    print('208 world',*(sample[k] for k in ('count','clear','near','median','parallel','length')))
    if report is first:
        unresolved = {}
        for row in rows:
            for loc in row['locations']:
                loc = tuple(loc)
                unresolved[loc] = unresolved.get(loc,0)+1
        print('initial residuals',unresolved)
    if title!='handoffs':
        print()
