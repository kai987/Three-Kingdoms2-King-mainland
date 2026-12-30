"""Join verified game curves to GIS evidence and publish the local comparison page."""
import csv,re,shutil,hashlib
from common import *
dest=Path('build/m503/public/map545')
dest.mkdir(parents=True,exist_ok=True)
def table(name):
    with (out/name).open() as f:return list(csv.DictReader(f,delimiter='\t'))
front={r['id']:r for r in table('frontier.tsv')}
domestic={(int(r['epoch']),r['id']):r for r in table('domestic-after.tsv')}
cases=table('counties.tsv')
current=openings('after')
prior=openings()
index={};paths=[];data=[];rows=[]
def code(d):
    if d not in index:
        index[d]=len(paths)
        paths.append(d)
    return index[d]
for t,old in zip(current,prior):
    k=t['key'];epoch=t['epoch']
    assert t['epoch']==old['epoch']
    before=json.loads((build/'before'/(k+'.paths.json')).read_text())
    after=json.loads((build/'after'/(k+'.paths.json')).read_text())
    assert np.array_equal(loadgrid(build/'after'/(k+'.bin')),loadgrid(build/('gis'+k+'.bin')))
    cities=[]
    for i,(a,b) in enumerate(zip(t['sites'],old['sites'])):
        key=a['id']
        assert pin(a)==pin(b) and a['x']==b['x'] and a['y']==b['y'] and key==b['id']
        assert a['area']>0
        d=dict(**a,was=b['area'],new=code(after[i]),old=code(before[i]))
        if i<t['count']:
            row=domestic[epoch,key]
            d.update(seat=row['reference'],ref=[float(row['lon']),float(row['lat'])],
                     inside=row['reference_in'],guide=row['fraction'],note=row['caution'],
                     sources=re.findall(r'https?://[^\s]+',row['source']))
        else:
            r=front[key]
            d.update(near=float(r['near_pct']),prior=float(r['old_near_pct']))
        cities.append(d)
    changes=[r for r in cases if int(r['epoch'])==epoch and r['before']!=r['parent']]
    for r in changes:
        row=next(d for d in domestic.values() if d['id']==r['future'])
        r['xy']=[float(row['lon']),float(row['lat'])]
    data.append(dict(epoch=epoch,file=t['file'],cities=cities,changes=changes))
    rows.append([epoch,t['count'],len(cities),sum(d['new']!=d['old']for d in cities),
                 sum(r['before']!=r['after'] for r in changes),hashlib.sha256((build/('gis'+k+'.bin')).read_bytes()).hexdigest()])
with (out/'openings.tsv').open('w') as f:
    csv.writer(f,delimiter='\t',lineterminator='\n').writerows([['epoch','common','full','paths_changed','county_updates','gis_and_runtime_sha256'],*rows])
(dest/'districts.json').write_text(json.dumps(dict(paths=paths,openings=data),ensure_ascii=False,separators=(',',':')))
# Elevation and water for the inspection layer, one sample per game cell.
sample=np.load('docs/verification/map-514/terrain.npz')
z=sample['dem'].astype('f')
slope_y,slope_x=np.gradient(nd.gaussian_filter(z,.75))
shade=np.clip((slope_y+slope_x)/450,-.42,.36)
water=sample['water'].copy()
water[board]|=terrain()>=128
ramp=np.array([[0,136,169,113],[300,101,151,104],[850,95,120,82],[1450,142,128,95],
               [2600,165,145,126],[4100,194,184,166],[5800,237,239,234]])
rgba=np.full((*shape,4),255,dtype='u1')
for i,color in enumerate([28,101,135]):
    a=np.interp(z,ramp[:,0],ramp[:,i+1])*(1+shade)
    rgba[:,:,i]=np.where(water,color,np.clip(a,0,255))
rgba.tofile(dest/'terrain.rgba')
shutil.copyfile('game/assets/map-426/expanded.webp',dest/'expanded.webp')
shutil.copyfile(Path(__file__).with_name('index.html'),dest/'index.html')
for name in ['world.gpkg','counties.tsv','frontier.tsv','domestic-after.tsv']:
    shutil.copyfile(out/name,dest/name)
for page in ['map510','map514']:
    p=dest.parent/page/'index.html'
    if p.exists():
        html=p.read_text()
        if '../map545/' not in html:
            p.write_text(html.replace('</header>','<a href="../map545/">郡界勘察 5.45</a></header>',1))
        shutil.copyfile(out/'world.gpkg',p.parent/'world.gpkg')
print(len(paths),'unique curves,',sum(len(r['cities'])for r in data),'verified records')
print([(a['name'],a['was'],a['area'])for a in data[12]['cities'] if a['id'] in ('yilou','dunhuang','okjeo','buyeo')])
