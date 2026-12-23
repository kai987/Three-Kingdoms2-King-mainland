"""Interpretations, approximate WGS84 controls and evidence for October 208."""
import sys
sys.path.insert(0,'tools/map-411')
from research import items, sources

def cite(code,title,date,url,note):
    sources[code]=dict(title=title,date=date,url=url,note=note)

cite('S27','《水经注》卷二十七 · 沔水','北魏追述','https://zh.wikisource.org/wiki/水經注/27',
     '沔水经南郑县南，城南临津流。下游又经西城县故城南。河与城的相对方位可参考，后世所见河槽不能直接回推至建安十三年。')
cite('HZ','汉台区政府 · 汉中古城墙','地方沿革','https://www.htq.gov.cn/hzshtqzf/zjht/lswh/200906/af5e36518629f0291a8b0d43b48ba59b.shtml',
     '先秦旧城在后世城东北，隋代往西南迁。仅约束查勘范围，不能直接把秦城当汉城。')
cite('XC','安康学院 · 《安康文化》2010 年第一期','地方研究','https://snwh.aku.edu.cn/info/1024/1137.htm',
     '地方文史将北周迁城前的旧址放在江北中渡台一带，结合故城南过水的记载缩小调查范围。')
cite('AK','安康市政协 · 安康历史沿革','地方沿革','https://zx.ankang.gov.cn/Content-2420038.html',
     '西城为安康旧称，历代曾多次迁建。仅用于区域比定。')
cite('JM','四川在线 · 昭化古城','2024 年地方报道','https://sichuan.scol.com.cn/ggxw/202406/82547442.html',
     '昭化处于嘉陵江与白龙江交汇处。桔柏渡可作查勘方向，不能由现名上推汉末津址。')
cite('HY','《华阳国志》卷一 · 巴志','东晋追记','https://zh.wikisource.org/wiki/華陽國志/卷一',
     '叙阆中有渝水及水边聚落。水陆活动有依据，未提供码头位置。')
study={r['id']:r for r in items}

# Study centres, not excavated coordinates. Latitude at each city must exceed the river's.
seats={'hanzhong':[107.033,33.079],'xicheng':[109.010,32.710]}
channels={
 'hanzhong':[[106.94,33.091],[106.965,33.077],[106.99,33.059],[107.01,33.051],
             [107.034,33.053],[107.055,33.044],[107.08,33.034],[107.10,33.043],[107.14,33.058]],
 'xicheng':[[108.93,32.648],[108.95,32.655],[108.975,32.667],[108.99,32.673],
            [109.006,32.692],[109.016,32.700],[109.033,32.711],[109.058,32.713],[109.09,32.738]]}
berths={'hanzhong':channels['hanzhong'][4],'xicheng':channels['xicheng'][4]}
han={
 'hanzhong':('南郑 · 汉中郡治','S27 HZ','汉水应在南郑城南。原登记点在河以南，建议把城址查勘中心移至今汉台老城东北一带，沿城南低地查北岸津口。','秦城与隋城只提供方位参照。此处未确认汉代城墙或码头遗迹。',6),
 'xicheng':('西城县 · 中渡台','S27 XC AK','原城附近汉水本已南过，但原港在远处东北方。将江北中渡台一带作为城址候选区，沿南面低地寻找同岸登船处。','东北方向有泊位并不直接违反南过城的记载。改线依据是旧城比定与地形。208 年按西城县理解，勿套用后设郡治。',5),
 'jiameng':('葭萌 · 两江交会','JM','优先查昭化附近白龙江与嘉陵江交会处及桔柏渡一带。维持原接驳水面。','缺少能把今天的渡头与 208 年设施一一对应的材料。',10),
 'baxi':('阆中 · 巴西郡','HY','以嘉陵江河曲内侧水岸为查勘区，保留原转运节点，核查城东近岸。','渝水记述不指明城东泊位。阆中是游戏的巴西郡节点。',9)}
actions={
 'wei':'按枋头附近分运点保留，不与白马津合并。',
 'dongjun':'保留为候选河埠，不改称仓亭津。',
 'qinghe':'保留黄河北折段的东泊位，与西港分开。',
 'qinghe-west':'保留本地河埠。南接白沟、北达渤海的全程运输均待证。',
 'pingyuan':'保留城东水岸，暂不套用后世渡名。',
 'jinan':'暂留黄河节点，另标济水调查线。两水间的转运未定。',
 'bohai':'保留内河换装点，不前推海岸线。',
 'julu':'改按季节性河埠候选评估，水深待核。',
 'hejian':'保留换装点，勿直接标成平虏渠口。',
 'yuyang':'保留盐关口调查区，作为转运候选。',
 'youbeiping':'保留新河东段入濡水的调查区。',
 'lu':'沿用鲁城北侧水岸，优先查洙泗分流。',
 'langya':'沿用开阳城东沂水段，岸别由地形试选。',
 'beihai':'保留湾内候选点，古岸与潮道待核。',
 'liaoxi':'仅保留游戏海路接口，暂不认定为固定港。',
}
def entry(key):
    if key in han:
        title,refs,why,limit,km=han[key]
        return dict(title=title,refs=refs.split(),reason=why,caveat=limit,km=km,
                    evidence='中' if key!='jiameng' else '低',location='低',
                    action='调整城址与泊位' if key in seats else '保留原泊位，岸点重算')
    r=study[key if key not in actions else 'p-'+key]
    info={k:r[k] for k in ['title','refs','reason','caveat','km','evidence','location']}
    info['action']=actions.get(key,'保留原渡线，复核两岸及文献比定中心。')
    if key=='qinghe-west':
        info['reason']='204 年引淇入白沟，206 年另开平虏、泉州二渠。后出的《水经注》可参照馆陶、清渊附近水序。213 年才有引漳入白沟的明确工程记录。'
        info['caveat']='橙色短段只标出原图接续两水的位置，213 年的工程线位仍待考。没有充分依据认定 208 年全线通航，也不能断言当时一定断流。'
    return info
