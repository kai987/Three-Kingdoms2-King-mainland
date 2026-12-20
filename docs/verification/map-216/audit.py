"""Check scale independently of the chart compiler and the rendering code."""
import base64
import json
import subprocess
from pathlib import Path

import numpy as np


def axis_pairs(sites,limit=1000):
    """Map 2.15 cardinal-pair measure, using the same city set."""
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

BASE = 'ee795755e22804b3af9c70a424dc434968a64ec1'
SCALE = 0.301
HERE = Path(__file__).resolve().parent


def scale(sites):
    loc = np.asarray([s['geo'] for s in sites])
    i,j = np.triu_indices(len(loc),1)
    lon,lat = np.deg2rad(loc.T)
    h = np.sin((lat[i]-lat[j])/2)**2 + np.cos(lat[i])*np.cos(lat[j])*np.sin((lon[i]-lon[j])/2)**2
    km = 2*6371.009*np.arcsin(np.sqrt(h))
    keep = km > 500
    result = dict(sites=len(loc), all_pairs=len(i), above_500_km=int(keep.sum()))
    for field in ('legacy','center','projected'):
        xy = np.asarray([s[field] for s in sites])
        pairs = np.column_stack((xy,loc))
        result[field] = {'axes':[axis_pairs(pairs,m) for m in (500,1000,1500)]}
        if field=='legacy':
            continue  # no single nominal scale for the old map
        d = np.linalg.norm(xy[i]-xy[j],axis=1)
        error = np.abs(d[keep]/(km[keep]*SCALE)-1)*100
        result[field]['absolute_error_percent'] = {
            'mean':round(float(error.mean()),4),
            'median':round(float(np.median(error)),4),
            'p95':round(float(np.percentile(error,95)),4),
            'max':round(float(error.max()),4)}
        assert np.percentile(error,95)<3
        assert all(abs(r['horizontal_excess_percent'])<5 for r in result[field]['axes'])
    return result


def check_markers(sites):
    # Invert the actual display projection, independently of the JS formula.
    x,y = np.asarray([s['projected'] for s in sites]).T
    x,y = (x-676)/SCALE,(512-y)/SCALE
    rho = np.hypot(x,y)
    c = 2*np.arcsin(rho/(2*6371.009))
    phi = np.deg2rad(28.7)
    lat = np.arcsin(np.cos(c)*np.sin(phi)+y*np.sin(c)*np.cos(phi)/rho)
    lon = np.arctan2(x*np.sin(c),rho*np.cos(phi)*np.cos(c)-y*np.sin(phi)*np.sin(c))
    coords = np.column_stack([111.25+np.rad2deg(lon),np.rad2deg(lat)])
    np.testing.assert_allclose(coords,[s['geo'] for s in sites],rtol=0,atol=1e-8)
    data = json.loads(Path('game/map-geography.js').read_text().split('=',1)[1].rstrip(';\n'))
    runs = np.frombuffer(base64.b64decode(data['land']),dtype=np.uint8)
    mask = np.repeat(runs>>6,(runs&63)+1).reshape(512,676)
    dry = (mask==1)|(mask==2)
    land = np.argwhere(dry)[:,::-1]*2+1
    for site in sites:
        p = np.array(site['projected'])
        q = site['center']
        if dry[tuple((p[::-1]//2).astype(int))]:
            assert np.linalg.norm(p-q)<.001
        else:
            nearest = np.min(np.sum((land-p)**2,axis=1))
            assert abs(np.sum((p-q)**2)-nearest)<1e-6,site['id']


def check():
    chart = json.loads((HERE/'chart.json').read_bytes())
    all_sites = chart['sites']
    active = [s for s in all_sites if s['active']]
    check_markers(all_sites)
    result = {'active_208':scale(active),'all':scale(all_sites)}
    baseline = json.loads((HERE.parent/'map-215/audit.json').read_bytes())
    assert baseline['sheet']['active_208_axis_pairs']==result['active_208']['legacy']['axes']
    delta = {s['id']:float(np.linalg.norm(np.subtract(s['center'],s['projected']))) for s in all_sites}
    result['shore_displacements_km'] = {k:round(v/SCALE,3) for k,v in delta.items() if v>.001}
    result['maximum_displacement_km'] = round(max(delta.values())/SCALE,3)
    files = ['game/config/route-geometry.json',*map(str,sorted(Path('game/data/campaigns').glob('[0-9]*.json')))]
    assert len(files)==30
    subprocess.run(['git','diff','--exit-code',BASE,'--',*files],check=True)
    name='game/config/route-passages.json'
    old=json.loads(subprocess.check_output(['git','show',BASE+':'+name]))
    new=json.loads(Path(name).read_bytes())
    for k in ['crossings','control']:
        assert old[k]==new[k],k
        result[k]=len(new[k])
    return result


if __name__=='__main__':
    print(json.dumps(check(),indent=2))
