"""Trace the unmodified baseline on individual meal dates."""
import json,sys,gzip
from pathlib import Path
sys.path[:0]=['tools/tax-long','tools/fiscal']
import run,report
from remake import food

seed,key=sys.argv[1].split('/')
run.OUT=Path('build/grain-flow/diagnosis')/seed
run.PLAN['options'].update(seed=int(seed),fiscal_balance=2)
serve=food.serve
out=[]

def trace(state,city,required,part,batch):
    due=serve(state,city,required,part,batch)
    tax=state.extension['taxation']['cities'][city.id]
    r=state.extension['grain_market'][city.id]
    gap=max(0,due-city.grain)
    if gap or (part==3 and state.month in (9,12,2,5)):
        out.append([state.turn,state.month,city.id,city.owner,required,city.grain,city.gold,
                    tax['reserve'],tax['last'].get('mouths',0),r['stock'],r['monthly_supply'],gap])
    return due

food.serve=trace
assert not run.run(5,Path('game/data/campaigns')/(key+'.json'))
file=Path('5')/(key+'.json.gz')
read=lambda root:report.compare.read(root/file,5,key,180)
doc=read(run.OUT)
assert doc==read(Path('docs/verification/reserves/raw/final')/seed)
fields='frame month city owner need grain gold private residents stock supply gap'.split()
(run.OUT/(key+'.json.gz')).write_bytes(gzip.compress(json.dumps(dict(fields=fields,rows=out,save=doc['save']),separators=(',',':')).encode(),mtime=0))
print('verified',seed,key,len(out))
