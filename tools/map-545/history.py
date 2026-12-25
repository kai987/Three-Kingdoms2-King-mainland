"""Do the administrative crosswalk in the same projection as worldLookup."""
import csv,base64,sys
from collections import Counter
from common import *
sys.path.insert(0,'game')
from geographic_grid import forward

def guides():
    chart=loadjs('game/map-administration.js','GameMapAdministration')
    code=np.frombuffer(base64.b64decode(chart['runs']),np.uint8)
    hints=np.repeat(code[1::2],code[::2]).reshape(512,676)
    y,x=np.indices((900,936))
    uv=forward(np.stack((72+(2*x+1)/26,50-(2*y+1)/30),axis=-1))
    u,v=np.floor(uv/2).astype(int).transpose(2,0,1)
    ok=(u>=0)&(u<676)&(v>=0)&(v<512)
    ref=np.zeros(shape,'u1')
    ref[board][ok]=hints[v[ok],u[ok]]
    return chart['ids'],ref

def audit(mode):
    ids,ref=guides()
    c=db()
    seats={(j,k):(seat,lon,lat,note,refs) for j,k,seat,lon,lat,note,refs in c.execute(
        'select epoch,key,seat,ref_lon,ref_lat,caution,refs from seats')}
    rows=[];outside=Counter();loss=Counter()
    for t in openings(mode):
        year=t['epoch']
        sites=t['sites'][:t['count']]
        grid=loadgrid(build/mode/(t['key']+'.bin'))
        table=np.bincount(ref.astype(np.int32).ravel()*256+grid.ravel(),minlength=(len(ids)+1)*256).reshape(-1,256)
        for i,s in enumerate(sites,1):
            k=s['id'];seat,lon,lat,note,refs=seats[year,k]
            code=ids.index(k)+1 if k in ids else 0
            here=point(lon,lat)
            other=grid[here]
            reported=t['sites'][other-1]['id'] if other else 'outside'
            if other!=i:outside[k,reported]+=1
            n=int(table[code,1:].sum()) if code else 0
            hit=int(table[code,i]) if code else 0
            if n and hit<.5*n:loss[k]+=1
            rows.append([year,k,s['name'],seat,lon,lat,reported,n,hit,round(hit/n,4) if n else '',note,refs])
    assert len(rows)==4270
    with (out/('domestic-'+mode+'.tsv')).open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows([['epoch','id','name','reference','lon','lat','reference_in','guide_cells','in_district','fraction','caution','source'],*rows])
    print('references not held',sum(outside.values()),outside)
    print('below half',sum(loss.values()),loss)
    print('no comparable band',sorted(set(r[1] for r in rows if not r[7])))
    print('overlaps',sum(r[8] for r in rows),sum(r[7] for r in rows))
if __name__=='__main__':audit(sys.argv[1])
