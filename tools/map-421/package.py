"""Export spatial layers, scenario memberships and citations in WGS84."""
from common import *
from gazetteer import entries
import fiona,sqlite3,re
from collections import defaultdict

d={**read(B/'land.json'),**read(B/'graph.json')}
d['sources']=a['sources']
d['sources']['GZ']=dict(title='广州 · 珠水润泽番禺大地',url='https://www.gz.gov.cn/zlgz/whgz/content/post_9196337.html',
                        note='古海湾、岛屿与潮口。珠江口范围可考，补绘航槽为现代地形约束下的推定。')
d['sources']['HK']=dict(title='壶口瀑布 · 旱地行船',url='https://szzy.7lue.cn/read/273c201baac8455fcb695c00e8fb687d/Text-chapter7.xhtml',
                        note='地形阻隔与后世转运说明。不能据此把上、下游接成汉末直航。')
d['sources']['DEM']=dict(title='Mapzen Terrain Tiles · AWS',url='https://registry.opendata.aws/terrain-tiles/',
                         note='现代地形。区域坡度和起伏用于走廊筛选。')
d['notice']=a['sheets']['han']['notice']
d['catalog']=reg['roads']
for version in [315,316,317]:
    for line in Path(f'docs/verification/map-{version}/README.md').read_text().splitlines():
        if not line.startswith('| '):continue
        who=line.split('|')[1].strip()
        for town in d['towns'].values():
            if town['traditional'] not in who.split('、'):continue
            for url in re.findall(r'\]\((https?://[^)]+)\)',line):
                if url not in town['sources']:town['sources'].append(url)
for r in d['strokes']:
    if r.get('deviation',0)>5:r['flag']='新旧线偏差较大，须核查分汊和古槽。'
    if r['key'] in ['zhang','fuyang','hutuo','si','baigou','ziya','daqing']:
        r['study']={'zhang':'zhang','fuyang':'fu','hutuo':'fu','si':'si','baigou':'bai','ziya':'zhang','daqing':'fu'}[r['key']]
    if r['river']=='yellow' and r['p'][-1][0]>1092:r['study']='yellow'
for k,reference in entries():
    town=d['towns'][k]
    town['attestation']=reference
    town['sources'].append(reference['url'])
d['studies']={s['id']:s for s in a['studies']}
d['reviews']={r['id']:r for r in a['reviews']}
d['history']=a['history']
for k in ['hanzhong','xicheng']:
    town=d['towns'][k]
    town['sources']=list(dict.fromkeys(town['sources']+[d['sources'][j]['url'] for j in d['studies'][k]['refs']]))
d['unpaired']=[p['key'] for p in a['extras'] if p['key'] not in d['ports']]
d['unassigned']=[k for k in a['lanes'] if k not in d['paths']]
for k,p in d['ports'].items():
    p['tile']=region(p['position'])
    p['label']=d['studies'][p['study']]['name'] if p['study'] else d['towns'][p['id']]['name']+('海港' if 'sea' in p['modes'] or 'explore' in p['modes'] else '渠港' if p.get('dates') else '内河港')
    p['node']=d['aliases'][k.split('@')[1]]
    if p['id']=='nanhai':p['refs']=['GZ']
    if p['id'] in ('jincheng','shuofang'):p['refs']=['HK']
for k,v in d['paths'].items():
    v['nodes']=[d['aliases'][x] for x in k.split(':')]
for k,c in d['canals'].items():
    for p in c['stops']:
        if k.endswith('_xin'):d['ports'][p]['dates']=[k]
    c['refs']={'cao':['三國志/卷01'],'survey':[],'wu':['三國志/卷47'],'food':['晉書/卷026'],'deng':['三國志/卷28','晉書/卷001']}[c['source']]
    c['refs']=['https://zh.wikisource.org/zh-hant/'+x for x in c['refs']]
    if c['source'] in ('survey','cao','food'):c['refs'].append('https://szzy.7lue.cn/read/fcdc7f28e76bc7877e1d17f9ba4c4f7b/02613234e08a8c970ba975f208dddc36.md')
for k in (a['xinhe']['west'],a['xinhe']['east']):
    if isinstance(k,str) and k in d['paths']:d['paths'][k]['dates']=['historical_canal_xin']
for k in a['xinhe']['route'][::2]:d['paths'][k]['dates']=['historical_canal_xin']
save(D/'national.json',d)
db=D/'national.gpkg'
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
    feature('ports',k,'Point',v['position'],town=v['id'],node=v['node'],name=v['label'],tile=v['tile'],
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
    feature('ferries',k,'LineString',v['ends'],name=v['name'])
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
with fiona.Env(OGR_CURRENT_DATE='2000-01-01T00:00:00.000Z'):
    for layer,features in rows.items():
        fields={k:type(v).__name__ for k,v in features[0]['properties'].items()}
        with fiona.open(db,'w',driver='GPKG',layer=layer,crs='EPSG:4326',schema={'geometry':features[0]['geometry']['type'],'properties':fields}) as target:
            target.writerecords(features)
with sqlite3.connect(db) as con:
    for table in ['catalog','sources','studies','reviews','canals','voyages','epochs','tiles','towns']:
        data=d[table]
        con.execute(f'CREATE TABLE {table} (id TEXT PRIMARY KEY, record TEXT NOT NULL)')
        items=data.items() if type(data)==dict else ((v.get('id',v.get('date')),v) for v in data)
        con.executemany(f'INSERT INTO {table} VALUES(?,?)',[(key,json.dumps(v,ensure_ascii=False)) for key,v in items])
        con.execute("INSERT INTO gpkg_contents(table_name,data_type,identifier) VALUES(?,'attributes',?)",(table,table))
    con.execute("UPDATE gpkg_contents SET last_change='2000-01-01T00:00:00.000Z'")
print('GPKG',[(k,len(v)) for k,v in rows.items()])
