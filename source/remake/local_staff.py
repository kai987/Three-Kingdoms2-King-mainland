"""Fictional personal names and matching local, frontal clerk portraits.

Order is fixed for saved identities. Names are stylised transcriptions,
not attestations of historical individuals. Skills never depend on origin.
"""
from .world_campaign import PARENT, SITES

# Each row pairs the three male and two female paintings for one locale.
NAMES = {
    'xiongnu': '呼延達 須卜勒 丘林穆 蘭若枝 伊連珠',
    'selenga': '烏延羅 達木林 郁久延 呼蘭珠 雅洛',
    'zhangbei': '素勒真 何莫支 莫達延 阿蘭朵 朵羅',
    'balkh': '阿爾沙 密多利 那沙伽 婆羅蜜 蘇莉迦',
    'huangzhong': '滇洛 零達 研渠 阿禾 迷珠',
    'liangshao': '燒當勒 先達 梁朔 離央 素蘭',
    'zhangzhung': '達欽 桑布 朗扎 雍措 洛姆',
    'yueban': '阿闥 白勒 烏洛 伊蘭 薩妲',
    'wusun': '翕昆 烏達 彌車 芷蘭 細娜',
    'cheshi': '車利 達密 烏延 采羅 娜合',
    'shule': '迦羅 班達 蘇摩 莎梨 羅娜',
    'qiuci': '白延 白羅 白祇 白梨 白曼',
    'yanqi': '龍達 龍安 龍勝 龍珠 龍月',
    'xiyu': '李懷遠 趙文川 張平沙 馬春蘭 楊素衣',
    'yutian': '尉遲和 尉遲羅 于彌 尉遲蓮 于曼',
    'wucha': '婆利 沙祇 達沙 若娜 羅蘭',
    'shanshan': '鄯安 尼羅 樓達 鄯蘭 米梨',
    'wuhuan': '烏延律 阿伏利 蘇合達 呼蘭 蹋月',
    'danhan': '慕容勒 宇文達 拓跋丘 雲若 可蘭',
    'buyeo': '解多 婁加 扶余達 解珠 余羅',
    'yilou': '伊圖 木合 烏林 阿珠 依娜',
    'goguryeo': '高乙支 明臨達 乙支那 高蓮 優羅',
    'okjeo': '沃支 阿達 古婁 沃月 多音',
    'dongye': '不耐利 濊達 伊伐 夫羅 阿蘭',
    'baekje': '扶余支 真古 解乙 真珠 余花',
    'mokji': '辰支 目羅 馬干 辰花 伊素',
    'saro': '朴阿干 昔達 金伊伐 昔月 朴羅',
    'zhouhu': '高阿良 良支 扶良 海珠 羅音',
    'gaya': '金首支 金伊那 伽干 金多美 首羅',
    'tsushima': '津守 海彦 阿岐 津女 波音',
    'iki': '壹支男 磯彦 久志 珠依 海女',
    'matsura': '松浦彦 波多 比古 佐依 千波',
    'ito': '伊都彦 阿岐良 都志 伊世 玉依',
    'na': '那津 久米彦 宇多 那美 宇佐',
    'fumi': '宇美彦 志賀 伊岐 佐保 多麻',
    'yamatai': '大和彦 纏向男 志貴 夜麻 比賣乃',
    'kuna': '尾張彦 熊依 美濃男 千代 由良',
    'toma': '吉備彦 備前男 連志 吉乃 香夜',
    'funan': '范達 憍陳羅 蘇林 柳瑪 素蓮',
    'linyi': '范摩 區達 釋利 區珠 范娑',
    'shan': '雍達 撣羅 曼都 婉莎 南妲',
    'pyu': '悉利 毗羅 摩利 娑彌 迦梨',
    'jinlin': '素那 金達 沙羅 金瑪 娜麗',
    'dunxun': '頓羅 毗耶 摩奴 素妲 曼梨',
    'panpan': '盤達 闍羅 質多 羅妲 珠梨',
    'langyaxiu': '狼迦 毗多 蘇利 摩耶 迦娜',
    'yediao': '耶婆 達磨 室利羅 婆娑 珊妲',
    'sidiao': '斯摩 羅迦 質羅 梨娑 阿麗',
    'taxila': '毗沙 伐摩羅 迦膩羅 波瑪 羅妮',
    'tamralipti': '笈多 達多 婆蘇 蓮華 蜜多羅',
    'madurai': '阿里萬 毗蘭 摩蘭 瑪拉 薇妮',
    'arsacid': '米赫蘭 奧羅達 維斯坦 羅珊 娜希德',
    'sasan': '法魯赫 阿爾達 古德爾 瑪希娜 希琳',
    'kangju': '阿勒都 那毗達 拔延 阿依娜 蘇勒迦',
    'sogd': '那內達 康弗 史延達 娜娜依 米維娜',
    'dayuan': '毗羅伽 弗羅延 宛達 奧希雅 蘭珂',
    'khwarazm': '法爾納 阿茲達 阿塔爾 薇斯 塔蜜拉',
    'anuradhapura': '帝須 蘇摩那 那伽 蘇琪 阿努',
}
NAMES = {key: tuple(names.split()) for key,names in NAMES.items()}


def locale(city_id, camp=None, silk_court=None):
    # Stay local after conquest, promotion, and transfer of an employee.
    if city_id == 'merv':
        return silk_court or 'arsacid'
    if camp and city_id == camp:
        return 'xiongnu'
    if city_id in ('ujjain','paithan','vijayapuri'):
        return 'taxila' if city_id=='ujjain' else 'madurai'
    if city_id in SITES:
        return PARENT.get(city_id,city_id)
    return {'liucheng':'wuhuan','guonei':'goguryeo'}.get(city_id)
