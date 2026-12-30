"""Fit the actual fort silhouettes on both projections, once at build time.
Only the drawing is offset. GameMapChronology owns the dated survey, ports and roads.
"""
import argparse
import json
from pathlib import Path
import subprocess
from functools import cache

import numpy as np
from PIL import Image
from jinzhou_survey import retain_outside
from scipy.signal import fftconvolve
from geographic_grid import forward

GAME = Path(__file__).parent
OUT = GAME / 'map-fort-sites.js'
DIMS = {'normal': (29,19), 'large': (36,27), 'giant': (42,31)}
# Date variants are keyed by canonical EQC location. Count a site once per
# variant. Reserve room for in-campaign upgrades (Qiao, E and Jianye).
SOURCE = """
for(const name of ['map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-chronology'])require('./'+name+'.js');
const E=GameMapExtent,T=GameMapChronology;
E.select(true);
const data=require('./data/campaigns/index.json');
const changes=require('./config/city-scale-rules.json').cities;
const table={};
for(const f of [...data.catalogs,'supplements/279-11.json']){
 const scene=require('./data/'+f);
 T.select(scene);
 for(const id of Object.keys(GameMapGeography.cities)){
  const p=GameMapRegistration.position({id});
  const key=id+':'+p.join(',');
  const row=table[key]??={id,p,tier:'normal',core:!!scene.city_profiles[id]};
  for(const tier of [scene.city_profiles[id]?.tier,...(changes[id]?.changes||[]).map(c=>c.tier)]){
   if(tier==='giant'||tier==='large'&&row.tier!=='giant')row.tier=tier;
  }
 }
}
console.log(JSON.stringify(table));
"""


def masks():
    for proj,n,h,w in [('eqc',6,2400,2496),('laea',4,2048,2704)]:
        water=np.zeros((n*h,n*w),np.float32)
        for i in range(n):
            for j in range(n):
                with Image.open(GAME/f'assets/map-detail/{proj}-{i}-{j}.webp') as im:
                    r,g,b=np.asarray(im,dtype=np.int16)[1:-1,1:-1,:3].transpose(2,0,1)
                blue = (b-r>31)&(g-r>15)
                name = f'{proj}-{i}-{j}.webp'
                if name in ('eqc-4-1.webp', 'laea-2-0.webp'):
                    retain_outside(blue, name)
                water[j*h:(j+1)*h,i*w:(i+1)*w] = blue
        yield water


# Preserve the registered Map 3 survey across artwork upgrades. These
# alpha windows are byte-identical to the four original WebP alpha planes.
@cache
def registration_mask(tier):
    x, y, w, h = {'normal': (68, 160, 488, 315), 'large': (638, 80, 600, 446),
                  'giant': (2, 713, 624, 458), 'outpost': (688, 765, 504, 352)}[tier]
    with Image.open(GAME / 'map-source/forts.png') as im:
        return np.asarray(im.getchannel('A'))[y:y+h, x:x+w]


@cache
def silhouette(tier,scale):
    # SVG's xMidYMid meet samples the original alpha channel. Include a
    # second size for crowded roads and give the gate double weight.
    w,h=DIMS[tier]
    a = registration_mask(tier)
    j,i=np.indices((2*int(h*scale*5)+1,2*int(w*scale*5)+1))
    y,x=j-j.max()//2,i-i.max()//2
    raw=min(w/a.shape[1],h/a.shape[0])
    weight=0
    for size in (scale*1.03,scale*.74):
        u=np.floor(a.shape[1]/2+x/(8*raw*size)*(-1 if tier=='normal' else 1)).astype(int)
        v=np.floor(a.shape[0]/2+(y/(8*size)-1)/raw).astype(int)
        valid=(u>=0)&(v>=0)&(u<a.shape[1])&(v<a.shape[0])
        weight=weight+np.where(valid,a[v%a.shape[0],u%a.shape[1]]/255.,0)*(1+(y>0).astype(int))
    return (weight/weight.sum()).astype(np.float32)


def pressure(mask,xy,tiles):
    # Cross-correlate a local window, never a full 216 MP image per city.
    x,y=np.rint(xy.T*8).astype(int)
    x0,y0=x.min()-tiles.shape[1]//2,y.min()-tiles.shape[0]//2
    window=mask[y0:y.max()+tiles.shape[0]//2+1,x0:x.max()+tiles.shape[1]//2+1]
    heat=fftconvolve(window,tiles[::-1,::-1],mode='valid')
    return np.maximum(0,heat[y-y.min(),x-x.min()]).round(5)


def project(p):
    return forward(p/[26,-30]+[72,50])


# Keep the icon on the historically relevant bank even at confluences.
# Screen y grows southward. Bounds apply to the symbol only.
LIMITS={
    # Keep Tsushima and Iki on their islands instead of choosing the
    # nearest large patch across the strait. Keep Kyushu sites in order.
    'iki':(1499,485,1502,487.3), 'tsushima':(1486,466,1492,476),
    'matsura':(1501,495,1509,503), 'ito':(1510,492,1517,505),
    'na':(1517,492,1524,503), 'fumi':(1523,490,1532,500),
    'jianping': (983,555,996,565),
    'lean': (1186,383,1200,398), 'badong': (973,554,979,566),
    'bajun': (886,600,895,616), 'jiangyang': (856,620,869,631),
    'xiangyang': (1030,541,1043,553), 'wuchang': (1107,590,1118,601),
    # Keep Bushan back from the edge of the bend. The reduced zoom
    # silhouette catches the water even though the centre stays dry.
    'yulin': (977,806,984,812),
    'chaisang': (1129,610,1146,623), 'nanjun': (1034,577,1054,589),
    'guangling': (1223,516,1243,529), 'pingyuan': (1143,375,1156,388),
}


class Site:
    def __init__(self,row,layers):
        self.id=row['id']
        self.tier=tier=row['tier']
        self.anchor=p=np.array(row['p'])
        self.size=np.array(DIMS[tier])
        y,x=np.mgrid[-12:12.01:.5,-12:12.01:.5]
        xy=p+np.column_stack((x.ravel(),y.ravel()))
        bounds=LIMITS.get(self.id)
        if self.id=='jiangxia':
            bounds=(1101,584,1110,597) if p[1]>580 else (p[0]-10,p[1]-10,p[0]+10,p[1]+2)
        if bounds:
            xy=xy[((xy>=bounds[:2])&(xy<=bounds[2:])).all(axis=1)]
        maps=[xy]
        if row['core']:maps.append(project(xy))
        good=np.ones(len(xy),bool)
        for mask,pixels in zip(layers,maps):
            i,j=(pixels.T*8).astype(int)
            good &= mask[j,i]==0
        assert good.any(),self.id
        self.views=[v[good] for v in maps]
        self.xy=xy=xy[good]
        # Penalise jumping to the opposite bank. A neighbour can force a
        # lateral move on dry land but cannot override a shoreline limit.
        samples=p+(xy[:,None,:]-p)*np.arange(.1,1.,.1)[None,:,None]
        i,j=(samples*8).astype(int).transpose(2,0,1)
        cost=np.linalg.norm(xy-p,axis=1)**2+layers[0][j,i].mean(axis=1)*190
        choices=[]
        islands=self.id in ('tsushima','iki')
        narrow=islands or self.id in ('matsura','ito','na','fumi')
        scales=[.52,.44,.36,.28,.20]+([.16,.12,.09] if islands else [])
        for scale in scales:
            kernel=silhouette(tier,scale)
            wet=np.maximum.reduce([pressure(layer,v,kernel) for layer,v in zip(layers,self.views)])
            choices.append(cost+wet*2300+(1-scale/.52)*200)
            if not narrow and wet.min()<.003 and scale<=.44:break
        self.scores=np.stack(choices)
        self.scales=np.array(scales[:len(choices)])
        self.near=[]
        self.best=np.unravel_index(self.scores.argmin(),self.scores.shape)

    def solve(self):
        cost=self.scores.copy()
        for other in self.near:
            index,point=other.best
            gap=(self.size*self.scales[:,None]+other.size*other.scales[index])/2+[.6,.6]
            for a,b in zip(self.views,other.views):
                delta=abs(a-b[point])
                overlap=np.minimum(gap[:,0,None]-delta[:,0],gap[:,1,None]-delta[:,1])
                cost+=np.maximum(0,overlap)*500
        best=np.unravel_index(cost.argmin(),cost.shape)
        moved=self.best!=best
        self.best=best
        return moved

    def result(self):
        s,k=self.best
        return [*self.xy[k].round(3).tolist(),float(self.scales[s])]


def build():
    rows=json.loads(subprocess.check_output(['node','-e',SOURCE],cwd=GAME))
    layers=list(masks())
    sites={k:Site(v,layers) for k,v in rows.items()}
    # Nearby pairs are indexed once. Different dates of one node are exclusive.
    for a in sites.values():
        a.near=[b for b in sites.values() if a.id!=b.id and abs(a.anchor-b.anchor).max()<52]
    for _ in range(20):
        if not sum(site.solve() for site in sites.values()):break
    rows=[f' "{k}":'+json.dumps(s.result(),separators=(',',':')) for k,s in sorted(sites.items())]
    return ('// Generated by build_fort_sites.py. EQC symbol centres and drawing scales.\n'
            'globalThis.GameFortSites={\n'+',\n'.join(rows)+'\n};\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    text=build()
    if parser.parse_args().check:
        assert OUT.read_text()==text,'regenerate map-fort-sites.js'
    else:
        OUT.write_text(text)
