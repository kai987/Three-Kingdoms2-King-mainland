"""Build an interpretive 208 CE layer. Never alter 4.21 registration or navigation."""
import hashlib, json, math, os
from pathlib import Path
import fiona
import numpy as np
from shapely import box, Polygon, LineString, Point, get_parts, union_all
from shapely.geometry import mapping, shape
from shapely.ops import substring
from catalog import groups, extra
from regions import lakes, bays
from widths import measure
from valleys import constrain

base=Path('build/m421')
out=Path('build/m422/public')
out.mkdir(exist_ok=True,parents=True)
d=json.loads((base/'public/national.json').read_text())
for k,h in json.loads(Path('game/map-source/geographic-vectors.json').read_text()).items():
 assert hashlib.sha256((base/(k+'.zip')).read_bytes()).hexdigest()==h
sources={**d['sources'],**{k:dict(zip(('title','date','url','note'),v)) for k,v in extra.items()}}
ledger={}
for row in groups.strip().splitlines():
 basin,ids,refs,score,note=row.split('|')
 for token in ids.split():
  a,*b=map(int,token.split('-'))
  for i in range(a,(b or [a])[0]+1):
   assert i not in ledger
   ledger[i]=dict(basin=basin,refs=refs.split(),evidence=score,note=note,targets=[])
assert set(ledger)==set(range(220)),set(range(220))-ledger.keys()
ledger=dict(sorted(ledger.items()))  # JS looks up 4.21 strokes by their original integer ID
def ll(p):
 return [(round(72+x/26,6),round(50-y/30,6)) for x,y in p]
def clean(p):
 return [(round(x,6),round(y,6)) for x,y in p]
def parse(p):
 return [tuple(map(float,k.split(','))) for k in p.split()] if isinstance(p,str) else p
def trim(p,at):
 l=LineString(p)
 return list(substring(l,0,l.project(Point(at))).coords)
def tail(p,at):
 return trim(p[::-1],at)[::-1]
raw=[ll(r['p']) for r in d['strokes']]
for i,r in enumerate(d['strokes']):
 assert r['index']==i
 ledger[i]['key']=r['key']
 ledger[i]['old']=ll(r.get('aligned') or (d['paths'][r['replacement']]['p'] if r.get('replacement') else r['p']))
with fiona.open('zip://build/m421/rivers_lake_centerlines.zip') as f:
 def ne(i):
  return f[i].geometry.coordinates
 upper=ne(696)[0]+ne(695)[1]+ne(696)[2][::-1]+ne(695)[0]+ne(696)[1]
 additions={i:ne(i) for i in (289,406,538,582,672,675,682,683,684,685,732,735,756)}
features={}
def add(key,name,p,old=(),size=2,kind='river',refs='',note='',score='',loc='',anchors='',method='拟线'):
 p=clean(parse(p))
 a=ledger[old[0]] if old else {}
 refs=refs.split() or a['refs']
 score=score or a['evidence']
 if size==0: loc='低'
 assert key not in features and all(k in sources for k in refs)
 features[key]=dict(id=key,name=name,kind=kind,refs=refs,note=note or a['note'],evidence=score,
   location=loc or ('中' if score!='低' else '低'),rank=size,old=list(old),p=p,method=method,
   anchors=[(n,*map(float,[x,y])) for n,x,y in (v.split(',') for v in anchors.split())])
 for i in old:ledger[i]['targets'].append(key)
def seq(a,b):
 return list(range(a,b+1))
def chain(ids):
 return [p for i in ids for p in raw[i]]
# Boundary basins are marked as proxies and never backdated as surveyed courses.
extent=box(84,10,132,50)
with fiona.open('zip://build/m421/rivers_lake_centerlines.zip') as lines:
 def part(i,n=0):
  return list(get_parts(shape(lines[i].geometry).intersection(extent))[n].coords)
 for k,n,p,rank,ref,note in [
  ('song','松花江',part(129)[::-1]+part(128)[:-1]+part(129,1)[::-1]+part(613)[::-1]+part(613,1),4,'W30','东北地域方位可参，以下游出图处截断。'),
  ('nen','嫩江',part(301)+part(320),3,'W30','北界来水，向南汇入松花江。'),
  ('amur','黑龙江',part(704),4,'W30','图幅东北界内的一段，汇松花江处在界外。'),
  ('tumen','图们江',part(90),2,'W30','仅示长白山地区东向排水，不比定古名。'),
  ('westliao','西辽河',part(610)[::-1],3,'S14','草原平原河槽迁徙频繁，接辽水上段。'),
  ('yarlung','雅鲁藏布江',part(737)+part(742)[::-1]+part(743),4,'','青藏高原东南谷地，展示大拐弯及南流。'),
  ('tarim','塔里木河',part(604)[::-1],2,'XY','图幅西缘东流，汉代尾闾方向待考，不强接今孔雀河。'),
  ('peacock','孔雀河',part(603),2,'XY','下游向楼兰低地，末端位置存疑。')]:
  add(k,n,p,size=rank,refs=('NE '+ref).strip(),score='低',note=note+' 仅示现代参照，208 年河线未定。',method='现代参照')
with fiona.open('zip://build/m421/lakes.zip') as water:
 for i,n in [(492,'兴凯湖'),(506,'纳木错'),(524,'博斯腾湖'),(533,'色林错'),(545,'鄂陵湖'),(554,'扎陵湖'),(567,'贝尔湖')]:
  outline=shape(water[i].geometry).simplify(.009).exterior.coords
  add('lake'+str(i),n,outline,[],0,'lake','NE','高原或边地湖盆定位参照。未得到可约束建安水位的岸滩断代资料，保留现代轮廓，不计入古湖复原。','低',method='现代参照')
# The same exact node terminates each tributary. Shared reaches are single geometries.
add('zhang','漳水 · 交漳口至昌亭',
 '113.96,36.36 114.07,36.36 114.19,36.33 114.27,36.34 114.40,36.31 114.49,36.33 114.57,36.39 114.62,36.50 114.76,36.61 114.83,36.72 114.96,36.76 115.03,36.84 115.04,36.95 115.12,37.06 115.11,37.20 115.22,37.33 115.39,37.42 115.52,37.54 115.55,37.67 115.67,37.80 115.74,37.91 115.91,37.98 116.10,38.00 116.24,38.11',
 [148],3,refs='S10 W1 K HB',score='高',note='《浊漳水》按邺、列人、曲周、钜鹿、信都、下博次序复核。邺北至曲周较稳，信都以下经、注对阜城次序已有分歧。暂向东北会滹沱，昌亭为候选区。建安十八年引漳入白沟晚于本图。',
 anchors='交漳口,113.96,36.36 邺北,114.40,36.31 列人方向,114.83,36.72 曲周东,115.03,36.84 钜鹿方向,115.12,37.06 信都西,115.52,37.54 下博西,115.74,37.91 昌亭疑区,116.24,38.11')
add('qing','清漳水 · 涉县上源','113.28,37.55 113.42,37.45 113.52,37.26 113.48,37.13 113.57,37.01 113.66,36.97 113.64,36.86 113.78,36.70 113.72,36.60 113.82,36.54 113.87,36.44 113.96,36.36',[148],refs='S10 NE',score='中',note='清漳自涉县东南来会浊漳。上源诸溪仅示东侧一支，旧线混合了两源。')
add('zhuo','浊漳水 · 长子上源','112.70,36.08 112.86,36.12 113.02,36.23 113.04,36.34 113.12,36.48 113.20,36.48 113.28,36.41 113.42,36.39 113.48,36.32 113.59,36.35 113.68,36.29 113.80,36.34 113.96,36.36',[148],refs='S10 NE',score='中',note='长子、屯留、潞地对应浊漳南源一路，东经峡谷出山。峡口及古津位置不精确。')
add('hutuo','滹沱河 · 繁峙至昌亭',
 '113.65,39.28 113.50,39.26 113.28,39.21 113.09,39.12 112.95,39.07 112.75,38.89 112.77,38.76 112.92,38.63 112.97,38.49 113.07,38.43 113.18,38.45 113.29,38.36 113.44,38.38 113.56,38.31 113.66,38.35 113.76,38.31 113.84,38.37 114.01,38.33 114.11,38.25 114.29,38.22 114.42,38.14 114.57,38.13 114.72,38.08 114.86,38.10 115.03,38.15 115.18,38.17 115.33,38.23 115.51,38.20 115.66,38.17 115.78,38.19 115.89,38.16 116.04,38.13 116.24,38.11',
 [146,72],3,refs='MD AN S10 S11 W1 GC HB',score='中',note='滹沱专篇已佚。繁峙、忻定及太行出口由地形约束，平原取真定、藁城、饶阳南至昌亭会漳假说。旧线在平原大幅折返。分流及会口仅低可信，不能把后世白马渠当作主流。',anchors='繁峙方向,113.28,39.21 忻定盆地,112.97,38.49 太行出口,114.11,38.25 真定,114.57,38.13 藁城,114.86,38.10 深泽,115.18,38.17 饶阳南,115.78,38.19 昌亭疑区,116.24,38.11')
add('shared','衡漳 · 清河合口方向','116.24,38.11 116.35,38.12 116.43,38.19 116.59,38.19 116.69,38.25 116.76,38.37 116.83,38.48 116.96,38.53 117.06,38.63 117.22,38.69 117.43,38.84',[148,145,105,103],3,refs='S9 S10 ZH W1',score='中',loc='低',note='昌亭以下暂合绘。经北皮亭、浮阳西、章武方向趋海。故渎、分汊与平舒以下口门均低可信，勿读作天津单一出口。',anchors='合清候选,116.59,38.19 浮阳西,116.76,38.37 参户方向,116.83,38.48 湾西,117.43,38.84')
add('alt','滹沱别渎 · 北线异说','115.78,38.19 115.90,38.32 116.07,38.36 116.21,38.51 116.39,38.56 116.55,38.69 116.67,38.84',[146],1,'variant','S9 S11 CA','滱、易与滹沱互见。文安方向仅展示另一种分流可能，年代未决，不作为第二条确定干流。','低')
add('pinglu','平虏渠 · 206','116.83,38.48 116.80,38.56 116.78,38.69 116.67,38.84',[136,84],1,'canal','W1 S10 S11 CA','《武帝纪》记呼沲入泒水。参户亭附近平虏城仅是地名线索，北接文安洼地方向为试绘，不能排除其他渠首。','高','低')
add('baigou','白沟 · 204','114.52,35.69 114.61,35.77 114.66,35.88 114.83,35.97 114.91,36.14 115.04,36.29 115.16,36.43 115.26,36.55',[135,66],1,'canal',loc='低')
add('qinghe','清河 · 馆陶以北','115.26,36.55 115.39,36.71 115.54,36.88 115.67,37.15 115.89,37.35 116.12,37.44 116.19,37.62 116.36,37.79 116.53,38.02 116.59,38.19',[104,102],2,loc='低')
add('fu','滏水 · 大陆泽方向',trim(raw[147],(114.89,37.40)),[147],1,refs='S10 K HB',score='低',note='滏水入平原后暂止于低地。现代滏阳河至子牙河的全线不直接采用。')
add('yellowUp','黄河 · 河源至潼关',upper[:-1]+raw[43][:1],size=4,refs='S2 S3 S4 NE',score='中',note='补入源区、河套与晋陕峡谷。河套主汊多变，暂按现代谷线，源区湖间连线仅为连续示意。',method='现代谷轴')
add('yellow','黄河 · 潼关至千乘',chain([43,44,32,33])+[(113.36,34.93)]+[q for i in [34,35,36,37,38,6] for q in ledger[i]['old']]+[(118.31,37.48)],[43,44,*seq(32,38),6,98],5,anchors='潼关,110.25,34.61 东郡方向,115.27,35.79 古口候选,118.31,37.48')
add('jiang','长江 · 蜀至吴',chain([4,5])+tail(raw[26],raw[5][-1])+[(120.67,31.93)],[4,5,*seq(9,26),70,138],5)
add('han','汉水 · 汉中至汉阳',trim(raw[7],(114.01,30.56))+[(114.08,30.54),(114.15,30.51),(114.22,30.50)],[7,*seq(27,31)],4)
add('huai','淮水 · 淮阴独流入海',trim(raw[8],(116.48,32.5))+chain([41,42,77])+[(119.11,33.63),(119.27,33.74),(119.34,33.92),(119.55,34.10)],[8,40,41,42,75,77],4)
add('xi','西江 · 苍梧至番禺','111.31,23.49 111.49,23.45 111.75,23.56 111.96,23.47 112.11,23.23 112.25,23.12 112.45,23.05 112.64,23.13 112.80,23.15 112.85,23.02 113.01,22.76',[39],4,refs='S37 GZ NE',score='中',note='沿苍梧、封开、肇庆谷地东下入番禺西湾。取消旧线绕向南部山地的弯折，分流口待核。')
add('gan','赣水 · 豫章以北续入江',chain([201,61,62,63])+[(116.13,29.13),(116.05,29.26),(116.13,29.51),(116.19,29.73)],[201,61,62,63],3)
add('ji','济水 · 巨野至渤海','116.05,35.53 116.23,35.78 116.32,35.92 116.47,36.13 116.62,36.28 116.77,36.55 116.99,36.7 117.24,36.79 117.37,36.87 117.65,36.93 117.96,37.02 118.23,37.04 118.45,37.10 118.81,37.14',size=3,refs='S7 S8 ZH',score='中',loc='低',note='巨野东北出，循济南北侧、齐地北缘入海。上游伏流争议不作连线，勿与今黄河混读。')
add('luan','濡水 · 滦河',additions[289],size=3,refs='S14 L NE',score='中',note='补燕山东侧出海干流，今三角洲口门只作方向。',method='现代谷轴')
add('min','闽江',additions[406]+tail(raw[83],additions[406][-1]),[83],3)
add('red','红河',trim(additions[582],(106.25,20.5)),[130],3,loc='低')
for key,name,ids,rank,note in [
 ('nu','怒江',[675,682],3,'峡谷骨架，未核实古水名，图外下游不延伸。'),
 ('lan','澜沧江',[732,735],4,'上游扎曲与中下游合绘，西南流域缺建安断代线。'),
 ('nan','南盘江、红水河',[672,683,-684,685],3,'经黔江、浔江至苍梧，北盘、郁江来会。'),
 ('tuo','沱沱河',[756],2,'长江源流示意，不在诸源间作历史取舍。')]:
 add(key,name,[p for i in ids for p in additions[abs(i)][::1 if i>0 else -1]],size=rank,refs='NE',score='低',note=note,method='现代谷轴')
# Order is hydrological, not the order in the old registry.
merged=[
 ('通天河、金沙江',[1,2,3],4),('渭水',[178,45,46,47],3),('岷江',[182,48,49],3),
 ('嘉陵江',[186,51,52,53],3),('涪水',[188,54],2),('湘水',[198,55,56,57,58,59],3),
 ('沅水',[196,60],3),('涡水',[156,65],2)]
for name,ids,rank in merged:
 add('r'+str(ids[0]),name,chain(ids),ids,rank,method='分段合并')
for i,name,indices in [
 (125,'钱塘江',[85,86,87]),(124,'泗水',[90,91]),(132,'辽水',[79,80]),(133,'大梁水',[96]),
 (134,'沂水',[99]),(137,'泉州渠 · 206',[88]),(139,'海河下游候选',[68,69,73]),(142,'潞水',[81,82]),
 (154,'汴水',[67]),(155,'睢水',[93,94]),(157,'肥水',[71]),(158,'邗沟',[74]),
 (159,'汝水',[89]),(153,'颍水',[76,78,100,101]),(131,'太湖东岸水道',[95])]:
 p=raw[i]
 if i==132:p=additions[538]
 if i==139:p=trim(p,(117.48,39.03))+[(117.48,39.03)]
 add('r'+str(i),name,p,[i,*indices],3 if i in [125,124,132] else 2,
     'canal' if i in [137,158] else 'variant' if i==131 else 'river',method='支线归并')
names={0:'雅砻江',64:'郁水下段',106:'疏勒河',107:'党河',108:'黑河 · 河西',109:'石羊河',110:'巴音河',111:'可鲁克湖出流',112:'布哈河',
 113:'湟水',114:'沁水',115:'大渡河',116:'乌江',117:'澧水',118:'资水',119:'修水',120:'抚水',121:'信水',122:'饶水',123:'濡须水',
 128:'沱江 · 交趾',129:'泸江 · 交趾',192:'堵水西源',193:'堵水东源',213:'夏水',214:'江汉洼地分汊'}
exclude={50:'与长江宜宾以下重合',92:'泗水下段重复',97:'涡水上段重复',126:'域外未定',127:'域外未定',**{i:'云梦湖区示意纹理' for i in range(215,220)}}
for i,a in ledger.items():
 if i in exclude:
  a['excluded']=exclude[i]
  continue
 if a['targets']:continue
 p=raw[i]
 name=names.get(i) or d['strokes'][i]['name']
 if i==144:p=trim(p,(116.27,38.81))+[(116.67,38.84),(116.89,38.95),raw[139][0]]
 if i==163:p=trim(p,raw[162][0])+raw[162][:1]
 if i==64:p=trim(p,(110.09,23.40))+[(110.09,23.4)]
 if i==207:p=trim(p,(113.64,22.83))
 if i==206:p=trim(p,(112.84,23.12))+[(112.85,23.02)]
 if i==214:name='江汉洼地分汊'
 add('r'+str(i),name,p,[i],3 if i in [0,108,115,116,140,177,184,189,203,204,206,207,209] else 2,
     'variant' if i==214 else 'river',method='局部调整' if p!=raw[i] else '保留参考')
features['r132'].update(method='现代谷轴',location='低')
constrain(features)
# Remove short return loops in three legacy lines by cutting at their own crossing.
for k in ('huai','r178','r204'):
 a=features[k]
 p=a['p']
 while not LineString(p).is_simple:
  j=next(j for j in range(3,len(p)+1) if not LineString(p[:j]).is_simple)
  last=LineString(p[j-2:j])
  hit=LineString(p[:j-2]).intersection(last)
  if hit.is_empty and LineString(p[j-3:j-1]).covers(last):
   p=p[:j-2]+p[j-1:]
   continue
  assert hit.geom_type=='Point' and not hit.is_empty,(k,j,hit,p[j-4:j])
  p=trim(p[:j-2],hit.coords[0])+p[j-1:]
 a.update(p=p,method='去回折')
# Secondary corrections are bounded. Do not force all river endpoints onto another basin.
for k,parent in {'r167':'yellowUp','r174':'yellowUp','r175':'yellowUp','r176':'yellowUp',
 'r133':'r132','r143':'r142','r197':'r196','r117':'r196','r119':'gan','r164':'jiang','r160':'huai','r123':'jiang',
 'han':'jiang','gan':'jiang','r0':'r1','r182':'jiang','r186':'jiang','r188':'r186','r178':'yellow',
 'r114':'yellow','r124':'huai','r134':'r124','r153':'huai','r159':'huai','r156':'huai','r177':'yellowUp',
 'r113':'yellowUp','r115':'r182','r116':'jiang','r151':'han','r191':'han','r194':'han','r195':'jiang',
 'r204':'r64','r203':'nan','r129':'red','r128':'red','r149':'yellow','r150':'r149','r189':'r186','r184':'jiang',
 'r181':'r178','r179':'r178','r180':'r178','r154':'r124','r155':'r124','r141':'r140','r202':'gan','r199':'r198','r200':'r198'}.items():
 a=features[k]
 l=LineString(features[parent]['p'])
 reach=LineString(a['p'])
 overlap=reach.intersection(l)
 if not overlap.is_empty:
  first=min((Point(pt) for part in get_parts(overlap) for pt in part.coords),key=reach.project)
  if reach.project(first)>.5*reach.length:
   a['p']=trim(a['p'],first.coords[0])
   a.update(parent=parent,gap=0,join='交点收束')
   continue
 endpoint=Point(a['p'][-1])
 pt=l.interpolate(l.project(endpoint))
 dist=pt.distance(endpoint)
 a.update(parent=parent,gap=round(dist,5))
 if dist<=.18:
  a['p']=clean(trim(a['p'],pt.coords[0])+list(pt.coords))
  a['join']='近邻试接'
 else:a['join']='未接待核'
for row in lakes.strip().splitlines():
 k,n,s,r,note,p=row.split('|')
 add(k,n,p,[],0,'lake',r,note,s,method='湖沼范围')
extent=box(84,10,132,50)
with fiona.open('zip://build/m421/land.zip') as f:
 land=union_all([shape(v.geometry).intersection(extent) for v in f.filter(bbox=extent.bounds)]).simplify(.009)
sea=extent.difference(land)
patches={}
for row in bays.strip().splitlines():
 k,n,r,note,p=row.split('|')
 patches[k]=(n,r,note,Polygon(parse(p)))
newsea=union_all([sea]+[v[-1] for v in patches.values()])
def coast(area):
 return area.boundary.intersection(extent.buffer(-.0001))
shore=coast(newsea)
# Terminate estuarine centre lines at the first contact with the study shore.
for k in ['jiang','min','red','r125','r132','r211','r212','r208','r209','r210','tumen']:
 a=features[k]
 river=LineString(a['p'])
 if not river.intersects(shore):continue
 first=min(river.project(Point(pt)) for part in get_parts(river.intersection(shore)) for pt in part.coords)
 assert first>river.length*.64,(k,first/river.length)
 a['p']=list(substring(river,0,first).coords)
 a['mouth']='试接岸线'

for k,(n,r,note,poly) in patches.items():
 reach=shore.intersection(poly.buffer(.00001))
 segment=max(get_parts(reach),key=lambda l:l.length)
 add(k,n,segment.coords,[],0,'coast',r,note,'中' if k!='jiaozhi' else '低',method='局部复原')
# Regional index of the unmodified (modern proxy) shoreline.
for k,n,bounds,ref in [
 ('liao','辽东湾',(120,39,123.7,41.3),'S14'),('east','辽东以东',(123.7,34,131,43),'S14'),
 ('luanSea','滦河口',(118.1,39,120,40.4),'L'),('qi','胶东半岛',(119.5,34.9,122.9,38.2),'R'),
 ('yue','杭州湾与浙东',(120.4,27.3,122.9,30.8),'S40'),('fujian','闽粤东岸',(115,22.7,120.6,27.3),'HX'),
 ('south','北部湾与粤西',(107.2,20.1,113.4,22.5),'HX'),('hainan','海南岛',(108.5,18,111.2,20.15),'HX'),
 ('taiwan','台湾岛',(120,21.5,122.1,25.4),'NE')]:
 part=max(get_parts(shore.intersection(box(*bounds))),key=lambda l:l.length)
 add(k,n,part.coords,[],0,'coast','NE'+(' '+ref if ref!='NE' else ''),'本区暂无可转绘为 208 年等时线的依据。标出一段现代海岸供定位，其余灰线同属现代参照。','低',method='现代参照')
def polys(multi):
 return [[clean(r.coords) for r in [p.exterior,*p.interiors]] for p in get_parts(multi) if p.geom_type=='Polygon']
for a in features.values():
 a['p']=clean(a['p'])
 if a['method']=='保留参考':
  a['note']+=' 此条采用底表谷线，史据等级指流域关系，逐弯古槽未定。'
 if a['rank']:
  a['p']=[p for j,p in enumerate(a['p']) if not j or p!=a['p'][j-1]]
  if a['location']=='低':a['method']+=' · 存疑'
for k,why in {
 'zhang':'卷十所载二丈是攻邺围堑尺寸，不能用作漳水河宽。',
 'hutuo':'专篇散佚。宽度缺证，今河灌溉和季节变化大，未命中不代表无水。',
 'yellow':'卷五的四十步指一段故渎，不能外推至东汉全河。',
 'jiang':'卷三十四的郭洲、卷三十五的节度石均非过水断面。',
 'han':'河谷库区回水与汉阳分口均可能改变现代参照。',
 'shared':'汇流与分汊位置不定，不将两河宽度相加。',
 'pinglu':'史载开凿及通运目的，不能由船宽反推渠宽。'
}.items():features[k]['width_note']=why
# The labels locate river reaches, not surveyed city or lock coordinates.
anchor_groups={
 'zhang': [('S10 SX','中'),('W1 S10','中'),('S10','中'),('S10','中'),('S10 K','低'),('S10','中'),('S10','低'),('S10 HB','低')],
 'hutuo':[('GC HR','中'),('HR AN','中'),('GC HR','中'),('GC HR','中'),('GC HR','中'),('HB','低'),('S10 S11','低'),('S10 HB','低')],
 'shared':[('S9 S10','低'),('S9 S10','中'),('S10 W1','低'),('S10 ZH','低')],
 'yellow':[('S4','中'),('S5 H','中'),('H D ZH','低')]
}
controls=[]
for k,groups_here in anchor_groups.items():
 a=features[k]
 assert len(a['anchors'])==len(groups_here)
 a['control_refs']=[]
 for idx,((n,x,y),(refs,grade)) in enumerate(zip(a['anchors'],groups_here)):
  a['control_refs'].append(dict(refs=refs.split(),location=grade))
  controls.append(dict(geometry=mapping(Point(x,y)),properties=dict(river=k,seq=idx+1,name=n,refs=refs,location=grade)))
measure(features)
used={k for f in [*features.values(),*ledger.values()] for k in f['refs']}|{'GW','NE','DEM'}
data=dict(year=208,items=list(features.values()),ledger=list(ledger.values()),
          sea=polys(newsea),modern=polys(sea),sources={k:sources[k] for k in sorted(used)})
def dump(obj):
 return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
(out/'water208.json').write_text(dump(data))
rows=[]
for a in features.values():
 geom=(Polygon if a['kind']=='lake' else LineString)(a['p'])
 assert geom.is_valid and geom.length>0,a['id']
 props={k:a.get(k,'') for k in ('id','name','kind','method','evidence','location','note','rank','join','parent')}
 props.update(year=208,width_note=a.get('width_note',''),width_src='https://zenodo.org/records/1297434' if a['rank'] else '',refs=' '.join(a['refs']),urls=' '.join(sources[k]['url'] for k in a['refs']),
   widths=dump(a.get('widths',[])),ancient_m=None,width_grade='低' if a['rank'] else '不适用',controls=dump(a['anchors']),control_refs=dump(a.get('control_refs',[])),original=dump(a['old']))
 rows.append(dict(type='Feature',geometry=mapping(geom),properties=props))
(out/'water208.geojson').write_text(dump(dict(type='FeatureCollection',features=rows)))
os.environ['OGR_CURRENT_DATE']='2024-01-01T00:00:00.000Z'
db=out/'water208.gpkg'
db.unlink(missing_ok=True)
def write(layer,items):
 schema={'geometry':items[0]['geometry']['type'] if layer!='sources' else 'None','properties':{k:'int' if isinstance(v,int) else 'float' if k=='ancient_m' else 'str' for k,v in items[0]['properties'].items()}}
 with fiona.open(db,'w',driver='GPKG',crs='EPSG:4326',layer=layer,schema=schema) as f:
  f.writerecords(items)
for kind in ['river','canal','variant','coast','lake']:
 write(kind,[r for r in rows if r['properties']['kind']==kind])
write('archive421',[dict(geometry=mapping(LineString(r['old'])),properties=dict(idx=i,key=r['key'],reason=r.get('excluded',''),targets=dump(r['targets']),refs=' '.join(r['refs']),note=r['note'])) for i,r in ledger.items()])
write('shore208',[dict(geometry=mapping(shore),properties=dict(year=208,note='局部复原与现代参照拼接，非全线断代'))])
write('controls',controls)
write('sources',[dict(geometry=None,properties={'ref':k,'date':'','note':'',**v}) for k,v in data['sources'].items()])
