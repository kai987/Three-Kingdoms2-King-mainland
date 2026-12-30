"""Compare both grids with the same unsimplified reference and city coordinates."""
import base64
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import label
from scipy.spatial import cKDTree

from coast import outlines, records

BASE='492c14088dd8fc3f0e99c79b64e852b42aa47389'


def previous(name):
    return subprocess.check_output(['git','show',BASE+':'+name])


def mask(data):
    grid=json.loads(data.decode().split('=',1)[1].strip(' ;\n'))
    return np.array([bool(v>>6) for v in base64.b64decode(grid['runs'])
                     for _ in range((v&63)+1)]).reshape(512,676)


def land(points,xx,yy):
    # Independent even/odd intersections on original, unsimplified rings.
    result=np.zeros((len(yy),len(xx)),bool)
    for shape in points:
        x,y=shape.T
        a,b=np.roll(shape,1,axis=0).T
        for i,row in enumerate(yy):
            idx=(y>row)!=(b>row)
            hits=x[idx]+(a[idx]-x[idx])*(row-y[idx])/(b[idx]-y[idx])
            result[i]|=np.searchsorted(np.sort(hits),xx,side='right')%2==1
    return result


def boundary(cover):
    # Use cell-face midpoints, excluding the artificial edges of the crop.
    y,x=np.nonzero(cover[1:]!=cover[:-1])
    q,p=np.nonzero(cover[:,1:]!=cover[:,:-1])
    return np.vstack((np.column_stack((x*2+1,y*2+2)),np.column_stack((p*2+2,q*2+1))))


def score(actual,reference):
    a,b=boundary(actual),boundary(reference)
    dist=np.concatenate((cKDTree(a).query(b)[0],cKDTree(b).query(a)[0]))
    return {'different_cells':int(np.sum(actual!=reference)),
            'mean_boundary_distance':round(float(dist.mean()),3),
            'p95':round(float(np.percentile(dist,95)),3)}


def fit(cities):
    # A local equirectangular yardstick, with a single latitude of reference.
    # Compare actual registered site extents, never the surrounding margins.
    values=np.array(cities)
    x,y,lon,lat=values.T
    mid=(max(lat)+min(lat))/2
    ew=np.ptp(lon)*np.cos(np.deg2rad(mid))*np.pi*6371.009/180
    ns=np.ptp(lat)*np.pi*6371.009/180
    sx,sy=np.ptp(x)/ew,np.ptp(y)/ns
    return dict(n=len(cities),lat_reference=round(float(mid),3),extent=[int(np.ptp(x)),int(np.ptp(y))],
                east_west_km=round(float(ew),1),north_south_km=round(float(ns),1),
                horizontal_units_per_km=round(float(sx),4),vertical_units_per_km=round(float(sy),4),
                aspect_error_percent=round(float(100*(sx/sy-1)),2))


def axis_pairs(sites,limit=1000):
    """Supplementary check of long near-cardinal pairs, not an acceptance gate."""
    a=np.asarray(sites,dtype=float)
    i,j=np.triu_indices(len(a),k=1)
    dx,dy,dlon,dlat=np.abs(a[i]-a[j]).T
    k=np.pi*6371.009/180
    ew=dlon*k*np.cos(np.deg2rad((a[i,3]+a[j,3])/2))
    ns=dlat*k
    slope=np.tan(np.deg2rad(5))
    horizontal=(ew>limit)&(ns<ew*slope)
    vertical=(ns>limit)&(ew<ns*slope)
    sx=dx[horizontal]/ew[horizontal]
    sy=dy[vertical]/ns[vertical]
    return dict(minimum_km=limit,half_angle_degrees=5,
                horizontal_pairs=len(sx),vertical_pairs=len(sy),
                horizontal_median=round(float(np.median(sx)),4),
                vertical_median=round(float(np.median(sy)),4),
                horizontal_excess_percent=round(float(100*(np.median(sx)/np.median(sy)-1)),2))


def extent(cover):
    zones,_=label(cover)
    main=np.argmax(np.bincount(zones.ravel())[1:])+1
    y,x=np.where(zones==main)
    return [int(np.ptp(x)+1)*2,int(np.ptp(y)+1)*2]


def check():
    filename='game/map-relief.js'
    versions={'before':mask(previous(filename)),'after':mask(Path(filename).read_bytes())}
    regions=outlines()
    data=records()
    results={}
    for key,(l,t,r,b) in {'east':(958,442,1234,732),'vietnam':(342,818,500,1024),
                          'taiwan':(1124,642,1196,790),'luzon':(1074,884,1200,1024)}.items():
        xx,yy=np.arange(l+1,r,2),np.arange(t+1,b,2)
        target=land(regions[key],xx,yy)
        if key=='east':
            # Exclude Taiwan, Penghu and Ryukyu from the mainland comparison.
            target[(yy[:,None]>=646)&(xx>=1088)]=False
        row=results[key]={}
        for version,grid in versions.items():
            current=grid[t//2:b//2,l//2:r//2].copy()
            if key=='east':
                current[(yy[:,None]>=646)&(xx>=1088)]=False
            row[version]=score(current,target)
        for metric in ['different_cells','mean_boundary_distance']:
            assert row['after'][metric]<row['before'][metric],(key,row)
    for key,index,(l,t,r,b) in [('taiwan',205,(1114,642,1196,790)),('luzon',172,(1074,884,1200,1024))]:
        lon,lat=data[index].T
        if key=='luzon':
            lower=18.6-(1024-912)/26
            # The frame cuts the Bicol Peninsula off from northern Luzon.
            # Match connected components on BOTH sides. Separately report
            # the full clipped NE ring including the re-entering headlands.
            visible=lat>=lower
            results[key]['all_fragments_aspect']=round(float(np.ptp(lon[visible])*
                np.cos(np.deg2rad((max(lat)+lower)/2))/(max(lat)-lower)),4)
            breaks=np.flatnonzero(~visible)
            assert visible[0] and visible[-1]
            main=np.r_[0:breaks[0],breaks[-1]+1:len(lat)]
            lon,lat=lon[main],lat[main]
        reference=np.ptp(lon)*np.cos(np.deg2rad((lat.max()+lat.min())/2))/np.ptp(lat)
        results[key]['geographic_aspect']=round(float(reference),4)
        for version,grid in versions.items():
            w,h=extent(grid[t//2:b//2,l//2:r//2])
            error=100*(w/h/reference-1)
            results[key][version].update(width=w,height=h,aspect_error_percent=round(float(error),2))
        assert abs(error)<5,(key,results[key])
    sites=json.loads(subprocess.check_output(['node','-e',"""
      require('./game/map-registration.js');
      const c=require('./game/data/campaigns/208-10.json');
      console.log(JSON.stringify(Object.fromEntries(c.cities.map(t=>[t.id,
       [...GameMapRegistration.position(t),...c.city_coordinates[t.id]]]))))
    """]))
    active=json.loads(Path('game/data/campaigns/208-10.json').read_bytes())['active_cities']
    results['sheet']={'world':[1352,1024],'render':[5408,4096],
        'all_sites':fit(list(sites.values())),
        'active_208':fit([sites[k] for k in active]),
        'active_208_axis_pairs':[axis_pairs([sites[k] for k in active],lim) for lim in (500,1000,1500)]}
    for name in ['game/config/route-geometry.json',*map(str,sorted(Path('game/data/campaigns').glob('[0-9]*.json')))]:
        assert previous(name)==Path(name).read_bytes(),name
    name='game/config/route-passages.json'
    old,new=json.loads(previous(name)),json.loads(Path(name).read_bytes())
    for k in ['crossings','control']:
        assert old[k]==new[k],k
        results[k]=len(new[k])
    return results


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
