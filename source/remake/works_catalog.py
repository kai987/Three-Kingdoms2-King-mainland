"""Dated engineering proposals. Only dated facts belong in the chronicles.

The work seasons, concurrent local shifts, material lots and effects are model
inputs. See docs/historical-works.md for the evidence and accounting boundary.
"""
from typing import NamedTuple


class Plan(NamedTuple):
    city: str
    date: tuple
    title: tuple
    account: tuple
    source: str
    crew: int
    months: int
    timber: int
    iron: int
    tools: int
    effect: str
    gain: int

    @property
    def notice(self):
        return self.title[0]+'，可於軍議查閱工程簿。'

    @property
    def shifts(self):
        return self.crew * self.months * 3

    @property
    def materials(self):
        return dict(timber=self.timber, iron=self.iron, tools=self.tools)

    @property
    def grain(self):
        return (self.shifts + 19) // 20

    @property
    def fee(self):
        return (self.shifts + 299) // 300


PLANS = {
    'xuxia': Plan('yingchuan', (196, 11), ('許下屯田陂塘', '許下の屯田と溜池'),
        ('曹操在許下募民屯田。田間蓄水工程為推演，與屯田政令分計。',
         '曹操が許下で民を募って屯田を始めた。溜池は政策とは別に試算した。'),
        '三國志/卷01', 1800, 5, 3, 1, 3, 'land', 32),
    'shaopi': Plan('jiujiang', (202, 10), ('劉馥修芍陂', '劉馥の芍陂改修'),
        ('劉馥鎮合肥，興修芍陂、茹陂、七門、吳塘，灌溉稻田。工期按任內修繕估算。',
         '合肥を治めた劉馥は芍陂・茹陂・七門・呉塘を修め稲田を潤した。在任中の工事として試算。'),
        '三國志/卷15', 3200, 7, 5, 2, 4, 'land', 55),
    'tongque': Plan('wei', (210, 12), ('鄴城銅雀臺', '鄴の銅雀台'),
        ('建安十五年冬，曹操在鄴作銅爵臺。三臺分期營建。', '建安十五年冬、曹操が鄴で銅爵台を築く。三台は個別に造営。'),
        '三國志/卷01', 5000, 18, 12, 5, 5, 'court', 8),
    'shitou': Plan('danyang', (212, 4), ('建業石頭城', '建業の石頭城'),
        ('孫權城石頭，改秣陵為建業，據江岸形勝設防。', '孫権が石頭に城を築き、秣陵を建業と改め、長江の岸を固めた。'),
        '三國志/卷47', 4000, 10, 8, 5, 5, 'fort', 6),
    'ruxu': Plan('lujiang', (212, 10), ('濡須口築塢', '濡須口の砦'),
        ('呂蒙勸孫權夾水口立塢，扼守巢湖入江水道。', '呂蒙は孫権に水口を挟んで砦を設けるよう進言し、巣湖から長江への水路を守った。'),
        '三國志/卷54', 2500, 4, 7, 3, 3, 'fort', 5),
    'jinhu': Plan('wei', (213, 3), ('鄴城金虎臺', '鄴の金虎台'),
        ('金虎臺居銅雀臺以南，後稱金鳳臺。工程按南臺另估。', '銅雀台の南にある金虎台は後に金鳳台と呼ばれた。南台のみを計上。'),
        '水經注/10', 3500, 10, 9, 3, 4, 'court', 5),
    'bingjing': Plan('wei', (214, 6), ('鄴城冰井臺', '鄴の氷井台'),
        ('北臺設冰室、粟窖與鹽窖，儲冰及石炭以備不虞。', '北台には氷室、穀物や塩の貯蔵穴を設け、氷や石炭を備えた。'),
        '水經注/10', 4000, 12, 9, 4, 6, 'store', 5),
    'lingyun': Plan('henan', (221, 12), ('洛陽凌雲臺', '洛陽の凌雲台'),
        ('魏文帝時營建凌雲臺，與後來明帝大治洛陽宮分列。', '魏の文帝の時代に凌雲台を造営。後年の明帝による洛陽宮の工事と分ける。'),
        '三國志/卷02', 4500, 14, 11, 4, 5, 'court', 7),
    'dujiang': Plan('shujun', (227, 11), ('都江堰置官護堰', '都江堰の堰官と維持工事'),
        ('諸葛亮北征時，設堰官，徵丁一千二百人守護都安堰。本案計一季歲修。',
         '諸葛亮の北伐にあたり堰官を置き、一千二百人を堰の維持に充てた。一季の補修を計上。'),
        '水經注/33', 1200, 3, 4, 1, 2, 'land', 24),
    'chengguo': Plan('fufeng', (233, 2), ('成國渠與臨晉陂', '成国渠と臨晋陂'),
        ('《晉書》記司馬懿於青龍元年穿成國渠、築臨晉陂，溉田數千頃。兩工合計一次。', '『晋書』によれば、青龍元年に司馬懿が成国渠を開き臨晋陂を築き、数千頃を灌漑。両工事を一括計上。'),
        '晉書/卷001', 4000, 12, 7, 4, 6, 'land', 70),
    'hefei': Plan('hefei', (233, 5), ('滿寵築合肥新城', '満寵の合肥新城'),
        ('滿寵議在合肥城西三十里依險築城，使吳軍遠離水軍接應。', '満寵は合肥の西三十里に険阻な地を選び、呉軍を水軍から引き離す策を立てた。'),
        '三國志/卷26', 3600, 8, 8, 5, 5, 'fort', 8),
    'baoxie': Plan('hanzhong', (233, 11), ('褒斜棧道與斜谷邸閣', '褒斜道と斜谷の倉庫'),
        ('蜀軍曾以木牛運糧。建興十一年冬，集米斜谷口，修治邸閣，次年以流馬轉運。棧道工量推定，子午、儻駱另列備選。',
         '木牛を用いた蜀軍は建興十一年冬、斜谷口に米を集め倉庫を整え、翌年は流馬で運んだ。桟道工事は推計。子午・儻駱は別案。'),
        '三國志/卷33', 2600, 4, 9, 4, 3, 'road', 10),
    'ziwu': Plan('hanzhong', (233, 11), ('子午道備修', '子午道の補修案'),
        ('子午谷為秦嶺通道。備選推演，無同年大修記載。', '子午谷は秦嶺を越える経路。同年の大修理を示す記録はなく、仮想の案。'),
        '三國志/卷33', 2200, 7, 10, 4, 4, 'road', 10),
    'tangluo': Plan('hanzhong', (233, 11), ('儻駱道備修', '儻駱道の補修案'),
        ('駱谷亦通漢中。備選推演，按漢中轉運支線估工，未新增地圖道路。',
         '駱谷からも漢中に通じる。仮想の補修案として漢中の中継力のみを強化する。'),
        '三國志/卷33', 2000, 6, 8, 3, 4, 'road', 5),
    'luoyang': Plan('henan', (235, 4), ('曹叡大治洛陽宮', '曹叡の洛陽宮造営'),
        ('魏明帝營昭陽、太極殿及總章觀。徵役妨農，群臣屢諫。', '魏の明帝が昭陽・太極殿と総章観を造営。農時を失うとして臣下がたびたび諫めた。'),
        '三國志/卷03', 9000, 24, 24, 10, 10, 'court', 12),
    'huainan': Plan('jiujiang', (241, 10), ('鄧艾淮南屯田陂堨', '鄧艾の淮南屯田と堰'),
        ('鄧艾議淮南北分屯五萬人，且田且守。此處僅計田間陂堨，不重計漕渠。', '鄧艾は淮南・淮北で五万人による屯田と防備を提案。田の堰だけを計上し、運河は除く。'),
        '三國志/卷28', 6000, 15, 8, 5, 8, 'land', 75),
    'lexiang': Plan('nanjun', (270, 6), ('陸抗鎮樂鄉', '陸抗の楽郷駐屯'),
        ('陸抗督西陵、樂鄉等地，治樂鄉。據駐防推演修繕，非城池始建之年。', '陸抗が西陵などを督し楽郷に駐屯。築城年は断定せず、守備施設の補修を想定。'),
        '三國志/卷58', 2400, 6, 6, 3, 3, 'fort', 5),
    'xiling': Plan('yiling', (272, 12), ('西陵修治城圍', '西陵の城壁修復'),
        ('陸遜重視西陵門戶。步闡據城叛吳，陸抗圍城，克復後整修城防。', '陸遜が重視した西陵で歩闡が挙兵。陸抗は城を包囲し、奪還後に城壁を修復した。'),
        '三國志/卷58', 3000, 5, 6, 4, 4, 'fort', 6),
    'zhuge': Plan('yongchang', (225, 8), ('永昌諸葛堰', '永昌の諸葛堰'),
        ('據保山地方傳說擬案，築堰蓄水，供軍民飲用與灌溉。南征年為推演時點。',
         '保山の伝承をもとに南征の年に設定。堰を築き、飲用水と灌漑用水を確保する。'),
        '保山地方傳說', 1100, 5, 4, 1, 3, 'land', 26),
    'jiangzhou': Plan('bajun', (226, 5), ('李嚴築江州大城', '李厳の江州大城'),
        ('李嚴更築江州大城，周回十六里，分設郡縣倉。工期按移屯江州後估算。',
         '李厳が江州に周囲十六里の大城を築き倉を分けた。江州駐屯後の工期を推計。'),
        '華陽國志/卷一', 5600, 16, 14, 7, 8, 'fort', 7),
    'baidi': Plan('badong', (226, 6), ('永安白帝城江防', '永安・白帝城の江防'),
        ('李嚴移屯江州，留兵守永安。據此擬修夔門一帶江防，並非始築白帝城。',
         '李厳の江州移駐後も永安に守備兵が残った。白帝城の新築ではなく峡口の防備を想定。'),
        '三國志/卷40', 2300, 5, 6, 4, 4, 'fort', 5),
    'jiangroute': Plan('bajun', (226, 9), ('江州至永安清障', '江州から永安への航路整備'),
        ('依上游江防擬清理礙航漂木，整備縴道。李嚴穿山通水之議未成，此案只用既有江道。',
         '上流の流木除去と曳舟道の補修案。李厳の開削案は実現せず、既存の川筋だけを使う。'),
        '華陽國志/卷一', 1700, 4, 3, 3, 4, 'river', 15),
    'jiuli': Plan('shujun', (227, 2), ('重修成都九里堤', '成都・九里堤の修築'),
        ('依成都護城堤傳說擬定，修補城西北堤岸，防洪護田。確切修築年月未詳。',
         '成都の伝承をもとに西北の堤を補強し、田畑を洪水から守る。工事年月は推定。'),
        '成都地方傳說', 2400, 6, 6, 2, 5, 'land', 20),
    'shanhe': Plan('hanzhong', (227, 4), ('增築漢中山河堰', '漢中・山河堰の増築'),
        ('因漢中舊堰增築分水設施，灌溉前線屯田。開工時點依北駐漢中推定。',
         '漢中の旧堰に分水施設を加え屯田を潤す。着工時期は北伐の駐屯に合わせた推定。'),
        '漢中水利沿革', 2600, 8, 6, 3, 5, 'land', 46),
    'jinniu': Plan('zitong', (227, 6), ('整修金牛道', '金牛道の整備'),
        ('按北伐轉運需求擬修梓潼、葭萌至漢中的石徑與棧橋，並無同月大修的確證。',
         '北伐の輸送を想定し梓潼・葭萌から漢中までの石道と桟橋を修める。月は推定。'),
        '華陽國志/卷二', 3200, 8, 11, 4, 5, 'road', 10),
    'jianmen': Plan('jiameng', (227, 9), ('劍門關設防', '剣門関の防備'),
        ('據劍閣山險擬架棧設關，守葭萌以南入蜀要道。以北伐前整備推演。',
         '剣閣の険路に桟道と関を設け、葭萌の南を守る。北伐前の備えとして設定。'),
        '三國志/卷44', 2900, 8, 10, 5, 5, 'fort', 8),
    'qishan': Plan('tianshui', (228, 2), ('祁山堡增防', '祁山の砦の増強'),
        ('諸葛亮攻祁山，隴右震動。據戰事擬補堡壘，非祁山堡始建年月。',
         '諸葛亮が祁山を攻め隴右が動揺。戦況から砦の補強を想定し、創建年とはしない。'),
        '三國志/卷35', 1900, 4, 5, 3, 3, 'fort', 4),
    'jieting': Plan('tianshui', (228, 3), ('街亭守隘與護泉', '街亭の守備と水源確保'),
        ('張郃斷馬謖汲道，破蜀軍於街亭。據此擬加固山口與取水通道。',
         '張郃が馬謖の水路を断ち街亭で勝利。峠と水場への道を固める案。'),
        '三國志/卷17', 1400, 3, 4, 2, 3, 'fort', 3),
    'chian': Plan('hanzhong', (228, 5), ('赤岸府庫整備', '赤岸の府庫整備'),
        ('箕谷退軍後，趙雲請將餘絹收存赤岸府庫。據此擬補修庫舍，非新置府庫。',
         '箕谷の撤退後、趙雲は余った絹を赤岸に納めるよう求めた。既存の倉の補修を想定。'),
        '三國志/卷36', 1500, 5, 8, 3, 3, 'store', 3),
    'longyou': Plan('longxi', (228, 7), ('隴右諸城與烽候', '隴右の諸城と烽火台'),
        ('依隴右諸郡攻守形勢，擬整修隴西城圍、烽候與警戒據點。',
         '隴右の攻防から隴西の城壁・烽火台・見張り所を整える案。'),
        '三國志/卷17', 3300, 8, 9, 5, 6, 'fort', 7),
    'chencang': Plan('fufeng', (228, 10), ('郝昭備守陳倉', '郝昭の陳倉防備'),
        ('曹真料蜀軍將由陳倉出，遣郝昭等治城。工期依冬季攻城前備守推估。',
         '曹真は蜀軍の進路を予測し郝昭らに陳倉を修めさせた。冬の攻城前を想定。'),
        '三國志/卷09', 2800, 3, 8, 5, 4, 'fort', 7),
    'chencangroad': Plan('wudu', (229, 5), ('整修陳倉故道', '陳倉故道の整備'),
        ('按武都、故道方向的轉運需求擬修山道橋棧，與陳倉城防分計。',
         '武都方面の輸送に備え山道の橋を修繕する案。陳倉の城防とは別に計上。'),
        '三國志/卷35', 2400, 6, 9, 4, 5, 'road', 10),
    'repair': Plan('hanzhong', (234, 8), ('斜谷閣道搶修', '斜谷の桟道の応急修理'),
        ('魏延退軍焚閣道，楊儀等槎山通道。估列一月應急修復，不重收邸閣工費。',
         '魏延が桟道を焼き、楊儀らは山を切り開いた。応急復旧一か月分のみを計上。'),
        '三國志/卷40', 1800, 1, 5, 1, 3, 'road', 5),
    'chishan': Plan('danyang', (245, 4), ('句容赤山塘蓄水', '句容・赤山塘の貯水'),
        ('孫吳築塘灌田，亦為破崗瀆調蓄水源。按通渠時期估工，只計堤塘。',
         '呉の溜池は田を潤し破岡瀆の水も調節した。水路整備期に合わせ堤の費用だけを計上。'),
        '赤山湖灌溉工程', 3100, 9, 7, 3, 6, 'land', 42),
    'taichu': Plan('danyang', (247, 3), ('孫權改建太初宮', '孫権の太初宮改築'),
        ('赤烏十年二月徙南宮，三月改作。諸將州郡分役，徙武昌舊宮材瓦，次年三月告成。',
         '赤烏十年二月に南宮へ移り三月に改築を開始。諸将と州郡が分担し武昌の旧材瓦を転用、翌年三月に完成。'),
        '三國志/卷47', 4400, 12, 18, 5, 6, 'court', 8),
    'hanle': Plan('hanzhong', (258, 10), ('漢城、樂城深備', '漢城・楽城の縦深防御'),
        ('姜維議斂兵聚穀，退就漢、樂二城。依調防方案擬補城圍與軍倉。',
         '姜維は兵と穀物を集め漢城・楽城へ退く策を進言。守備の変更に合わせ城壁と倉を補修。'),
        '三國志/卷44', 4300, 10, 11, 6, 7, 'fort', 7),
    'yangan': Plan('hanzhong', (263, 4), ('陽安關口設防', '陽安関の守備'),
        ('姜維請分護陽安關口與陰平橋頭，後主未即施行。本案可提前備守關口。',
         '姜維は陽安関と陰平橋頭の分守を願ったが直ちには実施されなかった。関の防備を選べる。'),
        '三國志/卷44', 1700, 3, 5, 3, 3, 'fort', 4),
    'yinping': Plan('yinping', (263, 4), ('陰平橋頭設防', '陰平橋頭の守備'),
        ('據姜維分兵之請，另估陰平橋頭木柵與警哨。所列為備選，非已成工事。',
         '姜維の分守案により陰平の橋頭の柵と番所を別に試算。完成済みの施設ではない。'),
        '三國志/卷44', 1300, 2, 5, 2, 2, 'fort', 5),
    'zhaoming': Plan('danyang', (267, 6), ('孫皓營昭明宮', '孫晧の昭明宮造営'),
        ('《三國志》避諱作顯明宮。寶鼎二年六月起於太初宮東，廣築園囿土山，十二月移居。',
         '『三国志』では避諱して顕明宮と記す。宝鼎二年六月に太初宮の東で着工。庭園と築山を造り十二月に移った。'),
        '三國志/卷48', 12000, 6, 32, 12, 12, 'court', 10),
    'lianhu': Plan('danyang', (304, 4), ('曲阿後湖（練湖）', '曲阿後湖（練湖）'),
        ('西晉永興年間遏溪灌溉雲陽，後稱練湖。按今丹陽市位置列入建業方面的後續水利，月份推定。',
         '西晋の永興年間に渓流をせき止め雲陽を灌漑。後の練湖。建業方面の後続事業として月は推定。'),
        '鎮江水利遺產', 2700, 8, 6, 3, 5, 'land', 38),
}

# Only historically grounded episodes enter the calendar. Design alternatives
# remain buildable and receive a completion scene without inventing an annal.
OPTIONS = frozenset("ziwu tangluo zhuge baidi jiangroute jiuli shanhe jinniu jianmen longyou chencangroad yinping".split())
SOURCES = {
    '赤山湖灌溉工程': 'https://www.nju.edu.cn/info/1056/446991.htm',
    '鎮江水利遺產': 'https://www.jsxc.gov.cn/whwy/whcc/202510/t20251015_87126.shtml',
    '華陽國志/卷一': 'https://zh.wikisource.org/wiki/華陽國志_(四庫全書本)/全覽',
}
PLANS = dict(sorted(PLANS.items(), key=lambda item: item[1].date))
BY_CITY = {city: tuple(k for k, w in PLANS.items() if w.city == city)
           for city in {w.city for w in PLANS.values()}}
EVENTS = {'historical_works_' + k: w for k, w in PLANS.items() if k not in OPTIONS}


class Irrigation(NamedTuple):
    crop: int
    flood: int
    drought: int
    area: int


# Primary catchments. Risk and residual damage use the same relative percentages.
WATER = {
    'xuxia': Irrigation(4, 5, 10, 3), 'shaopi': Irrigation(8, 10, 20, 8),
    'zhuge': Irrigation(5, 0, 15, 3), 'jiuli': Irrigation(0, 20, 0, 2),
    'shanhe': Irrigation(6, 5, 15, 5), 'dujiang': Irrigation(8, 25, 30, 0),
    'chengguo': Irrigation(10, 0, 20, 10), 'huainan': Irrigation(12, 15, 30, 15),
    'chishan': Irrigation(6, 10, 15, 5), 'lianhu': Irrigation(5, 5, 15, 4),
}
# Partial reach is a design estimate, independent of later changes of ownership.
SECONDARY = {'shaopi': ('hefei',), 'huainan': ('hefei', 'runan')}
CATCHMENTS = {key: {PLANS[key].city: 100, **dict.fromkeys(SECONDARY.get(key, ()), 50)} for key in WATER}
WATER_BY_CITY = {city: tuple(key for key, reach in CATCHMENTS.items() if city in reach)
                 for city in set().union(*CATCHMENTS.values())}
LEGACY_WATER = frozenset(WATER) - {'xuxia', 'shaopi', 'huainan'}

# Existing route endpoints, never newly generated roads or changes to rivers.
ROADS = {
    ('fufeng', 'hanzhong'): ('baoxie', 'tangluo', 'repair'),
    ('hanzhong', 'jingzhao'): ('ziwu', 'tangluo'),
    ('fufeng', 'wudu'): ('chencangroad',),
    ('hanzhong', 'wudu'): ('chencangroad',),
    ('hanzhong', 'jiameng'): ('jinniu',),
    ('hanzhong', 'zitong'): ('jinniu',),
    ('jiameng', 'zitong'): ('jinniu',),
}
# A parallel natural river is not the canal fed by the reservoirs.
RIVERS = {
    'bajun:fuling:river': ('jiangroute',),
    'fuling:badong:river': ('jiangroute',),
    'danyang:wujun:pogang:river': ('chishan', 'lianhu'),
}
