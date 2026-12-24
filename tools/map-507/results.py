from pathlib import Path
import csv,json,sys
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path('build/m507')
cast=json.loads(Path('tools/map-507/cast.json').read_text())
def load(k):
    with (base/(k+'.tsv')).open() as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    checks={(r['scenario'],r['world']):r for r in rows}
    assert len(checks)==len(rows)==60
    return checks
before,after,touch=map(load,('before','after','touch'))
table=[]
for id,title,lead,ruler,fiction in cast:
    tests=[p[id,v] for p in [after,touch] for v in ['0','1']]
    assert all(r['match']=='1' and r['checked']==r['preview']==lead and r['leader']==ruler and r['capital']==r['focus'] for r in tests)
    table.append([id[8:14],title,ruler,fiction,any(before[id,v]['match']=='0' for v in '01')])
assert sum(v[-1] for v in table)==14
Path('docs/verification/map-507/atlas/results.json').write_text(json.dumps(sorted(table,key=lambda row:(row[3],row[0])),ensure_ascii=False,indent=1)+'\n')
