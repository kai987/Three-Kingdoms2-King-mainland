"""Silk Road opening seats. See docs/verification/map-566 for evidence and limits."""
from .silk_road import SITES

# A dynastic cutoff for new games, not an exact date for the fall of Merv.
SUCCESSION = 224
# Polity, standard, governor or local ruler, garrison commander.
COURTS = {
    'arsacid': ('安息帝國', '安', '安息東境長官', '安息騎將'),
    'sasan': ('薩珊波斯', '波', '波斯東境長官', '波斯騎將'),
    'kangju': ('康居', '康', '康居王', '康居弓騎將'),
    'sogd': ('粟特城邦', '粟', '撒馬爾罕城主', '粟特衛將'),
    'dayuan': ('大宛', '宛', '大宛王', '大宛騎將'),
    'khwarazm': ('花剌子模', '花', '花剌子模王', '綠洲守將'),
}
SOURCES = {
    'merv': 'https://whc.unesco.org/en/list/886/',
    'kangju': 'https://whc.unesco.org/en/tentativelists/5286/',
    'sogd': 'https://www.iranicaonline.org/articles/sogdiana-iii-history-and-archaeology/',
    'dayuan': 'https://www.iranicaonline.org/articles/fargana-i-in-the-pre-islamic-period/',
    'khwarazm': 'https://whc.unesco.org/en/tentativelists/6903/',
}
NOTES = {
    'merv': ('以木鹿綠洲代表伊朗東境，帝都在地圖外。224 年起開局改屬薩珊，當地易手年代未定。',
             'メルヴはイラン東方の拠点。帝都は地図外。224年以降の開始時はサーサーン朝領とするが、現地の交代時期は不明。'),
    'kangju': ('以康卡古城代表錫爾河中游活動區，未確定為王庭。《晉書》載泰始中遣使獻馬。',
               'カンカ遺跡でシル川中流の活動域を示す。王都の比定は未確定。『晋書』には泰始年間の献馬の記録がある。'),
    'sogd': ('阿弗拉西阿卜古城代表粟特諸城之一，與康居的從屬程度未詳。',
             'アフラシアブ遺跡をソグド諸都市の代表とした。康居への従属の程度は不明。'),
    'dayuan': ('以明鐵佩古城代表費爾干納盆地的城邑，未斷定為貳師城。',
               'フェルガナ盆地の都市をミンテパ遺跡で代表させた。弐師城との同定は未確定。'),
    'khwarazm': ('阿姆河下游的古代花剌子模，以托普拉克城宮殿遺址為據，與中世紀王朝有別。',
                 'アム川下流の古代ホラズム。トプラク・カラの宮殿遺跡を採用。中世の王朝とは異なる。'),
}


def history(site):
    zh, ja = NOTES[site]
    sources = [SOURCES[site]]
    if site == 'merv':
        sources.append('https://www.iranicaonline.org/articles/kushanshahs-01/')
    if site in ('kangju', 'dayuan'):
        sources.append('https://zh.wikisource.org/zh-hant/晉書/卷097')
    return dict(detail=zh+' 界線、兵糧與道路為遊戲推定。',
                detail_ja=ja+' 境界、兵糧、道筋は推定。', sources=sources,
                neutral_label=SITES[site][0]+'（中立）')
