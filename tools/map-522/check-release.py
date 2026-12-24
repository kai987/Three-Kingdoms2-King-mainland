"""Check the archive, both selections, and all eyes, nose and mouth points."""
from prepare import records,b,d
from pathlib import Path
from hashlib import sha256
import json,sys
sys.path.insert(0,str(b))
from landmarks import aligned
def load(file):
    return json.loads(file.read_text())
def check():
    keys=load(d/'sheets.json')
    assert set(keys)==set(load(d/'prompts.json')) and len(keys)==26
    for folder in ['raw','ref']:
        rows=(d/('SHA256-'+folder)).read_text().splitlines()
        assert len(rows)==len(keys)
        for line in rows:
            digest,name=line.split()
            assert Path(name).stem in keys and sha256((b/folder/name).read_bytes()).hexdigest()==digest
    variants={}
    for k,p in keys.items():
        bounds=load(d/'boundaries'/(k+'.json'))
        assert bounds==load(b/'meta'/(k+'.json'))
        assert p['ids']==[r['num'] for r in bounds['tiles']]
        assert bounds['sha']==sha256((b/'raw'/(k+'.png')).read_bytes()).hexdigest()
        measurements=records(d/'measurements'/(k+'.jsonl'))
        assert measurements==records(b/'measured'/(k+'.jsonl'))
        for i,r in zip(p['ids'],measurements,strict=True):
            assert i==r['num'] and (k,i) not in variants
            variants[k,i]=r
    for stage in [d/'first',d]:
        selected=load(stage/'choices.json')
        history=load(stage/'review.json')
        assert len({(h['num'],h['key']) for h in history})==len(history)
        assert len(selected)==180
        assert {str(h['num']):h['key'] for h in history if h['used']}==selected
        for h in history:assert variants[h['key'],h['num']]['sha']==h['sha']
        baseline=records(b/'before.jsonl')
        records_now=records(stage/'after.jsonl')
        margin=1
        for i,(r,m) in enumerate(zip(records(stage/'selection.jsonl'),records_now,strict=True)):
            k=selected.get(str(i),'old')
            assert m==(baseline[i] if k=='old' else variants[k,i])
            assert r['sha']==m['sha'] and r['key']==k
            p=aligned(m['pose'])
            x,y,w,_=r['frame']
            for j in (7,11,13,15,17,19):
                margin=min(margin,.5-abs(p[j]*1000-x)/(.8*w),.5-abs(p[j+1]*1000-y)/w)
        assert margin>0 and len(records_now)==1224
        print(stage.name,len(history),'options',len(selected),'changed','closest landmark margin',round(float(margin),6))
    print('Verified 26 art sources, 26 references and',len(variants),'candidate images.')
if __name__=='__main__':check()
