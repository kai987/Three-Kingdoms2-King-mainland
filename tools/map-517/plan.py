"""Bind each slot to a person before drawing. Run from the original tree."""
import hashlib, json, statistics as st
from pathlib import Path
from remake.world_campaign import role_profile
d=Path('docs/verification/map-517')
people=[json.loads(s) for s in (d/'baseline.jsonl').read_text().splitlines()]
catalog={p['person_id']:p['profile'] for p in json.load(open('game/data/campaigns/208-10.json'))['people']}
exceptions={'up':'关羽 黄忠 张飞 许褚 典韦 张辽 马超 颜良 文丑 祝融 孙尚香 黄盖 魏延 兀突骨 孟获 吕布 华雄 周泰 太史慈 赵云 夏侯惇 张角 董卓 孙坚 公孙瓒 孙权 吕玲绮 甘宁 庞德 马腾 华佗'.split(),
'level':'陆逊 吕蒙 周瑜 姜维 徐晃 夏侯渊 曹仁 郭嘉 曹洪 关银屏 张郃 邓艾 徐庶 曹丕 刘禅 刘表 孙策 荀彧'.split(),
'front':'刘备 曹操 司马懿 鲁肃 羊祜 袁绍 荀攸 高顺 赵氏贞 大乔 张春华 蔡氏 于禁 王异 甄氏 陶谦 刘虞 袁术'.split(),
'low':'诸葛亮 庞统 贾诩 程昱 杜预 陈宫 田丰 钟会 陈登 黄月英 法正 李儒 司马师 司马昭'.split()}
for r in people:
 ident=r['id']; g=r['group']; n=r['name']
 pf=catalog.get(ident) or role_profile(ident,int(ident.endswith('-guard')),False)
 w,i=pf['martial_strength'],pf['intellect']; a=pf['source_stats'].get('leadership',pf['virtue'])
 t=int(hashlib.sha256(ident.encode()).hexdigest()[:8],16)%1000
 x,y=map(st.mean,list(zip(*(v for v in r['pose'] if v)))[:2])
 seat=(g in ('court','emperor') or ident.endswith('-chief'))
 pose=next((k for k,v in exceptions.items() if n in v),None)
 if not pose:
  if seat:pose='front' if t%4!=0 else 'level'
  elif i-w>30 and i>69 and t%2:pose='low'
  elif w>74 and w-i>=24:pose='up' if t%3 else 'level'
  elif a>=73 or pf['virtue']>=75 or t%3==0:pose='front'
  else:pose='level'
 r.update(x=x,y=y,kind=pose,w=w,i=i,a=a,t=t)
picks={}
def sheet(k,rows,mode,n):
 assert len(rows)==n*n
 picks[k]=dict(n=n,mode=mode,ids=[v['num'] for v in rows])
sheet('p22',[r for r in people if r['group']=='p22'],'mix',6)
def priority(r):return ((r['kind']=='up')*10+(r['y']<10)*5-r['y']/100+r['t']/10000)
def rank(r):return (r['kind']!='low',r['kind']!='front',r['w']-r['i'],r['t'])
def pool(a,b):return [r for r in people if a<=r['group']<=b and r['group']!='p22']
def batches(rows,config,n,prefix):
 rows=sorted(sorted(rows,key=priority)[:n*n*sum(x[1] for x in config)],key=rank)
 j=0
 for mode,count in config:
  for _ in range(count):
   j+=1
   sheet(prefix+str(j).zfill(2),rows[:n*n],mode,n)
   rows=rows[n*n:]
batches(pool('p12','p35'),[('bow',2),('front',5),('mix',2),('side',9)],6,'s')
batches(pool('p05','p11'),[('mix',2),('side',3)],5,'f')
batches(pool('p01','p04'),[('hero',1),('mix',1)],4,'h')
leaders=[r for r in people if r['group']=='court' and r['width']==408]
batches(leaders,[('front',2),('side',1)],3,'k')
assert len({i for p in picks.values() for i in p['ids']})==sum(len(p['ids']) for p in picks.values())
(d/'sheets.json').write_text(json.dumps(picks,indent=1)+'\n')
(d/'roles.json').write_text(json.dumps([{k:r[k] for k in ('id','name','kind','w','i','a','t')} for r in people],ensure_ascii=False,indent=1)+'\n')
for k,p in picks.items():
 print(k,p['mode'],' '.join(people[v]['name'] for v in p['ids'])[:70])
