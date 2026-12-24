from common import *
import fiona,sqlite3
from collections import defaultdict

def export(d,db):
    db.unlink(missing_ok=True)
    rows=defaultdict(list)
    def feature(layer,key,kind,p,**props):
        rows[layer].append(dict(geometry=dict(type=kind,coordinates=xy(p)),properties=dict(key=str(key),**props)))
    for e in d['epochs']:
        for k,c in e['active'].items():
            h=d['towns'][k]
            feature('seats',k,'Point',c['xy'],epoch=e['date'],name=c['label'],seat=c['seat'],tile=c['tile'],height=c['height'],
                    ref_lon=c['ref'][0],ref_lat=c['ref'][1],original=json.dumps(h['base']),note=h['note'],caution=h.get('attestation',{}).get('note',''),refs=' '.join(h['sources']))
    for k,v in d['ports'].items():
        feature('ports',k,'Point',v.get('bank',v['position']),town=v['id'],node=v['node'],name=v['label'],tile=v['tile'],
                works=' '.join(v.get('dates',[])),study=v['study'] or '',original=json.dumps(xy(v['old'])))
    for i,v in enumerate(d['roads']):
        name=v['id']
        feature('roads',i,'LineString',v['p'],route=name,src=v['src'],dst=v['dst'],km=v['km'],grade=v['mean'],method=v['method'])
        if 'pier'in v:feature('piers',i,'LineString',v['pier'],port=v['dst'])
        if 'pass'in v:feature('passes',i,'Point',v['pass'],route=name)
        for j,c in enumerate(v['cross']):
            feature('crossings',str(i)+'-'+str(j),'Point',np.mean(c['p'],axis=0),road=i,status=c['kind'],event=c.get('event',''),
                    study=c.get('review',''),banks=json.dumps(xy(c['p'])))
    for k,v in d['studies'].items():
        if 'ends' not in v:continue
        feature('ferries',k,'LineString',v.get('track424',v['ends']),name=v['name'])
        for t in v['links']:feature('approaches',t['id'],'LineString',t['points'],target=t['target'])
    for k,v in d['paths'].items():
        feature('lanes',k,'LineString',v['p'],src=v['nodes'][0],dst=v['nodes'][1],mode=v['kind'],event=v['event'] or ' '.join(v.get('dates',[])))
    for i,v in enumerate(d['joins']):
        feature('transfers',i,'Point',v['p'][0],event=v['event'],edge=v['edge'],host=v['host'],proposal=int(v['proposed']))
        if v['proposed']:feature('proposals',i,'LineString',v['p'],event=v['event'],host=v['host'])
    for r in d['strokes']:
        key=r['key']
        feature('hydro_reference',r['index'],'LineString',r['p'],river=key,dry=r['dry'])
        lines=r.get('segments',[d['paths'][r['replacement']]['p'] if 'replacement' in r else r.get('aligned',r['p'])])
        for p in lines:feature('hydro_survey',r['index'],'LineString',p,river=key,flag=r.get('flag',''),method='constrained' if 'aligned'in r else 'reach' if 'replacement'in r else 'reference')
    feature('hydro_survey','estuary','LineString',d['mouth'],river='pearl:mouth',flag='GZ',method='GZ')
    for k,c in d.get('channels',{}).items():
        for i,t in enumerate(c['parts']):
            feature('navigable',k+'-'+str(i+1),'LineString',t['p'],river=c['name'],base=t['base'],width=t['width'],
                    scale=c.get('multiplier',3),lanes=json.dumps(c['lanes']),refs=' '.join(c['refs']))
    if 'fords' in d:
        feature('hydro_survey','hun','LineString',d['hun']['p'],river='浑河',flag='HN HR',method='valley')
        for k,f in d['fords'].items():
            feature('ferries',k,'LineString',f['track'],name=f['name'])
            for i,p in enumerate(f['ends']):
                feature('landings',k+'-'+str(i),'Point',p,ford=k,side=i,roads=json.dumps(f['members']))
        for i in d['valleys']:
            r=d['roads'][i]
            feature('valleys',i,'LineString',r['p'],name=r['valley'],refs=' '.join(r['refs']),controls=json.dumps([(n,xy(q)) for n,q in r['controls']],ensure_ascii=False))
    with fiona.Env(OGR_CURRENT_DATE='2000-01-01T00:00:00.000Z'):
        for layer,features in rows.items():
            fields={k:type(v).__name__ for k,v in features[0]['properties'].items()}
            with fiona.open(db,'w',driver='GPKG',layer=layer,crs='EPSG:4326',schema={'geometry':features[0]['geometry']['type'],'properties':fields}) as target:
                target.writerecords(features)
    with sqlite3.connect(db) as con:
        for table in ['catalog','sources','studies','reviews','canals','voyages','epochs','tiles','towns']+(['fords'] if 'fords' in d else []):
            data=d[table]
            con.execute(f'CREATE TABLE {table} (id TEXT PRIMARY KEY, record TEXT NOT NULL)')
            items=data.items() if type(data)==dict else ((v.get('id',v.get('date')),v) for v in data)
            con.executemany(f'INSERT INTO {table} VALUES(?,?)',[(key,json.dumps(v,ensure_ascii=False)) for key,v in items])
            con.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier) VALUES(?,'attributes',?)",(table,table))
        con.execute("UPDATE gpkg_contents SET last_change='2000-01-01T00:00:00.000Z'")
    print('GPKG',[(k,len(v)) for k,v in rows.items()])
