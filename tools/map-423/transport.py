"""Hand-chosen valley corridors, least-cost approaches, water-side and land-side endpoints."""
from geography import *
from shapely.ops import substring

sources={
    'BX':('汉台区 · 褒斜栈道','https://www.htq.gov.cn/hzshtqzf/zjht/lswh/202104/ad1c853e723f40e68b72aa961214665e.shtml','褒谷、马道、江口、五里坡、桃川至眉县斜谷。'),
    'TL':('洋县傥骆古道 · 经地与支路','https://www.sohu.com/a/391012062_214535','洋县、华阳和周至西骆谷之间存在多种走法。'),
    'ZW':('小探子午道 · 汉魏旧路与后世分支','https://hsb.hspress.net/system/2025/0315/229420.shtml','石泉、池河方向取汉魏旧路说。'),
    'SQ':('石泉县 · 子午道','https://www.shiquan.gov.cn/Content-1624542.html','石泉段地望参照。'),
    'HN':('国家林草局 · 沈阳浑河','https://www.forestry.gov.cn/c/www/ztq/26305.jhtml','抚顺、沈阳、辽中至太子河会水方向。'),
    'XT':('辽宁文旅 · 上伯官城址','https://whly.ln.gov.cn/whly/wlzt/zcgjwhgy/jsdt/2026081311362850516/index.shtml','沈抚之间的汉代郡治比定，不作为码头遗址证明。'),
    'HR':('HydroRIVERS 亚洲 1.0','https://www.hydrosheds.org/products/hydrorivers','按现代谷地校核。'),
    'NE':('Natural Earth · 海陆','https://www.naturalearthdata.com/downloads/10m-physical-vectors/','现代岸线参照。')
}
X='xuantu@1205,23'
L='luzon@1134,925'
XP='1205,23:1175,82'
LP='1120,688:1134,925'
def ports(d,river):
    d['sources'].update({k:dict(title=n,url=u,note=t)for k,(n,u,t) in sources.items()})
    for k,edge in [(X,XP),(L,LP)]:
        port=d['ports'][k]
        row=next(r for r in d['roads'] if r['dst']==k)
        city=row['p'][0]
        lane=d['paths'][edge]
        orig=lane['p']
        lane['old']=orig
        if k==X:
            l=LineString(river)
            # A short quay on the bank beside the seat. Leave the Liao channel intact.
            cut=l.project(Point(project(123.646,41.792)))
            p=np.round(substring(l,cut,l.length).coords,6).tolist()
            dock=p[0]
            port.update(refs=['XT','HN','HR'],reason='旧登记节点位于辽河上游，与沈抚之间的城址相距约 116 公里。本次取城南浑河近岸，循谷地接入原辽东航段。')
        else:
            # Keep the northern shore west of the river mouth and on the same landmass.
            dock=pt(ij(project(121.575,18.402)))
            p=orig[:-1]
            while xy(p[-1])[1]<18.57:p.pop()
            p+=route([p[-1],dock],'sea')[1:]
            port.update(refs=['NE','DEM'],reason='旧标记位于近海。改取北岸河口西侧的陆地，城港路沿同一岸抵达码头，泊位留在水中。')
        assert cells(wet,sample(p)).all(),(k,'dry lane')
        lane['p']=p
        lo,box=window(ij([dock]),16)
        land=wet[box]==0
        banks=np.argwhere(land & nd.maximum_filter(~land,3))+lo
        choices=[]
        for cell in banks:
            q=pt(cell)
            if k==L and q!=[1288.9375,948.1875]:continue
            score=km([q,dock])+.45*km([city,q])+.01*float(cells(grade,q))
            choices.append((score,q))
        for _,q in sorted(choices):
            try:road=route([city,q],'dry')
            except ValueError:continue
            if not cells(wet,sample(road)).any():break
        else:raise ValueError(k)
        port.update(bank=q,position=dock,evidence='选址推定',location='低',caveat='陆侧图标和水侧靠船点分开。并无 208 年港址实测依据。')
        row.update(p=road,pier=[q,dock],method='4.23',cross=[])
        profile(row)
        a['ports'][k].update(position=q,points=road+[dock],dock=dock)
        a['lanes'][edge]=p
        print(port['label'],'old km',round(km([city,port['old']]),1),'road km',row['km'],'bank',xy(q),'pier',xy(dock))
    d['hun']=dict(name='浑河 · 玄菟至三岔河方向',p=river,refs=['HN','HR'],key='浑河',reason='上游经过沈抚之间，平原段循现代谷轴向西南试接。',evidence='中',location='低')
    # Four land roads intersect the newly charted river. Keep 4.21 crossing IDs stable.
    for r in d['roads']:
        if r['id'] not in ('liaodong:xuantu:land','xuantu:guonei:land','liaodong:liaoxi:land','changli:liaodong:land'):continue
        t=dict(p=r['p'],id=r['id'])
        crossings(t)
        for c in t['cross']:
            if all(LineString(c['p']).distance(LineString(x['p']))>.15 for x in r['cross']):r['cross'].append(c)

# Search near the named controls within about 2 km for low, dry valley cells.
def valley(name,controls):
    points=[]
    for n,x,y in controls:
        rc=ij(project(x,y))
        lo,box=window(np.asarray([rc]),5)
        distance=np.linalg.norm(np.indices(wet[box].shape).transpose(1,2,0)-5,axis=2)
        cost=distance*24+.45*grade[box]+height[box]*.28+wet[box]*1e5
        q=pt(lo+np.unravel_index(cost.argmin(),cost.shape))
        points.append([n,q])
    return points

def valleys(d):
    roads=d['roads']
    idx=next(i for i,r in enumerate(roads) if r['id']=='hanzhong:jingzhao:land')
    assert all(idx in e['roads'] for e in d['epochs'])
    mid=roads[idx]
    start,end=mid['p'][0],mid['p'][-1]
    west=valley('褒斜',[
        ('褒谷口',106.98,33.18),('马道',106.93,33.40),('江口',107.04,33.66),
        ('红崖河',107.11,33.83),('太白',107.32,34.06),('五里坡方向',107.39,34.06),
        ('桃川',107.53,34.06),('鹦鸽',107.63,34.01),('斜峪关',107.76,34.15)])
    east=valley('子午',[
        ('洋县',107.54,33.22),('黄金峡方向',107.83,33.16),('石泉',108.25,33.05),
        ('池河',108.42,33.03),('两河',108.41,33.26),('分水岭方向',108.42,33.55),
        ('江口',108.58,33.68),('沣峪方向',108.77,33.85),('子午峪',108.91,34.01)])
    # Keep the existing middle road, recording the nearest reaches, not invented sites.
    middle=LineString(mid['p'])
    mid.update(valley='傥骆道',refs=['TL','DEM'],evidence='中',location='推定',
        reason='原路线经洋县北上，近傥水、骆谷方向。保留原线作为中路，局部翻岭取道待考。',
        controls=[[n,list(middle.interpolate(middle.project(Point(project(x,y)))).coords[0])] for n,x,y in
                  [('洋县方向',107.54,33.22),('华阳方向',107.54,33.6),('骆谷方向',108.1,34.08)]])
    d['valleys']=[idx]
    for name,key,controls,refs,reason in [
        ('褒斜道','baoxie',west,['BX','DEM'],'西路经褒谷、马道、江口，越太白山地循斜水出眉县，再沿渭河南岸至长安。'),
        ('子午道','ziwu',east,['ZW','SQ','DEM'],'东路沿汉水至石泉，经池河谷地北上，翻越秦岭后由子午峪出山。南段分支有争议。')]:
        p=route([start]+[q for _,q in controls]+[end],'valley')
        r=dict(id='hanzhong:jingzhao:'+key,src=mid['src'],dst=mid['dst'],method='4.23',p=p,
               valley=name,controls=controls,refs=refs,reason=reason,evidence='中',location='推定',
               caveat='地名约束走廊，坡度及河谷取现代地形，栈道遗址和当年通行状况待考。')
        profile(r)
        crossings(r)
        for e in d['epochs']:e['roads'].append(len(roads))
        d['valleys'].append(len(roads))
        roads.append(r)
        print(name,r['km'],r['peak'],len(r['cross']),'simple',LineString(p).is_simple)

def reroute_huai(d):
    # Two roads reused four now submerged islets. Move the common section
    # inland, solving it once, and use exactly the reverse trace southbound.
    pair=[next(r for r in d['roads'] if r['id']==k)for k in ['guangling:xiapi:land','xiapi:danyang:land']]
    south,north=project(119.57,33.81),project(119.26,34.16)
    def nearest(p,q):return int(np.linalg.norm(np.subtract(p,q),axis=1).argmin())
    first=pair[0]['p']
    part=route([first[nearest(first,south)],first[nearest(first,north)]],'valley')
    # Round the turn onto the shared approach on land, before the river.
    vertex=np.array(part[0])
    a=vertex+[0,1.32]
    b=np.array(part[1])
    arc=[((1-t)**2*a+2*t*(1-t)*vertex+t*t*b).round(6).tolist() for t in np.linspace(0,1,10)]
    assert not cells(wet,sample(arc)).any()
    part=arc+part[2:]
    for i,r in enumerate(pair):
        p=r['p'][::-1] if i else r['p']
        new=p[:nearest(p,south)]+part+p[nearest(p,north)+1:]
        r['p']=new[::-1] if i else new
        profile(r)
        crossings(r)
        mouth=[c for c in r['cross'] if c['p'][0][0]>1220 and 470<c['p'][0][1]<490]
        print('Huai shared crossing',r['id'],[(v['kind'],xy(v['p']))for v in mouth])
        assert len(mouth)==1
        mouth[0]['kind']='津渡候选'
        mouth[0]['huai']=True
