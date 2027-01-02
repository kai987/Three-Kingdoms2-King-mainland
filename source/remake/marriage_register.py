"""One register for the reference tree and the one-time campaign snapshot.

Dates are game cutoffs (YYYYMM, start inclusive, end exclusive), NOT exact
wedding dates. The basis records estimates and distinctions such as posthumous
honours. Only marriages with two catalogue IDs can enter the simulation.
"""
from typing import NamedTuple

VERSION = 1
WIFE = 0
SIDE = None


def _pid(ref):
    if isinstance(ref, int):
        return f'san14-candidate-{ref:04d}'
    return ref if ref.startswith(('@', 'historical-')) else 'historical-lady-' + ref


class Union(NamedTuple):
    husband: str
    wife: str
    start: int
    end: int
    primary: int | None
    basis: str

    def active(self, date):
        return self.start <= date < self.end

    def secondary(self, date):
        return self.primary is None or self.primary > date


def _union(husband, wife, start, end, primary, basis):
    return Union(_pid(husband), _pid(wife), start, end, primary, basis)


# S = 三國志 (including Pei's notes), H = 後漢書, J = 晉書, K = 三國史記.
# Use the documented household role, not the title in the portrait catalogue.
_LING, _SHAO, _XIAN = ('historical-han-' + k for k in ('ling', 'shao', 'xian'))
_U = 'historical-goguryeo-queen-u'
DATED = (
    _union(521, 'liu', 17401, 18801, SIDE, 'S5 魏略、S20 劉夫人早終，據曹昂及清河公主遊戲生年推定'),
    _union(526, 'qiu', 20601, 22605, SIDE, 'S20 仇昭儀生曹霖，據曹霖遊戲生年估'),
    _union(553, 'yuan', 20101, 25205, SIDE, 'S6、S50 袁術女入吳後婚期估，未受后位'),
    _union(570, 'zhou', 22501, 24105, WIFE, 'S53、S59 黃武四年迎周瑜女，月估，止於孫登卒'),
    _union(_XIAN, 'donggui', 19701, 20001, SIDE, 'H10下 董貴人入宮年估，建安五年正月以案後為界'),
    _union(_LING, 129, 17601, 18905, 18012, 'H10下 何氏，據少帝生年估入宮，光和三年立后'),
    _union(_SHAO, 'tang', 18904, 19002, WIFE, 'H10下 唐姬為弘農王妃，婚期以即位年估'),
    _union(_XIAN, 'fu', 19001, 21411, 19504, 'H10下 伏壽，西遷為貴人，興平二年立后'),
    _union(_XIAN, 509, 21307, 23404, SIDE, 'H10下 曹憲，建安十八年納，未立后'),
    _union(_XIAN, 520, 21307, 23404, 21501, 'H10下 曹節，建安二十年立后'),
    _union(_XIAN, 502, 21401, 23404, SIDE, 'H10下 曹華，年小待年，入宮月推定'),
    _union(266, 252, 18301, 19903, WIFE, 'S8 侯太守以女妻公孫瓚，據遊學及起兵先後估'),
    _union(35, 936, 18301, 20205, WIFE, 'S6、S5 劉氏為袁紹妻，據袁尚年齡估'),
    _union(32, 800, 19701, 19901, SIDE, 'S6 裴注九州春秋，袁術納馮方女，據壽春時期及諸婦爭寵推定婚期與名分'),
    _union(953, 321, 19101, 20808, WIFE, 'S6 蔡氏為劉表後妻，據入荊州後估'),
    _union(621, 41, 19701, 22001, WIFE, 'S25 列女傳，趙昂妻王異，據冀城之役子女年齡估，終期按遊戲壽命'),
    _union(769, 864, 19601, 21309, WIFE, 'S36、S25 馬超妻，據冀城家屬遇害估；楊氏為遊戲人名對應'),
    _union(456, 750, 19301, 19812, WIFE, 'S36 裴注，秦宜祿妻杜氏，據秦朗年齡及下邳之役估'),
    _union(521, 'ding', 17501, 19706, WIFE, 'S5 魏略，丁氏為嫡，據宛城喪子後訣別估'),
    _union(521, 816, 17901, 22001, 19706, 'S5 卞氏二十入室，丁氏廢後為繼室，轉正月份估'),
    _union(521, 164, 19501, 22001, SIDE, 'S20 環夫人生衝、據、宇，據曹衝生年估'),
    _union(521, 750, 19812, 22001, SIDE, 'S36 下邳破後曹操納杜氏'),
    _union(29, 459, 19901, 20408, WIFE, 'S5 甄氏建安中嫁袁熙，據出鎮幽州估，止於鄴破'),
    _union(526, 459, 20408, 22106, WIFE, 'S5 甄氏鄴破後歸曹丕，按元配處理，黃初二年賜死'),
    _union(526, 101, 21305, 22605, 22209, 'S5 郭氏於魏公時入，黃初三年立后'),
    _union(126, 'qinghe', 21801, 24601, WIFE, 'S9 曹操以清河公主妻夏侯楙，按遊戲生年及曹操在世時估，終期按遊戲壽命'),
    _union(516, 322, 20901, 21601, WIFE, 'S12 崔琰兄女為曹植妻，婚期與賜死年估'),
    _union(424, 636, 22301, 23004, SIDE, 'S28 張昌蒲按側室處理，據鍾會生年估，另有正嫡賈氏'),
    _union(501, 'mao', 22501, 23709, 22711, 'S3、S5 明悼毛氏黃初中入，太和元年立后，景初元年賜死'),
    _union(501, 'guo', 22606, 23901, 23812, 'S5 明元郭氏黃初中入宮，按明帝即位受寵估，景初二年立后'),
    _union(344, 630, 20601, 24704, WIFE, 'J31 張春華為司馬懿妻，據長子生年估'),
    _union(346, 'hui', 22701, 23412, WIFE, 'J31 夏侯徽生五女，婚期及青龍二年卒月估'),
    _union(346, 858, 23701, 25501, WIFE, 'J31 夏侯徽卒後先娶吳質女，黜後續娶羊徽瑜，月年估'),
    _union(348, 50, 23101, 26508, WIFE, 'J31 王元姬既笄歸司馬昭，按虛歲估'),
    _union(52, 'yan', 24801, 29801, WIFE, 'J96 鍾琰適王渾，據王濟生年估，終期以王渾卒年為界'),
    _union(952, 163, 19410, 21001, SIDE, 'S34 甘氏小沛納妾，攝內事及追尊不改生前名分，卒年估'),
    _union(952, 792, 19607, 20901, WIFE, 'S38 麋竺於海西進妹為夫人，終期不詳，估在孫夫人前'),
    _union(952, 565, 20912, 21201, WIFE, 'S32、S34 孫夫人，依遊戲既有結親月及入蜀後還吳估'),
    _union(961, 'mu', 19401, 20901, WIFE, 'S31、S34 劉焉為瑁納吳氏，據劉焉及劉瑁卒年估'),
    _union(952, 'mu', 21406, 22304, WIFE, 'S34 劉備定益州後納吳氏，按成都平定估'),
    _union(656, 120, 20001, 22106, WIFE, 'S9 魏略，建安五年夏侯氏為張飛妻，月估'),
    _union(440, 249, 20301, 23408, WIFE, 'S35 襄陽記，黃承彥妻以女，按隆中時期估'),
    _union(945, 622, 22105, 23706, WIFE, 'S33、S34 張飛長女，章武元年太子妃，建興十五年薨'),
    _union(945, 'zhang', 23707, 27112, 23801, 'S33、S34 張飛次女，姊歿後入為貴人，延熙元年正月立后'),
    _union(551, 'wu', 17401, 19201, WIFE, 'S46、S50 吳夫人生孫策等，據長子生年及孫堅卒年異說估'),
    _union(557, 584, 19912, 20004, WIFE, 'S54 克皖納大橋，嫡庶未明，據江表傳稱婿推定'),
    _union(379, 411, 19912, 21012, WIFE, 'S54 克皖納小橋，嫡庶未明，據江表傳稱婿推定'),
    _union(576, 444, 20201, 20412, WIFE, 'S51 孫翊妻徐氏，據任丹楊太守前後估'),
    _union(902, 558, 21612, 24502, WIFE, 'S58、S60 孫權以策女配陸遜，按建安二十一年平尤突後估'),
    _union(553, 'xie', 19901, 20401, WIFE, 'S50 吳夫人聘謝氏為妃，據徐氏入室及早卒估'),
    _union(553, 'xu', 20401, 21107, WIFE, 'S50 徐氏於討虜將軍時聘為妃，遷治後廢處吳，分界估'),
    _union(553, 841, 20101, 23812, SIDE, 'S50 步氏於破廬江後東渡，據長女生年估，卒後追贈'),
    _union(553, 'langya', 22301, 24212, SIDE, 'S50 琅邪王氏黃武中得幸，據孫和生年及立儲後估'),
    _union(553, 'nanyang', 23401, 24201, SIDE, 'S50 南陽王氏嘉禾中得幸，據孫休生年及出居公安估'),
    _union(553, 779, 24201, 25202, 25105, 'S47、S50 潘氏據孫亮生年估，太元元年立后'),
    _union(496, 582, 22901, 24901, WIFE, 'S50、S60 孫魯班先周循後全琮，黃龍元年尚主，全琮卒年從本傳'),
    _union(382, 580, 22901, 25001, WIFE, 'S50、S57 孫魯育先朱據後劉纂，黃龍初尚主'),
    _union(542, 'he', 24101, 25312, SIDE, 'S50 何姬據孫皓生年估，張氏為嫡妃'),
    _union(578, 'quan', 25011, 26012, WIFE, 'S50 全氏於孫亮立嗣前後成婚，月估'),
    _union(548, 'zhu', 25012, 26407, WIFE, 'S50 赤烏末納朱據女為妃，月估'),
    _union(554, 'teng', 25901, 28412, WIFE, 'S50 滕氏於孫皓封烏程侯後受聘，年估'),
    _union('historical-goguryeo-gogukcheon', _U, 18002, 19705, WIFE, 'K16 故國川王二年二月立于氏為王后'),
    _union('historical-goguryeo-sansang', _U, 19705, 22705, WIFE, 'K16 山上王即位後以于氏為后，繼位月估'),
)

BY_PAIR = {(u.husband, u.wife): u for u in DATED}

# These two pre-campaign marriages remain visible when the wives return
# to the Wu roster. They are not active couples, even with unlimited life.
WU_WIDOWS = {_pid(w): BY_PAIR[_pid(h), _pid(w)] for h, w in ((557, 584), (379, 411))}


def opening_widows(catalog, state):
    """Read only the two dated records. Do not add dead officers to a save."""
    if (not state or catalog.data['start_year'] < 211
            or 'opening_version' not in state.extension.get('households', {})):
        return []
    records = []
    for union in WU_WIDOWS.values():
        husband, wife = catalog.ids.get(union.husband), catalog.ids.get(union.wife)
        if husband is None or husband in state.officers or wife not in state.officers:
            continue
        records.append(dict(parents=[husband, wife], opening_date=union.start,
                            widowed_date=union.end, secondary=union.secondary(union.end - 1)))
    return records
