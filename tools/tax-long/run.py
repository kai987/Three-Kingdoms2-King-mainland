"""Run the real observer command and validation without generating browser views."""
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

PLAN=json.loads(Path('docs/verification/tax-long/plan.json').read_text())
OUT=Path('build/tax-long')
FIELDS='cities gold grain population hungry arrears hidden private owed overdue days wages shortage levies returns'.split()


def sample(state):
    x=state.extension
    accounts=x['taxation']['cities']
    wages=x.get('payroll',{}).get('shortfalls',{})
    out={}
    for key,c in state.cities.items():
        if c.owner=='neutral':
            continue
        a=accounts[key]
        h=x['city_development']['cities'][key]
        d=a['debt']
        owing=(d['principal']-d['paid']) if d else 0
        overdue=owing if d and x['taxation']['month']-d['issued']>=3 else 0
        f=x['food']['cities'][key]['meal']
        work=a.get('shift',{})
        values=(1,c.gold,c.grain,h['population'],int(bool(f.get('missing'))),0,a.get('hidden',0),
                a['reserve'],owing,overdue,work.get('days',0),work.get('wages',0),work.get('short',0),
                int(max(a['policy']['household'],a['policy']['land'])>100),a.get('restored',0) if state.day==1 else 0)
        assert min(values)>=0 and values[6]<=values[3]
        if work:
            assert work['turn']==state.turn-1
        row=out.setdefault(c.owner,[0]*len(values))
        for i,n in enumerate(values):
            row[i]+=n
    for r in wages.values():
        if r['owner'] in out:
            out[r['owner']][5]+=1
    return [state.year,state.month,state.day,out]


def run(stage,path):
    from remake.session import CampaignSession
    opts=json.loads(Path(PLAN['rules']).read_text())|PLAN['options']|dict(taxation=stage)
    dst=OUT/str(stage)
    dst.mkdir(exist_ok=True,parents=True)
    doc=dict(key=path.stem,stage=stage,fields=FIELDS,rows=[],status='running')
    target=dst/(path.stem+'.json.gz')
    def write():
        blob=json.dumps(doc,sort_keys=True,separators=(',',':')).encode()
        tmp=target.with_suffix('.part')
        tmp.write_bytes(gzip.compress(blob,compresslevel=4,mtime=0))
        tmp.replace(target)
    start=time.monotonic()
    try:
        ss=CampaignSession([path],record_journal=False)
        ss.command('new',opts,0)
        game=ss.game
        doc['rows'].append(sample(game.state))
        # Campaign.command validates and commits each transaction. Only drop the
        # presentation response, never AI, combat, transport or ledger checks.
        game.view=lambda: {}
        for n in range(1,PLAN['turns']+1):
            if game.state.phase=='finished':
                doc['status']='finished'
                break
            before=game.state.turn
            game.command('observe_turn',{},game.revision)
            if game.state.phase=='finished' and game.state.turn==before:
                doc['status']='finished'
                break
            assert game.state.turn==before+1
            doc['rows'].append(sample(game.state))
            if n%36==0:
                write()
                print(stage,path.stem,n,round(time.monotonic()-start,1),flush=True)
        else:
            doc['status']='complete'
        del game.view
        saved=ss.export_save(compact=True)
        ss.load_save(saved,ss.revision)
        assert saved==ss.export_save(compact=True)
        doc['save']=sha256(json.dumps(saved,sort_keys=True).encode()).hexdigest()
    except Exception as exc:
        doc['status']='error'
        doc['reason']=type(exc).__name__+' '+str(exc)
        for f,_ in traceback.walk_tb(exc.__traceback__):
            if f.f_code.co_name=='validate' and 'row' in f.f_locals:
                print(stage,path.stem,repr(f.f_locals['row'])[:700],flush=True)
        traceback.print_exc()
    write()
    print(stage,path.stem,len(doc['rows'])-1,doc['status'],doc.get('reason',''),flush=True)
    return doc['status']=='error'


if __name__=='__main__':
    arm=int(sys.argv[1])
    assert arm in range(2,6)
    if len(sys.argv)==4 and sys.argv[2]=='one':
        sys.exit(run(arm,Path(sys.argv[3])))
    files=sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
    assert len(files)==PLAN['scenarios']
    jobs=files if len(sys.argv)==3 else [p for p in files if p.stem in sys.argv[3:]]
    with ThreadPoolExecutor(int(sys.argv[2])) as pool:
        codes=list(pool.map(lambda path:subprocess.call([sys.executable,__file__,str(arm),'one',str(path)]),jobs))
    sys.exit(int(any(codes)))
