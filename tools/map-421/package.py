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
from national_export import export
export(d,D/'national.gpkg')
