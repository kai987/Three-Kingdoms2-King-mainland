"""Rebuild shared sea corridors. Existing voyages retain their port stops."""
from geometry425 import *
from collections import defaultdict
import networkx as nx
from national_export import export

d=read(out.parent/'inland.json')
old={k:v for k,v in d['paths'].items() if v['kind']=='sea'}
assert len(old)==67
edges=list(old.values())
nodes={}
for v in old.values():
    for k,p in zip(v['nodes'],[v['p'][0],v['p'][-1]]):
        assert nodes.setdefault(k,p)==p
portnodes={p['node'] for p in d['ports'].values()}
new={}
zones=defaultdict(list)
def part(a,b,p,area):
    assert p[0]==nodes[a] and p[-1]==nodes[b] and not dry(p),(a,b)
    key='sea425:'+a+':'+b
    assert key not in new
    new[key]=dict(kind='sea',event=None,nodes=[a,b],p=p,coastal=True,area=area)
    zones[area].append(key)

def chart(area,a,b,guide,branches=(),radius=3.3,coast=False):
    p=arc([nodes[a],*[project(q) for q in guide],nodes[b]],radius,coast)
    line=LineString(p)
    last=0
    for node,at in [*branches,(b,None)]:
        s=line.project(Point(project(at))) if at else line.length
        assert s>last+.05,(area,node,s,last)
        q=np.round(substring(line,last,s).coords,6).tolist()
        if at:
            assert node not in portnodes and node not in ['956,135','xin-sea','1175,82']
            nodes[node]=q[-1]
        q[0],q[-1]=nodes[a],nodes[node]
        part(a,node,q,area)
        a,last=node,s

# Retain named river approaches and the existing through channels outside
# the affected coast. The old long-haul direct lines are not copied.
for i in [13,16,17,18,20,25,26,46,50,54,56,57,58,59,60,61]:
    key=list(old)[i]
    v=old[key]
    if i in (16,17,18,20,25,26,57,58,60):
        p=v['p']
        v=dict(v,p=arc([p[0],*p[2:-2],p[-1]],1.6))
    new[key]=v
    if i in [46,54]:zones['bohai'].append(key)
    if i in [13,61]:zones['zhemin'].append(key)
# The Xin mouth stays fixed, with a western join for the southbound route.
chart('bohai','993,155','xin-sea',[(118.12,38.97),(118.38,38.87),(118.61,38.88)],
      [('west',(118.35,38.88))],2.4)
chart('bohai','xin-sea','1111,131',[(119.21,39.13),(119.43,39.52),(119.84,39.83),(120.5,40.02),(121,39.99)],
      [('north',(119.53,39.6))],4,True)
chart('bohai','1057,141','north',[],radius=1.2)
# One western bay arc connects the Yellow mouth, Beihai and Donglai.
chart('bohai','west','1187,231',[(118.19,38.58),(118.17,38.11),(118.31,37.79),(118.55,37.6),
      (119.1,37.43),(119.57,37.41),(120.18,37.8),(120.86,37.99),(121.3,37.93),
      (121.67,37.74),(122.27,37.64),(122.66,37.48)],
      [('delta',(118.54,37.62)),('bei',(119.12,37.43)),('dong',(120.11,37.78)),('strait',(121.22,37.91))],4.1,True)
chart('bohai','995,187','delta',[(118.39,37.57)],radius=1.4)
chart('bohai','1048,233','bei',[(119.06,37.32)],radius=1.3)
chart('bohai','1112,208','dong',[(120.12,37.6)],radius=1.2)
chart('liao','strait','1221,159',[(121.12,38.28),(121.37,38.57),(121.93,38.87),(122.56,39.03),(123.06,39.34),(123.95,39.46)],
      [('liao',(123.06,39.34))],4)
chart('liao','1188,144','liao',[(122.99,39.51)],radius=1.6)
# From the mouth of the Yangtze around the Zhejiang headlands to Fujian.
chart('zhemin','1183,415','1071,691',[(121.94,30.82),(122.48,30.42),(122.52,30.06),
      (122.25,29.67),(122.13,29.21),(121.87,28.74),(121.8,28.32),(121.44,27.98),
      (121.18,27.61),(120.44,26.99),(120.06,26.57),(119.88,26.02),(119.9,25.51),(119.4,24.99)],
      [('bay',(122.49,30.26)),('kuai',(121.83,28.71)),('lin',(121.36,27.98)),
       ('min',(119.88,25.97)),('tai',(119.88,25.43))],3.8,True)
chart('zhemin','1147,483','bay',[(121.23,30.34),(121.76,30.28),(122.23,30.19)],radius=2.2)
chart('zhemin','1188,536','kuai',[(121.71,28.74)],radius=1.3)
chart('zhemin','1148,568','lin',[(121.15,28.03)],radius=1.2)
chart('zhemin','1105,621','min',[],radius=1.1)
chart('island','tai','1120,688',[(120.25,25.13),(120.36,24.72),(120.28,24.19)],radius=4.4)
chart('island','1120,688','1134,925',[(120.04,23.72),(120.03,23.06),(120.42,22.42),
      (121.24,21.32),(121.58,20.24),(121.62,19.17)],radius=7)
# Pearl Bay and Qiongzhou. Continue the same trunk beyond each harbour.
chart('lingnan','1071,691','565,871',[(118.43,24.3),(117.85,23.84),(117.06,23.38),(116.65,23.07),
      (116.02,22.75),(115.26,22.62),(114.68,22.36),(114.3,22.28),(113.8,22.02),
      (113.15,21.76),(112.5,21.5),(111.72,21.46),(111.15,21.31),(110.92,21.07),
      (110.77,20.52),(110.65,20.29),(110.29,20.18)],
      [('shantou',(116.94,23.17)),('shanwei',(115.48,22.56)),('pearl425',(113.76,22.06)),('gao',(111.81,21.4)),('qiong',(110.05,20.2))],4.5,True)
chart('lingnan','796,824','pearl425',[(113.61,22.21)],radius=1.8)
chart('lingnan','716,852','gao',[],radius=1.5)
chart('gulf','552,868','qiong',[],radius=1.5)
chart('gulf','565,871','452,876',[(109.52,20.37),(109.42,20.82),(109.06,21.17),
       (108.58,21.34),(107.88,21.39),(107.23,21.11)], [('hepu',(109.06,21.17))],3.9,True)
chart('gulf','532,844','hepu',[(109.24,21.29)],radius=1.2)
chart('gulf','452,876','436,996',[(106.52,20.28),(106.31,19.92),(106.1,19.31),
      (105.99,18.97),(106.26,18.42),(106.73,17.98),(106.79,17.51)],
      [('jiuzhen',(106.27,19.91))],3.6,True)
chart('gulf','400,908','jiuzhen',[],radius=1.5)
# Two other approaches used to cross the outgoing leg or double back.
for i,j,stop,fork in [(19,64,11,'donghai'),(43,44,15,'lel')]:
    a,b=edges[i]['nodes']
    c,e=edges[j]['nodes']
    p,q=edges[i]['p'],edges[j]['p']
    if i==19:
        contact=LineString(p).intersection(LineString(q)).geoms
        pt1=max(contact,key=lambda pt:pt.distance(Point(p[0])))
        p=p[:stop]+[list(pt1.coords[0])]+p[stop:]
    nodes[fork]=p[stop]
    if i==19:
        part(a,fork,soften(p[:stop+1],1.4),'sulu')
        part(fork,b,soften(p[stop:],1.1),'sulu')
        part(c,fork,arc([q[0],nodes[fork]],.8),'sulu')
    else:
        part(a,fork,soften(p[:stop+1],1.4),'liao')
        part(fork,b,soften(p[stop:],.5),'liao')
        part(fork,e,arc([nodes[fork],*q[7:]],.7),'liao')

# Smooth the free through points on either side of a chart break.
for node in ['565,871','1071,691','1111,131','1187,231','1221,159']:
    x,y=[v for v in new.values() if node in v['nodes']]
    a,b=(v['p'] if v['nodes'][i]==node else v['p'][::-1] for v,i in [(x,1),(y,0)])
    path=LineString(soften(a+b[1:],2.4))
    s=path.project(Point(nodes[node]))
    for v,p in [(x,substring(path,0,s)),(y,substring(path,s,path.length))]:
        q=np.round(p.coords,6).tolist()
        v['p']=q if v['p'][0]==q[0] or v['p'][-1]==q[-1] else q[::-1]
    nodes[node]=x['p'][x['nodes'].index(node)*-1]

graph=nx.Graph()
for k,v in new.items():
    assert not dry(v['p']),k
    graph.add_edge(*v['nodes'],key=k)
    assert [nodes[n] for n in v['nodes']]==[v['p'][0],v['p'][-1]],k
assert nx.is_tree(graph)
def route(a,b):
    path=nx.shortest_path(graph,a,b)
    parts=[]
    for x,y in zip(path,path[1:]):
        k=graph[x][y]['key']
        parts.append([k,new[k]['nodes'][0]!=x])
    return parts

from itertools import groupby
usage=defaultdict(list)
for v in d['voyages']:
    parts=[]
    for sea,group in groupby(v['parts'],lambda t:t[0] in old):
        run=list(group)
        if sea:
            k,rev=run[0]
            start=old[k]['nodes'][int(rev)]
            k,rev=run[-1]
            end=old[k]['nodes'][int(not rev)]
            run=route(start,end)
            for k,_ in run:usage[k].append(v['id'])
        parts.extend(run)
    v['parts']=parts
alias=dict(zip('1017,177 1071,157 1107,177 1141,183 1189,169 1211,471 1203,533 1155,587 1117,635 983,739 877,791 797,829 681,841 619,865 523,875'.split(),
               'west north dong strait liao bay kuai lin min shantou shanwei pearl425 gao qiong hepu'.split()))
audit=['original\tfrom\tto\tsegments']
for k,v in old.items():
    a,b=[alias.get(n,n) for n in v['nodes']]
    audit.append('\t'.join([k,a,b,' '.join(('-' if rev else '+')+s for s,rev in route(a,b))]))
(out.parent/'segments.tsv').write_text('\n'.join(audit)+'\n')
names=dict(bohai='渤海湾',liao='辽东与朝鲜半岛',sulu='东海港外',zhemin='浙闽沿岸',lingnan='岭南沿岸',gulf='北部湾',island='夷洲与吕宋')
areas={k:dict(name=names[k],keys=keys,shared=sum(len(usage[s])>1 for s in keys))for k,keys in zones.items()}
d['seaSurvey']=dict(areas=areas,previous={k:v['p'] for k,v in old.items() if new.get(k)!=v})
d['paths']={k:v for k,v in d['paths'].items() if k not in old}|new
save(out/'national.json',d)
print('sea edges',len(old),'to',len(new),'shared',sum(len(v)>1 for v in usage.values()))
export(d,out/'national.gpkg')
