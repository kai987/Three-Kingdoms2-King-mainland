"""Fictional personal names and matching regional clerk portraits.

Order is fixed for saved identities. Names are stylised transcriptions,
not attestations of historical individuals. Skills never depend on origin.
"""
from .world_campaign import PARENT, SITES
from .clerk_names import WOMEN
from .local_portrait_data import WEIGHTS, PREVIOUS_WEIGHTS, HOME_WEIGHTS

# Original order is part of the saved identity and early family algorithms.
LEGACY_NAMES = {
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
LEGACY_NAMES = {key: tuple(names.split()) for key, names in LEGACY_NAMES.items()}
_BASE = {
    **LEGACY_NAMES,
    'ujjain': ('提婆', '樓達羅', '毗羅那', '金曼', '若妮'),
    'paithan': ('悉達', '沙多', '瞿曇達', '蓮羅', '伐娣'),
    'vijayapuri': ('勝提', '伐摩達', '悉羅', '那伽莉', '摩娜'),
}
# Slots 6–8 are men, 9–12 are women. The labels are fictional transcriptions.
_ADDITIONS = {
    'xiongnu': '獨孤望 赫連真 呼衍拓 蘭玉枝 獨孤雲 須卜月 丘林燕',
    'selenga': '阿勒烏 蒙古達 朔林 阿雲 朵蘭 烏雅娜 克烈珠',
    'zhangbei': '軻蘭 拓羅敏 烏木支 烏蘭 青禾 羅莎 雅珠',
    'balkh': '阿薩多 米赫爾 伐羅達 瑪多娜 娜希婭 達梨 古麗',
    'huangzhong': '滇達 迷遠 零昂 蘭禾 零珠 研月 滇蘭',
    'liangshao': '先零布 梁延 研勒 研花 先蘭 阿雁 梁玉',
    'zhangzhung': '札西 尼瑪 卓嘉 雍珠 曲珍 卓瑪 央金',
    'yueban': '伊達 烏蘇 赫勒 蘭塔 米婭 雅玉 烏珠',
    'wusun': '烏勒 昆達 翕侯延 羅蓮 翕蘭 伊娜 阿若',
    'cheshi': '車明 蘇達 烏延光 車月 烏蘭珠 米蓮 莎若',
    'shule': '那羅 竺伽 蘇提 婆娜 米蘭 阿莉 竺蓮',
    'qiuci': '白安 白達 白崇 白若 白蘭 白英 白芷',
    'yanqi': '龍弘 龍元 龍和 龍雲 龍玉 龍華 龍蘭',
    'xiyu': '張子安 馬文固 王長寧 李青箬 陳靜姝 趙蘭心 張雲錦',
    'yutian': '尉遲敏 于安 尉遲達 于蘭 尉遲月 尉遲華 于雪',
    'wucha': '蘇利安 波斯達 梵提 芭黎 阿依 羅妮 迷月',
    'shanshan': '樓望 鄯寧 車延 樓珠 鄯雪 麗莎 蘭娜',
    'wuhuan': '難樓安 阿羅支 烏延茂 阿珠 呼月 烏延蘭 蘇雲',
    'danhan': '拓跋義 慕容武 宇文朔 慕容蓮 宇文蘭 拓跋雪 雲英',
    'buyeo': '夫余真 解光 婁安 解秀 余明 婁華 扶余月',
    'yilou': '阿勒圖 烏達 木伊 依蘭 雅木 木珠 伊朵',
    'goguryeo': '高達 乙支光 明臨弘 高蘭 乙支花 明臨月 高蓉',
    'okjeo': '東沃達 古明 婁德 沃蓮 阿英 泉月 多蘭',
    'dongye': '伊延 濊禾 夫利 伊蘭 阿靜 夫月 蘭珠',
    'baekje': '真達 扶余武 解川 真秀 解月 扶余華 余珠',
    'mokji': '辰延 目達 真支 辰月 目蓮 伊珠 蘇花',
    'saro': '昔林 朴真 金良 朴蓮 昔英 金月 朴珠',
    'zhouhu': '良海 高延 扶島 良月 高珠 扶羅 波蘭',
    'gaya': '首露安 金達 伊支 金蓮 伊花 首珠 金阿羅',
    'tsushima': '津彥 波守 島主 磯女 津花 海音 波乃',
    'iki': '磯守 海津 島彥 津依 阿波 海乃 珠女',
    'matsura': '松津 浦守 磯彥 千津 浦女 若波 松依',
    'ito': '伊津 都彥 志守 伊依 珠乃 志女 香津',
    'na': '那彥 津男 久米守 那依 伊乃 久美女 那津女',
    'fumi': '都守 宇彥 彌津 宇依 阿津 都女 佐乃',
    'yamatai': '纏向彥 大和男 志賀守 美依 夜乃 志貴女 香夜乃',
    'kuna': '尾張男 熊彥 美濃守 尾張女 美乃 伊世女 千依',
    'toma': '吉備守 備津 連彥 吉依 備女 連乃 佐波',
    'funan': '范蘇 范達羅 憍陳達 范珠 柳蓮 范蘭 摩妮',
    'linyi': '范利 區達羅 范光 范蓮 區月 范羅 伽妮',
    'shan': '撣達 阿羅 佉利 素雲 阿莎 婉蓮 曼莉',
    'pyu': '伽達 提婆 阿利 珊妮 摩蓮 素梨 伊娜',
    'jinlin': '金利 蘇摩 那達 金蓮 蘇娜 羅梨 莉婭',
    'dunxun': '頓利 摩達 蘇羅 羅莎 阿蓮 婉梨 頓蘭',
    'panpan': '盤達羅 質多利 迦提 盤珠 蓮妮 羅曼 伊娜',
    'langyaxiu': '蘇羅達 羅利 達多 迦蓮 狼迦娜 莉珠 素曼',
    'yediao': '摩利達 蘇提 耶達 妮羅 曼珠 阿麗 耶華',
    'sidiao': '斯達 毗摩 多羅 羅蓮 素妮 婆達 伊莉',
    'taxila': '毗達 迦羅那 蘇摩提 希拉 羅蒂 蓮娜 伽莉',
    'tamralipti': '蘇摩達 婆羅 密多 伽娜 伊羅 蘇曼 波蒂',
    'madurai': '摩尼 達密羅 伽利 蓮妲 摩莉 阿妮 鉢摩',
    'arsacid': '阿爾萬 巴爾達 米特拉 羅珊娜 阿扎爾 莎琳 法莉',
    'sasan': '帕帕克 阿爾望 巴赫拉 米娜 妮露 珀莉 薩拉',
    'kangju': '拔都 安達支 康勒 康珠 月蘭 阿莉雅 羅米',
    'sogd': '康薩 安延 米羅 安珠 史娜 康蘭 米月',
    'dayuan': '宛達羅 毗勒 阿伐 蘇莉 奧莎 宛蓮 妮珂',
    'khwarazm': '阿法爾 米赫達 索拉布 娜茲 露珊 米希 妲娜',
    'anuradhapura': '羅訶那 帝沙 密多羅 素琪羅 瑪莉 阿妮 蓮華',
    'ujjain': '魯陀摩 帝婆達 羅迦那 希羅 婆娑妮 米娑羅 伽莉娜',
    'paithan': '婆悉提 迦多 達摩那 羅提 伽蓮 蘇婭 優妮',
    'vijayapuri': '悉利達 勝摩 訶利多 伊羅娜 珠娑 曼伽 莉達',
}
# Eight new fictional transcriptions per locale. Keep the twelve saved labels in place.
NAMES = {key: first + tuple(_ADDITIONS[key].split()) + tuple(WOMEN[key].split())
         for key, first in _BASE.items()}
SLOTS = {'male': (1, 2, 3, 6, 7, 8), 'female': (4, 5, *range(9, 21))}


def locale(city_id, camp=None, silk_court=None, *, original=False):
    # Stay local after conquest, promotion, and transfer of an employee.
    if city_id == 'merv':
        return silk_court or 'arsacid'
    if camp and city_id == camp:
        return 'xiongnu'
    if city_id in ('ujjain','paithan','vijayapuri'):
        if not original:
            return city_id
        return 'taxila' if city_id=='ujjain' else 'madurai'
    if city_id in SITES:
        return PARENT.get(city_id,city_id)
    return {'liucheng':'wuhuan','guonei':'goguryeo'}.get(city_id)


def home_face(gender, roll, excluded=()):
    """Draw once from the generic roster, renormalizing after family exclusions."""
    first = 8 if gender == 'female' else 1
    rows = HOME_WEIGHTS[gender == 'female']
    draw = roll % (10000 if not excluded else max(1, sum(
        w for i, w in enumerate(rows, first) if f'clerk-{i:02d}' not in excluded)))
    for slot, weight in enumerate(rows, first):
        key = f'clerk-{slot:02d}'
        if key not in excluded:
            if draw < weight:
                return key
            draw -= weight
    return None


def choose(culture, gender, roll, excluded=(), *, expanded=True):
    """Choose from the measured roster for this save. Remove used family slots before drawing."""
    slots = SLOTS[gender]
    rows = (WEIGHTS if expanded else PREVIOUS_WEIGHTS)[culture][gender == 'female']
    if excluded:
        available = [(slot, key, weight) for slot, (key, weight) in zip(slots, rows)
                     if f'local-{culture}-{key}' not in excluded]
        total = sum(weight for _, _, weight in available)
    else:
        available = ((slot, key, weight) for slot, (key, weight) in zip(slots, rows))
        total = 10000
    if total == 0:
        raise ValueError('No unused local portrait')
    draw = roll % total
    for slot, key, weight in available:
        if draw < weight:
            return NAMES[culture][slot-1], f'local-{culture}-{key}'
        draw -= weight
    raise ValueError('Invalid local portrait weights')
