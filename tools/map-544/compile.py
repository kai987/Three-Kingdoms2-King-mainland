"""Build per-opening distances from the same indexed lines used by map-gis.js."""
from collections import defaultdict, Counter
from hashlib import sha256
import json, math, mmap, struct, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'source'))
from remake import route_network, world_campaign
from remake.campaign import Catalog
from remake.travel import kilometers


def js(key, name):
    return json.loads((ROOT/f'game/map-{name}.js').read_text().split(key+'=')[1].rstrip(';\n'))


gis=js('GameGISData','gis-data')
rim=js('GameRimData','rim-data')
districts=js('GameRimDistricts','rim-districts')['keys']
dem_file=(ROOT/'build/m507/height.bin').open('rb')
dem=mmap.mmap(dem_file.fileno(),0,access=mmap.ACCESS_READ)
assert len(dem)==4368*4200*2


def ll(p):
    return p[0]/26+72,50-p[1]/30


def elevation(x,y):
    i=min(4367,max(0,int((x+312)*2)))
    j=min(4199,max(0,int((y+300)*2)))
    return max(0,struct.unpack_from('<h',dem,2*(4368*j+i))[0])


def segment(points, dry):
    km=px=extra=peak=0
    for a,b in zip(points,points[1:]):
        if a==b:
            continue
        size=math.dist(a,b)
        leg=kilometers(ll(a),ll(b))
        px+=size
        km+=leg
        if dry:
            steps=math.ceil(size*2)
            for j in range(steps):
                t=(j+.5)/steps
                h=elevation(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t)
                peak=max(peak,h)
                pct=next((p for start,p in BANDS if h>=start),100)
                extra+=leg/steps*(100/pct-1)
    return km,px,extra,peak


def profile(parts,pier=()):
    records=[segment(ps,not wet) for wet,ps in parts]
    if pier:
        records.append(segment([parts[-1][1][-1],*pier],False))
    wet=sum(w and math.dist(ps[0],ps[-1])>=1.1 for w,ps in parts)
    return [*[round(sum(r[i] for r in records),4) for i in range(3)],
            max(r[3] for r in records),wet,round(math.dist(parts[0][1][0],(pier or parts[-1][1])[-1]),4)]


def smooth(points):
    result=[points[0]]
    for a,b in zip(points[1:],points[2:]):
        start=result[-1]
        end=[(u+v)/2 for u,v in zip(a,b)]
        for n in range(1,17):
            t=n/16
            result.append([(1-t)**2*u+2*(1-t)*t*v+t*t*w for u,v,w in zip(start,a,end)])
    return result+[points[-1]]


BANDS=[(5000,30),(4500,45),(3500,65),(2500,85),(1800,90),(1000,95)]
roads=[profile(ps,pier)for a,b,ps,pier in gis['roads']]
rimroads={}
for key,kind,ps,crossings in rim['routes']:
    a,b=(districts[k] for k in key.split('-'))
    row=profile([(0,smooth(ps))])
    row[4]=len(crossings)
    rimroads[a,b]=rimroads[b,a]=row
voyages={}
for v in gis['voyages']:
    key=v['id']
    if v['group']=='canal':
        key=':'.join([v['from'],v['to'],key[len('historical_canal_'):],'river'])
    rows=[]
    for name,rev in v['parts']:
        kind,ps,*_=gis['paths'][name]
        kind='sea' if kind in ('explore','sea') else 'river'
        ps=ps[::-1] if rev else ps
        if rows and rows[-1][1][-1]!=ps[0]:
            ps=[rows[-1][1][-1],*ps]
        rows.append((kind,ps))
    voyages[key]=v,rows

def connect(day):
    e=gis['dates'][day]
    arcs=dict(rimroads)
    ports={}
    for i in e['roads']:
        a,b,_,pier=gis['roads'][i]
        if pier:
            ports[b]=roads[i]
        elif (a,b) not in arcs:
            arcs[a,b]=arcs[b,a]=roads[i]
    return e['routes'],arcs,ports


charts={day:connect(day)for day in gis['dates']}
def measure(r,day):
    k=r['id']
    routes,arcs,ports=charts[day]
    if r['mode']=='land':
        # If a later county is absent the older survey has a direct
        # bypass. The live map also gives the direct arc precedence.
        a,b=r['from'],r['to']
        parent=routes.get(k.split('@')[0],[])
        if (a,b) in arcs:
            return [arcs[a,b]],[]
        if a in parent and b in parent:
            start,end=parent.index(a),parent.index(b)
            chain=parent[start:end+1]
            assert len(chain)>1,(day,k,parent)
        else:
            chain=[a,*r.get('via',[]),b]
        rows=[arcs.get(pair) for pair in zip(chain,chain[1:])]
        if not all(rows):
            return
        return rows,[]
    v,rows=voyages[k]
    if not all(p in ports for p in v['stops']):
        return
    assert v['from']==r['from'] and v['to']==r['to']
    return [ports[p]for p in v['stops']],[[kind,*profile([(1,ps)])]for kind,ps in rows]

def main():
    source=Catalog(ROOT/'game/data/campaigns/208-10.json')
    game=world_campaign.expand(source,world_campaign.additions(source.data)).data
    legs=[*route_network.variants(game['travel_routes']),*game['exploration_routes']]
    result={}
    overrides=defaultdict(dict)
    missing=[]
    for r in legs:
        k=r['id']
        groups=defaultdict(list)
        for day in charts:
            p=measure(r,day)
            if not p:
                live=gis['dates'][day]['sites']
                if r['from'] in live and r['to'] in live and not set(r.get('via',())).intersection(live):
                    raise ValueError((day,k,'Missing active geometry'))
            if p:
                groups[json.dumps(p,separators=(',',':'))].append(day)
        if not groups:
            missing.append(k)
            continue
        default=max(groups,key=lambda x:len(groups[x]))
        result[k]=json.loads(default)
        for values,days in groups.items():
            if values!=default:
                for day in days:
                    overrides[day][k]=json.loads(values)
    print('routes',len(result),'changes',sum(map(len,overrides.values())),'unresolved',len(missing),missing[:25])
    if missing:
        raise ValueError('Unresolved routes')
    payload=json.dumps([result,overrides],sort_keys=True,separators=(',',':'))
    target=ROOT/'source/remake/survey_march_data.py'
    target.write_text('"""Generated by tools/map-544/compile.py. Units in km, map units, extra km, metres, crossings and chord."""\n'
                      +'VERSION = '+repr(sha256(payload.encode()).hexdigest())+'\n'
                      +'BASE, DATED = '+payload.replace(']],"',']],\n"')+'\n')

if __name__=='__main__':
    main()
