"""Settlement estimates, separate from state names, dynastic seats and GIS pins.

Households in texts often cover entire kingdoms. Use them for relative scale
only. See docs/frontier-openings.md for the evidence and the retained proxies.
"""
from typing import NamedTuple


class Settlement(NamedTuple):
    population: int
    land: int
    industry: int
    governance: int
    gold: int
    grain: int
    reserves: int
    chief: int
    guard: int
    tier: str = 'normal'

    def stocks(self):
        return dict(gold=self.gold, grain=self.grain, reserves=self.reserves)

    def development(self):
        return dict(population=self.population, land=self.land, industry=self.industry, governance=self.governance)

    def income(self):
        # Recurring supply uses productive land, workshops and the local levy.
        # Do not count a one-off treasury or garrison as a source of income.
        return dict(gold=6+self.industry//5, grain=17+self.land*2//5, reserves=8+self.reserves//45)


HAN = 'https://zh.wikisource.org/wiki/漢書/卷096'
LATER = 'https://zh.wikisource.org/wiki/後漢書/卷88'
EAST = 'https://zh.wikisource.org/wiki/三國志/卷30'
# Keep the country's name in SITES for its polity, commander and banner.
# The Xiyu garrison takes its opening-specific seat in apply_station.
SEATS = {
    'wusun': ('赤谷城', HAN+'下'), 'cheshi': ('務塗谷', HAN+'下'),
    'shule': ('疏勒城', HAN+'上'), 'qiuci': ('延城', HAN+'下'),
    'yanqi': ('南河城', LATER), 'yutian': ('西城', LATER),
    'wucha': ('烏秅城', HAN+'上'), 'shanshan': ('扜泥城', HAN+'上'),
    'dongye': ('不耐城', EAST), 'okjeo': ('沃沮城', EAST),
}

# Population, land preparation, workshops, order, treasury, stores, levy,
# commander and deputy. Values describe a settlement plus its hinterland.
OPENINGS = {
    # Western Regions. Smaller mountain settlements and caravan stations
    # rely less on local fields than the larger irrigated oasis cities.
    'yueban': Settlement(8600, 72, 42, 46, 510, 2210, 460, 850, 480),
    'wusun': Settlement(26300, 116, 81, 59, 880, 4180, 1050, 2040, 1060),
    'cheshi': Settlement(9300, 101, 85, 52, 690, 2850, 480, 880, 490),
    'shule': Settlement(21600, 145, 142, 61, 1080, 4030, 790, 1590, 860),
    'qiuci': Settlement(32600, 168, 165, 67, 1230, 4820, 960, 1890, 1010, 'large'),
    'yanqi': Settlement(19200, 151, 107, 60, 890, 3960, 720, 1490, 840),
    'xiyu': Settlement(6200, 84, 78, 58, 680, 3040, 370, 890, 510),
    'yutian': Settlement(28800, 163, 151, 65, 1170, 4690, 910, 1800, 980, 'large'),
    'wucha': Settlement(2600, 49, 39, 43, 380, 1520, 170, 320, 180),
    'shanshan': Settlement(11700, 98, 116, 56, 860, 2870, 510, 1010, 530),
    # Korea Strait and Wa. Keep ancient country names where excavations
    # identify a settlement but cannot recover its period name.
    'gaya': Settlement(11400, 112, 141, 54, 940, 3160, 520, 890, 530),
    'tsushima': Settlement(3400, 51, 69, 49, 590, 1930, 210, 440, 260),
    'iki': Settlement(5200, 84, 74, 51, 620, 2280, 280, 530, 300),
    'matsura': Settlement(7700, 96, 82, 50, 690, 2590, 350, 630, 370),
    'ito': Settlement(8800, 108, 101, 59, 810, 2760, 430, 790, 440),
    'na': Settlement(15600, 137, 129, 57, 920, 3590, 660, 1270, 710),
    'fumi': Settlement(4600, 88, 62, 48, 510, 2190, 250, 490, 280),
    'yamatai': Settlement(24900, 150, 125, 62, 1050, 4370, 920, 1830, 940),
    'kuna': Settlement(12300, 113, 71, 48, 610, 3030, 620, 1190, 650),
    'toma': Settlement(16400, 132, 99, 55, 830, 3640, 680, 1210, 720),
    # Mainland and island Southeast Asia. Delta farms, inland walled towns
    # and entrepots have different stores and workshop bases.
    'funan': Settlement(23900, 167, 146, 63, 1180, 4560, 850, 1650, 930, 'large'),
    'oceo': Settlement(13700, 109, 157, 58, 1260, 3170, 480, 810, 490),
    'linyi': Settlement(14800, 125, 101, 55, 850, 3480, 710, 1390, 750),
    'shan': Settlement(6800, 81, 58, 46, 500, 2460, 340, 670, 370),
    'pyu': Settlement(14100, 140, 110, 57, 830, 3680, 620, 1170, 700),
    'halin': Settlement(10900, 119, 114, 53, 790, 3310, 490, 910, 510),
    'ksetra': Settlement(7900, 104, 77, 50, 620, 2610, 360, 690, 390),
    'jinlin': Settlement(7300, 93, 103, 49, 820, 2520, 310, 590, 340),
    'dunxun': Settlement(9600, 91, 132, 54, 1060, 2830, 410, 770, 450),
    'panpan': Settlement(6500, 89, 87, 49, 710, 2430, 300, 560, 330),
    'langyaxiu': Settlement(8100, 98, 92, 51, 760, 2660, 390, 710, 410),
    'yediao': Settlement(10600, 124, 88, 48, 740, 2980, 470, 840, 480),
    'sidiao': Settlement(5900, 80, 75, 46, 650, 2310, 290, 540, 310),
    # South Asian royal seats, craft centres and Indian Ocean ports.
    'taxila': Settlement(25400, 134, 173, 65, 1190, 4250, 880, 1790, 970, 'large'),
    'mathura': Settlement(31700, 168, 184, 66, 1310, 4790, 950, 1850, 990, 'large'),
    'tamralipti': Settlement(17800, 139, 159, 57, 1250, 3720, 580, 1070, 620),
    'madurai': Settlement(22700, 152, 152, 63, 1110, 4170, 820, 1560, 880),
    'anuradhapura': Settlement(25200, 178, 136, 68, 1050, 4830, 830, 1610, 900, 'large'),
    # Northern camps, Manchuria and peninsular settlements.
    'danhan': Settlement(17400, 108, 66, 54, 720, 3560, 940, 1920, 1030),
    'east_xianbei': Settlement(10800, 90, 51, 47, 560, 2830, 640, 1240, 690),
    'buyeo': Settlement(24200, 146, 112, 61, 930, 4460, 930, 1810, 1020),
    'yilou': Settlement(4200, 68, 42, 42, 390, 2040, 270, 490, 310),
    'okjeo': Settlement(7400, 110, 67, 46, 540, 2730, 360, 630, 380),
    'dongye': Settlement(8700, 106, 80, 50, 650, 2800, 400, 710, 430),
    'baekje': Settlement(11900, 127, 94, 53, 710, 3350, 590, 1090, 630),
    'mokji': Settlement(12700, 131, 107, 56, 800, 3500, 570, 1060, 610),
    'saro': Settlement(11100, 116, 104, 55, 760, 3160, 530, 990, 560),
    'zhouhu': Settlement(3800, 60, 57, 45, 490, 1840, 220, 420, 230),
    'saketa': Settlement(17900, 148, 132, 59, 910, 3840, 670, 1220, 700),
    'kausambi': Settlement(20500, 157, 149, 61, 1080, 4010, 710, 1360, 750),
    'pataliputra': Settlement(34700, 176, 161, 64, 1230, 5220, 970, 1860, 1100, 'large'),
    'campa': Settlement(15300, 151, 127, 57, 920, 3810, 560, 1030, 610),
    'huangzhong': Settlement(9400, 91, 63, 49, 570, 2610, 530, 1010, 560),
    'liangshao': Settlement(6700, 78, 44, 45, 440, 2080, 420, 820, 440),
    'zhangzhung': Settlement(4800, 58, 54, 46, 480, 1990, 300, 570, 320),
    # Gandhara, Bactria and the northern steppe.
    'purusa': Settlement(33800, 155, 181, 67, 1340, 4930, 1070, 2080, 1120, 'large'),
    'nagara': Settlement(12100, 121, 119, 56, 870, 3140, 510, 970, 550),
    'kabul': Settlement(10300, 99, 108, 54, 830, 2970, 490, 960, 520),
    'kapisa': Settlement(16100, 130, 143, 60, 1080, 3620, 650, 1290, 710),
    'balkh': Settlement(27500, 161, 163, 64, 1200, 4630, 930, 1850, 1030, 'large'),
    'emshi': Settlement(8900, 106, 78, 50, 640, 2710, 390, 720, 410),
    'termez': Settlement(15200, 133, 139, 58, 1010, 3530, 630, 1130, 640),
    'dalverzin': Settlement(11800, 123, 115, 55, 820, 3220, 480, 870, 520),
    'khovd': Settlement(5300, 67, 45, 45, 410, 1980, 330, 660, 350),
    'orkhon': Settlement(9700, 90, 59, 49, 530, 2640, 550, 1080, 580),
    'tuul': Settlement(8200, 83, 50, 47, 480, 2380, 500, 950, 530),
    'kerulen': Settlement(7600, 77, 49, 46, 450, 2250, 470, 940, 520),
    'selenga': Settlement(13500, 101, 68, 53, 650, 3260, 750, 1450, 820),
    'zhangbei': Settlement(14700, 105, 70, 52, 680, 3380, 810, 1530, 870),
    'ujjain': Settlement(25600, 150, 175, 65, 1300, 4460, 840, 1650, 920, 'large'),
    'paithan': Settlement(21900, 145, 159, 62, 1170, 4110, 770, 1500, 860),
    'vijayapuri': Settlement(14300, 128, 123, 57, 930, 3540, 600, 1120, 630),
    'merv': Settlement(26600, 164, 166, 64, 1280, 4710, 890, 1720, 970, 'large'),
    'khwarazm': Settlement(14600, 143, 113, 58, 890, 3600, 610, 1140, 680),
    'sogd': Settlement(22300, 142, 170, 63, 1340, 4130, 770, 1430, 820),
    'kangju': Settlement(16900, 124, 103, 56, 870, 3650, 790, 1490, 860),
    'dayuan': Settlement(19800, 153, 123, 60, 980, 3940, 800, 1560, 890),
}
