"""Map 5.07 to 8 samples per world unit. Keep 5.06 edge values and phase."""
import json
from pathlib import Path
import numpy as np, cv2, fiona
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from shapely.geometry import shape, mapping, box
from shapely.ops import unary_union
cv2.setNumThreads(3)
z=Path('build/m510')
a=Path('docs/verification/map-507/atlas')
cache=Path('build/m507/survey')
w,h=2184,2100
W,H=w*8,h*8
dx,dy=312,300
region=unary_union([box(60,-10,72,60),box(72,50,144,60)])
def plane(name,dtype):
    return np.memmap(z/(name+'.raw'),dtype,'w+',shape=(H,W))
def blur(m,r):
    return cv2.GaussianBlur(m,(0,0),r)
def edges(name,g,src):
    step=g.shape[1]//w
    old=np.memmap('build/'+src+'.raw',g.dtype,'r',shape=(1800*step,1872*step))
    for vertical in [True,False]:
        field=g if vertical else g.T
        s=old if vertical else old.T
        x,y=(dx*step,dy*step) if vertical else (dy*step,dx*step)
        # Extend the last native survey row by a short, smooth transition.
        m=step*6
        sub=field[y-m:y,x:]
        val=np.linspace(0,1,m,dtype='f')[:,None]
        sub[:]=sub+(s[:1].astype('f')-sub)*val*val*(3-2*val)
        field[y:y+step,x:]=s[:step]
    if step==1:g[dy:,dx:]=old
    g[:dy*step,:dx*step][-step:,-step:]=old[0,0]
    print(name,flush=True)
    if step==1:g.astype('<f4').tofile(z/(name+'.raw'))
    else:g.flush()
def terrain():
    dem=np.fromfile('build/m507/height.bin','<i2').reshape(h*2,w*2)
    grid=cv2.resize(np.maximum(dem,0).astype('f'),(w,h),interpolation=cv2.INTER_AREA)
    smooth=blur(grid,1.7)
    broad=blur(smooth,7)
    mass=np.sqrt(np.maximum(0,blur(smooth**2,7)-broad**2))
    gy,gx=np.gradient(smooth)
    for name,g in [('ridge',np.tanh((smooth-broad)/(38+.8*mass))),('light',np.tanh((gy+gx)/(55+.39*mass))),('mass',mass),('elevation',blur(grid,.70))]:
        edges(name,g,'m50w/'+name)
    geo=json.loads((a/'places.geojson').read_text())
    points=[[p['properties']['x'],p['properties']['y']] for p in geo['features'] if p['properties']['area']!='north']
    yy,xx=np.indices(grid.shape,dtype='f')
    dis=cKDTree(points).query(np.stack((xx+.5,yy+.5),axis=-1))[0].astype('f')
    edges('settlement',dis,'m50w/settlement')
    del xx,yy,dis,grid,gy,gx,smooth
    bands={name:plane(name,typ) for name,typ in [('height','<i2'),('slope','<u2'),('relief','<u2'),('shade','u1'),('form','u1')]}
    texture=np.zeros((h,w),'f')
    el=cv2.resize(dem,(W,H),interpolation=cv2.INTER_CUBIC)
    for j in range(0,H,400):
        n=W if j<=dy*8 else dx*8+80
        start=max(0,j-12)
        v=el[start:j+412,:n].astype('f')
        gy,gx=np.gradient(blur(v,1.2))
        grade=np.hypot(gx,gy)
        span=cv2.dilate(v,np.ones((7,7),'u1'))-cv2.erode(v,np.ones((7,7),'u1'))
        sl=slice(j-start,j-start+400)
        for k,q in [('height',v),('slope',grade),('relief',span),('shade',np.clip(128+(gx+gy)*1.4,45,210)),('form',np.where(span>145,5,2))]:
            bands[k][j:j+400,:n]=q[sl]
        texture[j//8:j//8+50,:n//8]=cv2.resize((span+.7*grade)[sl],(n//8,50),interpolation=cv2.INTER_AREA)
    for k,g in bands.items():edges(k,g,'m426/'+k)
    med=cv2.medianBlur(texture,3)
    edges('texture',blur(med+np.clip(texture-med,-45,45)*.42,.88),'m50w/texture')
    del el,bands
    # Supply lake, shore and channel geometry for the interactive GIS too.
    water=[]
    wet=np.ones((H,W),'u1')
    for key in ['land','lakes','rivers_lake_centerlines']:
        with fiona.open('zip://'+str(((cache if key=='land' else z)/(key+'.zip')).resolve())) as f:
            for row in f.filter(bbox=region.bounds):
                p=row.properties
                rank=int(p.get('scalerank') or 0)
                if p.get('featurecla') in ('Reservoir','Lake Centerline') or p.get('name')=='Aydar Ko‘l':continue
                obj=shape(row.geometry)
                if not obj.intersects(region):continue
                obj=obj.intersection(region)
                if obj.is_empty:continue
                width=0
                if key=='rivers_lake_centerlines':
                    width=max(2,16-rank*2)
                    for line in getattr(obj,'geoms',[obj]):
                        if line.geom_type!='LineString':continue
                        xy=np.array(line.coords)[:,:2]
                        pts=np.rint((xy-[60,60])*[208,-240]).astype('i')
                        cv2.polylines(wet,[pts],False,1,width)
                else:
                    for poly in getattr(obj,'geoms',[obj]):
                        if poly.geom_type!='Polygon':continue
                        rings=[np.rint((np.array(r.coords)[:,:2]-[60,60])*[208,-240]).astype('i') for r in [poly.exterior,*poly.interiors]]
                        cv2.fillPoly(wet,rings,int(key=='lakes'))
                water.append(dict(type='Feature',geometry=mapping(obj.simplify(.0015)),properties=dict(layer=key,name=p.get('name_zh') or p.get('name') or '',rank=rank,width=width/8)))
    (z/'hydro.geojson').write_text(json.dumps(dict(type='FeatureCollection',features=water),ensure_ascii=False,separators=(',',':')))
    old=np.memmap('build/m506/shore.raw','<i2','r',shape=(14400,14976))
    # Continue the exact old inlets at the join. The coast is already baked
    # into the original panels. Neither old painted water nor navigation moves.
    X,Y=dx*8,dy*8
    for mask,ref,x,y in [(wet,old,X,Y),(wet.T,old.T,Y,X)]:
        edge=(ref[0]>0).astype('u1')
        mask[y-6:y,x:]=edge
        for l,r in np.where(np.diff(np.r_[0,edge,0]))[0].reshape(-1,2):
            if r-l>150:continue
            mid=(l+r)//2
            ys,xs=np.where(mask[y-135:y-8,x+max(0,mid-76):x+mid+77])
            if len(xs):
                xs+=max(0,mid-76)
                n=np.argmin((xs-mid)**2+(ys-128)**2)
                # Bresenham interpolation works on the transposed view too.
                for u in np.linspace(0,1,220):
                    cx=x+round(mid+(xs[n]-mid)*u)
                    cy=y-4+round((ys[n]-131)*u)
                    rad=round((r-l)*.5*(1-u)+2*u)
                    mask[cy,cx-rad:cx+rad+1]=1
    wet[Y:,X:]=old>0
    shore=plane('shore','<i2')
    for j in range(0,H,400):
        start=max(0,j-304)
        n=W if j<=Y else X+360
        m=wet[start:j+704,:n]
        d=np.clip(cv2.distanceTransform(m,cv2.DIST_L2,5)-cv2.distanceTransform(1-m,cv2.DIST_L2,5),-290,290)
        s=cv2.GaussianBlur(d,(9,9),1.1)
        d=np.where(m,np.maximum(.23,s),np.minimum(-.23,s))
        shore[j:j+400,:n]=np.rint(d[j-start:j-start+400]*8)
    shore[Y:Y+8,X:]=old[:8];shore[Y:,X:X+8]=old[:,:8]
    shore.flush()
    for key in ['marsh','islet']:plane(key,'u1').flush()
    print('hydrography',len(water))
def eco():
    names={};polygons=[]
    with fiona.open('build/m506/eco/Ecoregions2017.shp') as f:
        for row in f.filter(bbox=region.bounds):
            p=row.properties;k=p['ECO_ID']
            if k>0 and p['BIOME_NUM']:
                names[k]=(int(p['BIOME_NUM']),p['ECO_NAME'])
                polygons.append((row.geometry,k))
    grid=rasterize(polygons,out_shape=(h,w),transform=from_bounds(60,-10,144,60,w,h),dtype='uint16')
    nearest=distance_transform_edt(grid==0,return_indices=True,return_distances=False)
    grid=grid[tuple(nearest)]
    lut=np.zeros((6,max(names)+1),'f')
    for k,(b,n) in names.items():
        lut[:,k]=[b==13,b in (7,8,9,10,11) or 'desert steppe' in n,b in (3,5,6) or 'pine forest' in n,b in (1,14),b==2 or 'Gangetic' in n or 'Terai' in n,(b in (1,3,5,6,14) and 'deciduous' not in n) or 'evergreen' in n]
    for name,v in zip(['arid','steppe','pine','moist','seasonal','evergreen'],lut):
        edges(name,blur(v[grid],5.5),'m506/'+name)
if __name__=='__main__':
    terrain()
    eco()
