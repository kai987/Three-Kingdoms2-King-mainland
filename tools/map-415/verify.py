"""Check GIS exports against 4.14, independent of candidate path generation."""
import gzip,json,sqlite3
from pathlib import Path
import numpy as np
import fiona
from shapely import LineString, get_coordinates, line_interpolate_point, distance, union_all
from shapely.geometry import shape

out=Path('build/m415/public')
base=Path('build/m414/public')
db=out/'survey-208.gpkg'
def read(p):return json.loads(p.read_text())
def unpack(p):return gzip.decompress(p.read_bytes())
def sample(line):
    return line_interpolate_point(line,np.arange(.0005,line.length-.00005,.002))
def eq(ll):return (np.array(ll)-[72,50])*[26,-30]
def same(a,b):np.testing.assert_allclose(a,b,rtol=0,atol=.00001)

features=[]
for key,n,m in [('han',4,0),('d22',15,3)]:
    d=read(out/(key+'.json'))
    old=read(base/(key+'.json'))
    raw=unpack(out/(key+'.bin'))
    assert raw.startswith(unpack(base/(key+'.bin')))
    wet=np.frombuffer(raw[-d['height']*1248:],'u1').reshape(-1,1248)
    ocean=np.zeros_like(wet)
    if key=='d22':ocean[240:]=np.fromfile('build/m412/sea.raw','u1').reshape(-1,1248)
    def cells(points):
        x,y=np.floor((get_coordinates(points)-d['origin'])*8).astype(int).T
        assert min(x.min(),y.min())>=0 and max(x)<1248 and max(y)<len(wet)
        return y,x
    ports={p['id']:p for p in old['ports']}
    assert len(d['sites'])==n+m
    assert {p['registry'] for p in d['sites'] if 'registry' in p}==ports.keys()
    assert d['roads']==[r['points'] for r in old['routes']]
    fs=read(out/(key+'.geojson'))['features']
    features+=fs
    lookup={(f['properties']['id'],f['properties']['kind'],f['properties']['phase']):f for f in fs}
    total=before=after=changed=bridges=0
    shifted=[]
    for r in d['sites']:
        i=r['id']
        assert r['refs'] and all(d['sources'][c]['url'].startswith('https://') for c in r['refs'])
        def check(kind,phase,expected):
            same(eq(lookup[i,kind,phase]['geometry']['coordinates']),expected)
        if r['kind']=='ferry':
            assert r['ends']==old['holds'][i]
            for phase in ['old','new']:check('ferry',phase,r['ends'])
            check('ferry_centre','study',r['anchor'])
            assert LineString(r['ends']).distance(shape({'type':'Point','coordinates':r['anchor']}))<.1
            continue
        source=ports[r['registry']]
        assert r['old']['road']+r['old']['pier'][1:]==source['points']
        for phase in ['old','new']:
            route=r[phase]
            assert route['road'][-1]==route['pier'][0]
            check('approach',phase,route['road'])
            check('city',phase,route['road'][0])
            check('pier',phase,route['pier'])
            check('port',phase,route['pier'][-1])
            check('landing',phase,route['pier'][0])
        route=r['new']
        before+=r['old']['km']
        after+=route['km']
        changed+=route['road']!=r['old']['road']
        assert len(route['profile'])==120 and route['km']>0
        if route['pier'][-1]!=source['points'][-1]:
            shifted.append(i)
            x,y=route['road'][0]
            c=np.array(r['channel'])
            assert y<np.interp(x,c[:,0],c[:,1]) and y<route['road'][-1][1]
            check('han_course','proposal',c)
            assert wet[cells(sample(LineString(c)))].all()
        else:same(route['road'][0],source['points'][0])
        trace=LineString(route['road'])
        assert trace.is_simple,i
        pts=sample(trace)
        total+=len(pts)
        ij=cells(pts)
        assert not ocean[ij].any(),i
        assert wet[cells(sample(LineString(route['pier'])))].all(),i
        hit=wet[ij]>0
        spans=[LineString(span) for span in route['bridges']]
        assert len(spans)==len(source['crossings'])
        for line,c in zip(spans,source['crossings']):
            assert line.hausdorff_distance(LineString(c['points']))<.00001
            assert wet[cells(sample(line))].all()
            bridges+=1
        if hit.any():assert spans and np.all(distance(pts[hit],union_all(spans))<.0001),i
        if i=='qinghe-west':
            gap=lookup[i,'unverified_link','uncertain_208']
            assert gap['properties']['navigable_208']=='unknown'
            assert r['water'][0][-1]==r['gap'][0] and r['water'][1][0]==r['gap'][-1]
            assert '213' in r['reason'] and '204' in r['reason']
    assert shifted==(['hanzhong','xicheng'] if key=='han' else [])
    print(key,'ports',n,'ferries',m,'shifted',shifted,'changed roads',changed,'km',round(before,1),round(after,1),
          'samples',total,'old bridges',bridges,'unmatched 0 sea 0 unmarked crossings 0')
with sqlite3.connect(db) as c:
    assert c.execute('PRAGMA integrity_check').fetchone()==('ok',)
    assert not list(c.execute('PRAGMA foreign_key_check'))
    assert c.execute('select count(distinct study) from citations').fetchone()==(22,)
    print('GIS records',*[c.execute('select count(*) from '+table).fetchone()[0] for table in ['studies','sources','citations','sites','lines']])
for layer,t in [('sites','Point'),('lines','LineString')]:
    expected=[f for f in features if f['geometry']['type']==t]
    with fiona.open(db,layer=layer) as reader:
        assert len(reader)==len(expected) and reader.crs.to_epsg()==4326
        for record,feature in zip(reader,expected):
            assert shape(record.geometry).equals_exact(shape(feature['geometry']),1e-8)
            assert all(record.properties[k]==v for k,v in feature['properties'].items())
