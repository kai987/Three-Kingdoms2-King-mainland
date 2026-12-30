"""Bind art directions to permanent IDs. No save or ability is generated here."""
from pathlib import Path
import json, re
from remake import world_campaign as w
root=Path('game')
read=lambda f:json.loads(Path(f).read_text())
registry=dict((k,int(v)) for k,v in re.findall(r'"([-\w]+)": (\d+)',(root/'court-rulers.js').read_text()))
d=read(root/'assets/portraits/index.json')['people']
women={r['person_id'] for r in read('art/portraits/plan.json')['female_art_direction']['people']}
people={p['person_id']:p for p in read('game/data/campaigns/208-10.json')['people']}
assert people.keys()==d.keys()
for k,p in people.items():assert d[k]['name']==p['name']
names={k:p['name'] for k,p in people.items()}
names['historical-cai-yang-runan']='蔡阳'
for key,site in w.SITES.items():
    for role in ('chief','guard'):
        names[f'world-{key}-{role}']=site[0]+(('主' if w.OWNERS[key]=='realm_'+key else '守') if role=='chief' else '尉')
for key,vs in w.rim_sites.OFFICERS.items():
    for role,name in zip(('chief','guard'),vs):names[f'world-{key}-{role}']=name
available={k:v for k,v in names.items() if k not in registry}
def named(text):
    out=[]
    for name in text.split():
        ks=[k for k,v in available.items() if v==name]
        assert len(ks)==1,(name,ks)
        out.append(ks[0])
    return out
sheets={}
def plate(keys,kind,cols):
    assert 0<len(keys)<=cols**2
    ident='p%02d'%(len(sheets)+1)
    sheets[ident]=dict(kind=kind,n=cols,ids=keys,names=[available.pop(k) for k in keys])
plate(named('关羽 张飞 赵云 黄忠 诸葛亮 庞统 司马懿 郭嘉 周瑜 陆逊 鲁肃 吕蒙 典韦 许褚 张辽 徐晃'),'heroes',4)
plate(named('孙尚香 貂蝉 大乔 小乔 祝融 黄月英 关银屏 吕玲绮 王异 甄氏 蔡氏 张春华 鲍三娘 花鬘 马云𫘧 赵氏贞'),'ladies',4)
plate(named('夏侯惇 夏侯渊 曹仁 曹洪 荀彧 荀攸 贾诩 程昱 徐庶 姜维 魏延 马岱 甘宁 太史慈 黄盖 周泰'),'heroes',4)
plate(named('邓艾 钟会 羊祜 杜预 司马师 司马昭 陈宫 田丰 颜良 文丑 高顺 陈登 庞德 华雄 于禁 张郃'),'heroes',4)
plate([k for k in available if k in women],'women',6)
def take(cities,desc,other='',n=5):
    roles=[f'world-{k}-{r}' for k in cities.split() for r in ('chief','guard')]
    who=[k for k in roles if k in available]+named(other)
    plate(who,desc,n)
take('buyeo yilou okjeo dongye baekje mokji saro gaya','northeast','罽须 优居 然人 晏留 乙巴素 高优娄 明临於漱 驳位居 得来 密友 刘屋句 纽由 多优 阴友 明临笏睹 于氏')
take('danhan east_xianbei khovd orkhon tuul kerulen selenga zhangbei huangzhong liangshao zhangzhung yueban wusun','nomad','难楼 苏仆延 乌延 速附丸 轲比能')
take('cheshi shule qiuci yanqi xiyu yutian wucha shanshan taxila purusa nagara kabul kapisa balkh emshi termez dalverzin','west')
take('mathura saketa kausambi pataliputra campa tamralipti madurai anuradhapura funan oceo linyi shan pyu halin ksetra','south')
take('tsushima iki matsura ito na fumi yamatai kuna toma jinlin dunxun panpan langyaxiu yediao sidiao','maritime',n=4)
plate(named('步度根 越吉 迷当大王 彻里吉 北宫伯玉 沙摩柯 兀突骨 木鹿大王 带来洞主 朵思大王 孟优 阿会喃 忙牙长 董荼那 金环三结 张宝 张梁 程远志 邓茂 管亥 张曼成 波才 孙仲')+['historical-cai-yang-runan','historical-ma-yong-longxi'],'border',5)
def skill(key):
    p=people[key]['profile']
    return p['martial_strength']-p['intellect'],p['martial_strength'],p['intellect']
order=sorted(available,key=skill,reverse=True)
for start in range(0,len(order),36):
    group=order[start:start+36]
    rating=sum(skill(k)[0] for k in group)/len(group)
    plate(group,'warriors' if rating>18 else 'officials' if rating<-15 else 'officers',6)
assert not available and len(names)==1220 and len(registry)==122
out=Path('docs/verification/map-515')
(out/'roster.json').write_text(json.dumps(sheets,ensure_ascii=False,indent=1)+'\n')
