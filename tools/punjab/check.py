"""Independent cell intersections, upstream/downstream witnesses and installed layers."""
from pathlib import Path
import csv
import hashlib
import io
import json
import math
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image
import rasterio

from derive import BASE, OUT, WORK, REACHES, SITE, X,Y,W,H, baseline

def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_roads():
    g=json.loads(open('game/map-gis-data.js').read().split('GameGISData=')[1].rstrip(';\n'))
    with rasterio.open('docs/verification/map-554/water.tif') as f:
        mask=f.read(1)
        for path in ('docs/verification/map-564/guangxin.tif',SITE,'docs/verification/estuary/delta.tif','docs/verification/river64/rivers.tif'):
            with rasterio.open(path) as src:
                i,j=f.index(*src.xy(0,0))
                mask[i:i+src.height,j:j+src.width]=src.read(1)
    wrong=[]
    counts=[0,0]
    for idx,(_,_,pieces,pier) in enumerate(g['roads']):
        for wet,ps in pieces:
            counts[wet]+=1
            for a,b in zip(ps,ps[1:]):
                cuts={0.,1.}
                for c,d in zip(a,b):
                    for v in range(math.floor(min(c,d)*8)+1,math.ceil(max(c,d)*8)):
                        cuts.add((v/8-c)/(d-c))
                cuts=sorted(cuts)
                for t,u in zip(cuts,cuts[1:]):
                    length=math.dist(a,b)*(u-t)
                    if length<1e-7:
                        continue
                    x,y=[c+(d-c)*(t+u)*.5 for c,d in zip(a,b)]
                    if mask[math.floor((y+300)*8),math.floor((x+312)*8)]!=wet:
                        wrong.append((idx,wet,x,y,length))
    print('Roads, land and wet pieces',len(g['roads']),counts,'bank exceptions',wrong)
    # Jiangxia shares the existing landing with road 324. Permit only the
    # measured sub-cell contact with that shore, never a mid-river gap.
    for idx,wet,x,y,length in wrong:
        assert idx==480 and not wet and length<.021
        assert math.dist((x,y),(1099.875,588.7296428))<.011
    assert len(wrong)<=1
    pieces=g['roads'][520][2]
    assert all(w==n%2 for n,(w,pts) in enumerate(pieces)) and len(pieces)==11
    for (_,a),(_,b) in zip(pieces,pieces[1:]):
        assert a[-1]==b[0]
    # The five crossings must remain on the same system of rivers and
    # reach external water. A nearby tributary cannot satisfy the local test.
    cv2.floodFill(mask,None,(519,10800),2,flags=4)
    for name,x,y,width in REACHES:
        print(name,'sea',mask[int((y+300)*8),int((x+312)*8)]==2)
        assert mask[int((y+300)*8),int((x+312)*8)]==2


def check_water():
    lines=json.loads((OUT/'channels.json').read_text())
    controls={r['season']:r['raw_sha256'] for r in csv.DictReader(
        (OUT.parent/'map-553/assets.tsv').open(),delimiter='\t') if r['panel']=='eqc-0-3'}
    controls['autumn']='fc75bef49a1780783e41e82063e4c591bfffdec7aaa2a91ebdd6707eec4c3368'
    rows=[['edition','view','river','joined','dry_witnesses','samples']]
    def check(label,tile,wet,r):
        for name,x,y,_ in REACHES:
            xy=np.array(lines[name])
            # Sample both arms, including the intersection, at 1/16 map unit.
            i,j=np.floor((xy-[X,Y])*r).astype(int).T
            ix,jy=int((x-X)*r),int((y-Y)*r)
            local=wet[jy-5*r:jy+5*r,ix-5*r:ix+5*r]
            ids=cv2.connectedComponents(local,connectivity=4)[1][j-jy+5*r,i-ix+5*r]
            ok=bool(ids[16] and ids[16]==ids[112])
            missed=int(np.count_nonzero(ids!=ids[16]))
            rows.append([label,tile,name,int(ok),missed,len(ids)])
            if label=='before':
                assert ok==(name not in ('Ravi','Beas'))
            else:
                assert ok and not missed,rows[-1]
    old,transform=baseline()
    check('before','GIS',old,8)
    with rasterio.open(SITE) as src:
        assert src.transform.almost_equals(transform)
        wet=src.read(1)
        assert np.all(wet>=old) and int((wet-old).sum())==736
        check('after','GIS',wet,8)
    updates=[['season','panel','previous_sha256','webp_sha256','raw_sha256','bytes']]
    for season in ('spring','summer','autumn','winter'):
        for panel,r,ox,oy,b in [('eqc-0-3',16,0,450,1),('world',3,0,0,0),('expanded',3,-312,-300,0)]:
            file=Path('game/assets/map-426')/('' if season=='autumn' else season)/(panel+'.webp')
            before=subprocess.check_output(['git','show',BASE+':'+str(file)])
            data=file.read_bytes()
            assert sha(before)!=sha(data)
            updates.append([season,panel,sha(before),sha(data),'',len(data)])
            with Image.open(io.BytesIO(data)) as im:
                left,top=(X-ox)*r+b,(Y-oy)*r+b
                rgb=np.asarray(im.crop((left,top,left+W*r,top+H*r)),dtype='i2')
                red,green,blue=rgb.transpose(2,0,1)
                check(season,panel,((blue>red+21)&(green>red+16)).astype('u1'),r)
            if b:
                # Compare the uncompressed bleed exactly. Lossy WebP may
                # change quantization even when the source pixels match.
                control=(WORK/'control'/season/(panel+'.rgb')).read_bytes()
                assert sha(control)==controls[season]
                raw=(WORK/season/(panel+'.rgb')).read_bytes()
                updates[-1][4]=sha(raw)
                a,before_rgb=[np.frombuffer(buf,'u1').reshape(2402,2498,3) for buf in (raw,control)]
                for edge in (np.s_[:3],np.s_[-3:],np.s_[:,:3],np.s_[:,-3:]):
                    assert np.array_equal(a[edge],before_rgb[edge])
                with Image.open(io.BytesIO(before)) as src,Image.open(io.BytesIO(data)) as dst:
                    diff=abs(np.asarray(src,dtype='i2')-np.asarray(dst,dtype='i2'))
                    edges=[diff[:3],diff[-3:],diff[:,:3],diff[:,-3:]]
                    print(season,'raw borders equal, decoded edge max MAE',max(e.mean() for e in edges))
                    assert max(e.mean() for e in edges)<2
    for name,data in [('assets',updates),('probes',rows)]:
        with (OUT/(name+'.tsv')).open('w') as f:
            csv.writer(f,delimiter='\t',lineterminator='\n').writerows(data)
    return updates


def previous_windows(updates):
    work=WORK/'shore'
    work.mkdir(exist_ok=True)
    prior=OUT.parent/'map-554'
    for name in ('water.tif','probes.tsv','water-checks.tsv','panels.txt'):
        if not (work/name).exists():
            (work/name).symlink_to((prior/name).resolve())
    with (prior/'assets.tsv').open() as f:
        header,*rows=csv.reader(f,delimiter='\t')
    replace={tuple(r[:2]):r for r in updates[1:]}
    with (work/'assets.tsv').open('w') as f:
        csv.writer(f,delimiter='\t',lineterminator='\n').writerows(
            [header,*[replace.get(tuple(r[:2]),r) for r in rows]])
    subprocess.run([sys.executable,'tools/map-554/verify.py','--installed'],check=True,
                   env={**os.environ,'MAP_554_OUT':str(work)})
    subprocess.run(['node','tools/map-564/water.cjs'],check=True)


if __name__=='__main__':
    check_roads()
    if '--roads' not in sys.argv:
        previous_windows(check_water())
