/* Read-only event playback. Acknowledgements never become campaign commands. */
'use strict';
(function(root){
 const CITY_POPULATION_LIMIT=Number.MAX_SAFE_INTEGER;
 const RELOCATION_LOOT_LIMITS={gold:50000,grain:100000,treasure:99};
 const civilEntry=(typeof module==='object'&&module.exports?require('./portraits.js'):root.GamePortraits)?.civilEntry;
 const canals=typeof module==='object'&&module.exports?require('./map-canals.js'):root.GameCanals;
 const WORK_SCENES=Object.freeze({
 // BEGIN work-scenes
  xuxia:{"city":"yingchuan","title":["許下屯田陂塘","許下の屯田と溜池"],"gain":32,"effect":"land","water":{"crop":4,"flood":5,"drought":10,"area":3}},
  shaopi:{"city":"jiujiang","title":["劉馥修芍陂","劉馥の芍陂改修"],"gain":55,"effect":"land","water":{"crop":8,"flood":10,"drought":20,"area":8}},
  tongque:{"city":"wei","title":["鄴城銅雀臺","鄴の銅雀台"],"gain":8,"effect":"court"},
  shitou:{"city":"danyang","title":["建業石頭城","建業の石頭城"],"gain":6,"effect":"fort"},
  ruxu:{"city":"lujiang","title":["濡須口築塢","濡須口の砦"],"gain":5,"effect":"fort"},
  jinhu:{"city":"wei","title":["鄴城金虎臺","鄴の金虎台"],"gain":5,"effect":"court"},
  bingjing:{"city":"wei","title":["鄴城冰井臺","鄴の氷井台"],"gain":5,"effect":"store","storage":5},
  lingyun:{"city":"henan","title":["洛陽凌雲臺","洛陽の凌雲台"],"gain":7,"effect":"court"},
  zhuge:{"city":"yongchang","title":["永昌諸葛堰","永昌の諸葛堰"],"gain":26,"effect":"land","optional":true,"water":{"crop":5,"flood":0,"drought":15,"area":3}},
  jiangzhou:{"city":"bajun","title":["李嚴築江州大城","李厳の江州大城"],"gain":7,"effect":"fort"},
  baidi:{"city":"badong","title":["永安白帝城江防","永安・白帝城の江防"],"gain":5,"effect":"fort","optional":true},
  jiangroute:{"city":"bajun","title":["江州至永安清障","江州から永安への航路整備"],"gain":15,"effect":"river","optional":true},
  jiuli:{"city":"shujun","title":["重修成都九里堤","成都・九里堤の修築"],"gain":20,"effect":"land","optional":true,"water":{"crop":0,"flood":20,"drought":0,"area":2}},
  shanhe:{"city":"hanzhong","title":["增築漢中山河堰","漢中・山河堰の増築"],"gain":46,"effect":"land","optional":true,"water":{"crop":6,"flood":5,"drought":15,"area":5}},
  jinniu:{"city":"zitong","title":["整修金牛道","金牛道の整備"],"gain":10,"effect":"road","optional":true},
  jianmen:{"city":"jiameng","title":["劍門關設防","剣門関の防備"],"gain":8,"effect":"fort","optional":true},
  dujiang:{"city":"shujun","title":["都江堰置官護堰","都江堰の堰官と維持工事"],"gain":24,"effect":"land","water":{"crop":8,"flood":25,"drought":30,"area":0}},
  qishan:{"city":"tianshui","title":["祁山堡增防","祁山の砦の増強"],"gain":4,"effect":"fort"},
  jieting:{"city":"tianshui","title":["街亭守隘與護泉","街亭の守備と水源確保"],"gain":3,"effect":"fort"},
  chian:{"city":"hanzhong","title":["赤岸府庫整備","赤岸の府庫整備"],"gain":3,"effect":"store","storage":3},
  longyou:{"city":"longxi","title":["隴右諸城與烽候","隴右の諸城と烽火台"],"gain":7,"effect":"fort","optional":true},
  chencang:{"city":"fufeng","title":["郝昭備守陳倉","郝昭の陳倉防備"],"gain":7,"effect":"fort"},
  chencangroad:{"city":"wudu","title":["整修陳倉故道","陳倉故道の整備"],"gain":10,"effect":"road","optional":true},
  chengguo:{"city":"fufeng","title":["成國渠與臨晉陂","成国渠と臨晋陂"],"gain":70,"effect":"land","water":{"crop":10,"flood":0,"drought":20,"area":10}},
  hefei:{"city":"hefei","title":["滿寵築合肥新城","満寵の合肥新城"],"gain":8,"effect":"fort"},
  baoxie:{"city":"hanzhong","title":["褒斜棧道與斜谷邸閣","褒斜道と斜谷の倉庫"],"gain":10,"effect":"road"},
  ziwu:{"city":"hanzhong","title":["子午道備修","子午道の補修案"],"gain":10,"effect":"road","optional":true},
  tangluo:{"city":"hanzhong","title":["儻駱道備修","儻駱道の補修案"],"gain":5,"effect":"road","optional":true},
  repair:{"city":"hanzhong","title":["斜谷閣道搶修","斜谷の桟道の応急修理"],"gain":5,"effect":"road"},
  luoyang:{"city":"henan","title":["曹叡大治洛陽宮","曹叡の洛陽宮造営"],"gain":12,"effect":"court"},
  huainan:{"city":"jiujiang","title":["鄧艾淮南屯田陂堨","鄧艾の淮南屯田と堰"],"gain":75,"effect":"land","water":{"crop":12,"flood":15,"drought":30,"area":15}},
  chishan:{"city":"danyang","title":["句容赤山塘蓄水","句容・赤山塘の貯水"],"gain":42,"effect":"land","water":{"crop":6,"flood":10,"drought":15,"area":5}},
  taichu:{"city":"danyang","title":["孫權改建太初宮","孫権の太初宮改築"],"gain":8,"effect":"court"},
  hanle:{"city":"hanzhong","title":["漢城、樂城深備","漢城・楽城の縦深防御"],"gain":7,"effect":"fort"},
  yangan:{"city":"hanzhong","title":["陽安關口設防","陽安関の守備"],"gain":4,"effect":"fort"},
  yinping:{"city":"yinping","title":["陰平橋頭設防","陰平橋頭の守備"],"gain":5,"effect":"fort","optional":true},
  zhaoming:{"city":"danyang","title":["孫皓營昭明宮","孫晧の昭明宮造営"],"gain":10,"effect":"court"},
  lexiang:{"city":"nanjun","title":["陸抗鎮樂鄉","陸抗の楽郷駐屯"],"gain":5,"effect":"fort"},
  xiling:{"city":"yiling","title":["西陵修治城圍","西陵の城壁修復"],"gain":6,"effect":"fort"},
  lianhu:{"city":"danyang","title":["曲阿後湖（練湖）","曲阿後湖（練湖）"],"gain":38,"effect":"land","water":{"crop":5,"flood":5,"drought":15,"area":4}},
 // END work-scenes
 });
 const CHAPTER_TEXT=Object.freeze({
  ...canals?.chapters,
 // BEGIN public-works
  historical_works_xuxia:{"counts":[0,0,1],"front":false,"title":["許下屯田陂塘","許下の屯田と溜池"],"text":["曹操在許下募民屯田。田間蓄水工程為推演，與屯田政令分計。","曹操が許下で民を募って屯田を始めた。溜池は政策とは別に試算した。"],"sources":[["三國志/卷01","https://zh.wikisource.org/wiki/三國志/卷01"]],"works":{"crew":1800,"months":5,"gold":198,"grain":1350,"materials":{"timber":3,"iron":1,"tools":3}}},
  historical_works_shaopi:{"counts":[0,0,1],"front":false,"title":["劉馥修芍陂","劉馥の芍陂改修"],"text":["劉馥鎮合肥，興修芍陂、茹陂、七門、吳塘，灌溉稻田。工期按任內修繕估算。","合肥を治めた劉馥は芍陂・茹陂・七門・呉塘を修め稲田を潤した。在任中の工事として試算。"],"sources":[["三國志/卷15","https://zh.wikisource.org/wiki/三國志/卷15"]],"works":{"crew":3200,"months":7,"gold":399,"grain":3360,"materials":{"timber":5,"iron":2,"tools":4}}},
  historical_works_tongque:{"counts":[0,0,1],"front":false,"title":["鄴城銅雀臺","鄴の銅雀台"],"text":["建安十五年冬，曹操在鄴作銅爵臺。三臺分期營建。","建安十五年冬、曹操が鄴で銅爵台を築く。三台は個別に造営。"],"sources":[["三國志/卷01","https://zh.wikisource.org/wiki/三國志/卷01"]],"works":{"crew":5000,"months":18,"gold":1269,"grain":13500,"materials":{"timber":12,"iron":5,"tools":5}}},
  historical_works_shitou:{"counts":[0,0,1],"front":false,"title":["建業石頭城","建業の石頭城"],"text":["孫權城石頭，改秣陵為建業，據江岸形勝設防。","孫権が石頭に城を築き、秣陵を建業と改め、長江の岸を固めた。"],"sources":[["三國志/卷47","https://zh.wikisource.org/wiki/三國志/卷47"]],"works":{"crew":4000,"months":10,"gold":701,"grain":6000,"materials":{"timber":8,"iron":5,"tools":5}}},
  historical_works_ruxu:{"counts":[0,0,1],"front":false,"title":["濡須口築塢","濡須口の砦"],"text":["呂蒙勸孫權夾水口立塢，扼守巢湖入江水道。","呂蒙は孫権に水口を挟んで砦を設けるよう進言し、巣湖から長江への水路を守った。"],"sources":[["三國志/卷54","https://zh.wikisource.org/wiki/三國志/卷54"]],"works":{"crew":2500,"months":4,"gold":318,"grain":1500,"materials":{"timber":7,"iron":3,"tools":3}}},
  historical_works_jinhu:{"counts":[0,0,1],"front":false,"title":["鄴城金虎臺","鄴の金虎台"],"text":["金虎臺居銅雀臺以南，後稱金鳳臺。工程按南臺另估。","銅雀台の南にある金虎台は後に金鳳台と呼ばれた。南台のみを計上。"],"sources":[["水經注/10","https://zh.wikisource.org/wiki/水經注/10"]],"works":{"crew":3500,"months":10,"gold":614,"grain":5250,"materials":{"timber":9,"iron":3,"tools":4}}},
  historical_works_bingjing:{"counts":[0,0,1],"front":false,"title":["鄴城冰井臺","鄴の氷井台"],"text":["北臺設冰室、粟窖與鹽窖，儲冰及石炭以備不虞。","北台には氷室、穀物や塩の貯蔵穴を設け、氷や石炭を備えた。"],"sources":[["水經注/10","https://zh.wikisource.org/wiki/水經注/10"]],"works":{"crew":4000,"months":12,"gold":789,"grain":7200,"materials":{"timber":9,"iron":4,"tools":6}}},
  historical_works_lingyun:{"counts":[0,0,1],"front":false,"title":["洛陽凌雲臺","洛陽の凌雲台"],"text":["魏文帝時營建凌雲臺，與後來明帝大治洛陽宮分列。","魏の文帝の時代に凌雲台を造営。後年の明帝による洛陽宮の工事と分ける。"],"sources":[["三國志/卷02","https://zh.wikisource.org/wiki/三國志/卷02"]],"works":{"crew":4500,"months":14,"gold":961,"grain":9450,"materials":{"timber":11,"iron":4,"tools":5}}},
  historical_works_jiangzhou:{"counts":[0,0,1],"front":false,"title":["李嚴築江州大城","李厳の江州大城"],"text":["李嚴更築江州大城，周回十六里，分設郡縣倉。工期按移屯江州後估算。","李厳が江州に周囲十六里の大城を築き倉を分けた。江州駐屯後の工期を推計。"],"sources":[["華陽國志/卷一","https://zh.wikisource.org/wiki/華陽國志_(四庫全書本)/全覽"]],"works":{"crew":5600,"months":16,"gold":1377,"grain":13440,"materials":{"timber":14,"iron":7,"tools":8}}},
  historical_works_dujiang:{"counts":[0,0,1],"front":false,"title":["都江堰置官護堰","都江堰の堰官と維持工事"],"text":["諸葛亮北征時，設堰官，徵丁一千二百人守護都安堰。本案計一季歲修。","諸葛亮の北伐にあたり堰官を置き、一千二百人を堰の維持に充てた。一季の補修を計上。"],"sources":[["水經注/33","https://zh.wikisource.org/wiki/水經注/33"]],"works":{"crew":1200,"months":3,"gold":149,"grain":540,"materials":{"timber":4,"iron":1,"tools":2}}},
  historical_works_qishan:{"counts":[0,0,1],"front":false,"title":["祁山堡增防","祁山の砦の増強"],"text":["諸葛亮攻祁山，隴右震動。據戰事擬補堡壘，非祁山堡始建年月。","諸葛亮が祁山を攻め隴右が動揺。戦況から砦の補強を想定し、創建年とはしない。"],"sources":[["三國志/卷35","https://zh.wikisource.org/wiki/三國志/卷35"]],"works":{"crew":1900,"months":4,"gold":260,"grain":1140,"materials":{"timber":5,"iron":3,"tools":3}}},
  historical_works_jieting:{"counts":[0,0,1],"front":false,"title":["街亭守隘與護泉","街亭の守備と水源確保"],"text":["張郃斷馬謖汲道，破蜀軍於街亭。據此擬加固山口與取水通道。","張郃が馬謖の水路を断ち街亭で勝利。峠と水場への道を固める案。"],"sources":[["三國志/卷17","https://zh.wikisource.org/wiki/三國志/卷17"]],"works":{"crew":1400,"months":3,"gold":188,"grain":630,"materials":{"timber":4,"iron":2,"tools":3}}},
  historical_works_chian:{"counts":[0,0,1],"front":false,"title":["赤岸府庫整備","赤岸の府庫整備"],"text":["箕谷退軍後，趙雲請將餘絹收存赤岸府庫。據此擬補修庫舍，非新置府庫。","箕谷の撤退後、趙雲は余った絹を赤岸に納めるよう求めた。既存の倉の補修を想定。"],"sources":[["三國志/卷36","https://zh.wikisource.org/wiki/三國志/卷36"]],"works":{"crew":1500,"months":5,"gold":310,"grain":1125,"materials":{"timber":8,"iron":3,"tools":3}}},
  historical_works_chencang:{"counts":[0,0,1],"front":false,"title":["郝昭備守陳倉","郝昭の陳倉防備"],"text":["曹真料蜀軍將由陳倉出，遣郝昭等治城。工期依冬季攻城前備守推估。","曹真は蜀軍の進路を予測し郝昭らに陳倉を修めさせた。冬の攻城前を想定。"],"sources":[["三國志/卷09","https://zh.wikisource.org/wiki/三國志/卷09"]],"works":{"crew":2800,"months":3,"gold":373,"grain":1260,"materials":{"timber":8,"iron":5,"tools":4}}},
  historical_works_chengguo:{"counts":[0,0,1],"front":false,"title":["成國渠與臨晉陂","成国渠と臨晋陂"],"text":["《晉書》記司馬懿於青龍元年穿成國渠、築臨晉陂，溉田數千頃。兩工合計一次。","『晋書』によれば、青龍元年に司馬懿が成国渠を開き臨晋陂を築き、数千頃を灌漑。両工事を一括計上。"],"sources":[["晉書/卷001","https://zh.wikisource.org/wiki/晉書/卷001"]],"works":{"crew":4000,"months":12,"gold":755,"grain":7200,"materials":{"timber":7,"iron":4,"tools":6}}},
  historical_works_hefei:{"counts":[0,0,1],"front":false,"title":["滿寵築合肥新城","満寵の合肥新城"],"text":["滿寵議在合肥城西三十里依險築城，使吳軍遠離水軍接應。","満寵は合肥の西三十里に険阻な地を選び、呉軍を水軍から引き離す策を立てた。"],"sources":[["三國志/卷26","https://zh.wikisource.org/wiki/三國志/卷26"]],"works":{"crew":3600,"months":8,"gold":589,"grain":4320,"materials":{"timber":8,"iron":5,"tools":5}}},
  historical_works_baoxie:{"counts":[0,0,1],"front":false,"title":["褒斜棧道與斜谷邸閣","褒斜道と斜谷の倉庫"],"text":["蜀軍曾以木牛運糧。建興十一年冬，集米斜谷口，修治邸閣，次年以流馬轉運。棧道工量推定，子午、儻駱另列備選。","木牛を用いた蜀軍は建興十一年冬、斜谷口に米を集め倉庫を整え、翌年は流馬で運んだ。桟道工事は推計。子午・儻駱は別案。"],"sources":[["三國志/卷33","https://zh.wikisource.org/wiki/三國志/卷33"]],"works":{"crew":2600,"months":4,"gold":377,"grain":1560,"materials":{"timber":9,"iron":4,"tools":3}}},
  historical_works_repair:{"counts":[0,0,1],"front":false,"title":["斜谷閣道搶修","斜谷の桟道の応急修理"],"text":["魏延退軍焚閣道，楊儀等槎山通道。估列一月應急修復，不重收邸閣工費。","魏延が桟道を焼き、楊儀らは山を切り開いた。応急復旧一か月分のみを計上。"],"sources":[["三國志/卷40","https://zh.wikisource.org/wiki/三國志/卷40"]],"works":{"crew":1800,"months":1,"gold":160,"grain":270,"materials":{"timber":5,"iron":1,"tools":3}}},
  historical_works_luoyang:{"counts":[0,0,1],"front":false,"title":["曹叡大治洛陽宮","曹叡の洛陽宮造営"],"text":["魏明帝營昭陽、太極殿及總章觀。徵役妨農，群臣屢諫。","魏の明帝が昭陽・太極殿と総章観を造営。農時を失うとして臣下がたびたび諫めた。"],"sources":[["三國志/卷03","https://zh.wikisource.org/wiki/三國志/卷03"]],"works":{"crew":9000,"months":24,"gold":2898,"grain":32400,"materials":{"timber":24,"iron":10,"tools":10}}},
  historical_works_huainan:{"counts":[0,0,1],"front":false,"title":["鄧艾淮南屯田陂堨","鄧艾の淮南屯田と堰"],"text":["鄧艾議淮南北分屯五萬人，且田且守。此處僅計田間陂堨，不重計漕渠。","鄧艾は淮南・淮北で五万人による屯田と防備を提案。田の堰だけを計上し、運河は除く。"],"sources":[["三國志/卷28","https://zh.wikisource.org/wiki/三國志/卷28"]],"works":{"crew":6000,"months":15,"gold":1237,"grain":13500,"materials":{"timber":8,"iron":5,"tools":8}}},
  historical_works_chishan:{"counts":[0,0,1],"front":false,"title":["句容赤山塘蓄水","句容・赤山塘の貯水"],"text":["孫吳築塘灌田，亦為破崗瀆調蓄水源。按通渠時期估工，只計堤塘。","呉の溜池は田を潤し破岡瀆の水も調節した。水路整備期に合わせ堤の費用だけを計上。"],"sources":[["赤山湖灌溉工程","https://www.nju.edu.cn/info/1056/446991.htm"]],"works":{"crew":3100,"months":9,"gold":533,"grain":4185,"materials":{"timber":7,"iron":3,"tools":6}}},
  historical_works_taichu:{"counts":[0,0,1],"front":false,"title":["孫權改建太初宮","孫権の太初宮改築"],"text":["赤烏十年二月徙南宮，三月改作。諸將州郡分役，徙武昌舊宮材瓦，次年三月告成。","赤烏十年二月に南宮へ移り三月に改築を開始。諸将と州郡が分担し武昌の旧材瓦を転用、翌年三月に完成。"],"sources":[["三國志/卷47","https://zh.wikisource.org/wiki/三國志/卷47"]],"works":{"crew":4400,"months":12,"gold":1011,"grain":7920,"materials":{"timber":18,"iron":5,"tools":6}}},
  historical_works_hanle:{"counts":[0,0,1],"front":false,"title":["漢城、樂城深備","漢城・楽城の縦深防御"],"text":["姜維議斂兵聚穀，退就漢、樂二城。依調防方案擬補城圍與軍倉。","姜維は兵と穀物を集め漢城・楽城へ退く策を進言。守備の変更に合わせ城壁と倉を補修。"],"sources":[["三國志/卷44","https://zh.wikisource.org/wiki/三國志/卷44"]],"works":{"crew":4300,"months":10,"gold":827,"grain":6450,"materials":{"timber":11,"iron":6,"tools":7}}},
  historical_works_yangan:{"counts":[0,0,1],"front":false,"title":["陽安關口設防","陽安関の守備"],"text":["姜維請分護陽安關口與陰平橋頭，後主未即施行。本案可提前備守關口。","姜維は陽安関と陰平橋頭の分守を願ったが直ちには実施されなかった。関の防備を選べる。"],"sources":[["三國志/卷44","https://zh.wikisource.org/wiki/三國志/卷44"]],"works":{"crew":1700,"months":3,"gold":235,"grain":765,"materials":{"timber":5,"iron":3,"tools":3}}},
  historical_works_zhaoming:{"counts":[0,0,1],"front":false,"title":["孫皓營昭明宮","孫晧の昭明宮造営"],"text":["《三國志》避諱作顯明宮。寶鼎二年六月起於太初宮東，廣築園囿土山，十二月移居。","『三国志』では避諱して顕明宮と記す。宝鼎二年六月に太初宮の東で着工。庭園と築山を造り十二月に移った。"],"sources":[["三國志/卷48","https://zh.wikisource.org/wiki/三國志/卷48"]],"works":{"crew":12000,"months":6,"gold":1660,"grain":10800,"materials":{"timber":32,"iron":12,"tools":12}}},
  historical_works_lexiang:{"counts":[0,0,1],"front":false,"title":["陸抗鎮樂鄉","陸抗の楽郷駐屯"],"text":["陸抗督西陵、樂鄉等地，治樂鄉。據駐防推演修繕，非城池始建之年。","陸抗が西陵などを督し楽郷に駐屯。築城年は断定せず、守備施設の補修を想定。"],"sources":[["三國志/卷58","https://zh.wikisource.org/wiki/三國志/卷58"]],"works":{"crew":2400,"months":6,"gold":345,"grain":2160,"materials":{"timber":6,"iron":3,"tools":3}}},
  historical_works_xiling:{"counts":[0,0,1],"front":false,"title":["西陵修治城圍","西陵の城壁修復"],"text":["陸遜重視西陵門戶。步闡據城叛吳，陸抗圍城，克復後整修城防。","陸遜が重視した西陵で歩闡が挙兵。陸抗は城を包囲し、奪還後に城壁を修復した。"],"sources":[["三國志/卷58","https://zh.wikisource.org/wiki/三國志/卷58"]],"works":{"crew":3000,"months":5,"gold":384,"grain":2250,"materials":{"timber":6,"iron":4,"tools":4}}},
  historical_works_lianhu:{"counts":[0,0,1],"front":false,"title":["曲阿後湖（練湖）","曲阿後湖（練湖）"],"text":["西晉永興年間遏溪灌溉雲陽，後稱練湖。按今丹陽市位置列入建業方面的後續水利，月份推定。","西晋の永興年間に渓流をせき止め雲陽を灌漑。後の練湖。建業方面の後続事業として月は推定。"],"sources":[["鎮江水利遺產","https://www.jsxc.gov.cn/whwy/whcc/202510/t20251015_87126.shtml"]],"works":{"crew":2700,"months":8,"gold":441,"grain":3240,"materials":{"timber":6,"iron":3,"tools":5}}},
 // END public-works
 // BEGIN history-arc
  historical_arc_scarves:{"counts":[2,2,2],"front":false,"title":["黃巾舉事","黄巾の蜂起"],"text":["張角以太平道聯絡各地，事洩後各方提前起兵。","張角は太平道の信徒を各地で組織し、発覚を機に一斉に挙兵した。"],"alternative":["分散部眾，避開廣宗決戰","兵を分けて広宗の決戦を避ける"],"effect":["依史勢推進 · 士氣 +10 · 外交 -8","史実に沿って進める · 士気 +10 · 外交 -8"],"sources":[["後漢書/卷71","https://zh.wikisource.org/zh-hant/後漢書/卷71"]]},
  historical_arc_zhuo:{"counts":[1,4,1],"front":false,"title":["涿郡募義","涿郡の義勇兵"],"text":["張世平、蘇雙販馬至涿，資助劉備聚眾。關羽、張飛早年追隨，簡雍與劉備少相識。二月同聚為劇本推定。","馬商の張世平と蘇双が涿で劉備の挙兵を援助した。早くから従った関羽・張飛と旧友の簡雍が2月にそろうのは本作の設定。"],"alternative":["留守鄉里，暫緩應募","郷里を守り、出陣を見送る"],"effect":["聚眾扶漢 · 士氣 +6","義勇兵を募る · 士気 +6"],"sources":[["三國志/卷32","https://zh.wikisource.org/zh-hant/三國志/卷32"],["三國志/卷36","https://zh.wikisource.org/zh-hant/三國志/卷36"],["三國志/卷38","https://zh.wikisource.org/zh-hant/三國志/卷38"]],"opening":{"year":184,"month":2,"sides":["shu"],"cities":["fanyang"],"people":["san14-candidate-0952","san14-candidate-0147","san14-candidate-0656","san14-candidate-0185"],"morale":6,"relation":0}},
  historical_arc_zoujing:{"counts":[2,2,2],"front":false,"title":["從鄒靖討黃巾","鄒靖に従い黄巾を討つ"],"text":["劉備率部眾隨校尉鄒靖討黃巾。三月會師為推定，行軍與勝負由本局決定。","劉備は配下を率い、校尉の鄒靖に従って黄巾を討った。3月の合流は推定で、進軍と勝敗は本作の戦況による。"],"alternative":["固守涿縣，不赴軍前","涿県にとどまり、援軍を見送る"],"effect":["應校尉之召 · 外交 +10","校尉の招きに応じる · 外交 +10"],"sources":[["三國志/卷32","https://zh.wikisource.org/zh-hant/三國志/卷32"]],"opening":{"year":184,"month":3,"sides":["shu","han"],"cities":["fanyang","yan"],"people":["san14-candidate-0952","san14-candidate-0472"],"morale":0,"relation":10}},
  historical_arc_guangyang:{"counts":[1,0,1],"front":false,"title":["廣陽黃巾起事","広陽黄巾の蜂起"],"text":["中平元年四月，廣陽黃巾殺幽州刺史郭勳與太守劉衞。史書未言張角據薊，城防仍由守軍掌握。","中平元年4月、広陽の黄巾勢が幽州刺史の郭勲と太守の劉衛を殺害した。張角の薊占領は史料に見えず、守備兵は引き続き城を守る。"],"alternative":["先護官署，疏散吏民","先に官衙を守り、住民を避難させる"],"effect":["州郡長官遇害 · 士氣 -6","刺史と太守を失う · 士気 -6"],"sources":[["後漢書/卷8","https://zh.wikisource.org/zh-hant/後漢書/卷8"]],"opening":{"year":184,"month":4,"sides":["han"],"cities":["yan"],"people":[],"morale":-6,"relation":0}},
  historical_arc_zhoumu:{"counts":[1,2,1],"front":false,"title":["改置州牧","州牧の設置"],"text":["劉焉建議重用州牧。中平五年，朝廷以劉焉牧益州、劉虞牧幽州。本作以三月議政為節點，任命不直接改動城主。","劉焉は州牧の権限強化を進言した。中平5年、朝廷は劉焉を益州牧、劉虞を幽州牧に任じた。本作は3月の評議を描き、都市の所属は変えない。"],"alternative":["暫留刺史舊制","当面は刺史の制度を保つ"],"effect":["採納州牧之議","州牧の設置を認める"],"sources":[["後漢書/卷75","https://zh.wikisource.org/zh-hant/後漢書/卷75"],["後漢書/卷8","https://zh.wikisource.org/zh-hant/後漢書/卷8"]],"opening":{"year":188,"month":3,"sides":["han"],"cities":["henan"],"people":["san14-candidate-0925","san14-candidate-0932"],"morale":0,"relation":0}},
  historical_arc_guangzong:{"counts":[2,2,2],"front":false,"title":["廣宗圍城","広宗包囲"],"text":["漢軍圍攻廣宗。皇甫嵩後來趁守軍鬆懈，在夜間進兵。","漢軍は広宗を包囲し、皇甫嵩は守備の隙を突いて夜襲した。"],"alternative":["轉移糧秣，守住營寨","兵糧を移して陣を固める"],"effect":["本城損失現糧 20% · 士氣 -6 · 外交 -8","対象都市の兵糧を 20% 失う · 士気 -6 · 外交 -8"],"sources":[["後漢書/卷71","https://zh.wikisource.org/zh-hant/後漢書/卷71"]]},
  historical_arc_zhangjue:{"counts":[1,1,1],"front":false,"title":["張角病逝","張角の病没"],"text":["漢軍攻破廣宗時，張角已病逝，張梁戰死。確切病逝月份未詳。","広宗陥落時には張角はすでに病没し、張梁は戦死した。病没月は不明。"],"alternative":["延醫，暫緩交權","医師を招き代替わりを延期"],"effect":["張角身亡，所部歸入預備兵 · 士氣 -6","張角が死亡し配下は予備兵に移る · 士気 -6"],"sources":[["後漢書/卷71","https://zh.wikisource.org/zh-hant/後漢書/卷71"]]},
  historical_arc_hejin:{"counts":[1,1,1],"front":false,"title":["何進遇害","何進の暗殺"],"text":["何進謀誅宦官，入宮後遭張讓等人伏殺。","宦官を排除しようとした何進は宮中で張譲らに殺された。"],"alternative":["拒絕單獨入宮","単身での参内を拒む"],"effect":["何進身亡，所部歸入預備兵 · 士氣 -6","何進が死亡し配下は予備兵に移る · 士気 -6"],"sources":[["後漢書/卷69","https://zh.wikisource.org/zh-hant/後漢書/卷69"]]},
  historical_arc_eunuchs:{"counts":[1,0,1],"front":false,"title":["十常侍之亂","十常侍の乱"],"text":["袁紹等攻入宮省，張讓等挾少帝與陳留王出逃。","袁紹らが宮中に攻め入り、張譲らは少帝と陳留王を連れて逃れた。"],"alternative":["封鎖宮門，先護二王","宮門を固め二人を保護"],"effect":["依史勢推進 · 士氣 -10","史実に沿って進める · 士気 -10"],"sources":[["後漢書/卷69","https://zh.wikisource.org/zh-hant/後漢書/卷69"]]},
  historical_arc_capital:{"counts":[2,1,2],"front":false,"title":["董卓入洛","董卓の入洛"],"text":["董卓迎帝還洛，收編何進舊部，掌握朝政。","董卓は皇帝を迎え、何進の旧兵を吸収し朝廷を掌握した。"],"alternative":["拒西涼軍入城","西涼軍の入城を拒否"],"effect":["依史勢推進 · 士氣 -10 · 外交 -8","史実に沿って進める · 士気 -10 · 外交 -8"],"sources":[["三國志/卷06","https://zh.wikisource.org/zh-hant/三國志/卷06"]]},
  historical_arc_lubu:{"counts":[1,3,1],"front":false,"title":["王允與呂布誅董卓","王允と呂布の董卓誅殺"],"text":["王允與呂布密謀，董卓入未央宮時遇伏身亡。","王允と呂布が謀り、董卓は未央宮に入る際に討たれた。"],"alternative":["查驗宿衛，護送董卓","近衛兵を調べ董卓を護衛"],"effect":["董卓身亡，王允主持朝政 · 士氣 -6","董卓が死去し王允が朝政を執る · 士気 -6"],"sources":[["三國志/卷06","https://zh.wikisource.org/zh-hant/三國志/卷06"]]},
  historical_arc_changan:{"counts":[1,3,1],"front":false,"title":["李傕郭汜反攻長安","李傕と郭汜の長安攻め"],"text":["李傕、郭汜等收聚涼州兵反攻，呂布敗走，王允遇害。","李傕と郭汜らは涼州兵を集めて反撃し、呂布は敗走、王允は殺された。"],"alternative":["赦免涼州舊部","涼州軍を赦免する"],"effect":["王允身亡，李傕掌權 · 士氣 -6","王允が死去し李傕が実権を握る · 士気 -6"],"sources":[["三國志/卷06","https://zh.wikisource.org/zh-hant/三國志/卷06"]]},
  historical_arc_sunce:{"counts":[1,2,1],"front":false,"title":["孫策遇刺","孫策襲撃"],"text":["孫策出獵，遭許貢門客襲擊。臨終前將江東託付孫權。","狩りに出た孫策は許貢の食客に襲われ、死に臨んで江東を孫権に託した。"],"alternative":["增派護衛，取消獨獵","護衛を増やし単独の狩りを中止"],"effect":["孫策身亡，孫權繼位 · 士氣 -6","孫策が死去し孫権が継ぐ · 士気 -6"],"sources":[["三國志/卷46","https://zh.wikisource.org/zh-hant/三國志/卷46"]]},
  historical_arc_sunquan:{"counts":[1,1,1],"front":false,"title":["孫權繼領江東","孫権、江東を継ぐ"],"text":["張昭、周瑜等輔佐孫權，江東諸將漸次歸心。","張昭や周瑜らが孫権を支え、江東の諸将はしだいに従った。"],"alternative":["開府厚賞部曲","諸将と兵を厚く報いる"],"effect":["依史勢推進 · 士氣 +8","史実に沿って進める · 士気 +8"],"sources":[["三國志/卷47","https://zh.wikisource.org/zh-hant/三國志/卷47"]]},
  historical_arc_xuyou:{"counts":[2,3,2],"front":false,"title":["許攸夜奔曹營","許攸、曹操の陣へ"],"text":["許攸離開袁紹，向曹操指出烏巢糧屯的弱點。","袁紹を離れた許攸は、烏巣の兵糧庫の弱点を曹操に告げた。"],"alternative":["安撫許攸，封鎖糧報","許攸を慰留し糧庫の情報を守る"],"effect":["許攸轉投曹操 · 士氣 -5 · 外交 -8","許攸が曹操に仕える · 士気 -5 · 外交 -8"],"sources":[["三國志/卷01","https://zh.wikisource.org/zh-hant/三國志/卷01"]]},
  historical_arc_wuchao:{"counts":[2,3,2],"front":false,"title":["夜襲烏巢","烏巣夜襲"],"text":["曹操親率輕兵夜襲淳于瓊糧營，袁軍軍心動搖。","曹操は自ら軽装兵を率いて淳于瓊の糧営を襲い、袁軍は動揺した。"],"alternative":["分倉設伏，保住軍糧","兵糧を分散し伏兵を置く"],"effect":["本城損失現糧 40% · 士氣 -6 · 外交 -8","対象都市の兵糧を 40% 失う · 士気 -6 · 外交 -8"],"sources":[["三國志/卷01","https://zh.wikisource.org/zh-hant/三國志/卷01"]]},
  historical_arc_huang:{"counts":[2,3,2],"front":false,"title":["黃蓋詐降","黄蓋の偽降"],"text":["黃蓋見曹軍船艦相連，建議火攻，先以書信詐降。","曹軍の船が連なるのを見た黄蓋は火攻めを提案し、偽りの降書を送った。"],"alternative":["放棄火計，整軍固守","火計を見送り守りを固める"],"effect":["依史勢推進 · 士氣 +5 · 外交 -8","史実に沿って進める · 士気 +5 · 外交 -8"],"sources":[["三國志/卷54","https://zh.wikisource.org/zh-hant/三國志/卷54"]]},
  historical_arc_fire:{"counts":[2,3,2],"front":false,"title":["火燒赤壁","赤壁の火攻め"],"text":["黃蓋以蒙衝載薪灌油，乘風縱火，火勢延及岸上營寨。","黄蓋は薪と油を積んだ船を風に乗せ、炎は岸の陣営にまで広がった。"],"alternative":["解開船陣，設哨攔舟","船を離し哨船で迎撃"],"effect":["本城損失現糧 35% · 士氣 -6 · 外交 -8","対象都市の兵糧を 35% 失う · 士気 -6 · 外交 -8"],"sources":[["三國志/卷54","https://zh.wikisource.org/zh-hant/三國志/卷54"]]},
  historical_arc_white:{"counts":[2,2,2],"front":false,"title":["呂蒙白衣渡江","呂蒙の白衣渡江"],"text":["呂蒙讓精兵扮作商旅收取沿江哨所，直抵南郡。","呂蒙は精兵を商人に扮させて川沿いの見張りを押さえ、南郡に迫った。"],"alternative":["查驗商舟，加固江防","商船を検め川岸を警備"],"effect":["本城損失現糧 20% · 士氣 -6 · 外交 -8","対象都市の兵糧を 20% 失う · 士気 -6 · 外交 -8"],"sources":[["三國志/卷54","https://zh.wikisource.org/zh-hant/三國志/卷54"]]},
  historical_arc_maicheng:{"counts":[2,2,2],"front":false,"title":["關羽敗走麥城","関羽、麦城へ退く"],"text":["江陵失守，關羽退往麥城，突圍時在臨沮一帶被俘。","江陵を失った関羽は麦城へ退き、脱出の際に臨沮付近で捕らえられた。"],"alternative":["開山路，接應關羽","間道を開き関羽を救援"],"effect":["關羽身亡，所部歸入預備兵 · 士氣 -6 · 外交 -8","関羽が死亡し配下は予備兵に移る · 士気 -6 · 外交 -8"],"sources":[["三國志/卷54","https://zh.wikisource.org/zh-hant/三國志/卷54"]]},
  historical_arc_wei:{"counts":[1,1,1],"front":false,"title":["曹丕代漢","曹丕の受禅"],"text":["漢獻帝禪位，曹丕於繁陽受禪，改元黃初。","献帝から帝位を譲られた曹丕は繁陽で即位し、黄初と改元した。"],"alternative":["暫奉漢室，撥錢安民","漢室を奉じ民を慰撫"],"effect":["依史勢推進 · 士氣 +10","史実に沿って進める · 士気 +10"],"sources":[["三國志/卷02","https://zh.wikisource.org/zh-hant/三國志/卷02"]]},
  historical_arc_xiyu:{"counts":[1,1,1],"front":false,"title":["西域通使與長史府復置","西域との通交と長史府の再置"],"text":["黃初三年二月，鄯善、龜茲、于闐遣使奉獻，曹丕遣使撫勞。本作以此為西域長史府復置、由柳中移治海頭的分期，遷治確月未詳。","黄初三年二月、鄯善・亀茲・于闐の使節が貢物を献じ、曹丕は返使を送った。本作ではこの通交を西域長史府の再置と柳中から海頭への移転の節目とする。移転の正確な時期は不明。"],"alternative":["暫緩遣使，先整修河西驛路","返使を見送り、河西の駅路を整える"],"effect":["遣使撫勞西域三國 · 城池歸屬不變","西域三国に返使を送る · 都市の所属は変わらない"],"sources":[["三國志/卷02","https://zh.wikisource.org/zh-hant/三國志/卷02"],["後漢書/卷88","https://zh.wikisource.org/zh-hant/後漢書/卷88"]],"intro":["鄯善、龜茲、于闐的使者越過流沙，帶著方物來到洛陽。西域久未通使，今可遣使回訪，重開往來。陛下意下如何？","鄯善・亀茲・于闐の使節が砂漠を越え、貢物を携えて洛陽に参りました。西域との往来は久しく途絶えております。今こそ返使をお送りになってはいかがでしょうか。"]},
  historical_arc_han:{"counts":[1,2,1],"front":false,"title":["劉備成都稱帝","劉備、成都で即位"],"text":["劉備在成都即皇帝位，延續漢號，改元章武。","成都で即位した劉備は漢の国号を継ぎ、章武と改元した。"],"alternative":["緩議尊號，先安巴蜀","即位を延期し巴蜀を安定"],"effect":["依史勢推進 · 士氣 +10","史実に沿って進める · 士気 +10"],"sources":[["三國志/卷32","https://zh.wikisource.org/zh-hant/三國志/卷32"]]},
  historical_arc_wu:{"counts":[1,1,1],"front":false,"title":["孫權武昌稱帝","孫権、武昌で即位"],"text":["孫權在武昌即皇帝位，改元黃龍，後遷都建業。","武昌で即位した孫権は黄龍と改元し、のちに建業へ遷都した。"],"alternative":["暫守王號，整頓水軍","王号を保ち水軍を整備"],"effect":["依史勢推進 · 士氣 +10","史実に沿って進める · 士気 +10"],"sources":[["三國志/卷47","https://zh.wikisource.org/zh-hant/三國志/卷47"]]},
  historical_arc_baidi:{"counts":[1,3,2],"front":false,"title":["白帝託孤","白帝城の遺託"],"text":["劉備病篤於永安，託孤諸葛亮，以李嚴為副。","永安で病に伏した劉備は諸葛亮に後事を託し、李厳を副とした。"],"alternative":["延醫留駕，暫緩託孤","療養を優先し委任を延期"],"effect":["劉備病逝，劉禪繼位 · 士氣 -6","劉備が死去し劉禅が継ぐ · 士気 -6"],"sources":[["三國志/卷32","https://zh.wikisource.org/zh-hant/三國志/卷32"]]},
  historical_arc_jieting:{"counts":[2,3,2],"front":false,"title":["街亭失守","街亭の敗戦"],"text":["馬謖違背部署，在街亭被張郃擊敗，蜀軍退回漢中。","馬謖は指示に背き街亭で張郃に敗れ、蜀軍は漢中へ退いた。"],"alternative":["當道下寨，守住水源","街道に陣を敷き水源を守る"],"effect":["本城損失現糧 25% · 士氣 -6 · 外交 -8","対象都市の兵糧を 25% 失う · 士気 -6 · 外交 -8"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_masu:{"counts":[1,2,1],"front":false,"title":["諸葛亮治馬謖之罪","馬謖の軍律違反"],"text":["《諸葛亮傳》記戮謖謝眾，《馬良傳》亦記下獄物故，本作採軍法處死一說。","諸葛亮伝には処刑、馬良伝には獄死とある。本作では軍律による処刑を採る。"],"alternative":["赦其死罪，留用馬謖","死罪を免じ馬謖を留める"],"effect":["馬謖身亡，所部歸入預備兵 · 士氣 -6","馬謖が死亡し配下は予備兵に移る · 士気 -6"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_wuzhang:{"counts":[1,1,1],"front":false,"title":["諸葛亮病逝五丈原","諸葛亮、五丈原で病没"],"text":["諸葛亮與魏軍相持百餘日，病逝軍中。","魏軍と百日余り対峙した諸葛亮は陣中で病没した。"],"alternative":["提早撤軍，延醫休養","早く撤兵し療養させる"],"effect":["諸葛亮身亡，所部歸入預備兵 · 士氣 -6","諸葛亮が死亡し配下は予備兵に移る · 士気 -6"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_weiyan:{"counts":[1,2,1],"front":false,"title":["魏延與楊儀之爭","魏延と楊儀の対立"],"text":["退軍時魏延、楊儀互相表奏謀反。魏延部眾離散，馬岱追斬魏延。","撤退中に魏延と楊儀は互いに反逆を訴え、兵を失った魏延は馬岱に斬られた。"],"alternative":["分道撤軍，調解二將","別路で撤兵させ両将を仲裁"],"effect":["魏延身亡，所部歸入預備兵 · 士氣 -6","魏延が死亡し配下は予備兵に移る · 士気 -6"],"sources":[["三國志/卷40","https://zh.wikisource.org/zh-hant/三國志/卷40"]]},
  historical_arc_wangling:{"counts":[1,2,1],"front":false,"title":["淮南一叛・王凌之謀","淮南一叛・王凌の計画"],"text":["王凌謀立楚王曹彪，司馬懿沿水路疾進，王凌迎降。","楚王曹彪の擁立を図った王凌は、司馬懿の急進を受けて降伏した。"],"alternative":["以詔安撫淮南諸軍","詔で淮南の諸軍を慰撫"],"effect":["本城損失現糧 10% · 士氣 -6","対象都市の兵糧を 10% 失う · 士気 -6"],"sources":[["三國志/卷28","https://zh.wikisource.org/zh-hant/三國志/卷28"]]},
  historical_arc_guanqiu:{"counts":[1,3,1],"front":false,"title":["淮南二叛・毌丘儉文欽起兵","淮南二叛・毌丘倹と文欽"],"text":["毌丘儉、文欽自壽春舉兵討司馬師，兵敗後文欽奔吳。","毌丘倹と文欽は寿春で司馬師討伐の兵を挙げ、敗れた文欽は呉に逃れた。"],"alternative":["撤回徵令，分兵駐防","召還を撤回し分駐させる"],"effect":["本城損失現糧 15% · 士氣 -6","対象都市の兵糧を 15% 失う · 士気 -6"],"sources":[["三國志/卷28","https://zh.wikisource.org/zh-hant/三國志/卷28"]]},
  historical_arc_dan:{"counts":[1,2,1],"front":false,"title":["淮南三叛・壽春之圍","淮南三叛・寿春包囲"],"text":["諸葛誕據壽春求援於吳，司馬昭長圍其城，翌年城破。","寿春に拠った諸葛誕は呉に救援を求めた。司馬昭が包囲し翌年陥落した。"],"alternative":["留任諸葛誕，餉軍安眾","諸葛誕を留任させて軍を慰撫"],"effect":["本城損失現糧 25% · 士氣 -6","対象都市の兵糧を 25% 失う · 士気 -6"],"sources":[["三國志/卷28","https://zh.wikisource.org/zh-hant/三國志/卷28"]]},
  historical_arc_sima:{"counts":[1,1,1],"front":false,"title":["司馬氏掌政","司馬氏の執政"],"text":["高平陵之變後，曹爽一黨覆滅，司馬氏掌握魏廷大權。","高平陵の変で曹爽一派が失脚し、司馬氏が魏の実権を握った。"],"alternative":["分掌禁軍，制衡太傅","禁軍を分け太傅を牽制"],"effect":["依史勢推進 · 士氣 +6","史実に沿って進める · 士気 +6"],"sources":[["三國志/卷04","https://zh.wikisource.org/zh-hant/三國志/卷04"]]},
  historical_arc_yinping:{"counts":[2,1,2],"front":false,"title":["鄧艾偷渡陰平","鄧艾、陰平を越える"],"text":["鄧艾從陰平進入險道，出江由，逼近成都。","鄧艾は陰平から険路を越え江由に出て、成都に迫った。"],"alternative":["封險道，增援江由","間道を塞ぎ江由に増援"],"effect":["本城損失現糧 20% · 士氣 -6 · 外交 -8","対象都市の兵糧を 20% 失う · 士気 -6 · 外交 -8"],"sources":[["三國志/卷28","https://zh.wikisource.org/zh-hant/三國志/卷28"]]},
  historical_arc_chengdu:{"counts":[2,2,2],"front":false,"title":["成都請降","成都の降伏"],"text":["綿竹失守後，劉禪聽從譙周之議，向鄧艾請降。","綿竹を失った劉禅は譙周の進言を受けて鄧艾に降伏した。"],"alternative":["拒降，固守成都","降伏を拒み成都を守る"],"effect":["全勢力歸降，交出所有城池與軍隊，本方戰役結束","全都市と軍勢を引き渡して降伏し、自勢力の戦役を終了"],"sources":[["三國志/卷33","https://zh.wikisource.org/zh-hant/三國志/卷33"]]},
  historical_arc_zhonghui:{"counts":[1,1,1],"front":false,"title":["鍾會之亂","鍾会の乱"],"text":["鍾會在成都拘禁諸將，與姜維謀變，亂軍攻入，二人皆死。","鍾会は成都で諸将を拘束し姜維と挙兵を企てたが、乱兵に両者とも殺された。"],"alternative":["分置諸軍，調離鍾會","諸軍を分け鍾会を転任"],"effect":["鍾會身亡，所部歸入預備兵 · 士氣 -6","鍾会が死亡し配下は予備兵に移る · 士気 -6"],"sources":[["三國志/卷28","https://zh.wikisource.org/zh-hant/三國志/卷28"]]},
  historical_arc_jin:{"counts":[1,1,1],"front":false,"title":["司馬炎受禪建晉","司馬炎、西晋を建てる"],"text":["泰始元年十二月，司馬炎受魏禪，改國號為晉。","泰始元年十二月、司馬炎は魏の禅譲を受けて国号を晋とした。"],"alternative":["維持魏統，暫緩禪讓","魏を存続させ禅譲を見送る"],"effect":["司馬炎執掌朝廷，改旗為晉 · 士氣 +10","司馬炎が即位し晋の旗に替わる · 士気 +10"],"sources":[["晉書/卷003","https://zh.wikisource.org/zh-hant/晉書/卷003"]]},
  historical_arc_jianye:{"counts":[2,2,2],"front":false,"title":["王濬入建業，晉滅吳","王濬、建業に入る"],"text":["王濬舟師直抵建業，孫皓出降。天下統一仍依本局實際領地判定。","王濬が建業に達し孫皓が降伏した。天下統一は実際の領地で判定する。"],"alternative":["保留江防，拒絕投降","長江の守りを固め降伏を拒む"],"effect":["全勢力歸降，交出所有城池與軍隊，本方戰役結束","全都市と軍勢を引き渡して降伏し、自勢力の戦役を終了"],"sources":[["晉書/卷042","https://zh.wikisource.org/zh-hant/晉書/卷042"]]},
  historical_arc_himiko:{"counts":[2,0,2],"front":false,"title":["卑彌呼遣使帶方","卑弥呼、帯方に遣使"],"text":["倭女王遣難升米等至帶方求朝貢。景初二年與三年有異說，本作留出兩年窗口。","倭の女王は難升米らを帯方に派遣した。景初二年と三年の異説を踏まえ両年に機会を設けた。"],"alternative":["改派商船，暫不朝貢","商船だけを送り朝貢を延期"],"effect":["依史勢推進 · 士氣 +4 · 外交 +10","史実に沿って進める · 士気 +4 · 外交 +10"],"sources":[["三國志/卷30","https://zh.wikisource.org/zh-hant/三國志/卷30"]]},
  historical_arc_steppe:{"counts":[1,0,2],"front":false,"title":["鮮卑諸部分立","鮮卑諸部の分立"],"text":["檀石槐死後各部漸分，步度根、軻比能等先後崛起。開局以分部調兵表現離心。","檀石槐の死後、諸部が分立し歩度根や軻比能らが台頭した。兵の分散で表現する。"],"alternative":["會盟諸部，共守牧地","諸部を結び牧地を共同防衛"],"effect":["分調三分之一預備兵至東部 · 士氣 -8","予備兵の三分の一を東部に移す · 士気 -8"],"sources":[["三國志/卷30","https://zh.wikisource.org/zh-hant/三國志/卷30"]]},
  historical_arc_kebineng:{"counts":[2,0,2],"front":false,"title":["軻比能遇刺","軻比能暗殺"],"text":["幽州刺史王雄遣韓龍刺殺軻比能，鮮卑諸部再度分散。","幽州刺史王雄が韓龍を送り軻比能を暗殺させると、鮮卑の諸部は再び分かれた。"],"alternative":["搜查來客，加強王帳守備","来客を調べ本営を警備"],"effect":["部眾離散，軍心受挫 · 士氣 -10 · 外交 -8","諸部が離散し士気が下がる · 士気 -10 · 外交 -8"],"sources":[["三國志/卷30","https://zh.wikisource.org/zh-hant/三國志/卷30"]]},
  historical_arc_southrevolt:{"counts":[1,2,1],"front":false,"title":["南庭兵變","南庭の兵変"],"text":["徵騎不止，部眾殺羌渠，另立單于。於夫羅在外領兵，不得歸庭，後來往河東。","度重なる徴兵に反発した部衆が羌渠を殺し、別の単于を立てた。出征中の於夫羅は帰還できず、のち河東に移った。"],"alternative":["召集諸部，保護羌渠","諸部を集め羌渠を守る"],"effect":["羌渠身亡，於夫羅統領在外部眾 · 士氣 -6","羌渠が死亡し、於夫羅が出征部隊を率いる · 士気 -6"],"sources":[["後漢書/卷89","https://zh.wikisource.org/zh-hant/後漢書/卷89"]]},
  historical_arc_southescort:{"counts":[1,1,1],"front":false,"title":["去卑護駕","去卑、献帝を護衛"],"text":["獻帝東歸，李傕、郭汜追擊。右賢王去卑與白波諸將率軍前來，為天子開路。","東へ戻る献帝を李傕と郭汜が追った。右賢王の去卑が白波の諸将とともに駆けつけ、道を切り開いた。"],"alternative":["留騎護營","騎兵を陣営に残す"],"effect":["騎兵護送天子 · 士氣 +8","騎兵が天子を護衛 · 士気 +8"],"sources":[["後漢書/卷09","https://zh.wikisource.org/zh-hant/後漢書/卷09"],["資治通鑑/卷061","https://zh.wikisource.org/zh-hant/資治通鑑/卷061"]]},
  historical_arc_southcourt:{"counts":[2,3,2],"front":false,"title":["單于留鄴，去卑監國","単于は鄴に留まり、去卑が監国に"],"text":["呼廚泉入朝，曹操留單于於鄴，由去卑監國。五部分置的年份未詳，本局以部眾編入魏軍表示。","呼厨泉は鄴に留められ、去卑が監国となった。五部の編成年は明らかでないため、魏軍への編入で表す。"],"alternative":["辭謝召見，保留部眾","拝謁を辞退し独立を保つ"],"effect":["全勢力歸降，交出所有城池與軍隊，本方戰役結束","全都市と軍勢を引き渡して降伏し、自勢力の戦役を終了"],"sources":[["三國志/卷01","https://zh.wikisource.org/zh-hant/三國志/卷01"],["晉書/卷101","https://zh.wikisource.org/zh-hant/晉書/卷101"]]},
  historical_arc_khan:{"counts":[1,0,2],"front":false,"title":["軻比能崛起","軻比能の台頭"],"text":["軻比能以勇健、賞罰公平得眾。此處取魏初聯絡諸部為推演時點。","軻比能は勇気と公平な賞罰で人望を得た。魏初に諸部を結ぶ場面として描く。"],"alternative":["各部自治，賞賜牧民","各部の自治を認め牧民を慰労"],"effect":["依史勢推進 · 士氣 +10","史実に沿って進める · 士気 +10"],"sources":[["三國志/卷30","https://zh.wikisource.org/zh-hant/三國志/卷30"]]},
  historical_arc_seal:{"counts":[2,0,2],"front":false,"title":["親魏倭王金印","親魏倭王の金印"],"text":["魏授卑彌呼親魏倭王，賜金印紫綬。詔命與渡海送達有時間差。","魏は卑弥呼に親魏倭王の称号と金印紫綬を授けた。詔と印の到着には時差があった。"],"alternative":["只許互市，暫緩冊封","交易のみ許し冊封を延期"],"effect":["依史勢推進 · 士氣 +5 · 外交 +10","史実に沿って進める · 士気 +5 · 外交 +10"],"sources":[["三國志/卷30","https://zh.wikisource.org/zh-hant/三國志/卷30"]]},
  historical_arc_fleet:{"counts":[2,3,2],"front":false,"title":["晉滅吳之戰・六路並進","晋の呉征討・六軍の進撃"],"text":["司馬炎承羊祜伐吳之議，發二十餘萬。司馬伷出涂中，王渾出江西，王戎出武昌，胡奮出夏口，杜預出江陵，王濬、唐彬浮江東下。","羊祜の策を受け司馬炎は二十余万を動員。司馬伷は涂中、王渾は江西、王戎は武昌、胡奮は夏口、杜預は江陵へ。王濬と唐彬は長江を下る。"],"alternative":["按兵修船，暫緩東征","船を修理し東征を見送る"],"effect":["優先進軍吳境，勝負由實戰決定 · 士氣 +8 · 外交 -8","呉への進撃を優先、勝敗は戦闘次第 · 士気 +8 · 外交 -8"],"sources":[["晉書/卷003","https://zh.wikisource.org/zh-hant/晉書/卷003"]]},
  historical_arc_regent:{"counts":[1,2,1],"front":false,"title":["諸葛亮輔政","諸葛亮の輔政"],"text":["劉禪繼位，諸葛亮受命輔政，開府治事。","劉禅が即位し、諸葛亮は丞相府を開いて政務を担った。"],"alternative":["分任政務，安定朝局","政務を分担し朝廷を安定"],"effect":["依史勢推進 · 士氣 +8","史実に沿って進める · 士気 +8"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_floodfan:{"counts":[2,3,2],"front":false,"title":["水淹七軍","樊城、水没する七軍"],"text":["秋雨連綿，漢水暴漲。于禁七軍被淹，關羽乘舟進擊，于禁降，龐德不屈。","秋の長雨で漢水があふれた。関羽が船で攻めると于禁は降り、龐徳は屈しなかった。"],"alternative":["先撤低地諸營，轉運糧秣","低地の陣を引き払い兵糧を移す"],"effect":["襄陽軍糧損失 30%，蜀軍優先攻襄陽 · 士氣 -20 · 外交 -8","襄陽の兵糧を30%失い蜀軍は襄陽を優先 · 士気 -20 · 外交 -8"],"sources":[["三國志/卷36","https://zh.wikisource.org/zh-hant/三國志/卷36"]]},
  historical_arc_chencang:{"counts":[2,1,2],"front":false,"title":["諸葛亮二伐・陳倉","諸葛亮の第二次北伐・陳倉"],"text":["諸葛亮出散關圍陳倉。郝昭堅守，蜀軍糧盡而還，退軍時斬追將王雙。","散関から陳倉を囲むも郝昭が堅守。兵糧が尽きた蜀軍は退き、追撃した王双を討った。"],"alternative":["避開堅城，備糧過冬","堅城を避け越冬の糧を蓄える"],"effect":["漢中出征耗糧 15%，優先攻向目標郡，勝負由實戰決定 · 士氣 -4 · 外交 -8","漢中の兵糧を 15% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -4 · 外交 -8"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_wuyin:{"counts":[2,2,3],"front":false,"title":["諸葛亮三伐・武都陰平","諸葛亮の第三次北伐・武都と陰平"],"text":["陳式攻武都、陰平。諸葛亮進至建威，郭淮退兵，蜀遂得二郡。","陳式が二郡を攻め、諸葛亮は建威へ進んだ。郭淮は退き、蜀は両郡を得た。"],"alternative":["先守陽平關，暫緩分兵","陽平関を固め分進を見送る"],"effect":["漢中出征耗糧 8%，優先攻向目標郡，勝負由實戰決定 · 士氣 +10 · 外交 -8","漢中の兵糧を 8% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 +10 · 外交 -8"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_qishan:{"counts":[2,1,2],"front":false,"title":["諸葛亮四伐・再出祁山","諸葛亮の第四次北伐・再び祁山へ"],"text":["諸葛亮以木牛運糧，再出祁山。糧盡回師，追兵張郃在木門中箭身亡。","木牛で糧を運び再び祁山へ。糧が尽きて撤退すると、追った張郃が木門で矢に倒れた。"],"alternative":["縮短糧道，留守漢中","補給路を縮め漢中を守る"],"effect":["漢中出征耗糧 16%，優先攻向目標郡，勝負由實戰決定 · 士氣 -3 · 外交 -8","漢中の兵糧を 16% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -3 · 外交 -8"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_jlongxi:{"counts":[2,1,2],"front":false,"title":["姜維北伐一・隴西","姜維北伐一・隴西"],"text":["姜維出隴西，郭淮進軍追至彊中。此役以年繫事，月份為推定。","姜維が隴西へ出ると郭淮は彊中まで追った。出兵月は推定。"],"alternative":["先遣斥候探路","先に斥候を出す"],"effect":["漢中出征耗糧 6%，優先攻向目標郡，勝負由實戰決定 · 士氣 -2 · 外交 -8","漢中の兵糧を 6% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -2 · 外交 -8"],"sources":[["三國志/卷26","https://zh.wikisource.org/zh-hant/三國志/卷26"]]},
  historical_arc_jtao:{"counts":[2,1,2],"front":false,"title":["姜維北伐二・洮西","姜維北伐二・洮西"],"text":["隴右諸部起兵，姜維出洮西，與郭淮、夏侯霸相爭，迎接部眾。","隴右の諸部が挙兵。姜維は洮西で郭淮・夏侯霸と争い、人々を迎えた。"],"alternative":["守隘接應，不越洮水","峠で迎えて洮水を渡らない"],"effect":["漢中出征耗糧 8%，優先攻向目標郡，勝負由實戰決定 · 士氣 +4 · 外交 -8","漢中の兵糧を 8% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 +4 · 外交 -8"],"sources":[["三國志/卷26","https://zh.wikisource.org/zh-hant/三國志/卷26"]]},
  historical_arc_jescort:{"counts":[2,1,2],"front":false,"title":["姜維北伐三・迎治無戴","姜維北伐三・治無戴を迎える"],"text":["姜維西迎治無戴，廖化結城於成重山，郭淮分兵應對。出兵月為推定。","姜維は西へ治無戴を迎えに出た。廖化は成重山に築城し、郭淮は兵を分けた。月は推定。"],"alternative":["合兵掩護歸路","兵を集めて帰路を守る"],"effect":["漢中出征耗糧 7%，優先攻向目標郡，勝負由實戰決定 · 士氣 +3 · 外交 -8","漢中の兵糧を 7% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 +3 · 外交 -8"],"sources":[["三國志/卷26","https://zh.wikisource.org/zh-hant/三國志/卷26"]]},
  historical_arc_jniutou:{"counts":[2,1,2],"front":false,"title":["姜維北伐四・麴山","姜維北伐四・麴山"],"text":["蜀築麴山二城，陳泰截斷補給。姜維進至牛頭山救援，終因退路受脅撤兵。","蜀の麴山二城に陳泰が補給を断つ。姜維は牛頭山へ救援に出たが退路を脅かされ引いた。"],"alternative":["撤回孤軍，放棄築城","孤軍を戻し築城を見送る"],"effect":["漢中出征耗糧 12%，優先攻向目標郡，勝負由實戰決定 · 士氣 -8 · 外交 -8","漢中の兵糧を 12% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -8 · 外交 -8"],"sources":[["三國志/卷28","https://zh.wikisource.org/zh-hant/三國志/卷28"]]},
  historical_arc_jxiping:{"counts":[2,1,2],"front":false,"title":["姜維北伐五・西平","姜維北伐五・西平"],"text":["姜維復出西平，未克而還。遠征途中須兼顧漢中守備。","姜維は再び西平に出たが落とせずに帰った。遠征中も漢中の守備が要る。"],"alternative":["收兵屯田","兵を戻して屯田する"],"effect":["漢中出征耗糧 10%，優先攻向目標郡，勝負由實戰決定 · 士氣 -3 · 外交 -8","漢中の兵糧を 10% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -3 · 外交 -8"],"sources":[["三國志/卷33","https://zh.wikisource.org/zh-hant/三國志/卷33"]]},
  historical_arc_jnanan:{"counts":[2,1,2],"front":false,"title":["姜維北伐六・南安","姜維北伐六・南安"],"text":["費禕遇刺後，姜維率數萬人出石營，圍南安，糧盡退還。","費禕の死後、姜維は数万を率い石営から南安を囲んだが、兵糧が尽き撤退した。"],"alternative":["先積糧，再議圍城","兵糧を蓄えて攻囲を延期"],"effect":["漢中出征耗糧 15%，優先攻向目標郡，勝負由實戰決定 · 士氣 -5 · 外交 -8","漢中の兵糧を 15% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -5 · 外交 -8"],"sources":[["三國志/卷33","https://zh.wikisource.org/zh-hant/三國志/卷33"]]},
  historical_arc_jdidao:{"counts":[2,1,2],"front":false,"title":["姜維北伐七・狄道","姜維北伐七・狄道"],"text":["狄道長李簡舉城降蜀。姜維進兵，後徙河關、狄道、臨洮三縣民而還。","狄道の李簡が城ごと降った。姜維は進軍し、河関・狄道・臨洮の民を移して帰った。"],"alternative":["留民安業，暫不深入","住民を留め深入りを避ける"],"effect":["漢中出征耗糧 8%，優先攻向目標郡，勝負由實戰決定 · 士氣 +8 · 外交 -8","漢中の兵糧を 8% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 +8 · 外交 -8"],"sources":[["三國志/卷33","https://zh.wikisource.org/zh-hant/三國志/卷33"]]},
  historical_arc_jtaoxi:{"counts":[2,1,2],"front":false,"title":["姜維北伐八・洮西大捷","姜維北伐八・洮西の大勝"],"text":["姜維大破王經於洮西，進圍狄道。陳泰來援，姜維退駐鍾題。","姜維は洮西で王経を破り狄道を囲んだ。陳泰が救援に来ると鍾題まで退いた。"],"alternative":["見好即收，不圍狄道","深追いせず狄道を囲まない"],"effect":["漢中出征耗糧 10%，優先攻向目標郡，勝負由實戰決定 · 士氣 +12 · 外交 -8","漢中の兵糧を 10% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 +12 · 外交 -8"],"sources":[["三國志/卷44","https://zh.wikisource.org/zh-hant/三國志/卷44"]]},
  historical_arc_jduan:{"counts":[2,1,2],"front":false,"title":["姜維北伐九・段谷","姜維北伐九・段谷"],"text":["胡濟失期，姜維與鄧艾戰於段谷，士卒離散，姜維引咎自貶。","胡済が期日に遅れ、姜維は段谷で鄧艾に敗れた。兵は散り、姜維は自ら降格を願った。"],"alternative":["待援軍會合再戰","援軍の到着を待つ"],"effect":["漢中出征耗糧 16%，優先攻向目標郡，勝負由實戰決定 · 士氣 -15 · 外交 -8","漢中の兵糧を 16% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -15 · 外交 -8"],"sources":[["三國志/卷44","https://zh.wikisource.org/zh-hant/三國志/卷44"]]},
  historical_arc_jluo:{"counts":[2,1,2],"front":false,"title":["姜維北伐十・駱谷","姜維北伐十・駱谷"],"text":["魏調兵討諸葛誕。姜維乘虛出駱谷，至芒水挑戰，司馬望、鄧艾據險不出。","魏が諸葛誕の乱に兵を割く隙に駱谷から進む。芒水で挑むも司馬望と鄧艾は守りを固めた。"],"alternative":["不入谷道，整頓守備","谷に入らず守備を整える"],"effect":["漢中出征耗糧 12%，優先攻向目標郡，勝負由實戰決定 · 士氣 -3 · 外交 -8","漢中の兵糧を 12% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -3 · 外交 -8"],"sources":[["三國志/卷44","https://zh.wikisource.org/zh-hant/三國志/卷44"]]},
  historical_arc_jhouhe:{"counts":[2,1,2],"front":false,"title":["姜維北伐十一・侯和","姜維北伐十一・侯和"],"text":["姜維出侯和，為鄧艾所破，退往沓中。此後魏軍轉入攻蜀。","侯和に出た姜維は鄧艾に敗れ沓中に退いた。やがて魏は蜀への侵攻に転じる。"],"alternative":["撤回漢中，防魏南下","漢中に戻り魏の南下に備える"],"effect":["漢中出征耗糧 12%，優先攻向目標郡，勝負由實戰決定 · 士氣 -10 · 外交 -8","漢中の兵糧を 12% 消費し目標郡を優先、勝敗は戦闘次第 · 士気 -10 · 外交 -8"],"sources":[["三國志/卷44","https://zh.wikisource.org/zh-hant/三國志/卷44"]]},
  historical_arc_jiahq:{"counts":[2,3,2],"front":false,"title":["賈充節度襄陽","賈充、襄陽で諸軍を統べる"],"text":["賈充任大都督，楊濟副之，南屯襄陽，統籌諸軍。水軍順江而下，陸軍分道策應。","大都督賈充は副将楊済と襄陽に駐屯し諸軍を統べた。水軍が長江を下り、陸軍が各道から支える。"],"alternative":["各軍自守，暫緩合擊","各軍を守備に回し連携を見送る"],"effect":["維持各路進軍優先 · 士氣 +6 · 外交 -8","諸軍の進撃を引き続き優先 · 士気 +6 · 外交 -8"],"sources":[["晉書/卷040","https://zh.wikisource.org/zh-hant/晉書/卷040"]]},
  historical_arc_longzhong:{"counts":[1,2,1],"front":false,"title":["隆中對","隆中対"],"text":["諸葛亮勸劉備避曹操之鋒，結好孫權。跨有荊、益，據險自守，西和諸戎，南撫夷越，內修政理。待天下有變，荊州軍向宛、洛，益州軍出秦川。","諸葛亮は曹操との正面衝突を避け、孫権と結ぶよう劉備に説いた。荊州と益州の険を守り、西と南の諸族と和し、内政を整える。時が来れば荊州から宛・洛陽へ、益州から秦川へ進む。"],"alternative":["暫緩結援，先犒賞守軍","提携を急がず、守備兵をねぎらう"],"effect":["採納隆中對 · 孫權仍主政時，對吳外交 +10（至上限）","隆中対を採用 · 孫権が君主なら対呉感情 +10（上限まで）"],"sources":[["三國志/卷35","https://zh.wikisource.org/zh-hant/三國志/卷35"]]},
  historical_arc_pallava:{"counts":[1,0,1],"front":false,"title":["建志城傳來帕拉瓦的消息","カーンチーから届いたパッラヴァ家の報せ"],"text":["勝利城的商旅帶來南方消息，建志城的帕拉瓦家族正嶄露頭角。早期銅版銘文記有施地之事。興起年代未定，約三百年為遊戲推定。","勝利城に南方の商人が来た。カーンチーでパッラヴァ家が台頭しつつあるという。初期の銅板銘文には土地の寄進が記される。興起の年代は定かでなく、三百年頃と仮定した。"],"alternative":["派人沿商道查訪","街道に人を遣わし確かめる"],"effect":["收錄南方見聞，城池歸屬不變","南方の報せを記録する。都市の所属は変わらない"],"sources":[["Pallavas","https://doi.org/10.1002/9781119399919.eahaa00499"]]},
  historical_arc_ganlu:{"counts":[1,3,1],"front":false,"title":["甘露之變","甘露の変"],"text":["甘露五年五月，曹髦召王沈、王經、王業密議討司馬昭。王經苦諫，沈、業奔告昭。曹髦拔劍登輦，率數百人出宮，喝退東止車門的司馬伷。南闕下，賈充攔駕，成濟持戈刺死車上的天子。王經母子遇害，成濟被夷三族，賈充獲免。六月曹奐即位，朝政仍歸司馬昭。","甘露五年五月、曹髦は王沈・王経・王業に司馬昭討伐を打ち明けた。王経は諫め、王沈と王業は密告した。曹髦は剣を抜いて輦に乗り、数百人を率いて東止車門で司馬伷を退けた。南闕で賈充が行く手を阻み、成済が戈で車上の帝を刺し殺した。王経母子は処刑され、成済は三族を滅ぼされたが、賈充は処罰を免れた。六月に曹奐が即位し、司馬昭が実権を握り続けた。"],"alternative":["聽王經之諫，暫緩討昭","王経の諫言を聞き、挙兵を見送る"],"effect":["曹髦遇弒，司馬昭暫掌魏政 · 六月若條件允許則迎立曹奐 · 士氣 -10","曹髦が弑され、司馬昭が一時国政を担う · 六月に条件が整えば曹奐を擁立 · 士気 -10"],"sources":[["三國志/卷04","https://zh.wikisource.org/zh-hant/三國志/卷04"],["晉書/卷002","https://zh.wikisource.org/zh-hant/晉書/卷002"],["資治通鑑/卷077","https://zh.wikisource.org/zh-hant/資治通鑑/卷077"],["世說新語/賢媛","https://zh.wikisource.org/zh-hant/世說新語/賢媛"]],"intro":["「司馬昭之心，路人所知也。」曹髦決意親討司馬昭。王經苦諫，王沈、王業卻已出宮告密。宮中僅有數百人可用，還要拔劍登輦，親自出宮嗎？","「司馬昭の心は道行く者さえ知っている」。曹髦は自ら司馬昭を討つと決めた。王経は諫めたが、王沈と王業はすでに宮中を抜け出し密告した。手勢はわずか数百人。それでも剣を抜き、輦に乗って出撃するか。"]},
 // END history-arc
  historical_wu_funan:{
   title:["呂岱遣使南海","呂岱、南海へ使者を送る"],
   counts:[1,2,2],front:false,
   text:["交州平定，呂岱遣從事南行宣化。林邑、扶南等國遣使入貢。吳使往來南海，歷時數年。另據《梁書》，中郎康泰與宣化從事朱應曾出使扶南，記下沿途見聞。兩次記載是否指同一行程，尚無定論。","交州を平定した呂岱は従事を南方に派遣し、林邑や扶南などが使節を送りました。南海との往来は数年に及びます。『梁書』には中郎の康泰と宣化従事の朱応が扶南を訪れたとあります。呂岱の派遣と同じ旅かは不明です。"],
   sources:[["《三國志》呂岱傳","https://zh.wikisource.org/zh-hant/三國志/卷60"],["《梁書》扶南","https://zh.wikisource.org/wiki/梁書/卷54"]]
  },
  historical_xiping_revolt:{
   title:['西平麴演起事','西平の麴演が挙兵'],
   counts:[1,2,2],front:false,
   text:['西平麴演起兵，自稱護羌校尉，金城太守蘇則率軍西進。史載麴演一度送質請降，後再度舉兵，終為蘇則所斬。','西平で麴演が護羌校尉を自称して挙兵し、金城太守の蘇則が西へ進軍しました。史書によれば麴演は一度人質を送り降伏しましたが、再び兵を挙げ、蘇則に斬られました。'],
   sources:[['《三國志》蘇則傳','https://zh.wikisource.org/zh-hant/三國志/卷16']]
  },
  historical_jiuzhen_revolt:{
   title:["趙嫗起兵，陸胤入交州","趙嫗の挙兵と陸胤の交州赴任"],
   counts:[1,2,2],front:false,
   text:["赤烏十一年（248），交趾、九真多處城邑失守。越南史傳載，趙嫗（趙貞娘）在九真一帶舉兵反吳。孫權派陸胤出任交州刺史，史載其招撫與用兵並行，平定動亂。","赤烏十一年（248年）、交趾・九真で城邑が陥落しました。ベトナムの伝承では趙嫗（趙貞娘）が九真で呉に対し挙兵します。孫権は陸胤を交州刺史に任じ、史書によれば、陸胤は懐柔と武力で乱を鎮めました。"],
   sources:[["《三國志》陸胤傳","https://zh.wikisource.org/zh-hant/三國志/卷61"],["Bảo tàng Lịch sử Quốc gia","https://baotanglichsu.vn/vi/Articles/3098/14281/cuoc-khoi-nghia-cua-trieu-thi-trinh.html"]]
  },
  historical_youzhou_pacification:{
   title:["劉虞出鎮幽州","劉虞、幽州に赴任"],
   counts:[2,4,3],
   front:false,
   text:["張純與張舉聯合烏桓起事，朝廷命劉虞主理幽州。劉虞向諸部傳達招撫之意，公孫瓚則在北方以兵抵抗。地圖以薊、漁陽及遼西呈現幽州局勢。","張純と張挙が烏桓と結んで挙兵し、朝廷は劉虞に幽州を任せました。劉虞は諸部族に帰順を促し、公孫瓚は北方で武力をもって対抗しました。地図では薊・漁陽・遼西で幽州の情勢を示します。"],
   sources:[["《資治通鑑》卷059","https://zh.wikisource.org/zh-hant/資治通鑑/卷059"],["《後漢書》劉虞傳","https://zh.wikisource.org/zh-hant/後漢書/卷73"]]
  },
  historical_dong_zhuo_coalition:{
   title:["關東諸軍討董卓","関東諸侯、董卓討伐に挙兵"],
   counts:[4,4,3],
   front:true,
   text:["關東諸軍推袁紹為盟主，曹操亦起兵響應。河內太守王匡屯兵河陽津，本作以河內通往洛陽的路線呈現這條戰線。王匡軍按當前兵糧與道路進退。","関東の諸軍は袁紹を盟主に推し、曹操も挙兵しました。河内太守の王匡は河陽津に駐兵し、本作では河内から洛陽への経路でこの戦線を表します。王匡軍は兵糧と道の状況に応じて進退を決めます。"],
   sources:[["《三國志》武帝紀","https://zh.wikisource.org/zh-hant/三國志/卷01"],["《三國志》董卓傳","https://zh.wikisource.org/zh-hant/三國志/卷06"]]
  },
  historical_dong_zhuo_relocation:{
   title:["董卓遷都長安","董卓、長安へ遷都"],
   counts:[1,1,2],
   front:false,
   text:["初平元年（190年）二月，董卓因關東諸軍起兵，下令將漢獻帝與朝廷由洛陽遷往長安，迫使洛陽百姓西遷。董卓暫留洛陽，後焚燒宮室。《三國志・董卓傳》相連記述遷都與焚宮，《後漢書・獻帝紀》則把獻帝抵達長安與洛陽宮廟焚毀列於三月。《後漢書・董卓傳》也記載董卓命呂布發掘帝陵及公卿等人的墓葬，取走珍寶。遊戲中，長安另可接收增撥的兵糧。",
    "初平元年（190年）二月、関東の挙兵を受け、董卓は漢の献帝と朝廷を洛陽から長安へ移すよう命じ、洛陽の住民を西へ移住させました。董卓自身はしばらく洛陽に残り、後に宮殿を焼きました。『三国志』の董卓伝は遷都と焼き討ちを続けて伝え、『後漢書』の献帝紀は献帝の長安到着と洛陽の宮殿・宗廟の焼失を三月に記しています。『後漢書』の董卓伝には、董卓が呂布に歴代皇帝や公卿らの墓を掘らせ、財宝を持ち去ったことも記されています。ゲームでは、長安に兵糧も追加で搬入されます。"],
   sources:[["《三國志》董卓傳","https://zh.wikisource.org/zh-hant/三國志/卷06#董卓"],["《後漢書》獻帝紀","https://zh.wikisource.org/zh-hant/後漢書/卷9#初平"],["《後漢書》董卓傳","https://zh.wikisource.org/zh-hant/後漢書/卷72#董卓"]]
  },
  historical_sun_jian_jingzhou:{
   title:["孫堅進兵荊州","孫堅、荊州へ進軍"],
   counts:[3,3,4],
   front:true,
   text:["關東諸軍分裂，袁術遣孫堅攻劉表。《資治通鑑》將此戰繫於初平二年冬。本作以江夏、江陵呈現由長沙一帶進攻荊州的前線，襄陽為劉表的重鎮。","関東の諸軍が分裂し、袁術は孫堅を劉表の討伐に向かわせました。『資治通鑑』はこの戦いを初平二年の冬に置いています。本作では長沙方面から荊州へ向かう前線を江夏と江陵で表し、襄陽を劉表の要地とします。"],
   sources:[["《資治通鑑》卷060","https://zh.wikisource.org/zh-hant/資治通鑑/卷060"],["《三國志》孫堅傳","https://zh.wikisource.org/zh-hant/三國志/卷46"]]
  },
  historical_yanzhou_counteroffensive:{
   title:["兗州之變・濮陽攻防","兗州の変・濮陽攻防"],
   counts:[2,4,3],
   front:true,
   text:["張邈與陳宮迎立呂布，兗州多城響應。荀彧等人守住曹軍據點，曹操回軍向濮陽。本作沿用鄄城防區至濮陽的現有路線，雙方須實際調兵交戰。","張邈と陳宮が呂布を迎え、多くの城がこれに呼応しました。荀彧らが曹操軍の拠点を守り、曹操は軍を返して濮陽へ向かいました。本作では鄄城の防衛圏から濮陽へ至る既存の経路を使い、双方が実際に兵を動かして戦います。"],
   sources:[["《三國志》武帝紀","https://zh.wikisource.org/zh-hant/三國志/卷01"],["《資治通鑑》卷061","https://zh.wikisource.org/zh-hant/資治通鑑/卷061"]]
  },
  historical_welcome_han_emperor:{
   title:["曹操商議奉迎天子","曹操、献帝の迎え入れを協議"],
   counts:[1,4,3],
   front:false,
   text:["漢獻帝自關中東返，荀彧、程昱勸曹操迎奉朝廷，曹洪曾率軍西迎。史載獻帝七月返洛陽，九月東遷許縣。六月開局先呈現曹軍的奉迎之議，地圖標出陳留、許縣與洛陽。","献帝が関中から東に戻るなか、荀彧と程昱は曹操に朝廷を迎えるよう勧め、曹洪も軍を率いて西へ向かいました。史書では献帝は七月に洛陽へ戻り、九月に許へ移りました。六月の開幕では曹操軍の協議を描き、陳留・許・洛陽を地図に示します。"],
   sources:[["《三國志》武帝紀","https://zh.wikisource.org/zh-hant/三國志/卷01"],["《資治通鑑》卷062","https://zh.wikisource.org/zh-hant/資治通鑑/卷062"]]
  },
  historical_xiapi_expedition:{
   title:["曹操東征呂布","曹操の呂布討伐"],
   counts:[3,4,3],
   front:true,
   text:["建安三年，高順攻劉備，曹操於九月東征呂布。這個劇本三月開局，下邳與曹軍初始領地之間沒有直通道路，需先依實際戰局打通進軍路線。下邳的攻守與陳宮的去留由實戰決定。","建安3年、高順が劉備を攻め、曹操は9月に呂布討伐へ向かった。このシナリオは3月から始まり、初期配置では曹操領と下邳を直接結ぶ道がない。実際の戦況に応じて進路を確保し、下邳の攻防と陳宮の去就は戦闘で決まる。"],
   sources:[["《三國志·武帝紀》","https://zh.wikisource.org/zh-hant/三國志/卷01"],["《三國志·呂布傳》","https://zh.wikisource.org/zh-hant/三國志/卷07"]]
  },
  historical_runan_uprising:{
   title:["汝南起兵・劉辟響應袁紹","汝南で挙兵・劉辟が袁紹に呼応"],
   counts:[3,3,1],
   text:["建安五年七月，汝南黃巾劉辟起兵抗曹，響應袁紹，威脅許都南面的曹軍。","建安5年7月、汝南の黄巾勢力を率いる劉辟が曹操に背き、袁紹に呼応し、許の南で曹操軍の後方を脅かした。"],
   sources:[["《資治通鑑》卷六十三","https://zh.wikisource.org/zh-hant/資治通鑑/卷063"]]
  },
  historical_runan_first_mission:{
   title:["袁紹初遣劉備赴汝南","袁紹、劉備を汝南へ派遣"],
   counts:[3,2,1],
   text:["劉辟起兵後，袁紹命劉備率部往汝南，與劉辟相應，牽制許都以南的曹軍。軍令已下，行軍仍須備妥人馬與口糧。","劉辟の挙兵を受け、袁紹は劉備に汝南へ赴き、許の南で曹操軍の後方を脅かすよう命じた。部隊は兵と糧食を整えて出発する。"],
   sources:[["《三國志・先主傳》","https://zh.wikisource.org/zh-hant/三國志/卷32"]]
  },
  historical_runan_cao_ren:{
   title:["曹仁擊退劉備","曹仁、劉備を退ける"],
   counts:[3,2,1],
   text:["曹仁在汝南戰事中擊退劉備所部。劉備收攏部眾，退還袁紹軍中復命。","汝南で曹仁に敗れた劉備は、残兵をまとめて袁紹に復命する。"],
   sources:[["《三國志・先主傳》","https://zh.wikisource.org/zh-hant/三國志/卷32"]]
  },
  historical_runan_second_mission:{
   title:["南聯荊州・袁紹再遣劉備","荊州との連携を説き、劉備再び汝南へ"],
   counts:[3,2,1],
   text:["劉備暗中已有離開袁紹之意，便以南聯荊州牧劉表為由進言。袁紹採納其議，再命劉備統率本部兵馬赴汝南。","袁紹のもとを離れたい劉備は、南の荊州牧・劉表と手を結ぶよう進言した。袁紹はこれを容れ、劉備に自らの兵を率いて再び汝南へ赴くよう命じた。"],
   sources:[["《三國志・先主傳》","https://zh.wikisource.org/zh-hant/三國志/卷32"]]
  },
  historical_runan_liu_pi_joins:{
   title:["劉備與劉辟合兵","劉備と劉辟が合流"],
   counts:[3,2,1],
   text:["劉備率軍抵達汝南，與響應袁紹的劉辟會合，合力進擊曹軍。","劉備の軍が汝南に到着し、袁紹に呼応した劉辟と合流して、曹操軍に対抗した。"],
   sources:[["《資治通鑑》卷六十三","https://zh.wikisource.org/zh-hant/資治通鑑/卷063"]]
  },
  historical_runan_gong_du_joins:{
   title:["劉備再至汝南・龔都合兵","劉備、再び汝南へ・龔都が合流"],
   counts:[3,2,1],
   text:["劉備率部再至汝南，與聚兵於此的龔都會合。","劉備は兵を率いて再び汝南を訪れ、この地で兵を集めた龔都と合流した。"],
   sources:[["《資治通鑑》卷六十三","https://zh.wikisource.org/zh-hant/資治通鑑/卷063"]]
  },
  historical_runan_cai_yang_defeated:{
   title:["大破蔡陽","蔡陽軍を撃破"],
   counts:[3,3,1],
   text:["曹操命蔡陽率軍討伐汝南。劉備與龔都所部擊潰來軍，蔡陽戰死，汝南仍由聯軍控制。","曹操の命を受けた蔡陽が汝南を攻めた。劉備と龔都の部隊がこれを撃破し、蔡陽は戦死した。汝南は連合軍の手に残った。"],
   sources:[["《三國志・先主傳》","https://zh.wikisource.org/zh-hant/三國志/卷32"],["《三國志・武帝紀》","https://zh.wikisource.org/zh-hant/三國志/卷01"]]
  },
  historical_runan_cao_expedition:{
   title:["曹操親征汝南","曹操、汝南へ親征"],
   counts:[3,3,1],
   text:["建安六年秋，官渡戰事過後，曹操親率所部南下汝南。曹軍已出發，仍須沿實際路線行軍。","建安6年秋、官渡の戦いの後、曹操は自ら兵を率いて汝南に向かった。曹操軍は出陣し、実際の経路を進む。"],
   sources:[["《資治通鑑》卷六十四","https://zh.wikisource.org/zh-hant/資治通鑑/卷064"]]
  },
  historical_runan_liu_biao_refuge:{
   title:["劉備棄汝南・南投劉表","劉備、汝南を離れ劉表のもとへ"],
   counts:[3,3,2],
   text:["劉備率部撤離汝南，劉表接納並安置其部駐防荊州。史載劉備屯新野，本局以義陽作為駐軍節點。龔都部眾潰散，龔都自此下落不明。","劉備は配下を率いて汝南を離れた。劉表はこれを受け入れ、荊州に駐屯させた。史書の新野に当たる駐屯先として、この戦役では義陽を用いる。龔都の部隊は散り、本人の消息は伝わらない。"],
   sources:[["《資治通鑑》卷六十四","https://zh.wikisource.org/zh-hant/資治通鑑/卷064"]]
  },
  historical_liyang_campaign:{
   title:["河北爭亂・曹操北攻黎陽","河北争乱・曹操の黎陽進攻"],
   counts:[3,3,3],
   front:true,
   text:["袁紹去世後，袁尚接掌冀州，袁譚屯黎陽。建安七年九月，曹操北進，袁氏兄弟一度並肩抵禦。本作以鄴節點代表黎陽至鄴的戰線。曹軍可由濮陽（東郡）或河內進軍。","袁紹の死後、袁尚が冀州を継ぎ、袁譚は黎陽に陣取った。建安7年9月に曹操が北進すると、袁氏の兄弟は一時ともに抵抗した。本作では鄴を黎陽から鄴にかけての戦域の代理とする。曹操軍は濮陽（東郡）や河内から進軍できる。"],
   sources:[["《三國志·武帝紀》","https://zh.wikisource.org/zh-hant/三國志/卷01"],["《三國志·袁紹傳》","https://zh.wikisource.org/zh-hant/三國志/卷06"]]
  },
  historical_three_visits:{
   title:["徐庶薦諸葛亮","徐庶、諸葛亮を推薦"],
   counts:[2,3,2],
   front:false,
   text:["徐庶向劉備推薦諸葛亮。《三國志》記載，劉備駐屯新野時曾三次親往拜訪。劉備可從所在城池的「城政」啟程，每旬拜訪一次。","徐庶が劉備に諸葛亮を推薦した。『三国志』には、新野に駐屯していた劉備が自ら三度訪ねたとある。劉備のいる都市の「都市」メニューから、ひと旬に一度訪ねられる。"],
   sources:[["《三國志·諸葛亮傳》","https://zh.wikisource.org/zh-hant/三國志/卷35"],["《三國志·先主傳》","https://zh.wikisource.org/zh-hant/三國志/卷32"]]
  },
  historical_wuhuan_expedition:{
   title:["曹操北征烏桓","曹操の烏桓遠征"],
   counts:[1,5,2],
   front:false,
   text:["建安十二年，曹操北征烏桓。田疇引路，張遼領前鋒，曹純、張郃隨軍。本作從遼西集結，軍糧和道路允許時，史定武將領兵向柳城出發。","建安12年、曹操は烏桓を討つため北へ向かった。田疇が道を案内し、張遼が先鋒を率い、曹純と張郃が従軍した。ゲームでは遼西に集結し、兵糧と経路が確保できれば、史実の武将が柳城へ出陣する。"],
   aftermath:["建安十二年八月，曹軍在白狼山擊敗蹋頓。曹操親征，田疇引路，張遼任前鋒，曹純與張郃從征。九月曹軍自柳城還師，本劇本從戰後開始，柳城已歸曹操。","建安12年8月、曹操軍は白狼山で蹋頓を破った。曹操の親征に田疇が道を案内し、張遼が先鋒を務め、曹純と張郃が従軍した。9月に曹操軍は柳城から帰還した。このシナリオは戦後から始まり、柳城は曹操の支配下にある。"],
   sources:[["《三國志·武帝紀》","https://zh.wikisource.org/zh-hant/三國志/卷01"],["《三國志·田疇傳》","https://zh.wikisource.org/zh-hant/三國志/卷11#田疇"],["《三國志·張遼、張郃傳》","https://zh.wikisource.org/zh-hant/三國志/卷17"],["《三國志·曹純傳》","https://zh.wikisource.org/zh-hant/三國志/卷09#曹純"]]
  },
  historical_goguryeo_expedition:{
   title:["曹魏征高句麗","曹魏の高句麗遠征"],
   counts:[2,3,2],
   front:false,
   text:["正始年間，毌丘儉從玄菟出兵，攻陷丸都。憂位居（東川王）退走，玄菟太守王頎在後續戰事中追擊。魏軍後來撤回，《三國史記》記載憂位居於247年另築平壤城。遊戲以國內城代表集安的王都城域，毌丘儉與在役的王頎可集結出征。魏軍取勝後，國內城依戰果歸魏。","正始年間、毌丘倹は玄菟から出兵し、丸都を陥落させた。憂位居（東川王）は逃れ、玄菟太守の王頎が後の戦いで追撃した。魏軍はその後撤退し、『三国史記』によれば憂位居は247年に新たに平壌城を築いた。ゲームでは集安の王都圏を国内城で表し、毌丘倹と在籍中の王頎が集結して出陣する。戦闘で魏軍が勝てば、国内城は魏の支配下に入る。"],
   sources:[["《三國志·毌丘儉傳》","https://zh.wikisource.org/zh-hant/三國志/卷28#毌丘儉"],["《三國史記》東川王","https://zh.wikisource.org/zh-hant/三國史記/卷17#東川王"]]
  },
  historical_yizhou_campaign:{
   title:["涪城決裂・入蜀爭奪戰","涪城で決裂・入蜀争奪戦"],
   counts:[2,3,3],
   front:true,
   text:["劉璋與劉備因援軍和糧草問題決裂。建安十七年十二月，劉備由葭萌轉向涪城，益州北部成為戰線。劉備軍可沿現有道路由涪城或葭萌進軍，成都仍由當前守軍駐守。","援軍と兵糧をめぐって劉璋と劉備は決裂した。建安17年12月、劉備は葭萌から涪城へ進み、益州北部が戦域となった。劉備軍は涪城や葭萌から既存の道を進軍できる。成都は引き続き現在の守備軍が守る。"],
   sources:[["《資治通鑑》卷六十六","https://zh.wikisource.org/zh-hant/資治通鑑/卷066"],["《三國志·先主傳》","https://zh.wikisource.org/zh-hant/三國志/卷32"]]
  },
  historical_xiangfan:{
   title:["襄樊之戰・關羽北攻","襄樊の戦い・関羽の北進"],
   counts:[2,4,4],
   front:true,
   text:["關羽由荊州北攻，曹仁據守樊城。《武帝紀》記七月曹操遣于禁增援。《劉封傳》記劉封、孟達未應關羽向上庸求援。本作以襄陽代理樊城戰區，玩家可從房陵（上庸方向）直達襄陽，或從江陵先攻章陵。","関羽は荊州から北進し、曹仁は樊城を守った。『武帝紀』は7月に曹操が于禁を援軍に送ったと記す。『劉封伝』によれば、劉封と孟達は関羽が上庸に求めた援軍を送らなかった。本作では襄陽を樊城戦域の代理拠点とし、プレイヤーは房陵（上庸方面）から襄陽へ直行するか、江陵から先に章陵を攻められる。"],
   sources:[["《三國志·關羽傳》","https://zh.wikisource.org/zh-hant/三國志/卷36"],["《三國志·武帝紀》","https://zh.wikisource.org/zh-hant/三國志/卷01"],["《三國志·劉封傳》","https://zh.wikisource.org/zh-hant/三國志/卷40#劉封"]]
  },
  historical_memorial:{
   title:["諸葛亮上出師表","諸葛亮、出師の表を奉る"],
   counts:[1,2,2],
   front:false,
   text:["建興五年，諸葛亮向劉禪上《出師表》，勸他親近賢臣，並請命北伐。漢中是蜀軍北駐與備戰的據點。玩家可在漢中集結、備糧，日後依實際戰局決定何時進軍。","建興5年、諸葛亮は劉禅に『出師の表』を奉り、賢臣を重んじるよう諫め、北伐の許しを求めました。漢中は蜀軍が北方への出陣に備える拠点です。プレイヤーは漢中で兵と兵糧を集め、戦況に応じて進軍を決められます。"],
   sources:[["《三國志》諸葛亮傳","https://zh.wikisource.org/zh-hant/三國志/卷35#諸葛亮"],["《三國志》後主傳","https://zh.wikisource.org/zh-hant/三國志/卷33"]]
  },
  historical_longyou_response:{
   title:["祁山北伐・隴右三郡響應","祁山への北伐・隴右三郡の呼応"],
   counts:[2,1,3],
   text:["建興六年春，諸葛亮出祁山，南安、天水、安定響應蜀漢。三地轉歸蜀漢。天水太守馬遵與南安太守先後東撤。姜維與功曹梁緒、主簿尹賞、主記梁虔投奔諸葛亮。《魏略》亦記上官子脩隨姜維回冀縣。史實中張郃在街亭擊敗馬謖，曹魏隨後平定三地。在本戰役中，能否奪回由其後的戰局決定。","建興6年の春、諸葛亮は祁山に出兵し、南安・天水・安定が蜀漢に呼応しました。三地は蜀漢の支配下に入りました。天水太守の馬遵と南安太守は東へ退きました。姜維と功曹の梁緒、主簿の尹賞、主記の梁虔は諸葛亮のもとに身を寄せました。『魏略』は上官子脩も姜維と共に冀県に戻ったと記します。張郃が街亭で馬謖を破り、魏が三地を平定しました。この戦役での奪還は、その後の戦況によります。"],
   sources:[["《三國志》姜維傳","https://zh.wikisource.org/zh-hant/三國志/卷44#姜維"],["《三國志》曹真傳","https://zh.wikisource.org/wiki/三國志/卷09#曹真"],["《三國志》張既傳注引《魏略》","https://zh.wikisource.org/wiki/三國志/卷15#張既"],["《三國志》張郃傳","https://zh.wikisource.org/wiki/三國志/卷17#張郃"]]
  },
  historical_wuzhang:{
   title:["諸葛亮進軍五丈原","諸葛亮、五丈原へ進軍"],
   counts:[2,2,2],
   front:true,
   text:["建興十二年，諸葛亮由斜谷出兵，在五丈原與司馬懿對峙。本圖以扶風城代表五丈原一帶的戰區。蜀軍可從漢中備糧出征，兩軍依實際行軍與交戰決定勝負。","建興12年、諸葛亮は斜谷から出兵し、五丈原で司馬懿と対峙しました。本作では扶風の都市で五丈原周辺の戦域を表します。蜀軍は漢中で兵糧を整えて出陣でき、勝敗は部隊の進軍と交戦によって決まります。"],
   sources:[["《三國志》諸葛亮傳","https://zh.wikisource.org/zh-hant/三國志/卷35#諸葛亮"],["《三國志》後主傳","https://zh.wikisource.org/zh-hant/三國志/卷33"],["《晉書》宣帝紀","https://zh.wikisource.org/zh-hant/晉書/卷001#青龍"]]
  },
  historical_gaopingling:{
   title:["高平陵之變","高平陵の変"],
   counts:[1,3,1],
   front:false,
   text:["曹芳前往祭拜高平陵，司馬懿趁此時在洛陽上奏，要求解除曹爽兄弟的官職。這是魏廷內部的權力對峙。曹芳仍是魏主，司馬懿與曹爽的去留由此後的實際戰局決定。","曹芳が高平陵へ参拝に赴くと、司馬懿はその機に洛陽で上奏し、曹爽とその弟たちの罷免を求めました。魏の朝廷内で起きた政変です。魏の君主は曹芳のままで、司馬懿と曹爽の去就は以後の戦況に委ねられます。"],
   sources:[["《三國志》齊王紀","https://zh.wikisource.org/zh-hant/三國志/卷04#齊王"],["《晉書》宣帝紀","https://zh.wikisource.org/zh-hant/晉書/卷001#嘉平"]]
  },
  historical_wei_invades_shu:{
   title:["魏軍奉詔伐蜀","魏軍、詔を受け蜀へ進軍"],
   counts:[2,4,3],
   front:true,
   text:["景元四年五月，曹奐下詔，令鍾會由駱谷入蜀，鄧艾與諸葛緒分進以牽制姜維。本作的魏軍可沿既有路線進攻漢中或武都，守軍可以調度抵禦。成都的歸屬由實際戰事決定。","景元4年5月、曹奐は鍾会に駱谷から蜀へ入るよう命じ、鄧艾と諸葛緒にも別路を進んで姜維を牽制させました。本作では、魏軍が既存の経路で漢中や武都を攻め、守備側は部隊を動かして迎え撃てます。成都の帰趨は実際の戦いによって決まります。"],
   sources:[["《三國志》陳留王紀","https://zh.wikisource.org/zh-hant/三國志/卷04#陳留王"],["《三國志》鄧艾、鍾會傳","https://zh.wikisource.org/zh-hant/三國志/卷28#鄧艾"]]
  }
 });
 const THREE_VISITS=Object.freeze({
  historical_three_visits_first:['初訪隆中','隆中への一訪'],
  historical_three_visits_second:['再訪隆中','隆中への再訪'],
  historical_longzhong:['三顧茅廬・孔明出山','三顧の礼・孔明仕官']
 });
 if(typeof module==='object'&&module.exports)require('./map-history.js');
 const embassy=root.GameMapHistory.embassy;
 const SOUTHERN_MISSION=Object.freeze({
  ...Object.fromEntries(Object.entries(embassy).map(([key,r])=>[key,r.title])),
  historical_wu_southern_mission:['東吳遣使宣撫南海','東呉の南海使節'],
  luzon_landing:['朱應、康泰抵達呂宋','朱応・康泰、ルソンに到着'],
  luzon_settlement_completed:['呂宋築城完成','ルソンの築城完了']
 });
 const HAZARDS=(typeof module==='object'&&module.exports?require('./map-disasters.js'):root.GameMapDisasters).regionalLayers;
 function validWeather(row,limit){
  const d=row.details;
  if(!d||Object.keys(d).length!==3||typeof d.hazard!=='string'||!Object.hasOwn(HAZARDS,d.hazard)||row.audience!=='world'||row.person_ids?.length!==0)return false;
  const triple=(a,lo,hi)=>Array.isArray(a)&&a.length===3&&a.every(n=>Number.isSafeInteger(n)&&n>=lo&&n<=hi);
  if(!triple(d.counts,0,limit)||!triple(d.rates,1,100))return false;
  const total=d.counts.reduce((a,b)=>a+b,0);
  return total>0&&total<=limit&&row.city_ids?.length===Math.min(4,total);
 }
 const CHRONICLE={
  sanfu:{date:[194,4],title:['興平元年・三輔大旱','興平元年・三輔の大干ばつ'],scene:'chronicle-sanfu',
   story:['三輔自四月至七月少雨。朝廷遣使查問冤獄，獻帝避殿祈雨。','三輔では四月から七月まで干ばつが続き、献帝は正殿を離れ雨を祈りました。'],sources:['後漢書/卷9']},
  swarm:{date:[194,6],title:['興平元年・蝗群蔽野','興平元年・蝗害'],scene:'chronicle-swarm',
   story:['興平元年夏，旱勢未解，又見大蝗。濮陽相持的曹操、呂布兩軍也因糧荒撤離。','興平元年の夏、干ばつに続いて蝗害が広がり、濮陽で対峙した曹操と呂布の両軍も兵糧難で引き揚げました。'],sources:['後漢書/卷9','三國志/卷01']},
  famine:{date:[194,7],title:['興平元年・關中與兗州大饑','興平元年・関中と兗州の大飢饉'],scene:'chronicle-famine',
   story:['《武帝紀》記穀價每斛逾五十萬錢，饑民相食，曹操遣散新募吏兵。遊戲另計每批糧價，以預備兵表示新募兵員。','『武帝紀』によると穀物一斛が五十万銭を超え、飢えが極まり、曹操は新たに募った兵らを解散しました。本作では取引単価を別に設定し、予備兵を新兵とみなします。'],sources:['三國志/卷01','後漢書/卷9']},
  chibi:{date:[208,12],title:['建安十三年・赤壁軍疫','建安十三年・赤壁の軍疫'],scene:'chronicle-chibi',
   story:['《周瑜傳》記交鋒前曹軍已有疾患，《武帝紀》另記戰事不利、疫病與撤軍。本局由實際部署決定損失與勝負。','『周瑜伝』は開戦前の病を、『武帝紀』は敗戦と疫病、撤兵を伝えます。本作では実際の配置と戦況で結果が決まります。'],sources:['三國志/卷54','三國志/卷01']},
  jianan:{date:[217,11],title:['建安二十二年・北方大疫','建安二十二年・北方の大疫'],scene:'chronicle-jianan',
   story:['曹植記述貧寒人家受疫尤重，司馬朗隨軍至居巢時也遇上軍中大疫。曹丕致書吳質，追念先後離世的徐幹、陳琳、應瑒與劉楨。本局不因這條記載指定人物死亡。','曹植は貧しい家々の苦境を記し、司馬朗は居巣で軍中の大疫に遭いました。曹丕は呉質への書簡で徐幹、陳琳、応瑒、劉楨を偲びました。本作では特定の人物の死を強制しません。'],sources:['後漢書/卷9','三國志/卷15','三國志/卷21','全三國文/卷18']},
  luoyang:{date:[275,12],title:['咸寧元年・洛陽大疫','咸寧元年・洛陽の大疫'],scene:'chronicle-luoyang',
   story:['《晉書》記咸寧元年十二月洛陽大疫，次年正月因疫停朝。遊戲中的受災地區及減員比例為劇本設定。','『晋書』によると咸寧元年十二月に洛陽で大疫が起こり、翌年正月の朝会も中止されました。本作の被災地域と損失率はシナリオ上の設定です。'],sources:['晉書/卷003']}
 };
 function validChronicle(row){
  const d=row.details,entry=d&&Object.hasOwn(CHRONICLE,d.episode)&&CHRONICLE[d.episode];
  return !!entry&&row.year===entry.date[0]&&row.month===entry.date[1]&&row.day===1&&row.audience==='world'&&
   row.city_ids?.length>0&&row.city_ids.length<=8&&row.person_ids?.length===0&&row.factions?.length===0&&
   Object.keys(d).length===6&&['people','recruits','troops','crop','premium'].every(k=>Number.isSafeInteger(d[k])&&d[k]>=0)&&
   d.crop<=100&&d.premium<=100&&d.people%100===0;
 }
 const KINDS=Object.freeze({
  regional_disaster:['地域天災','地域の災害'],
  disaster_chronicle:['史載災情','史書の災害'],
  quake_damage:['震後災情','震災続報'],
  earthquake:['地震速報','地震速報'],road_interrupted:['地震斷路','地震による通行止め'],road_restored:['道路復通','道路の復旧'],
  ...Object.fromEntries(Object.entries(CHAPTER_TEXT).map(([kind,chapter])=>[kind,chapter.title])),
  ...THREE_VISITS,
  ...SOUTHERN_MISSION,
  campaign_start:['戰役揭幕','戦役の開幕'],officer_appeared:['武將登場','武将の登場'],
  recruit_success:['登用成功','登用に成功'],recruit_failure:['登用未果','登用を断られました'],
  defection:['武將轉屬','武将の移籍'],officer_death:['武將逝世','武将の死去'],
  succession:['主將繼任','君主の継承'],faction_ended:['勢力滅亡','勢力の滅亡'],
  faction_founded:['地方勢力起兵','地方勢力の挙兵'],faction_founding_skipped:['起兵未成','挙兵の不成立'],
  faction_coup:['勢力內部奪權','勢力内の政変'],faction_coup_skipped:['奪權未成','政変の不成立'],
  historical_guandu:['官渡開戰','官渡の戦いの開幕'],
  historical_sun_liu_alliance:['孫劉結盟','孫権・劉備の同盟'],
  historical_sun_liu_marriage:['劉備迎娶孫尚香','劉備と孫尚香の婚姻'],
  historical_cao_southern_campaign:['曹軍南下','曹操軍の南征'],
  historical_tongguan:['潼關開戰','潼関の戦いの開幕'],
  historical_sun_liu_alliance_ended:['孫劉盟約解除','孫権・劉備の同盟解消'],
  historical_yiling:['夷陵開戰','夷陵の戦いの開幕'],
  historical_xiang_river_boundary:['湘水劃界','湘水の盟約'],
  historical_hefei:['孫權北攻合淝','孫権の合肥進攻'],
  historical_hefei_defense:['張遼迎戰合淝','張遼、合肥で迎撃'],
  historical_hanzhong_preparation:['劉備籌備漢中戰事','劉備、漢中攻略を準備'],
  historical_hanzhong:['漢中開戰','漢中の戦いの開幕'],
  historical_dingjun:['定軍山交鋒','定軍山の戦い'],
  historical_nanzhong:['諸葛亮南征','諸葛亮の南征'],
  historical_liaodong:['魏軍征討遼東','魏軍の遼東遠征'],
  work_completed:['工程竣工','工事完成'],
  officer_unrest:['武將兵變','武将の反乱'],court_decision:['婚姻變動','婚姻の変化'],
  city_founded:['新城建置','新都市の開設'],city_captured:['城池易主','都市の陥落'],
  city_upgraded:['都市擴建','都市の発展'],city_renamed:['城名顯示變更','都市名表示の変更'],
  city_developed:['都市開發','都市の開発'],civil_unrest:['統治不穩','統治の不安定化'],city_harvest:['九月豐收','九月の豊作'],
  battle_started:['戰鬥開始','戦闘開始'],battle_result:['戰果揭曉','戦闘の結果'],battle_supply_exhausted:['戰場兵糧耗盡','戦場の兵糧切れ'],
  duel_started:['單挑交鋒','一騎討ち開始'],duel_result:['單挑結果','一騎討ちの結果'],
  tactic:['計略發動','計略の発動'],march_weather:['行軍遇險','行軍中の災害'],
  route_discovered:['發現新航路','新航路の発見'],march_arrived:['部隊抵達','部隊の到着'],
  march_resupplied:['行軍補給到達','行軍部隊への補給'],march_starvation:['行軍兵糧短缺','行軍中の兵糧不足'],march_retreat:['部隊自動撤退','部隊の自動撤退'],
  march_returned:['部隊折返','部隊の帰還'],new_year:['新年更始','新年の到来'],
  campaign_victory:['天下歸一','天下統一'],campaign_defeat:['戰役結束','戦役の終了'],
  ai_campaign:['敵軍動向','敵軍の動向'],
  child_birth:['子女誕生','子の誕生'],
  equipment_acquired:['武具取得','武具の獲得'],
  town_developed:['城町發展','町の発展'],officer_treated:['醫館療傷','医館での治療'],officer_studied:['學問進修','学問所での学習'],grain_traded:['市場交易','市場での取引'],equipment_bought:['武具購置','武具の購入'],prevention_improved:['防災整備','防災整備'],city_disaster:['城池災情','都市の災害'],
  treasure_found:['尋得寶物','宝の発見'],treasure_search_failed:['尋寶未果','宝の探索結果'],treasure_sold:['寶物出售','宝の売却'],officer_rewarded:['賞賜武將','武将への褒美'],governor_assigned:['太守任命','太守の任命'],
  staff_candidate:['地方文吏推薦','在地文官の推薦'],staff_hired:['文吏受聘','文官の雇用'],
  staff_declined:['婉拒文吏','文官の採用見送り'],staff_expired:['文吏候選異動','文吏候補の変更'],
  staff_salary:['文吏月俸與成果','文官の俸給と業務成果'],staff_allegiance:['文吏留任','文官の留任'],
  diplomacy_result:['外交結果','外交の結果'],domestic_report:['內政執行摘要','内政の実行報告'],transport_departed:['運輸隊出發','輸送隊の出発'],transport_arrived:['運輸隊抵達','輸送隊の到着'],transport_returned:['運輸隊折返','輸送隊の帰還'],transport_weather:['運輸途中遇險','輸送中の災害']
 });
 // Each registered kind owns one scene. The established IDs preserve artwork
 // already drawn for a single event, and disasters choose their own variant.
 const ESTABLISHED_SCENES=Object.freeze({
  historical_wu_southern_mission:'wu-southern-mission',
  luzon_landing:'luzon-survey',
  luzon_settlement_completed:'luzon-construction',
  historical_three_visits:'longzhong-road',
  historical_three_visits_first:'longzhong-first',
  historical_three_visits_second:'longzhong-second',
  historical_longzhong:'longzhong-study',
  historical_guandu:'guandu',
  historical_cao_southern_campaign:'red-cliffs',
  historical_sun_liu_marriage:'wedding',
  officer_death:'memorial'
 });
 const SCENE_ALT=Object.freeze({
  'historical-arc-southrevolt':['於夫羅在馬上回望南庭的煙火。','馬上から南庭の煙を振り返る於夫羅。'],
  'historical-arc-southescort':['去卑率騎護送天子。','天子の車を守る去卑と騎兵。'],
  'historical-arc-southcourt':['呼廚泉在鄴拜見曹操。','鄴で曹操に拝謁する呼厨泉。'],
  'historical-arc-pallava':['建志城的庭院裡，帕拉瓦君長接過銅版。','カーンチーの館で銅板を受け取るパッラヴァ家の長。'],
  'historical-arc-zhuo':['涿縣道旁，劉備向資助義軍的馬商致謝。','涿県の道端で、馬商の援助に礼を述べる劉備。'],
  'historical-arc-zoujing':['劉備率義軍隨鄒靖出征。','義勇兵を率いて鄒靖に従う劉備。'],
  'historical-arc-guangyang':['廣陽黃巾在薊城官署外舉旗。','薊の官衙の前で旗を掲げる広陽の黄巾勢。'],
  'historical-arc-zhoumu':['劉焉向朝廷進呈設州牧之議。','州牧の設置を朝廷に進言する劉焉。'],
  'historical-arc-xiyu':['關城外，魏使迎接帶著方物與駝隊的西域使團。','関城の外で、魏の使者が貢物と駱駝の隊列を伴う西域の使節を迎える。'],
  'canal-north':['河北工役開渠築岸','河北で堤を築く人々'],
  'canal-grain':['修渠後運送軍糧的船隊','改修された水路を進む兵糧船'],
  'canal-south':['江東山間的渠堰與作士','江東の丘陵で堰を築く作士'],
  tsunami:['海嘯巨浪湧入漁港，居民向高處撤離','漁港に押し寄せる津波から高台に逃れる人々'],
  fire:['震後街坊傳水救火','震災後の街で水を運び消火する人々'],
  landslide:['山崩落石，行旅避險','山崩れから逃れる旅人'],
  'debris-flow':['泥石流裹挾樹石衝入山谷','流木と岩を巻き込んで谷を下る土石流'],
  liquefaction:['河港地面液化，倉屋傾斜','河岸の液状化で傾く倉庫'],
  'quake-lake':['崩石堵江形成堰塞湖','山崩れで川がせき止められてできた湖'],
  epidemic:['震後醫者為災民診治','震災後に避難者を診る医師'],
  earthquake:['地震時市集瓦片落下，行人相互攙扶','揺れで市場の瓦が落ち、人々が支え合う光景'],
  'road-interrupted':['地震震斷山谷間的木橋','地震で崩れ落ちた谷間の木橋'],
  'road-restored':['行旅牽馬走過修復的木橋','修復された木橋を馬を引いて渡る旅人'],
  'longzhong-road':['通往隆中的山間小路','隆中へ続く山道'],
  'longzhong-first':['隆中草廬的院門','隆中の草庵の門'],
  'longzhong-second':['再次拜訪的隆中草廬','二度目に訪ねた隆中の草庵'],
  'longzhong-study':['劉備三顧茅廬，在門前向諸葛亮行禮','三度目の訪問で、草庵の前の諸葛亮に一礼する劉備'],
  guandu:['官渡平原的兩軍旌旗','官渡の平原に立つ両軍の旗'],
  'red-cliffs':['曹操率軍南下荊州','荊州へ南下する曹操軍'],
  'historical-dong-zhuo-relocation':['洛陽起火，百姓扶老攜幼西遷','洛陽を後に家族と西へ向かう人々'],
  'historical-runan-first-mission':['劉備初赴汝南，在渡口聽鄉人指路','初めて汝南へ赴く劉備が渡し場で道を聞く'],
  'historical-runan-cao-ren':['曹仁進駐河岸，劉備所部撤離','河岸を押さえる曹仁と退却する劉備軍'],
  'historical-runan-second-mission':['劉備再赴汝南，在河畔接令','再び汝南へ向かう劉備が川辺で命を受ける'],
  'historical-runan-uprising':['汝南河畔聚集的黃巾部眾','汝南の川辺に集まった黄巾の人々'],
  'historical-runan-liu-pi-joins':['劉備與劉辟在汝南郊外會合','汝南の郊外で合流する劉備と劉辟'],
  'historical-runan-gong-du-joins':['龔都在汝南渡口迎接劉備','汝南の渡し場で劉備を迎える龔都'],
  'historical-runan-cai-yang-defeated':['汝南郊外的蔡陽軍敗退','汝南の郊外で退く蔡陽軍'],
  'historical-runan-cao-expedition':['曹操軍在秋日行軍道上南下','秋の街道を南下する曹操軍'],
  'historical-runan-liu-biao-refuge':['劉表在荊州城外迎接劉備','荊州の城外で劉備を迎える劉表'],
  'historical-longyou-response':['祁山前線向諸葛亮呈遞竹簡的隴右使者','祁山の陣で諸葛亮に竹簡を差し出す隴右の使者'],
  'historical-wuhuan-expedition':['白狼山間進擊的騎隊','白狼山で突撃する騎兵隊'],
  'historical-goguryeo-expedition':['丸都山城下舉著赭黃紅邊「魏」字軍旗的魏軍','丸都山城のふもとで赤縁の黄土色の「魏」旗を掲げる魏軍'],
  wedding:['劉備與孫夫人在紅幔下相對行禮','赤い幕の下で向かい合い、礼を交わす劉備と孫夫人'],
  'child-birth':['家人圍坐，迎接襁褓中的新生兒','産着に包まれた赤子を囲む家族'],
  'prevention-improved':['役夫打樁、砌石，加固水閘旁的河堤','水門脇の堤で杭を打ち、石を積んで補強する人々'],
  memorial:['供奉牌位的廳堂','位牌を安置した広間'],
  flood:['遭洪水淹沒的城郊','洪水に見舞われた町外れ'],
  drought:['乾旱開裂的田地','干ばつでひび割れた農地'],
  'city-harvest':['農人將收割的稻穀紮成束，合力搬上牛車','刈り取った稲を束ね、力を合わせて牛車に積む農民たち']
 });
 function sceneAsset(id){
  return '/assets/event-scenes/'+id+'.webp';
 }
 // A bulletin can include several cities or simultaneous losses. Pick the
 // most specific scene independently of city order and keep all text rows.
 const shockScenes=[
  ['tsunami','tsunami'],['fire','fire','spread'],['epidemic','illness'],
  ['debris-flow','debris','debris_flow'],['flood','breach','outburst','flood'],
  ['quake-lake','lake','backwater','drained'],['landslide','slide','landslide'],
  ['liquefaction','liquefaction']
 ];
 function shockScene(causes=[]){
  const active=new Set(causes);
  return shockScenes.find(([, ...keys])=>keys.some(key=>active.has(key)))?.[0]||'earthquake';
 }
 function sceneForEvent(row){
  if(!Object.hasOwn(KINDS,row?.kind))return undefined;
  if(row.kind==='work_completed')return Object.hasOwn(WORK_SCENES,row.details?.project)?'works-'+row.details.project:undefined;
  if(CHAPTER_TEXT[row.kind]?.works)return 'works-'+row.kind.slice('historical_works_'.length);
  if(Object.hasOwn(embassy,row.kind))return 'wu-southern-mission';
  if(row.kind==='regional_disaster')return Object.hasOwn(HAZARDS,row.details?.hazard)?'weather-'+row.details.hazard:undefined;
  if(row.kind==='disaster_chronicle')return CHRONICLE[row.details?.episode]?.scene||'drought';
  if(row.kind==='earthquake')return shockScene(row.details?.losses?.map(loss=>loss.secondary));
  if(row.kind==='quake_damage')return shockScene(row.details?.causes);
  if(row.kind==='city_disaster')return row.details?.disaster==='flood'?'flood':'drought';
  return CHAPTER_TEXT[row.kind]?.scene??ESTABLISHED_SCENES[row.kind]??row.kind.replaceAll('_','-');
 }
 const STAFF=new Set(['staff_candidate','staff_hired','staff_declined','staff_expired','staff_salary','staff_allegiance']);
 const OPERATIONS=new Set(['domestic_report','transport_departed','transport_arrived','transport_returned','transport_weather']);
 const FACILITIES=new Set(['town_developed','officer_treated','officer_studied','grain_traded','equipment_bought','prevention_improved','city_disaster']);
 const CITY_OPERATIONS=new Set(['city_developed','civil_unrest']);
 const RUNAN_JOINS=new Set(['historical_runan_liu_pi_joins','historical_runan_gong_du_joins']);
 const EQUIPMENT=new Set(['equipment_acquired']);
 const TREASURY=new Set(['treasure_found','treasure_search_failed','treasure_sold','officer_rewarded','governor_assigned']);
 const SUPPLY=new Set(['march_resupplied','march_starvation','march_retreat']);
 const SUPPLY_REASONS=new Set(['city','convoy','cargo','shortage','route_blocked','no_friendly_city','origin_changed','target_changed','completed','node_wait_return','node_wait_received','node_wait_rescue','node_wait_no_exit']);
 const FOUNDINGS=new Set(['faction_founded','faction_founding_skipped']);
 const COUPS=new Set(['faction_coup','faction_coup_skipped']);
 // Fixed snapshot sizes for factions, people and cities where specified.
 const HISTORICAL_CAMPAIGNS=Object.freeze({
  historical_guandu:[2],historical_sun_liu_alliance:[2],historical_cao_southern_campaign:[3],
  historical_sun_liu_marriage:[2,3,2],
  historical_tongguan:[3,3],historical_sun_liu_alliance_ended:[2,2],historical_yiling:[2,2],
  historical_xiang_river_boundary:[2,2,3],historical_hefei:[2,3,3],historical_hefei_defense:[2,2,1],
  historical_hanzhong_preparation:[2,3,3],historical_hanzhong:[2,2,3],historical_dingjun:[2,2,1],
  historical_nanzhong:[2,2,3],historical_liaodong:[2,3,2],
  ...Object.fromEntries(Object.entries(CHAPTER_TEXT).map(([kind,chapter])=>[kind,chapter.counts]))
 });
 const MILESTONES=new Set([...Object.keys(HISTORICAL_CAMPAIGNS),...Object.keys(THREE_VISITS),...Object.keys(SOUTHERN_MISSION)]);
 const HISTORICAL=new Set(['disaster_chronicle',...MILESTONES,...FOUNDINGS,...COUPS]);
 const BATTLE_HISTORY=new Set(['battle_started','battle_result','battle_supply_exhausted','city_captured',
  'duel_started','duel_result','tactic','ai_campaign','march_weather','march_arrived','march_returned','route_discovered',...SUPPLY]);
 const HISTORY_FILTERS={all:['全部','すべて'],own:['本方勢力','自勢力'],historical:['史實','史実'],battle:['戰鬥・行軍','戦闘・行軍']};
 const WORLD=new Set(['earthquake','quake_damage','road_interrupted','road_restored','campaign_start','officer_appeared','officer_death','succession','faction_ended','faction_founded','faction_founding_skipped','faction_coup','faction_coup_skipped',...Object.keys(HISTORICAL_CAMPAIGNS),'city_founded','city_upgraded','city_renamed','city_captured','new_year','campaign_victory','campaign_defeat']);
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const clone=value=>JSON.parse(JSON.stringify(value));
 const beltId=(event,year)=>typeof event==='string'&&/^belt-[0-9]+-[a-z]+(?:-[a-z]+)*$/.test(event)&&(!year||event.startsWith(`belt-${year}-`));
 const inRange=(x,a,b)=>Number.isSafeInteger(x)&&x>=a&&x<=b;
 const QUAKE_HAZARDS=Object.freeze({none:['',''],landslide:['山崩','山崩れ'],debris_flow:['山崩轉泥石流','山崩れと土石流'],flood:['河岸潰淹','河岸の決壊'],fire:['火災','火災']});
 const SHOCK_CAUSES=Object.freeze({
  shaking:['震動','揺れ'],slide:['山崩','山崩れ'],debris:['泥石流','土石流'],fire:['失火','出火'],
  breach:['河岸潰淹','堤防決壊'],liquefaction:['土壤液化','地盤の液状化'],spread:['延燒','延焼'],
  lake:['山崩堵江','河道閉塞'],backwater:['堰塞湖回水','土砂ダムの湛水'],outburst:['堰塞湖潰決','土砂ダム決壊'],
  drained:['堰塞湖消退','湛水解消'],tsunami:['海嘯','津波'],illness:['震後疫病','震災後の疫病']
 });
 const DAMAGE_LABELS={
  dead:['居民死亡','住民死亡'],displaced:['新增待安置','新たな避難者'],wall:['城牆耐久','城壁耐久'],
  damage:['新增民居震損','家屋被害増加'],land:['耕地','農地'],industry:['產業','産業'],governance:['治理','統治'],
  gold:['金','資金'],grain:['糧','兵糧'],reserves:['預備兵','予備兵'],troops:['駐軍','駐屯兵'],injured:['武將受傷','武将負傷'],health:['體力合計','体力合計']
 };
 function validDamage(row){
  const d=row.details,b=d?.before,o=d?.offset,r=d?.relief,l=d?.loss;
  const numbers=(a,keys)=>a&&Object.keys(a).length===keys.length&&keys.every(k=>inRange(a[k],0,Number.MAX_SAFE_INTEGER));
  const limits={water:3,lake:2,port:2,slope:3,embers:1};
  return row.audience==='world'&&row.city_ids?.length===1&&!row.person_ids?.length&&!row.factions?.length&&
   d&&Object.keys(d).length===10&&[0,6,7,8,9].includes(d.degree)&&inRange(d.wave,0,3)&&
   Array.isArray(d.causes)&&d.causes.length>0&&d.causes.every(c=>typeof c==='string'&&Object.hasOwn(SHOCK_CAUSES,c))&&
   new Set(d.causes).size===d.causes.length&&!!d.wave===d.causes.includes('tsunami')&&
   d.timers&&!Array.isArray(d.timers)&&typeof d.timers==='object'&&Object.entries(d.timers).every(([k,n])=>Object.hasOwn(limits,k)&&inRange(n,1,limits[k]))&&
   numbers(b,['population','gold','grain','wall','damage','land','industry','governance','reserves','preparedness'])&&
   numbers(l,['dead','displaced','wall','damage','land','industry','governance','gold','grain','reserves'])&&
   l.dead%100===0&&l.displaced%100===0&&l.dead+l.displaced<=b.population&&b.wall+l.wall<=100&&b.damage+l.damage<=50&&
   ['land','industry','governance','gold','grain','reserves'].every(k=>l[k]<=b[k])&&
   Array.isArray(d.roster)&&d.roster.length<=100&&d.roster.every(p=>Array.isArray(p)&&p.length===2&&p.every(n=>inRange(n,0,100000000)))&&
   numbers(d.staff,['injured','health','troops'])&&d.staff.injured<=d.roster.length&&
   r&&typeof r.cutoff==='boolean'&&inRange(r.waiting,0,Number.MAX_SAFE_INTEGER)&&inRange(r.damage,0,b.damage)&&
   o&&['','flood','drought'].includes(o.monthly)&&inRange(o.level,0,3)&&inRange(o.grain,0,1e8)&&inRange(o.people,0,Number.MAX_SAFE_INTEGER)&&inRange(o.damage,0,b.damage);
 }
 const aftershockId=event=>typeof event==='string'&&/^belt-[0-9]+-[a-z]+(?:-[a-z]+)*-after-[1-9]$/.test(event);
 function validSource(row){
  const d=row.details;
  if(!Object.hasOwn(d,'aftershock'))return beltId(d.event,row.year);
  const p=d.aftershock;
  if(!p||Object.keys(p).length!==3||!inRange(p.delay,1,9)||!(row.turn>p.delay)||
     !inRange(p.magnitude,60,80)||d.magnitude>=p.magnitude||!Array.isArray(d.recovery))return false;
  const slot=(row.month-1)*3+(row.day-1)/10;
  return inRange(slot,0,35)&&beltId(p.event,row.year-(slot<p.delay?1:0))&&d.event===`${p.event}-after-${p.delay}`;
 }
 function validQuakeLoss(loss,id,after,degree){
  return loss&&Object.keys(loss).length===(after?12:10)&&loss.city===id&&typeof loss.secondary==='string'&&
   Object.hasOwn(QUAKE_HAZARDS,loss.secondary)&&inRange(loss.stock,0,100000000)&&
   inRange(loss.grain_loss,0,loss.stock)&&inRange(loss.residents,0,Number.MAX_SAFE_INTEGER)&&
   inRange(loss.population_loss,0,loss.residents)&&loss.population_loss%100===0&&
   (!after||(inRange(loss.unrepaired,0,loss.prior_damage)&&inRange(loss.extra_damage,0,loss.damage_added)&&
     loss.extra_damage===Math.min(50-loss.prior_damage-loss.damage_added+loss.extra_damage,Math.ceil(loss.unrepaired*(degree-5)/12))))&&
   inRange(loss.preparedness,0,100)&&inRange(loss.prior_damage,0,50)&&
   inRange(loss.damage_added,0,50-loss.prior_damage)&&inRange(loss.level,0,3);
 }
 function validQuake(row,cityCount){
  const d=row.details,o=d?.origin;
  return row.audience==='world'&&row.person_ids?.length===0&&row.factions?.length===0&&
   d&&Object.keys(d).length===(Object.hasOwn(d,'aftershock')?9:Object.hasOwn(d,'recovery')?8:Object.hasOwn(d,'losses')?7:6)&&validSource(row)&&inRange(d.magnitude,55,80)&&
   Array.isArray(d.belt)&&d.belt.length===2&&d.belt.every(s=>typeof s==='string'&&s.length>0&&s.length<=64)&&
   o&&Object.keys(o).length===6&&inRange(o.lon,9000,13500)&&inRange(o.lat,1500,4400)&&
   inRange(o.strike,0,179)&&inRange(o.depth,1,70)&&inRange(o.major,0,5000)&&
   inRange(o.minor,0,o.major)&&inRange(d.roads,0,475)&&Array.isArray(d.towns)&&
   d.towns.length<=cityCount&&Array.isArray(row.city_ids)&&row.city_ids.length===d.towns.length&&
   new Set(row.city_ids).size===d.towns.length&&d.towns.every((t,i)=>Array.isArray(t)&&t.length===2&&
    row.city_ids[i]===t[0]&&inRange(t[1],6,d.magnitude>=66?9:d.magnitude>=60?8:7))&&
   (!Object.hasOwn(d,'losses')||(Array.isArray(d.losses)&&d.losses.length===d.towns.length&&
    d.losses.every((loss,i)=>validQuakeLoss(loss,row.city_ids[i],!!d.aftershock,d.towns[i][1]))))&&
   (!Object.hasOwn(d,'recovery')||(Array.isArray(d.losses)&&Array.isArray(d.recovery)&&d.recovery.length===d.towns.length&&
    d.recovery.every((v,i)=>Array.isArray(v)&&v.length===3&&v[0]===row.city_ids[i]&&
     v[1]===(d.towns[i][1]>=7?d.losses[i].damage_added:(d.losses[i].extra_damage??0))&&v[2]===d.losses[i].population_loss)));
 }
 function validRoadEvent(row){
  const d=row.details;
  const belt=row.kind==='road_restored'&&(beltId(d?.event)||aftershockId(d?.event));
  return row.audience==='world'&&row.city_ids?.length===2&&row.city_ids[0]!==row.city_ids[1]&&
   row.person_ids?.length===0&&row.factions?.length===0&&d?.source==='earthquake'&&
   Object.keys(d).length===9&&(belt?inRange(d.magnitude,55,80):[55,62,68].includes(d.magnitude))&&Number.isInteger(d.intensity)&&
   d.intensity>=7&&d.intensity<=9&&Number.isSafeInteger(d.radius_km)&&d.radius_km>0&&
   Number.isSafeInteger(d.roads)&&d.roads>0&&Array.isArray(d.towns)&&d.towns.every(t=>
    Array.isArray(t)&&t.length===2&&typeof t[0]==='string'&&Number.isInteger(t[1])&&t[1]>=6&&t[1]<=9)&&
   (belt||typeof d.event==='string'&&/^quake-[0-9]+-(?:[0-9]|1[0-8])$/.test(d.event))&&
   typeof d.piece==='string'&&/^[0-9a-f]{16}$/.test(d.piece)&&Number.isSafeInteger(d.duration)&&d.duration>=1&&d.duration<=3;
 }
 function validCompletion(row){
  const d=row.details, work=WORK_SCENES[d.project];
  return row.audience==='world'&&typeof d.project==='string'&&Object.hasOwn(WORK_SCENES,d.project)&&
   row.person_ids.length===0&&row.city_ids.length===1&&row.city_ids[0]===work.city&&row.factions.length===1&&
   Object.keys(d).length===2&&Number.isSafeInteger(d.gain)&&d.gain>=0&&d.gain<=work.gain;
 }
 function validCivic(row){
  const d=row.details;
  if(row.audience!=='world')return false;
  if(row.kind==='court_decision')return Object.keys(d).length===2&&
   ['separate','repudiate','dismiss','promote','break_treaty'].includes(d.op)&&
   Number.isInteger(d.bond)&&d.bond>=0&&d.bond<=100&&row.person_ids.length<=2&&
   row.city_ids.length===1&&[1,2].includes(row.factions.length);
  const size=d.outcome==='defected'?2:1;
  return row.day===1&&Object.keys(d).length===3&&['warning','defected','suppressed','averted'].includes(d.outcome)&&
   Number.isInteger(d.loyalty)&&d.loyalty>=0&&d.loyalty<=100&&Number.isSafeInteger(d.troops)&&d.troops>=0&&
   row.person_ids.length===1&&row.city_ids.length===size&&row.factions.length===size;
 }
 function validEvent(row,cityCount=Number.MAX_SAFE_INTEGER,denominator=1000,grainScale=denominator===50?10:1000/denominator,individual=false){
  if(row?.kind==='diplomacy_result'&&!validDiplomacyEvent(row))return false;
  if(Object.hasOwn(SOUTHERN_MISSION,row?.kind)&&!validSouthernMission(row))return false;
  if(row?.kind==='city_harvest'&&!validHarvest(row,cityCount))return false;
  if(row?.kind==='regional_disaster'&&!validWeather(row,cityCount))return false;
  if(row?.kind==='disaster_chronicle'&&!validChronicle(row))return false;
  if(row?.kind==='quake_damage'&&!validDamage(row))return false;
  if(row?.kind==='earthquake'&&!validQuake(row,cityCount))return false;
  if(['road_interrupted','road_restored'].includes(row?.kind)&&!validRoadEvent(row))return false;
  return !!row&&Number.isSafeInteger(row.id)&&row.id>0&&Object.hasOwn(KINDS,row.kind)&&['player','world'].includes(row.audience)&&
   Number.isSafeInteger(row.year)&&row.year>0&&Number.isInteger(row.month)&&row.month>=1&&row.month<=12&&[1,11,21].includes(row.day)&&Number.isSafeInteger(row.turn)&&row.turn>0&&
   ['person_ids','city_ids','factions'].every(key=>Array.isArray(row[key])&&row[key].every(id=>typeof id==='string'&&id.length<=128))&&
   !!row.details&&typeof row.details==='object'&&!Array.isArray(row.details)&&
   (row.kind!=='child_birth'||validBirth(row))&&
   (row.kind!=='work_completed'||validCompletion(row))&&
   (!['officer_unrest','court_decision'].includes(row.kind)||validCivic(row))&&(!STAFF.has(row.kind)||validStaffEvent(row,cityCount))&&(!TREASURY.has(row.kind)||validTreasuryEvent(row))&&(!FACILITIES.has(row.kind)||validFacilityEvent(row,grainScale))&&(!CITY_OPERATIONS.has(row.kind)||validCityDevelopmentEvent(row,individual))&&(row.kind!=='battle_supply_exhausted'||validBattleSupplyEvent(row,denominator))&&(row.kind!=='battle_result'||!Object.hasOwn(row.details,'coalition')||validCoalitionCapture(row))&&(!EQUIPMENT.has(row.kind)||validEquipmentEvent(row))&&(!OPERATIONS.has(row.kind)||validOperationEvent(row,cityCount))&&(!SUPPLY.has(row.kind)||validSupplyEvent(row))&&(!FOUNDINGS.has(row.kind)||validFoundingEvent(row))&&(!COUPS.has(row.kind)||validCoupEvent(row))&&(!Object.hasOwn(HISTORICAL_CAMPAIGNS,row.kind)||validHistoricalCampaign(row,grainScale))&&(!Object.hasOwn(THREE_VISITS,row.kind)||validThreeVisit(row))&&(row.kind!=='city_upgraded'||validSizeEvent(row))&&(row.kind!=='city_renamed'||validNameEvent(row))&&(row.kind!=='tactic'||validTacticEvent(row));
 }
 function validBirth(row){
  const {father,mother,children}=row.details;
  return row.audience==='player'&&!row.person_ids.length&&!row.city_ids.length&&
   row.factions.length===1&&!!row.factions[0]&&row.factions[0]!=='neutral'&&
   Object.keys(row.details).length===3&&Array.isArray(children)&&children.length>0&&children.length<=100&&
   [father,mother,...children].every(name=>typeof name==='string'&&name.trim()&&[...name].length<=64);
 }
 function validHarvest(row,cityCount){
  const {details,city_ids:cities,person_ids:people,factions}=row;
  return row.audience==='player'&&row.month===10&&row.day===1&&
   Array.isArray(cities)&&cities.length>0&&cities.length<=cityCount&&new Set(cities).size===cities.length&&
   Array.isArray(people)&&people.length===0&&Array.isArray(factions)&&factions.length===1&&
   details&&Object.keys(details).join(',')==='bonuses'&&Array.isArray(details.bonuses)&&
   details.bonuses.length===cities.length&&details.bonuses.every(value=>Number.isSafeInteger(value)&&value>=0&&value<=100000000);
 }
 function validSouthernMission(row){
  const {details:d,kind,year,person_ids:people}=row;
  const pair=Array.isArray(people)&&people.length===2&&people[0]==='historical-zhu-ying-wu'&&people[1]==='historical-kang-tai-wu';
  const window=year*12+row.month>=227*12+2&&year*12+row.month<230*12+12;
  if(Object.hasOwn(embassy,kind))return window&&pair&&row.audience==='world'&&row.city_ids?.length===0&&
   row.factions?.length===1&&row.factions[0]==='wu'&&d&&Object.keys(d).length===0;
  const validPeople=Array.isArray(people)&&(people.length===0||(kind==='historical_wu_southern_mission'&&pair));
  const report=row.audience==='world'&&kind==='historical_wu_southern_mission'&&people?.length===2&&d?.storm_days===0;
  if((!report&&row.audience!=='player')||row.factions?.length!==1||row.factions[0]!=='wu'||!validPeople||
     row.city_ids?.length!==2||!['kuaiji','yizhou'].includes(row.city_ids[0])||row.city_ids[1]!=='luzon'||!d)return false;
  const keys=Object.keys(d).sort().join(',');
  if(kind==='historical_wu_southern_mission')return keys==='days,storm_days'&&((window&&pair)||(year===244&&!report))&&
   [0,10,20].includes(d.storm_days)&&Number.isSafeInteger(d.days)&&d.days>d.storm_days&&d.days<=10020;
  if(kind==='luzon_landing')return keys==='can_build'&&typeof d.can_build==='boolean';
  return keys==='troops,work_days'&&Number.isSafeInteger(d.troops)&&d.troops>=10000&&d.troops<=100000000&&
   d.work_days===Math.ceil(3600000/d.troops);
 }
 function validThreeVisit(row){
  const {audience,factions,person_ids:people,city_ids:cities,details}=row;
  return audience==='player'&&factions.length===1&&factions[0]==='shu'&&Object.keys(details).length===0&&
   people.length===2&&people[0]==='san14-candidate-0952'&&people[1]==='san14-candidate-0440'&&
   cities.length>=1&&cities.length<=2&&cities.at(-1)==='xiangyang'&&cities.every(id=>id&&id.trim()===id)&&new Set(cities).size===cities.length;
 }
 function validDiplomacyEvent(row){
  const d=row.details;
  const aid=d?.action==='request_grain';
  const fields=aid?'action,aid_reason,duration,grain,request_number,score,success':'action,duration,score,success';
  return row.factions?.length===2&&
   d&&Object.keys(d).sort().join(',')===fields&&
   ['truce','passage','commerce','renounce','bargain','goodwill','alliance','return_captives','request_attack','request_grain','surrender'].includes(d.action)&&
   (!aid||Number.isSafeInteger(d.grain)&&d.grain>0&&Number.isSafeInteger(d.request_number)&&d.request_number>0&&
    ['accepted','insufficient_surplus','relations'].includes(d.aid_reason)&&d.success===(d.aid_reason==='accepted'))&&
   typeof d.success==='boolean'&&Number.isInteger(d.score)&&d.score>=0&&d.score<=200&&
   Number.isInteger(d.duration)&&(d.action==='alliance'?d.duration>=1&&d.duration<=72:d.duration===0)&&
   row.city_ids?.length===(d.action==='request_attack'?2:1)&&row.person_ids?.length===(d.action==='return_captives'?2:1);
 }
 function validHistoricalCampaign(row,grainScale){
  const validIds=(ids,min,max)=>ids.length>=min&&ids.length<=max&&ids.every(id=>id.length>0&&id.trim()===id)&&new Set(ids).size===ids.length;
  if(row.kind==='historical_longyou_response'){
   const d=row.details, eligible=['san14-candidate-0203','san14-candidate-0972','san14-candidate-0010','san14-candidate-0408'];
   if(row.audience!=='world'||row.year!==228||row.month>3||
      row.factions.join(',')!=='shu,wei'||row.city_ids.join(',')!=='nanan,tianshui,anding')return false;
   if(!Object.keys(d).length)return row.person_ids.join(',')==='san14-candidate-0440';
   return Object.keys(d).sort().join(',')==='governor_withdrew,joined'&&typeof d.governor_withdrew==='boolean'&&
    Array.isArray(d.joined)&&d.joined.every(id=>eligible.includes(id))&&
    d.joined.join(',')===eligible.filter(id=>d.joined.includes(id)).join(',')&&
    row.person_ids.join(',')===['san14-candidate-0440',...d.joined,...(d.governor_withdrew?['san14-candidate-0764']:[])].join(',');
  }
  const [factions,people,cities]=HISTORICAL_CAMPAIGNS[row.kind];
  let validDetails=Object.keys(row.details).length===0;
  if(CHAPTER_TEXT[row.kind]?.alternative){
   const d=row.details;
   validDetails=Object.keys(d).sort().join(',')==='branch,gold,grain,morale,relation,troops'&&
    ['record','diverge'].includes(d.branch)&&['gold','grain','morale','relation','troops'].every(k=>Number.isSafeInteger(d[k]))&&
    d.gold<=0&&d.gold>=-50&&d.grain<=0&&d.troops>=0&&d.troops<=99999&&Math.abs(d.morale)<=100&&
    d.relation>=-8&&d.relation<=10&&(d.branch==='record'?d.gold===0:
     d.grain===0&&d.troops===0&&d.relation===0&&d.morale>=0&&d.morale<=4);
  }
  if(row.kind==='historical_arc_pallava'){
   const d=row.details;
   validDetails=validDetails&&row.year===300&&['realm_paithan','realm_vijayapuri'].includes(row.factions[0])&&
    row.city_ids[0]==='vijayapuri'&&(d.branch==='diverge'||(d.grain===0&&d.troops===0&&d.relation===0&&d.morale===0));
  }
  const opening=CHAPTER_TEXT[row.kind]?.opening;
  if(opening){
   const match=(list,expected)=>Array.isArray(list)&&list.length===expected.length&&list.every((v,i)=>v===expected[i]);
   const d=row.details,within=(value,limit)=>value>=Math.min(0,limit)&&value<=Math.max(0,limit);
   validDetails=validDetails&&row.year===opening.year&&row.month===opening.month&&
    match(row.city_ids,opening.cities)&&match(row.person_ids,opening.people)&&match(row.factions,opening.sides)&&
    !d.grain&&!d.troops&&(d.branch==='diverge'||within(d.relation,opening.relation)&&within(d.morale,opening.morale));
  }
  if(row.kind==='historical_arc_xiyu'){
   const d=row.details;
   validDetails=validDetails&&row.year===222&&row.month===2&&row.factions[0]==='wei'&&
    row.city_ids[0]==='henan'&&row.person_ids[0]==='san14-candidate-0526'&&
    (d.branch==='diverge'||(d.grain===0&&d.troops===0&&d.relation===0&&d.morale===0));
  }
  if(row.kind==='historical_dong_zhuo_relocation')validDetails=validDongZhuoRelocation(row,grainScale);
  if(RUNAN_JOINS.has(row.kind)){
   const d=row.details;
   validDetails=Object.keys(d).sort().join(',')==='deployed,troops'&&
    Number.isSafeInteger(d.troops)&&d.troops>=500&&d.troops<=10000&&typeof d.deployed==='boolean';
  }
  if(row.kind==='historical_runan_liu_biao_refuge'){
   const d=row.details;
   validDetails=Object.keys(d).join(',')==='dispersed'&&Number.isSafeInteger(d.dispersed)&&d.dispersed>=0&&d.dispersed<=10000;
  }
  return row.audience==='world'&&validDetails&&
   validIds(row.person_ids,people??1,people??4)&&validIds(row.city_ids,cities??1,cities??8)&&validIds(row.factions,factions,factions);
 }
 function validDongZhuoRelocation(row,grainScale){
  if(row.year!==190||row.month!==2||row.factions[0]!=='dong_zhuo'||row.person_ids[0]!=='san14-candidate-0736'||
     row.city_ids[0]!=='henan'||row.city_ids[1]!=='jingzhao')return false;
  const d=row.details,keys=Object.keys(d);
  if(!keys.length)return true;
  const inRange=(value,min,max)=>Number.isSafeInteger(value)&&value>=min&&value<=max;
  const hasLoot=Object.hasOwn(d,'loot'),legacyTroops=Object.hasOwn(d,'troops_to_reserves');
  const expectedKeys=`damage_after,damage_before,${hasLoot?'loot,':''}lost,moved,town_after,town_before${legacyTroops?',troops_to_reserves':''}`;
  if(keys.sort().join(',')!==expectedKeys||
     !inRange(d.town_before,1,3)||d.town_after!==1||!inRange(d.damage_before,0,50)||d.damage_after!==50)return false;
  const {moved,lost,loot}=d,limits={gold:100000000,grain:100000000,population:CITY_POPULATION_LIMIT};
  const reserveTransfer=Object.hasOwn(moved??{},'reserves')&&!legacyTroops;
  if((reserveTransfer||legacyTroops)&&!hasLoot)return false;
  if(reserveTransfer)limits.reserves=100000000;
  if(legacyTroops){
   if(!inRange(d.troops_to_reserves,0,moved?.troops))return false;
   limits.troops=100000000;
  }
  if(hasLoot){
   if(!loot||typeof loot!=='object'||Array.isArray(loot))return false;
   const lootFields=Object.hasOwn(loot,'grain')?['gold','grain','treasure']:['gold','treasure'];
   if(Object.keys(loot).sort().join(',')!==lootFields.join(',')||
      lootFields.some(field=>!inRange(loot[field],0,RELOCATION_LOOT_LIMITS[field]*(field==='grain'?grainScale:1))))return false;
  }
  return [moved,lost].every(amounts=>amounts&&typeof amounts==='object'&&!Array.isArray(amounts)&&
   Object.keys(amounts).sort().join(',')===Object.keys(limits).join(',')&&
   Object.entries(limits).every(([field,cap])=>inRange(amounts[field],0,cap)&&
    ((!reserveTransfer&&!legacyTroops&&field!=='population')||amounts[field]%100===0)))&&
   Object.entries(limits).every(([field,cap])=>moved[field]+lost[field]<=cap)&&
   (!hasLoot||(moved.gold+loot.gold<=limits.gold&&moved.grain+(loot.grain??0)<=limits.grain));
 }
 function validTacticEvent(row){
  const d=row.details,base=['tactic','success'],extra=Object.keys(d).filter(k=>!base.includes(k));
  if(!Number.isInteger(d.tactic)||d.tactic<0||d.tactic>15||typeof d.success!=='boolean')return false;
  if(!extra.length)return true;
  const keys=fields=>extra.length===fields.length&&fields.every(k=>Object.hasOwn(d,k));
  const amount=v=>Number.isSafeInteger(v)&&v>=0&&v<=100000000;
  if(d.tactic===2)return keys(['condition','condition_count'])&&d.condition==='phantom'&&Number.isInteger(d.condition_count)&&(d.success?[2,3]:[0]).includes(d.condition_count);
  if(d.tactic===15)return validQimenEvent(d,keys);
  if(d.tactic===10)return keys(['condition','condition_counts'])&&d.condition==='chain'&&Array.isArray(d.condition_counts)&&(d.success?d.condition_counts.length>=2&&d.condition_counts.length<=40:d.condition_counts.length===0)&&d.condition_counts.every(item=>item&&typeof item==='object'&&!Array.isArray(item)&&Object.keys(item).length===2&&typeof item.id==='string'&&item.id.length>0&&item.id.length<=128&&item.id.trim()===item.id&&Number.isInteger(item.remaining)&&item.remaining>=3&&item.remaining<=5)&&new Set(d.condition_counts.map(item=>item.id)).size===d.condition_counts.length;
  if(d.tactic===5)return keys(['affected_side','grain_before','grain_after','grain_loss'])&&['attackers','defenders'].includes(d.affected_side)&&[d.grain_before,d.grain_after,d.grain_loss].every(amount)&&d.grain_before-d.grain_after===d.grain_loss&&(d.success||d.grain_loss===0);
  if(d.tactic===8)return keys(['success_percent','target_loyalty','guaranteed_failure'])&&Number.isInteger(d.success_percent)&&d.success_percent>=0&&d.success_percent<=100&&Number.isInteger(d.target_loyalty)&&d.target_loyalty>=0&&d.target_loyalty<=100&&typeof d.guaranteed_failure==='boolean'&&d.guaranteed_failure===(d.target_loyalty>=71)&&d.guaranteed_failure===(d.success_percent===0)&&(!d.guaranteed_failure||!d.success);
  return false;
 }
 function validQimenEvent(d,keys){
  if(d.condition!=='qimen')return false;
  if(d.qimen_phase==='cast')return keys(['condition','condition_count','qimen_phase'])&&Number.isInteger(d.condition_count)&&(d.success?d.condition_count>=5&&d.condition_count<=9:d.condition_count===0);
  if(d.qimen_phase!=='daily'||!d.success||!keys(['condition','qimen_phase','qimen_ticks','experience_id','experience_gain'])||typeof d.experience_id!=='string'||!d.experience_id||d.experience_id.length>128||d.experience_id.trim()!==d.experience_id||!Number.isInteger(d.experience_gain)||d.experience_gain<0||d.experience_gain>2550||!Array.isArray(d.qimen_ticks)||!d.qimen_ticks.length||d.qimen_ticks.length>40)return false;
  return d.qimen_ticks.every(t=>t&&typeof t==='object'&&!Array.isArray(t)&&Object.keys(t).sort().join(',')==='before,id,loss,remaining,troops_after,troops_before'&&typeof t.id==='string'&&t.id.length>0&&t.id.length<=128&&t.id.trim()===t.id&&['before','remaining','troops_before','troops_after','loss'].every(k=>Number.isInteger(t[k]))&&t.before>=1&&t.before<=9&&t.remaining===t.before-1&&t.troops_before>=0&&t.troops_before<=10000&&t.troops_after>=0&&t.troops_after<=t.troops_before&&t.loss===t.troops_before-t.troops_after&&t.loss>=Math.min(80,t.troops_before)&&t.loss<=Math.min(150,t.troops_before))&&new Set(d.qimen_ticks.map(t=>t.id)).size===d.qimen_ticks.length;
 }
 function validCoupEvent(row){
  const d=row.details;
  if(row.audience!=='world'||row.day!==1||row.factions.length!==1||!row.factions[0]||
   row.city_ids.length>100||row.city_ids.some(id=>!id)||new Set(row.city_ids).size!==row.city_ids.length||
   row.person_ids.length!==4||row.person_ids.some(id=>!id)||new Set(row.person_ids).size!==4||
   Object.keys(d).sort().join(',')!=='coup_id,reason,released_troops'||
   typeof d.coup_id!=='string'||!/^[a-z][a-z0-9_-]{0,79}$/.test(d.coup_id)||
   !Number.isSafeInteger(d.released_troops)||d.released_troops<0)return false;
  return row.kind==='faction_coup'?row.city_ids.length>0&&d.reason==='executed'&&d.released_troops<=30000:
   d.reason==='conditions_changed'&&d.released_troops===0;
 }
 function validFoundingEvent(row){
  const d=row.details;
  if(row.audience!=='world'||row.day!==1||row.city_ids.length<1||row.city_ids.length>2||row.factions.length!==1||
   row.city_ids.some(id=>!id)||new Set(row.city_ids).size!==row.city_ids.length||!row.factions[0]||!row.person_ids.length||row.person_ids.length>100||
   row.person_ids.some(id=>!id)||new Set(row.person_ids).size!==row.person_ids.length||
   Object.keys(d).sort().join(',')!=='founding_id,reason,reserves'||
   typeof d.founding_id!=='string'||!/^[a-z][a-z0-9_-]{0,79}$/.test(d.founding_id)||
   !Number.isSafeInteger(d.reserves)||d.reserves<0)return false;
  return row.kind==='faction_founded'?d.reason==='formed'&&d.reserves<=1000*row.person_ids.length:
   ['city_occupied','leader_unavailable'].includes(d.reason)&&d.reserves===0;
 }
 function validDisasterFee(d,bases){
  return Number.isSafeInteger(d.cost_factor)&&d.cost_factor>=8000&&d.cost_factor<=61800&&
   bases.some(base=>Math.floor((base*d.cost_factor+5000)/10000)===d.gold);
 }
 function validFacilityEvent(row,grainScale){
  const d=row.details,k=row.kind,fields={town_developed:['actor','from_town','to_town','gold'],officer_treated:['actor','target','gold','before','after'],officer_studied:['actor','target','gold','before','after','bonus'],grain_traded:['actor','direction','batches','grain','gold','rate'],equipment_bought:['actor','target','slot','item','previous','gold'],prevention_improved:['actor','gold','gain','repair','preparedness_before','preparedness_after','damage_before','damage_after'],city_disaster:['disaster','gold','grain','reserves','rate','preparedness_before','preparedness_after','damage_before','damage_after']}[k];
  if(k==='officer_studied'&&Object.hasOwn(d,'tier'))fields.push('tier');
  if(k==='prevention_improved'&&Object.hasOwn(d,'cost_factor'))fields.push('cost_factor');
  if(k==='town_developed'&&Object.hasOwn(d,'grain'))fields.push('grain');
  if(k==='grain_traded'&&['battle_id','side','destination'].some(key=>Object.hasOwn(d,key)))fields.push('battle_id','side','destination');
  if(k==='grain_traded'&&Object.hasOwn(d,'emergency'))fields.push('emergency');
  if(k==='grain_traded'&&Object.hasOwn(d,'market_city'))fields.push('market_city');
  const num=(key,min,max)=>Number.isSafeInteger(d[key])&&d[key]>=min&&d[key]<=max,people=k==='city_disaster'?[]:[...new Set([d.actor,...(Object.hasOwn(d,'target')?[d.target]:[])])];
  if(row.audience!=='player'||row.city_ids.length!==1||!row.city_ids[0]||row.factions.length!==1||!row.factions[0]||people.some(id=>typeof id!=='string'||!id)||Object.keys(d).sort().join(',')!==fields.sort().join(',')||JSON.stringify(row.person_ids)!==JSON.stringify(people)||!num('gold',0,100000000))return false;
  if(k==='town_developed')return num('from_town',1,2)&&d.to_town===d.from_town+1&&d.gold>0&&
   (!Object.hasOwn(d,'grain')||d.gold===500*d.from_town&&d.grain===2000*d.from_town);
  if(k==='officer_studied'&&Object.hasOwn(d,'tier')){
   if(!num('tier',0,7)||!num('before',1,84)||!num('after',2,85)||!num('bonus',1,84))return false;
   const [base,low,high]=d.before<=30?[90,2,3]:d.before<=60?[60,3,4]:[30,2,3];
   return d.gold===base+10*d.tier&&d.bonus>=d.after-d.before&&
    d.after>=Math.min(85,d.before+low)&&d.after<=Math.min(85,d.before+high);
  }
  if(k==='officer_treated'||k==='officer_studied')return num('before',k==='officer_treated'?0:1,k==='officer_treated'?100:79)&&num('after',1,k==='officer_treated'?100:89)&&d.after>d.before&&d.gold>0&&(k==='officer_treated'||num('bonus',1,88)&&d.after-d.before>=5&&d.after-d.before<=12);
  if(k==='grain_traded'){
   const batch=100*grainScale;
   if(!['buy','sell'].includes(d.direction)||!num('batches',1,1000)||!num('rate',1,100)||!num('grain',1,1000*batch))return false;
   if(Object.hasOwn(d,'market_city')&&(typeof d.market_city!=='string'||!/^[a-z][a-z0-9_-]{0,79}$/.test(d.market_city)||
    (!Object.hasOwn(d,'battle_id')&&d.market_city!==row.city_ids[0])))return false;
   if(Object.hasOwn(d,'emergency'))return d.emergency===true&&d.direction==='buy'&&!Object.hasOwn(d,'battle_id')&&d.batches===Math.ceil(d.grain/batch)&&d.gold===Math.ceil(d.grain*d.rate/batch);
   return d.grain===d.batches*batch&&d.gold===d.batches*d.rate&&(!Object.hasOwn(d,'battle_id')||d.direction==='buy'&&d.destination==='battle'&&['attackers','defenders'].includes(d.side)&&typeof d.battle_id==='string'&&/^battle-[1-9][0-9]{0,9}$/.test(d.battle_id));
  }
  if(k==='equipment_bought')return ['weapon','armor'].includes(d.slot)&&num('item',0,d.slot==='weapon'?28:7)&&num('previous',0,d.slot==='weapon'?28:7)&&d.item!==d.previous&&d.gold>0;
  if(!['preparedness_before','preparedness_after'].every(key=>num(key,0,100))||!['damage_before','damage_after'].every(key=>num(key,0,50)))return false;
  if(k==='prevention_improved')return num('gain',0,100)&&num('repair',0,50)&&(Object.hasOwn(d,'cost_factor')?validDisasterFee(d,[25,26,27,28]):num('gold',1,100))&&d.preparedness_after-d.preparedness_before===d.gain&&d.damage_before-d.damage_after===d.repair;
  return ['flood','drought'].includes(d.disaster)&&num('rate',0,100)&&num('grain',0,100000000)&&num('reserves',0,100000000)&&d.preparedness_after<=d.preparedness_before&&d.damage_after>=d.damage_before&&(d.disaster==='drought'?d.gold===0:d.reserves===0)&&(d.preparedness_before!==100||!['gold','grain','reserves','rate'].some(key=>d[key]));
 }
 function validCityDevelopmentEvent(row,individual=false){
  const d=row.details,developed=row.kind==='city_developed',fields=developed?['actor','development','gold','before','after','gain','governance_before','governance_after']:['governance','category','gold_loss','grain_loss','population_loss','land_loss','industry_loss'];
  const scaled=developed&&Object.hasOwn(d,'gain_scale');
  if(scaled)fields.push('gain_scale');
  const area=Object.hasOwn(d,'area_queued')?'area_queued':'area_gain';
  if(scaled&&d.development==='land'&&Number.isSafeInteger(d[area])&&d[area]>0&&d[area]<=1000000)fields.push(area);
  if(scaled&&Object.hasOwn(d,'cost_factor'))fields.push('cost_factor');
  const num=(key,min,max)=>Number.isSafeInteger(d[key])&&d[key]>=min&&d[key]<=max;
  if(row.audience!=='player'||row.city_ids.length!==1||!row.city_ids[0]||row.factions.length!==1||!row.factions[0]||Object.keys(d).sort().join(',')!==fields.sort().join(','))return false;
  if(developed){
   const population=d.development==='population',unit=population?100:1,cap=population?CITY_POPULATION_LIMIT:999;
   const validGrowth=['before','after','gain'].every(key=>num(key,0,cap))&&d.after-d.before===d.gain
    &&(!scaled||(!population&&d.gain_scale===10&&d.gain<=5))
    &&(!population||((individual||['before','after'].every(key=>[0,99,cap%unit].includes(d[key]%unit)))&&(d.gain%unit===0||d.after===1999999||d.after===cap)));
   return ['land','industry','population'].includes(d.development)&&typeof d.actor==='string'&&!!d.actor&&JSON.stringify(row.person_ids)===JSON.stringify([d.actor])&&(Object.hasOwn(d,'cost_factor')?d.development==='land'&&validDisasterFee(d,[26,28,30,32,34]):num('gold',10,26)&&d.gold%2===0)&&validGrowth&&['governance_before','governance_after'].every(key=>num(key,0,100))&&d.governance_after===Math.min(100,d.governance_before+1+(d.gain/unit>=(scaled?4:31)?1:0))&&(d.gain>0||d[area]>0||d.governance_after>d.governance_before);
  }
  const categories={population:['population_loss'],resources:['gold_loss','grain_loss'],development:['land_loss','industry_loss']};
  if(row.person_ids.length||!num('governance',0,49)||typeof d.category!=='string'||!Object.hasOwn(categories,d.category))return false;
  return ['gold_loss','grain_loss','population_loss','land_loss','industry_loss'].every(key=>num(key,0,['gold_loss','grain_loss'].includes(key)?100000000:key==='population_loss'?CITY_POPULATION_LIMIT:999)&&(categories[d.category].includes(key)||d[key]===0))&&d.population_loss%100===0;
 }
 function validCoalitionCapture(row){
  const d=row.details.coalition,num=value=>Number.isSafeInteger(value)&&value>=0;
  const city=id=>typeof id==='string'&&id.length>0&&id.length<=128;
  return row.details.outcome==='victory'&&d&&typeof d==='object'&&!Array.isArray(d)&&
   Object.keys(d).sort().join(',')==='ally,captor,returns,shares,troops'&&
   city(d.captor)&&city(d.ally)&&d.captor!==d.ally&&
   Array.isArray(d.troops)&&d.troops.length===2&&d.troops.every(num)&&
   Array.isArray(d.shares)&&d.shares.length===2&&d.shares.every(share=>share&&
    Object.keys(share).sort().join(',')==='gold,grain,reserves'&&Object.values(share).every(num))&&
   Array.isArray(d.returns)&&d.returns.length<=40&&d.returns.every(city)&&new Set(d.returns).size===d.returns.length;
 }
 function validBattleSupplyEvent(row,denominator){
  const d=row.details,num=(key,min,max)=>Number.isSafeInteger(d[key])&&d[key]>=min&&d[key]<=max;
  return row.audience==='player'&&row.city_ids.length>=1&&row.city_ids.length<=2&&row.city_ids.every(id=>id)&&new Set(row.city_ids).size===row.city_ids.length&&row.factions.length>=1&&row.factions.length<=2&&row.factions.every(id=>id)&&new Set(row.factions).size===row.factions.length&&row.person_ids.length<=10&&row.person_ids.every(id=>id)&&new Set(row.person_ids).size===row.person_ids.length&&Object.keys(d).sort().join(',')==='battle_id,daily_grain,days,grain,missing_units,outcome,side'&&typeof d.battle_id==='string'&&/^battle-[1-9][0-9]{0,9}$/.test(d.battle_id)&&['attackers','defenders'].includes(d.side)&&num('days',1,30)&&num('grain',0,100000000)&&num('daily_grain',1,404000/denominator)&&num('missing_units',1,d.daily_grain*denominator)&&d.outcome===(d.side==='attackers'?'retreat':'victory');
 }
 function validEquipmentEvent(row){
  const d=row.details,num=(key,min,max)=>Number.isSafeInteger(d[key])&&d[key]>=min&&d[key]<=max;
  if(row.audience!=='player'||row.city_ids.length!==1||row.factions.length!==1||Object.keys(d).sort().join(',')!=='actor,battle_id,chance,from_person,item,method,previous,roll,slot,target'||!['weapon','armor'].includes(d.slot)||JSON.stringify(row.person_ids)!==JSON.stringify([...new Set([d.actor,d.target,d.from_person])]))return false;
  if(!num('item',0,d.slot==='weapon'?28:7)||!num('previous',0,d.slot==='weapon'?28:7)||d.item===d.previous||!Number.isSafeInteger(d.chance)||!Number.isSafeInteger(d.roll))return false;
  if(d.method==='owned')return d.from_person===d.target&&d.battle_id===null&&d.chance===0&&d.roll===-1;
  return d.method==='duel'&&d.actor===d.target&&d.from_person!==d.target&&typeof d.battle_id==='string'&&/^battle-[1-9][0-9]{0,9}$/.test(d.battle_id)&&[30,50,100].includes(d.chance)&&(d.chance===100?d.roll===-1:d.roll>=0&&d.roll<d.chance);
 }
 function validTreasuryEvent(row){
  const d=row.details,k=row.kind,keys={treasure_found:['actor','amount','chance','gold'],treasure_search_failed:['actor','amount','chance','gold'],treasure_sold:['actor','amount','gold'],officer_rewarded:['actor','target','kind','amount','gain','loyalty_before','loyalty_after'],governor_assigned:['governor','mode']}[k];
  if(row.audience!=='player'||row.factions.length!==1||row.city_ids.length!==1||Object.keys(d).sort().join(',')!==keys.sort().join(','))return false;
  const num=(key,min,max)=>Number.isSafeInteger(d[key])&&d[key]>=min&&d[key]<=max;
  if(k==='governor_assigned')return ['auto','manual'].includes(d.mode)&&(d.mode!=='manual'||d.governor!==null)&&JSON.stringify(row.person_ids)===JSON.stringify(d.governor===null?[]:[d.governor]);
  if(k==='officer_rewarded')return JSON.stringify(row.person_ids)===JSON.stringify([...new Set([d.actor,d.target])])&&['gold','treasure'].includes(d.kind)&&num('amount',1,d.kind==='gold'?100:1)&&num('gain',1,9)&&num('loyalty_before',0,99)&&num('loyalty_after',1,100)&&d.loyalty_after-d.loyalty_before===d.gain;
  if(JSON.stringify(row.person_ids)!==JSON.stringify([d.actor]))return false;
  return k==='treasure_sold'?num('amount',1,100)&&d.gold===d.amount*100:num('chance',15,80)&&d.amount===(k==='treasure_found'?1:0)&&d.gold===20;
 }
 function validNameEvent(row){
  const d=row.details;
  return row.audience==='world'&&row.day===1&&!row.person_ids.length&&row.city_ids.length===1&&row.factions.length===1&&
   Object.keys(d).sort().join(',')==='from_name,to_name'&&
   ['from_name','to_name'].every(key=>typeof d[key]==='string'&&d[key].trim().length>0&&d[key].length<=40&&!/[\u0000-\u001f\u007f]/u.test(d[key]))&&d.from_name!==d.to_name;
 }
 function validSupplyEvent(row){
  const d=row.details;
  const rescue=row.kind==='march_retreat'&&d.reason==='node_wait_rescue';
  const fields=(rescue?'convoy_id,eta_days,':'')+'grain,lost,reason,shortage_days,unit_id,unit_kind';
  if(Object.keys(d).sort().join(',')!==fields||
   !['march','convoy'].includes(d.unit_kind)||!SUPPLY_REASONS.has(d.reason)||row.audience!=='player'||
   row.factions.length!==1||row.city_ids.length<1||row.city_ids.length>2||
   new Set(row.city_ids).size!==row.city_ids.length||row.person_ids.length>100||
   new Set(row.person_ids).size!==row.person_ids.length)return false;
  for(const [key,min,max]of [['unit_id',1,1000000],['grain',0,100000000],['lost',0,100000000],['shortage_days',0,10000000]])
   if(!Number.isSafeInteger(d[key])||d[key]<min||d[key]>max)return false;
  if(d.reason.startsWith('node_wait_')&&(row.kind!=='march_retreat'||d.unit_kind!=='march'))return false;
  if(rescue&&(d.unit_kind!=='march'||row.person_ids.length||row.city_ids.length!==1||
   !Number.isSafeInteger(d.convoy_id)||d.convoy_id<1||d.convoy_id>1000000||
   !Number.isSafeInteger(d.eta_days)||d.eta_days<1||d.eta_days>10))return false;
  return row.kind==='march_resupplied'?d.grain>0&&d.lost===0:row.kind==='march_starvation'?d.grain===0&&d.shortage_days>0:d.grain===0&&d.lost===0;
 }
 function validSizeEvent(row){
  const d=row.details,tiers=['normal','large','giant'];
  return row.audience==='world'&&row.day===1&&!row.person_ids.length&&row.city_ids.length===1&&row.factions.length===1&&
   Object.keys(d).sort().join(',')==='from_tier,income,to_tier'&&tiers.includes(d.from_tier)&&tiers.includes(d.to_tier)&&d.from_tier!==d.to_tier&&
   !!d.income&&typeof d.income==='object'&&!Array.isArray(d.income)&&Object.keys(d.income).sort().join(',')==='gold,grain,reserves'&&
   Object.values(d.income).every(value=>Number.isSafeInteger(value)&&value>=0&&value<=100000000);
 }
 function validOperationEvent(row,cityCount){
  const d=row.details,domestic=row.kind==='domestic_report',fields=domestic?['gold','grain','reserves','morale','cities','reason']:['convoy_id','gold','grain','reserves','treasure','lost','reason'];
  const receipt=!domestic&&Object.hasOwn(d,'grain_receipt');
  if(Object.keys(d).length!==fields.length+Number(receipt)||fields.some(key=>!Object.hasOwn(d,key))||typeof d.reason!=='string'||!/^[a-z_]{1,80}$/.test(d.reason))return false;
  if(receipt&&!validTransportGrainReceipt(d.grain_receipt))return false;
  for(const key of fields)if(key!=='reason'&&(!Number.isInteger(d[key])||d[key]<0||d[key]>100000000))return false;
  return domestic?['turn','month'].includes(d.reason)&&d.cities>=1&&d.cities<=cityCount&&d.morale<=d.cities*100:d.convoy_id>=1&&d.treasure<=100;
 }
 function validTransportGrainReceipt(receipt){
  if(!receipt||typeof receipt!=='object'||Array.isArray(receipt))return false;
  const uses=['cargo_rations','cargo_route_loss','cargo_weather_loss','cargo_delivered','cargo_returned','cargo_abandoned','cargo_remaining'];
  const fields=['cargo_dispatched','cargo_received','cargo_loss_remainder','escort_base_grain','escort_extra_grain',...uses];
  const amount=value=>Number.isSafeInteger(value)&&value>=0&&value<=1600000000;
  if(Object.keys(receipt).length!==fields.length||
     fields.some(key=>!Object.hasOwn(receipt,key)||!amount(receipt[key])))return false;
  return receipt.cargo_loss_remainder<10000000&&
   receipt.cargo_dispatched+receipt.cargo_received===uses.reduce((total,key)=>total+receipt[key],0);
 }
 function validStaffEvent(row,cityCount){
  const d=row.details,allowed=['staff_id','name','portrait','reason','amount','paid','bonus','counts'];
  if(row.kind==='staff_salary')allowed.push('grain_amount','grain_paid');
  if(row.person_ids.length||row.city_ids.length!==1||row.factions.length<1||row.factions.length>2||Object.keys(d).some(k=>!allowed.includes(k)))return false;
  const required=row.kind==='staff_salary'?['amount','paid','bonus','counts']:['staff_id','name','portrait','reason'];
  if(required.some(k=>!Object.hasOwn(d,k)))return false;
  if(Object.hasOwn(d,'staff_id')&&(typeof d.staff_id!=='string'||!/^clerk-[0-9]{6,12}$/.test(d.staff_id)||Number(d.staff_id.slice(6))<1))return false;
  if(Object.hasOwn(d,'name')&&(typeof d.name!=='string'||!d.name.trim()||d.name.length>40||/[\u0000-\u001f\u007f]/u.test(d.name)))return false;
  if(Object.hasOwn(d,'portrait')&&!civilEntry?.(d.portrait))return false;
  if(Object.hasOwn(d,'reason')&&(typeof d.reason!=='string'||!/^[a-z_]{1,80}$/.test(d.reason)))return false;
  for(const k of ['amount','paid','grain_amount','grain_paid'])if(Object.hasOwn(d,k)&&(!Number.isInteger(d[k])||d[k]<0||d[k]>100000000))return false;
  if(Object.hasOwn(d,'bonus')&&(!d.bonus||typeof d.bonus!=='object'||Array.isArray(d.bonus)||Object.keys(d.bonus).sort().join(',')!=='gold,grain,reserves'||Object.values(d.bonus).some(n=>!Number.isInteger(n)||n<0||n>100000000)))return false;
  if(Object.hasOwn(d,'counts')&&(!d.counts||typeof d.counts!=='object'||Array.isArray(d.counts)||Object.keys(d.counts).sort().join(',')!=='cities,staff,total_unpaid'||!Number.isInteger(d.counts.staff)||d.counts.staff<1||!Number.isInteger(d.counts.cities)||d.counts.cities<1||d.counts.cities>cityCount||d.counts.staff<d.counts.cities||d.counts.staff>d.counts.cities*100||!Number.isInteger(d.counts.total_unpaid)||d.counts.total_unpaid<0||d.counts.total_unpaid>d.counts.staff))return false;
  if(row.kind!=='staff_salary')return true;
  const {staff,total_unpaid:unpaid}=d.counts;
  if(d.paid>d.amount||d.amount!==staff*5)return false;
  if(!Object.hasOwn(d,'grain_amount')&&!Object.hasOwn(d,'grain_paid'))return d.paid%5===0&&unpaid===staff-d.paid/5;
  return d.grain_amount===staff*10&&d.grain_paid<=d.grain_amount&&d.grain_paid>=(staff-unpaid)*10&&
   d.paid>=(staff-unpaid)*5&&(unpaid===0)===(d.paid===d.amount&&d.grain_paid===d.grain_amount);
 }
 function campaignKey(view){return view?.game?JSON.stringify([view.catalog?.scenario_id||view.catalog?.title||'',view.game.seed,view.game.player]):null;}
 function eventRows(view){
  const rows=view?.game?.extension?.events?.items,cityCount=view?.catalog?.cities?.length,denominator=view?.catalog?.grain_people_per_day;
  return Array.isArray(rows)?rows.filter(row=>validEvent(row,cityCount,denominator,view?.catalog?.grain_scale,view?.catalog?.map_epidemics?.impacts===true)).sort((a,b)=>a.id-b.id):[];
 }
 function historyRows(view){
  const rows=new Map(eventRows(view).map(row=>[row.id,row]));
  const milestones=view?.game?.extension?.events?.milestones;
  if(Array.isArray(milestones))for(const row of milestones){
   if(MILESTONES.has(row?.kind)&&!rows.has(row.id)&&validEvent(row,view?.catalog?.cities?.length,view?.catalog?.grain_people_per_day,view?.catalog?.grain_scale))rows.set(row.id,row);
  }
  // Old archives may have both the chronicle and the later departure.
  // Show the merged voyage once without changing saved event IDs or cursors.
  const entries=[...rows.values()];
  const merged=entries.some(row=>row.kind==='historical_wu_southern_mission');
  return entries.filter(row=>!merged||row.kind!=='historical_wu_funan').sort((a,b)=>b.id-a.id);
 }
 function automatic(row,player,inlineBattle=false){
  if(row.kind==='disaster_chronicle'||row.kind==='historical_wu_southern_mission'||Object.hasOwn(embassy,row.kind))return true;
  if(player==='observer')return Object.hasOwn(HISTORICAL_CAMPAIGNS,row.kind)||['campaign_victory','campaign_defeat'].includes(row.kind);
  if(row.kind==='city_harvest'||row.kind==='child_birth')return row.factions.includes(player);
  if(row.kind==='tactic'&&inlineBattle)return false;
  return STAFF.has(row.kind)||OPERATIONS.has(row.kind)||SUPPLY.has(row.kind)||TREASURY.has(row.kind)||FACILITIES.has(row.kind)||CITY_OPERATIONS.has(row.kind)||EQUIPMENT.has(row.kind)?row.factions.includes(player):row.audience==='player'||WORLD.has(row.kind)||row.factions.includes(player);
 }
 // Scene distinguishes hazards and completed projects. Keep independent choices separate.
 function batchKey(row){
  if(row.kind==='historical_three_visits'||row.kind==='luzon_landing'||CHAPTER_TEXT[row.kind]?.alternative)return row.id;
  return row.turn+':'+row.kind+':'+sceneForEvent(row);
 }
 function groupRows(rows,groups=[]){
  const batches=new Map(groups.map(group=>[batchKey(group[0]),group]));
  for(const row of rows){
   const key=batchKey(row);
   if(!batches.has(key)){
    const group=[];
    groups.push(group);
    batches.set(key,group);
   }
   batches.get(key).push(row);
  }
  return groups;
 }
 function create(options={}){
  const doc=options.document||root.document,modal=options.modal||doc?.querySelector('#event-dialog'),parent=options.parentDialog||doc?.querySelector('#dialog');
  const i18n=options.i18n||root.GameI18n,portraits=options.portraits||root.GamePortraits;
  const schedule=options.schedule||(fn=>root.setTimeout(fn,0)),getView=options.getView||(()=>null),isBusy=options.isBusy||(()=>false),isPreview=options.isPreview||(()=>false);
  let key=null,cursor=0,queue=[],active=null,historyMode=false,view=null,scheduled=false,portraitAttempted=false,shown=0,total=0,disposed=false;
  let historyFilter='all',historyRow=null,historyScroll=0;
  const locale=()=>i18n?.locale==='ja'?'ja':'zh-Hant',text=(tc,ja)=>locale()==='ja'?ja:tc;
  const label=value=>i18n?.t?i18n.t(String(value??''),locale()):String(value??'');
  function refreshHistoryLabel(){const button=doc?.querySelector?.('#event-history');if(button){button.textContent=text('事件回顧','出来事の記録');button.setAttribute('data-l10n-native',locale());}}
  function names(row,includePeople=true,includeRegnalTitles=false){
   const catalog=view?.catalog||{},people=includePeople?new Map((catalog.library||[]).map(p=>[p.person_id,p])):null;
   const personName=id=>{
    const person=people.get(id),current=Object.entries(view?.game?.officers||{}).find(([,officer])=>officer.person_id===id);
    const name=label(person?.name||(current&&catalog.names?.[current[0]])||text('未具名武將','名前未設定の武将'));
    const title=includeRegnalTitles&&person?.regnal_title?.[locale()];
    return title?`${name}（${title}）`:name;
   };
   const monthIndex=([year,month])=>year*12+month,date=monthIndex([row.year,row.month]);
   const cityName=id=>{
    const period=catalog.city_history?.[id]?.names?.find(p=>date>=monthIndex(p.from_date||[p.start??1,1])&&date<=monthIndex(p.to_date||[p.end??9999,12]));
    return period?.name||catalog.cities?.find(c=>c.id===id)?.name||text('未知城池','不明な都市');
   };
   return {people:includePeople?row.person_ids.map(personName):[],cities:row.city_ids.map(id=>label(cityName(id))),
    factions:row.factions.map(id=>{const faction=catalog.factions?.find(f=>f.id===id)||catalog.scheduled_factions?.find(f=>f.id===id);return label(faction?.display_name||faction?.name||(id==='neutral'?text('無主','空白都市'):text('未具名勢力','名前未設定の勢力')));})};
  }
  function description(row){
   if(row.kind==='child_birth'){
    const {father,mother,children}=row.details;
    if(!validBirth(row))return '';
    const names=children.map(label).join('、');
    return text(`${label(father)}與${label(mother)}的孩子${names}出生了。`,
     `${label(father)}と${label(mother)}の間に${names}が生まれました。`);
   }
   if(row.kind==='work_completed'){
    const {project:key,gain}=row.details;
    const strategy=typeof module==='object'&&module.exports?require('./strategy.js'):root.GameStrategy;
    return strategy?.workEffect({...WORK_SCENES[key],key,gain},text)??text('工役已畢。','工事が完了しました。');
   }
   if(Object.hasOwn(embassy,row.kind))return text(...embassy[row.kind].story);
   const observing=view?.game?.player==='observer';
   const chapter=CHAPTER_TEXT[row.kind];
   if(chapter){
    if(chapter.alternative){
     const d=row.details;
     const deltas=[['gold','金','金'],['grain','糧','兵糧'],['morale','士氣','士気'],['relation','外交','外交'],['troops','調入預備兵','予備兵に移動']]
      .filter(([k])=>d[k]).map(([k,tc,ja])=>text(tc,ja)+' '+(d[k]>0?'+':'')+d[k].toLocaleString());
     const action=d.branch==='diverge'?text('本局改寫 · ','別の道 · ')+text(...chapter.alternative):text('本局 · ','今回 · ')+text(...chapter.effect).split(' · ')[0];
     return action+'。'+(deltas.length?deltas.join('　')+'。':'')+' '+text('史載：','史書：')+text(...chapter.text);
    }
    const history=text(...(chapter.aftermath&&row.month===9?chapter.aftermath:chapter.text));
    if(row.kind==='historical_longyou_response'&&Array.isArray(row.details.joined)){
     const joined=names({...row,person_ids:row.details.joined},true).people.join(text('、','・'));
     const transfer=joined?text(` 本局加入蜀漢：${joined}。`,` この戦役で蜀漢に加わった武将は${joined}です。`):'';
     const withdrawal=row.details.governor_withdrew
      ?text(' 本局馬遵率部撤往魏境。',' この戦役で馬遵は配下の兵を率いて魏領に退きました。'):'';
     return history+transfer+withdrawal;
    }
    if(RUNAN_JOINS.has(row.kind)){
     const {troops,deployed}=row.details;
     return history+text(` 本次合流兵士 ${troops} 人。`,` 今回合流した兵は ${troops} 人です。`)
      +(deployed?text(' 所部已列入本場出戰名單。',' 一隊は今回の戦闘に参加します。'):'');
    }
    if(row.kind==='historical_runan_liu_biao_refuge'&&row.details.dispersed>0){
     return history+text(` 本次離散兵士 ${row.details.dispersed} 人。`,` この戦役で散った兵は ${row.details.dispersed} 人です。`);
    }
    return chapter.front?history+(observing?text(
     ' 路線可通行時，進攻方的 AI 會優先評估這條戰線，勝負由實際交戰決定。',
     ' 通行できる経路があれば、進攻側のAIはこの戦線を優先します。勝敗は実際の戦闘で決まります。'):text(
     ' 有可通行的路線時，進攻方的電腦會優先評估這條戰線。玩家自行下令，部隊按現有路線與兵糧規則行軍，勝負由實際交戰決定。',
     ' 通行できる経路があれば、進攻側のAIはこの戦線を優先します。プレイヤーは自分で出陣を命じます。部隊は既存の経路と兵糧のルールに従い、勝敗は実際の戦闘で決まります。')):history;
   }
   const n=names(row,true,true),p=n.people.join(text('、','・'))||text('武將','武将'),c=n.cities.join(' → ')||text('戰役地圖','戦役地図'),f=n.factions.at(-1)||text('本方','自軍'),d=row.details;
   switch(row.kind){
    case 'historical_three_visits_first':return text('劉備第一次到隆中，諸葛亮外出未歸。下旬可再訪。','劉備が初めて隆中を訪ねたが、諸葛亮は外出していた。次の旬にまた訪ねられる。');
    case 'historical_wu_southern_mission':return text(`呂岱平定交州後，奉孫權之命遣宣化從事朱應、中郎康泰從${n.cities[0]}出海，前往扶南。船隊先赴呂宋北岸，預計${d.days}日抵達，含風暴延誤${d.storm_days}日。`,`交州を平定した呂岱は孫権の命を受け、宣化従事の朱応と中郎の康泰を${n.cities[0]}から扶南へ派遣しました。最初の寄港地、ルソン北岸まで${d.days}日（暴風による遅延${d.storm_days}日を含む）の見込みです。`);
    case 'luzon_landing':return d.can_build?text('使節已登陸呂宋北岸。可派至少一萬名士兵築城，由鄰近吳城按旬調撥金與兵糧。','使節がルソン北岸に上陸しました。兵1万人以上を送り、近隣の呉領から旬ごとに金と兵糧を送って築城できます。'):text('使節路經呂宋，島上已有城池，船隊繼續南行。','使節はルソンに立ち寄りました。島にはすでに都市があり、船団は南へ進みます。');
    case 'luzon_settlement_completed':return text(`呂宋經${d.work_days}日施工完成，${d.troops}人入城，編入預備兵。`,`ルソンは延べ${d.work_days}日の工事で完成しました。兵${d.troops}人が入城し、予備兵に編入されました。`);
    case 'historical_three_visits_second':return text('劉備第二次到隆中，仍未見到諸葛亮，便留下書信。下旬可再訪。','劉備は再び隆中を訪ねたが、諸葛亮に会えず、書状を残した。次の旬にまた訪ねられる。');
    case 'historical_longzhong':return text(`劉備第三次到隆中，終於見到諸葛亮。諸葛亮應邀出仕，已列入${n.cities[0]}的武將名冊。`,`三度目の訪問で、劉備はついに諸葛亮と会った。諸葛亮は招きに応じて仕官し、${n.cities[0]}の武将名簿に加わった。`);
    case 'diplomacy_result':{
     const envoy=n.people[0],prisoner=n.people[1],targetCity=n.cities[1],sender=n.factions[0];
     const current=view?.catalog?.diplomacy?.version===2;
     const relation=current?'':text(`外交感情為${d.score}。`,`外交感情は${d.score}です。`);
     if(d.action==='goodwill'){
      if(!d.success)return text(`${envoy}的親善任務未能成功，禮品交還本方。`,`${envoy}の親善は成立せず、贈り物は自勢力へ返却されます。`);
      return text(`${envoy}向${f}送上禮物，改善了雙方關係。`,`${envoy}が${f}に贈り物を届け、両勢力の関係が改善しました。`)+relation;
     }
     if(d.action==='bargain'&&!d.success)return text('對方拒絕，未交割任何物品或人員。','相手が拒否し、受け渡しは行われませんでした。');
     if(d.action==='bargain')return text(`${envoy}與${f}完成交割，約定條件已生效。`,`${envoy}と${f}の交渉が成立し、条件を履行しました。`)+relation;
     if(d.action==='truce')return text('已付 300 金，雙方停戰 6 旬。','賠償金300を支払い、6旬の停戦が成立しました。');
     if(d.action==='passage')return text('雙方可互相借道 12 旬。','12旬の相互通行を認めました。');
     if(d.action==='commerce')return text('通商協定生效 12 旬。','12旬の通商協定が成立しました。');
     if(d.action==='renounce')return text('解盟後，各方對我方的信任下降。','同盟破棄で各勢力からの信頼が低下しました。');
     if(d.action==='alliance'&&!d.success)return text(`${f}拒絕了${envoy}提出的${d.duration}旬同盟，雙方未締約。`,`${f}は${envoy}の提案した${d.duration}旬の同盟を拒否しました。`);
     if(d.action==='alliance')return text(`${envoy}與${f}締結${d.duration}旬同盟。同盟期間互不出征，可通過盟友領地調動。`,`${envoy}が${f}と${d.duration}旬の同盟を締結しました。同盟中は互いに攻撃せず、同盟領を経由して移動できます。`);
     if(d.action==='request_attack')return d.success
      ?text(`${f}接受${sender}的請求，將優先評估向${targetCity}出征。`,`${f}は${sender}の要請を受け、${targetCity}への出陣を優先して検討します。`)
      :text(`${f}眼下無法攻打${targetCity}，拒絕了${sender}的請求。`,`${f}は現在${targetCity}を攻められず、${sender}の要請を断りました。`);
     if(d.action==='request_grain'){
      if(d.success)return text(`${f}向${n.cities[0]}撥出兩個月用糧（${d.grain}）。`,`${f}が${n.cities[0]}に2か月分の食糧（${d.grain}）を送りました。`)+relation;
      const reason=d.aid_reason==='insufficient_surplus'?text('餘糧不足','余剰食糧が不足しているため'):text('外交關係低於友好','外交関係が友好未満のため');
      return text(`${f}因${reason}，拒絕援助${n.cities[0]}。`,`${f}は${reason}、${n.cities[0]}への援助を断りました。`)+relation;
     }
     if(d.action==='return_captives')return d.success?text(`${f}已將${prisoner}交還${sender}。`,`${f}は${prisoner}を${sender}に返還しました。`):text(`${f}拒絕向${sender}交還${prisoner}。`,`${f}は${sender}への${prisoner}の返還を拒みました。`);
     return d.success
      ?text(`${f}接受${sender}的勸降，其城池、庫存及在籍武將轉歸${sender}。`,`${f}は${sender}の降伏勧告を受け入れ、所属都市・備蓄・在籍武将が${sender}に加わりました。`)
      :text(`${f}拒絕了${sender}的勸降。`,`${f}は${sender}の降伏勧告を拒否しました。`);
    }
    case 'city_developed':{
     const grazing=view?.catalog?.city_development?.cities?.[row.city_ids[0]]?.grazing;
     const land=grazing===100?text('開闢牧地','牧草地の整備'):grazing?text('開發農牧地','農牧地の整備'):text('土地開墾','土地の開墾');
     const development={land,industry:text('產業發展','産業の開発'),population:text('城町人口開發','町の人口開発')}[d.development];
     if(d.area_queued)return text(`${p}在${c}安排開墾 ${d.area_queued} km²，支出 ${d.gold} 金，完工後計入耕地。整備 ${d.before} → ${d.after}，統治度 ${d.governance_before} → ${d.governance_after}。`,`${p}が${c}で ${d.area_queued} km² の開墾を手配。費用 ${d.gold} 金、完了後に農地に加算。整備 ${d.before} → ${d.after}、統治度 ${d.governance_before} → ${d.governance_after}。`);
     return text(`${p}在${c}完成${development}，花費資金${d.gold}；${d.before} → ${d.after}（+${d.gain}）${d.area_gain?'，面積 +'+d.area_gain+' km²':''}，統治度${d.governance_before} → ${d.governance_after}。`,`${p}が${c}で${development}を終えました。支出は資金${d.gold}、${d.before} → ${d.after}（+${d.gain}）${d.area_gain?'、面積 +'+d.area_gain+' km²':''}、統治度${d.governance_before} → ${d.governance_after}です。`);
    }
    case 'civil_unrest':{
     const loss=d.category==='population'?text(`人口${d.population_loss}人`,`人口${d.population_loss}人`):d.category==='resources'?text(`資金${d.gold_loss}、兵糧${d.grain_loss}`,`資金${d.gold_loss}・兵糧${d.grain_loss}`):text(`土地${d.land_loss}、產業${d.industry_loss}`,`土地${d.land_loss}・産業${d.industry_loss}`);
     return text(`${c}統治不穩（統治度${d.governance}），本次實際損失：${loss}。城池歸屬未變，請安排開發以改善統治。`,`${c}の統治が不安定になりました（統治度${d.governance}）。今回の実損は${loss}です。都市の所属は変わりません。開発を進め、統治を整えましょう。`);
    }
    case 'town_developed':return text(`${p}在${c}完成城町發展，等級${d.from_town} → ${d.to_town}，花費${d.gold}金${d.grain===undefined?'':`和${d.grain}糧`}。`,`${p}が${c}の町を発展させ、段階が${d.from_town} → ${d.to_town}になりました。支出は資金${d.gold}${d.grain===undefined?'':`と兵糧${d.grain}`}です。`);
    case 'officer_treated':return text(`${names({...row,person_ids:[d.target]}).people[0]}在${c}醫館療傷，體力${d.before} → ${d.after}，花費${d.gold}金。恢復不超過本人體力上限。`,`${names({...row,person_ids:[d.target]}).people[0]}が${c}の医館で治療を受け、体力が${d.before} → ${d.after}になりました。支出は資金${d.gold}で、本人の体力上限を超えません。`);
    case 'officer_studied':return text(`${names({...row,person_ids:[d.target]}).people[0]}在${c}學問所進修，知${d.before} → ${d.after}，花費${d.gold}金。學習所得隨本局人物保存，已用於內政與計略。`,`${names({...row,person_ids:[d.target]}).people[0]}が${c}の学問所で学び、知が${d.before} → ${d.after}になりました。支出は資金${d.gold}です。成長はこの戦役の本人に保存され、内政と計略に反映されます。`);
    case 'grain_traded':{
     if(d.destination==='battle'){
      if(!d.market_city)return text(`${p}在${c}購買兵糧${d.grain}，由出發城支付資金${d.gold}，直接補入${d.side==='attackers'?'攻方':'守方'}隨軍兵糧。城內兵糧未增加。`,`${p}が${c}で兵糧${d.grain}を購入しました。出発都市から資金${d.gold}を支払い、${d.side==='attackers'?'攻撃側':'防御側'}の携行兵糧へ直接補給しました。都市の兵糧在庫は増えていません。`);
      const market=names({...row,city_ids:[d.market_city]},false).cities[0];
      const side=text(d.side==='attackers'?'攻方':'守方',d.side==='attackers'?'攻撃側':'防御側');
      return text(`${p}從${market}市場購糧${d.grain}，${c}支付${d.gold}金。糧食已補入${side}隨軍糧袋。`,
       `${p}が${market}市場で食糧${d.grain}を購入し、${c}が資金${d.gold}を支払いました。${side}の携行食糧に補給しました。`);
     }
     return text(`${p}在${c}${d.direction==='buy'?'買入':'賣出'}兵糧${d.grain}，${d.direction==='buy'?'支付':'取得'}${d.gold}金。實際庫存已結算。`,`${p}が${c}で兵糧${d.grain}を${d.direction==='buy'?'購入':'売却'}し、資金${d.gold}を${d.direction==='buy'?'支払い':'受け取り'}ました。実際の在庫に反映済みです。`);
    }
    case 'equipment_bought':{
     const item=view?.catalog?.facilities?.equipment_catalog?.[d.slot]?.find(row=>row.id===d.item),gear=item?(locale()==='ja'?item.name_ja:item.name_tc):text(`${d.slot==='weapon'?'武器':'防具'}${d.item+1}號`,`${d.slot==='weapon'?'武器':'防具'}${d.item+1}`),who=names({...row,person_ids:[d.target]}).people[0];
     return text(`${c}為${who}購置${gear}，花費${d.gold}金並替換原裝備，單挑效果已生效。`,`${c}で${who}のために${gear}を購入しました。資金${d.gold}を支払い、以前の装備と交換して一騎討ちに反映しました。`);
    }
    case 'equipment_acquired':{
     const item=view?.catalog?.equipment?.items?.[d.slot]?.find(item=>item.id===d.item),gear=item?(locale()==='ja'?item.name_ja:item.name_tc):text('特殊武具','特殊武具'),who=names({...row,person_ids:[d.target]}).people[0];
     return d.method==='owned'?text(`${who}重新裝備保管中的${gear}，已更新單挑攻防與重量效果。`,`${who}が保管中の${gear}を再装備し、一騎討ちの攻防と重量に反映しました。`):text(`${who}單挑擊敗${names({...row,person_ids:[d.from_person]}).people[0]}，取得${gear}。本次條件機率${d.chance}%；已記錄唯一持有權，不會重複發放。`,`${who}が${names({...row,person_ids:[d.from_person]}).people[0]}を一騎討ちで破り、${gear}を獲得しました。今回の条件確率は${d.chance}%です。唯一の所持権を記録し、重複発行しません。`);
    }
    case 'prevention_improved':return text(`${p}完成${c}防災整備，花費${d.gold}金；防災${d.preparedness_before} → ${d.preparedness_after}，災損${d.damage_before} → ${d.damage_after}。`,`${p}が${c}の防災整備を行いました。支出は資金${d.gold}、防災${d.preparedness_before} → ${d.preparedness_after}、被災度${d.damage_before} → ${d.damage_after}です。`);
    case 'regional_disaster':{
     if(!d.counts)return text(...KINDS[row.kind]);
     const grades=[['輕','軽'],['中','中'],['重','重']];
     const summary=d.counts.map((n,i)=>n?text(`${text(...grades[i])}災 ${n} 城（減產 ${d.rates[i]}%）`,`${text(...grades[i])}度 ${n} 都市（減収 ${d.rates[i]}%）`):'').filter(Boolean);
     if(view?.catalog?.map_regional?.compound){
      return summary.join('、')+text('。同城當月各次減產與史載災損相加，達 100% 即絕收。','。同じ都市の月内の減収は史実の災害分も加算し、100% に達すると収穫はありません。');
     }
     return summary.join('、')+text('。同城同旬取最高值，地域天災每月合計最多減產 30%。','。同じ都市・同じ旬では最大値を適用。地域災害による月の減収は最大 30% です。');
    }
    case 'disaster_chronicle':{
     const affected=row.city_ids.length;
     const rules=view?.catalog?.map_epidemics;
     const waves=(d.episode==='jianan'&&rules?.dynamic)||(d.episode==='luoyang'&&rules?.impacts);
     const losses=[waves?text(`首批波及 ${affected} 城。`,`最初の流行は ${affected} 都市です。`):
      text(`本局波及 ${affected} 城。`,`本作では ${affected} 都市が影響を受けました。`)];
     if(d.crop)losses.push(text(`減產 ${d.crop}%，每批買糧加 ${d.premium} 金。`,`減収 ${d.crop}%、購入単価は ${d.premium} 金上昇。`));
     if(d.people)losses.push(text(`人口減少 ${d.people}。`,`人口が ${d.people} 人減少。`));
     if(waves&&d.episode==='luoyang'){
      losses.push(text('本局由洛陽分三批波及八城，每城五級大疫持續六個月，無干預時累計疫損為起疫人口的 50%。次年正月停朝，河南持有勢力每旬少一枚命令書。',
       '洛陽から三段階で八都市に拡大。各都市でLv.5の大疫が半年続き、無対策時の総損失は流行開始時人口の50%。翌年正月の朝会中止で河南の領主の命令書が毎旬一枚減ります。'));
     }else if(waves){
      if(rules.seasonal)losses.push(text('四級大疫，每城持續六個月。無干預時，全程疫損以 34 城起疫人口合計的 40% 為目標，其中魏郡、潁川、河南、南陽各以 70% 計入。','Lv.4の大疫。各都市で半年続きます。無対策時の損失目標は34都市の流行開始時人口の合計40%で、魏郡・潁川・河南・南陽の各70%を含みます。'));
      else if(rules.impacts)losses.push(text('四級大疫，每城持續六個月，無干預時累計疫損為起疫人口的 25%。','Lv.4の大疫。各都市で半年続き、無対策時の総損失は流行開始時人口の25%。'));
      losses.push(text('本局由北方傳至中原，再波及江淮、關中與荊州。各地分三批起疫，軍隊、運輸和流民也可能帶來疫情。','北方から中原、さらに江淮・関中・荊州へ三段階で広がります。部隊や輸送隊、避難民の移動による流行もあります。'));
     }
     if(view?.catalog?.map_epidemics&&['jianan','luoyang','chibi'].includes(d.episode))losses.push(text('各城疫損逐旬結算，詳見人口圖。','各都市の疫病損失は旬ごとに計上。経過は人口図へ。'));
     if(d.recruits)losses.push(text(`曹軍遣散預備兵 ${d.recruits}。`,`曹操軍の予備兵 ${d.recruits} 人を解散。`));
     if(d.episode==='chibi'&&rules?.impacts)losses.push(text('減員含疫損 25% 與逃兵 2%，本月當地曹軍士氣額外降低 15 點，受災部隊訓練度降低 5 點。','損失は疫病25%と脱走2%。今月は現地の曹操軍の士気がさらに15低下し、被災部隊の訓練度が5低下します。'));
     if(d.episode==='chibi')losses.push(text(`曹軍減員 ${d.troops}，本月在當地交戰，前三日機動力每日少得 3 點。`,`曹操軍の減員は ${d.troops} 人。今月の現地戦では最初の三日間、機動力が毎日 3 低下します。`));
     return losses.join('');
    }
    case 'quake_damage':{
     if(!validDamage(row))return text('接獲震後災情報告。','震災の続報が届きました。');
     const names=d.causes.map(k=>text(...SHOCK_CAUSES[k])).join('、');
     const effects=Object.entries({...d.loss,...d.staff}).filter(([,v])=>v).map(([k,v])=>
      text(...DAMAGE_LABELS[k])+(['dead','displaced','injured','damage'].includes(k)?' ':' −')+v);
     const warnings=[];
     if(d.timers.lake)warnings.push(text('河道阻斷，下游須防潰決','川が塞がれ、下流に決壊の恐れ'));
     if(d.timers.port)warnings.push(text(`封港 ${d.timers.port} 旬`,`港閉鎖 ${d.timers.port} 旬`));
     if(d.timers.slope)warnings.push(text('遇雨恐有泥石流','降雨時に土石流の恐れ'));
     if(d.timers.embers)warnings.push(text('餘火恐延燒','延焼の恐れ'));
     if(d.timers.water&&(d.relief.waiting||d.loss.displaced))warnings.push(text('水源受損，及早安置可防疫','水源被害。早期の救済で疫病を予防'));
     return [`${c} · ${names}`,effects.join('、'),warnings.join('。')].filter(Boolean).join('。')+'。';
    }
    case 'earthquake':{
     if(!validQuake(row,Number.MAX_SAFE_INTEGER))return text('接獲地震報告。','地震の報告が届きました。');
     const o=d.origin,mag='M'+(d.magnitude/10).toFixed(1);
     const coords=`${(o.lat/100).toFixed(2)}°N ${(o.lon/100).toFixed(2)}°E`;
     const scale=['Ⅵ','Ⅶ','Ⅷ','Ⅸ+'];
     const towns=d.towns.map(([id,n],i)=>{
      const title=names({...row,city_ids:[id]},false).cities[0]+' '+scale[n-6];
      const loss=d.losses?.[i];if(!loss)return title;
      const cause=loss.secondary==='none'?'':' · '+text(...QUAKE_HAZARDS[loss.secondary]);
      const items=[cause];
      if(loss.damage_added)items.push(text('設施災損','施設被害')+' +'+loss.damage_added);
      if(loss.extra_damage)items.push(text(`（含未修民居追加 ${loss.extra_damage}）`,`（未復旧家屋の追加被害 ${loss.extra_damage} を含む）`));
      if(loss.grain_loss)items.push(text('倉糧','兵糧')+' −'+loss.grain_loss);
      if(loss.population_loss)items.push((d.recovery?text('待安置 ','要受け入れ '):text('人口流失 ','人口流出 '))+loss.population_loss);
      if(d.recovery?.[i][1])items.push(text('民居受損','家屋被害'));
      return title+items.join(' ');
     }).join('、');
     const axes=`${(o.major/5).toFixed(1)} × ${(o.minor/5).toFixed(1)} km`;
     const parent=d.aftershock;
     const sequence=parent?text(`主震 M${(parent.magnitude/10).toFixed(1)} 後第 ${parent.delay} 旬，`,`本震 M${(parent.magnitude/10).toFixed(1)} から ${parent.delay} 旬後、`):'';
     const risk=!parent&&d.magnitude>=60&&[5,6].includes(view?.game?.extension?.road_disasters?.version)?
      text('隨後 9 旬內可能有餘震，及早重建可減少追加震損。','今後 9 旬は余震のおそれがあります。早い復旧で追加被害を抑えられます。'):'';
     return sequence+text(
      `${d.belt[0]} ${mag}，震中 ${coords}，深度 ${o.depth} 公里。${o.major?'烈度 Ⅵ 以上範圍約 '+axes+'。':'地表未達烈度 Ⅵ。'}${towns?'城池烈度估計為 '+towns+'。':o.major?'城池均未達 Ⅵ。':''}${d.roads?d.roads+' 段陸路受阻，點地圖紅叉查看復通時間。':'陸路未因本次地震中斷。'}`,
      `${d.belt[1]} ${mag}、震央 ${coords}、深さ ${o.depth} km。${o.major?'中国震度 Ⅵ 以上の推定範囲は約 '+axes+'。':'地表では中国震度 Ⅵ 未満です。'}${towns?'都市の推定震度は '+towns+'。':o.major?'全都市が Ⅵ 未満です。':''}${d.roads?'陸路 '+d.roads+' 区間が寸断されました。地図の赤い×で復旧予定を確認できます。':'この地震による通行止めはありません。'}`)+risk;
    }
    case 'road_interrupted':{
     if(!validRoadEvent(row))return text('地震造成道路中斷。','地震で陸路が寸断されました。');
     const mag=(d.magnitude/10).toFixed(1),level=['','Ⅰ','Ⅱ','Ⅲ','Ⅳ','Ⅴ','Ⅵ','Ⅶ','Ⅷ','Ⅸ'];
     const harm=text(['路面受阻','局部崩損','嚴重損毀'][d.intensity-7],['路面の障害','一部崩落','甚大な損壊'][d.intensity-7]);
     const towns=d.towns.map(([id,degree])=>names({...row,city_ids:[id]},false).cities[0]+' '+level[degree]).join('、');
     return text(
      `M${mag} 地震，估計烈度 Ⅵ 以上半徑約 ${d.radius_km} 公里，${d.roads} 段陸路受阻。${c} 因地震中斷，烈度 ${level[d.intensity]}，${harm}，預計封閉 ${d.duration} 旬。${towns?'鄰城烈度：'+towns+'。':''}點紅叉查繞行路線。`,
      `M${mag} の地震で寸断された陸路は ${d.roads} 区間。中国の震度階級 Ⅵ 以上の推定範囲は半径約 ${d.radius_km} km。${c} は ${level[d.intensity]}（${harm}）で ${d.duration} 旬の通行止め。${towns?'周辺の都市の推定震度：'+towns+'。':''}地図の赤い×で迂回路を確認できます。`);
    }
    case 'road_restored':return text(`${c} 的地震封路已解除。實際通行仍受天候、道路與城池歸屬限制。`,`${c} の地震による通行止めが解除されました。通行には天候、道路、都市の所属による制約が残ります。`);
    case 'city_disaster':return text(`${c}發生${d.disaster==='flood'?'洪水':'旱災'}。本次實損：金${d.gold}、糧${d.grain}、預備兵${d.reserves}；防災${d.preparedness_before} → ${d.preparedness_after}，災損${d.damage_before} → ${d.damage_after}。在途貨物與武將帶兵不受這項城內結算影響。`,`${c}で${d.disaster==='flood'?'洪水':'干ばつ'}が発生しました。実損は資金${d.gold}・兵糧${d.grain}・予備兵${d.reserves}。防災${d.preparedness_before} → ${d.preparedness_after}、被災度${d.damage_before} → ${d.damage_after}です。輸送中の貨物や武将の配下兵は、この都市精算では減少しません。`);
    case 'city_harvest':{
     const total=(d.bonuses||[]).reduce((sum,bonus)=>sum+bonus,0);
     return text(`今年未遇洪水或旱災的 ${row.city_ids.length} 座都市九月豐收，產糧增加 20%，共入庫 ${total} 糧。`,
      `今年、洪水や干ばつのなかった ${row.city_ids.length} 都市が九月に豊作となりました。九月の糧生産が20%増え、合計 ${total} の糧を備蓄しました。`);
    }
    case 'treasure_found':return text(`${p}在${c}尋得寶1件，已入本城寶庫。本次花費20金，搜尋成功率${d.chance}%。`,`${p}が${c}で宝を1個発見し、都市の宝庫に収めました。探索費用は資金20、成功率は${d.chance}%でした。`);
    case 'treasure_search_failed':return text(`${p}在${c}尋寶未果。本次花費20金，成功率${d.chance}%；已使用本城與執行武將的本旬行動。`,`${p}は${c}で宝を発見できませんでした。費用は資金20、成功率は${d.chance}%。都市と実行武将の今旬の行動を使用しました。`);
    case 'treasure_sold':return text(`${c}出售寶${d.amount}件，取得金${d.gold}，款項已入本城。`,`${c}で宝${d.amount}個を売却し、資金${d.gold}を都市に収めました。`);
    case 'officer_rewarded':{
     const recipient=names({...row,person_ids:[d.target]}).people[0],gift=d.kind==='gold'?text(`金${d.amount}`,`資金${d.amount}`):text(`寶${d.amount}件`,`宝${d.amount}個`);
     return text(`${c}賞賜${recipient}${gift}，忠誠${d.loyalty_before} → ${d.loyalty_after}（+${d.gain}）。費用已扣除，依太守德值與本作規則結算。`,`${c}で${recipient}に${gift}を与え、忠誠が${d.loyalty_before} → ${d.loyalty_after}（+${d.gain}）になりました。費用は差し引き済みで、太守の徳と本作のルールに従って精算しました。`);
    }
    case 'governor_assigned':return text(`${c}太守：${d.governor?p:'尚無適任者'}（${d.mode==='auto'?'自動選任':'指定'}）。任命不消耗城池行動；兩名全勢力內政官的委任另行管理。`,`${c}の太守は${d.governor?p:'該当者なし'}（${d.mode==='auto'?'自動選任':'指定'}）です。任命では都市行動を使いません。勢力全体の内政担当2名は別に管理します。`);
    case 'campaign_start':return observing?text('第三方觀戰開始。所有勢力由 AI 行動。','第三者観戦が始まりました。すべての勢力がAIで行動します。'):text(`${f}展開新的戰役。每旬10日，請安排人事、兵力與行軍。`,`${f}による新たな戦役が始まります。1旬10日、人事・兵力・行軍を整えましょう。`);
    case 'officer_appeared':return d.uncommissioned
     ?text(`${p}在${c}登場，可婚配。滿 15 歲方可入仕。`,`${p}が${c}に登場。縁組が可能です。仕官は15歳からです。`)
     :row.factions.includes('wu')&&['historical-zhu-ying-wu','historical-kang-tai-wu'].includes(row.person_ids[0])
     ?text(`${p}出使歸來，在${c}歸隊。`,`${p}が使節の任務から帰り、${c}に復帰しました。`)
     :row.factions.length
     ?text(`${p}已到登場年代，在${c}加入${f}。`,`${p}が登場年を迎え、${c}で${f}に仕官しました。`)
     :text(`${p}已到登場年代，在${c}待訪。`,`${p}が登場年を迎え、${c}で仕官先を待っています。`);
    case 'recruit_success':return text(`${p}接受登用，加入${f}。`,`${p}が登用に応じ、${f}へ加わりました。`);
    case 'recruit_failure':return text(`${p}此次未接受登用。尋訪費用已按規則結算。`,`${p}は今回の登用を断りました。訪問費用は規則どおり精算されています。`);
    case 'defection':return text(`${p}的所屬已變更，現歸${f}。`,`${p}の所属が変わり、現在は${f}に仕えています。`);
    case 'officer_death':return text(`${p}離世。兵員與主將繼任依當前戰局結算。`,`${p}が死去しました。兵力と君主の継承は現在の戦況に従い処理されます。`);
    case 'succession':
     if(row.factions[0]==='han'){
      if(row.person_ids[0]==='historical-han-shao'&&d.previous==='historical-han-ling')
       return text('漢靈帝劉宏崩，皇子劉辯即位，是為少帝。','霊帝劉宏が崩御し、皇子の劉弁が即位しました。後漢の少帝です。');
      if(row.person_ids[0]==='historical-han-xian'&&d.previous==='historical-han-shao')
       return text('少帝劉辯退位，陳留王劉協即位，是為獻帝。','少帝劉弁が退位し、陳留王劉協が即位しました。後漢の献帝です。');
     }
     return text(`${p}接任${f}主將，勢力繼續行動。`,`${p}が${f}の君主を継承し、勢力の活動を続けます。`);
    case 'faction_ended':return text(`${f}失去繼續作戰的條件，退出戰役。`,`${f}は戦いを続けられなくなり、戦役から退場しました。`);
    case 'faction_founded':{const faction=/(?:勢力|势力)$/.test(f)?f:f+'勢力',cities=n.cities.join(text('、','・'))||c;return text(`${p}在${cities}起兵，成立${faction}。從${n.cities.length>1?'上述城池':'該城'}原有預備兵編入${d.reserves}兵，按武優先分配，每人至多1000兵；沒有額外產生兵員或錢糧。`,`${p}が${cities}で挙兵し、${faction}が成立しました。都市の既存の予備兵から${d.reserves}を編成し、武の高い順に1人最大1000兵を配分しました。兵員・資金・兵糧を新たに発生させる処理はありません。`);}
    case 'faction_founding_skipped':{const cities=n.cities.join(text('、','・'))||c;return text(`${n.people[0]||f}原定於${cities}起兵；${d.reason==='city_occupied'?'城池已易主':'起兵領袖已被登用、離世或不在本地待訪'}，本次未成立。保留現有的人事與城池歸屬，此起兵判定不會重複。`,`${n.people[0]||f}は${cities}で挙兵する予定でしたが、${d.reason==='city_occupied'?'都市が既に他勢力の支配下にある':'挙兵の指導者が登用済み・死去・現地不在のいずれかである'}ため成立しませんでした。現在の人事と都市の所属を維持し、この挙兵判定は繰り返しません。`);}
    case 'faction_coup':{const victims=n.people.slice(0,3).join(text('、','・')),successor=n.people[3]||text('繼任者','後継者');return text(`${victims}遇害，${successor}奪取原勢力主導權並自立。釋放兵員${d.released_troops}，各自歸入原所在城池的預備兵；沒有額外產生兵員或錢糧，其他城池與未涉事件武將沿用當前戰局。`,`${victims}が殺害され、${successor}が元の勢力の主導権を奪って自立しました。配下兵${d.released_troops}を、それぞれ元の所在都市の予備兵へ戻しました。兵員・資金・兵糧を新たに発生させず、その他の都市と事件に関与しない武将は現在の戦況を引き継ぎます。`);}
    case 'faction_coup_skipped':return text(`原定的內部奪權條件已改變：原主將或四名相關人物的歸屬、生死、行軍情況不符，本次不執行殺害或強制轉屬。尊重當前戰局，此判定不會重複。`,'予定していた政変の条件が変わりました。元の君主、または関係者4人の所属・生死・行軍状況が条件を満たさないため、殺害や強制的な所属変更を行いません。現在の戦況を尊重し、この判定は繰り返しません。');
    case 'historical_guandu':return text('曹操與袁紹在官渡一帶開戰。由電腦操控的一方會優先評估攻打對方，玩家自行下達出征命令。軍隊須備糧並走完實際路線，勝負由交戰結果決定。','曹操と袁紹の間で官渡の戦いが始まりました。AIは相手への進攻を優先して検討し、プレイヤーは自分で出陣を命じます。部隊は兵糧を携えて実際の経路を進み、勝敗は交戦の結果で決まります。');
    case 'historical_sun_liu_alliance':return text('孫權與劉備結盟，共同對抗曹軍。結盟期間，雙方不能攻打彼此的城池，各自指揮部隊。荊州局勢符合決裂條件、夷陵開戰，或曹、孫、劉任一方退出戰局時，盟約結束。','孫権と劉備が同盟を結び、曹操軍に対抗します。同盟中は互いの都市を攻められず、部隊はそれぞれの勢力が指揮します。荊州の情勢が決裂の条件を満たしたとき、夷陵の戦いが始まったとき、または曹・孫・劉のいずれかの勢力が戦役から退いたときに、同盟は終了します。');
    case 'historical_sun_liu_marriage':return text(
     `劉備與孫尚香成婚。孫尚香離開${n.cities[0]}，加入劉備勢力並駐於${n.cities[1]}。兩城的歸屬照舊。`,
     `劉備と孫尚香が婚姻を結びました。孫尚香は${n.cities[0]}を離れ、劉備軍に加わって${n.cities[1]}に駐在します。両都市の支配は従来どおりです。`);
    case 'historical_cao_southern_campaign':return text('曹軍開始籌劃南征。若曹軍由電腦操控，將優先評估南線出征，待兵力、兵糧與路線符合條件才發兵。若由玩家操控，出征由玩家決定。各場戰鬥按實際戰況結算。','曹操軍が南征の準備に入りました。AIが曹操軍を操作する場合は南方への出陣を優先し、兵力・兵糧・経路の条件がそろってから派兵します。プレイヤーが曹操軍を操作する場合は、自分で出陣を決めます。勝敗は各戦闘の結果に従います。');
    case 'historical_tongguan':return text('曹操與馬超、韓遂在潼關一帶開戰。馬超與韓遂各自領軍，至211年9月底互不攻城。由電腦操控的勢力會優先評估這條戰線，玩家自行下達出征命令。各軍依兵力、兵糧與實際路線行軍，勝負由交戰結果決定。','曹操と馬超・韓遂の間で潼関の戦いが始まりました。馬超と韓遂はそれぞれ軍を指揮し、211年9月末まで互いの都市を攻めません。AIはこの戦線での出陣を優先して検討し、プレイヤーは自分で出陣を命じます。各軍は兵力・兵糧と実際の経路に従って進み、勝敗は交戦の結果で決まります。');
    case 'historical_sun_liu_alliance_ended':return text('荊州局勢生變，孫權與劉備解除盟約。雙方可再次對彼此下達軍事命令，既有城池歸屬與部隊兵力依當前戰局保留。','荊州の情勢が変わり、孫権と劉備の同盟が解消されました。双方は互いに軍事行動を取れるようになります。都市の支配と各部隊の兵力は、現在の戦況を引き継ぎます。');
    case 'historical_yiling':return text('劉備與孫權因荊州之爭在夷陵一帶開戰。劉備由電腦操控時，會優先評估向孫權出征。玩家自行決定是否發兵。各軍備糧後沿實際路線前進，戰果由交戰結果決定。','荊州をめぐる対立から、劉備と孫権の間で夷陵の戦いが始まりました。AIが劉備軍を操作する場合は、孫権軍への出陣を優先して検討します。プレイヤーは派兵するかどうかを決めます。部隊は兵糧を携えて実際の経路を進み、戦果は交戦の結果で決まります。');
    case 'historical_xiang_river_boundary':return text('劉備與孫權以湘水劃分荊州，重修盟好。雙方確認現有城池歸屬，恢復同盟。','劉備と孫権は湘水を境に荊州を分け、盟約を結び直しました。双方は現在の都市支配を認め、同盟を回復します。');
    case 'historical_hefei':return text(
     '孫權準備北攻合淝。孫權軍的電腦將優先考慮攻向合肥，玩家自行下令。部隊須備糧並走完實際路線。',
     '孫権が合肥への進攻を準備します。孫権軍のAIは合肥への進攻を優先し、プレイヤーは自分で出陣を命じます。部隊は兵糧を携えて実際の経路を進みます。');
    case 'historical_hefei_defense':return text(
     '孫權軍抵達合肥，張遼迎戰。守軍按實際在場的兵力應戰，勝負依本場戰鬥結算。',
     '孫権軍が合肥に到着し、張遼が迎え撃ちます。守備側はその場の兵力で応戦し、勝敗は実際の戦闘で決まります。');
    case 'historical_hanzhong_preparation':return text(
     '法正勸劉備奪取漢中。曹操仍控制漢中，劉備可從蜀北據點籌措兵糧、集結部隊。這一階段是備戰，出征須另行下令。',
     '法正が劉備に漢中攻略を進言します。漢中はなお曹操の支配下にあり、劉備は蜀北の拠点で兵糧を整え、部隊を集められます。ここでは準備に入り、出陣には別途命令が必要です。');
    case 'historical_hanzhong':return text(
     '劉備與曹操展開漢中爭奪。劉備軍的電腦將優先考慮進攻漢中，玩家自行決定出征。兩軍沿實際路線調兵、補給並交戰。',
     '劉備と曹操の漢中争奪が始まります。劉備軍のAIは漢中への進攻を優先し、プレイヤーは自分で出陣を決めます。両軍は実際の経路で兵を動かし、補給を受けて戦います。');
    case 'historical_dingjun':return text(
     '黃忠與夏侯淵在漢中戰區交鋒。本作以漢中節點呈現定軍山一帶。兩將按實際兵力參戰，勝負由本場戰鬥決定。',
     '黄忠と夏侯淵が漢中戦域で交戦します。本作では漢中の拠点で定軍山周辺を表します。両将は実際の兵力で戦い、勝敗はこの戦闘で決まります。');
    case 'historical_nanzhong':return text(
     `諸葛亮於春季展開南征，此時戰事仍在進行。孟獲據${n.cities[0]}、${n.cities[1]}，蜀軍可沿現有道路出征。城池得失與武將去留依實際戰局處理。`,
     `諸葛亮は春に南征を始め、戦いはなお続いています。孟獲が${n.cities[0]}・${n.cities[1]}を押さえ、蜀軍は既存の経路で出陣できます。都市の支配と武将の去就は実際の戦況に従います。`);
    case 'historical_liaodong':return text(
     '曹叡命司馬懿討伐據守襄平的公孫淵。魏軍的電腦將優先考慮遼西至襄平的戰線，玩家自行調兵。攻城以部隊實際抵達為前提，勝負依交戰結果決定。',
     '曹叡が司馬懿に、襄平に拠る公孫淵の討伐を命じます。魏軍のAIは遼西から襄平に至る戦線を優先し、プレイヤーは自分で兵を動かします。部隊が到着して初めて攻城となり、勝敗は交戦の結果で決まります。');
    case 'city_founded':{const founded=n.cities[0]||c,parent=n.cities[1];return d.settlement
     ?text(`部隊自${parent}渡海，在${founded}設城。抵達的武將、兵力和剩餘兵糧已入城。`,`${parent}から渡海した部隊が${founded}に築城しました。武将と兵が入城し、残った兵糧が備蓄されました。`)
     :text(`${founded}依年代建置，承接${parent||'原城'}目前歸屬及部分資源。`,`${founded}が設定年代に開設され、${parent||'元の都市'}の現在の所属と一部の資源を引き継ぎました。`);}
    case 'city_renamed':return text(`${row.year}年${row.month}月起，本作節點的顯示城名由${label(d.from_name)}切換為${label(d.to_name)}。目前歸屬、武將、兵數與庫存保持實際戰局狀態。`,`${row.year}年${row.month}月から、本作の拠点表示名が${label(d.from_name)}から${label(d.to_name)}へ切り替わりました。現在の支配・武将・兵力・在庫は実際の戦況を引き継ぎます。`);
    case 'city_upgraded':{
     const tiers={normal:text('通常都市','通常都市'),large:text('大都市','大都市'),giant:text('巨大都市','巨大都市')},income=d.income||{};
     return text(`${c}於${row.year}年${row.month}月由${tiers[d.from_tier]||'大都市'}升為${tiers[d.to_tier]||'巨大都市'}。本作設定的基準月產為金${income.gold??0}、糧${income.grain??0}、預備兵${income.reserves??0}。實際月產請見都市情報。`,`${row.year}年${row.month}月、${c}が${tiers[d.from_tier]||'大都市'}から${tiers[d.to_tier]||'巨大都市'}へ発展しました。本作独自の基準月産は金${income.gold??0}・糧${income.grain??0}・予備兵${income.reserves??0}です。実際の月産は都市情報で確認できます。`);
    }
    case 'officer_unrest':{
     const who=n.people[0]||p,place=n.cities[0]||c;
     if(d.outcome==='warning')return text(`${place}・${who}（忠誠 ${d.loyalty}，兵 ${d.troops}）下月前忠誠達 36 或與君主親善達 75，可平息兵變。`,`${place}・${who}（忠誠${d.loyalty}・兵${d.troops}）来月までに忠誠36か君主との親善75で鎮静。`);
     if(d.outcome==='averted')return text(`${place}的兵變危機已解除。`,`${place}での反乱の危機は去りました。`);
     if(d.outcome==='defected')return text(`${who}在${place}起兵，率 ${d.troops} 人投奔${n.cities[1]}。`,`${who}が${place}で挙兵し、${d.troops} 人を率いて${n.cities[1]}へ寝返りました。`);
     return text(`${place}平定兵變，${who}下野，所部 ${d.troops} 人交回守軍。`,`${place}の反乱は鎮圧され、${who}は下野。配下 ${d.troops} 人は守備隊に戻りました。`);
    }
    case 'court_decision':{
     const op={separate:text('和離','協議離婚'),dismiss:text('遣妾','側室の離縁'),repudiate:text('休妻','離縁'),promote:text('扶正','正室への昇格'),break_treaty:text('解除外交聯姻','政略結婚の解消')}[d.op];
     return `${n.people.join('・')||f} · ${op} · ${text('親善','親善度')} ${d.bond}`;
    }
    case 'city_captured':{const owner=n.factions[0]||f;return text(`${c}的歸屬改為${owner}。駐軍及資源已結算。`,`${c}は${owner}の支配下となりました。守備隊と資源は精算済みです。`);}
    case 'battle_started':return observing?text(`${c}發生交戰，雙方由 AI 指揮。`,`${c}で戦闘が始まりました。両軍ともAIが指揮します。`):text(`${c}發生交戰。請依兵力、地形與敵軍狀態選擇行動。`,`${c}で戦闘が始まります。兵力・地形・敵の状態を見て行動を選びましょう。`);
    case 'battle_supply_exhausted':{
     const side=d.side==='attackers'?text('攻方','攻撃側'):text('守方','防御側'),shortage=(d.missing_units/(view?.catalog?.grain_people_per_day??1000)).toFixed(3).replace(/\.?0+$/,'');
     const outcome=d.side==='attackers'?text('攻方因缺糧撤退','攻撃側が兵糧不足で撤退'):text('守方因缺糧失守，攻方獲勝','防御側が兵糧不足で陥落し、攻撃側が勝利');
     return text(`${c}戰鬥已結算${d.days}日，${side}每日需兵糧${d.daily_grain}，現餘${d.grain}，本日缺少${shortage}。${outcome}。`,`${c}の戦闘で${d.days}日が経過しました。${side}は1日${d.daily_grain}の兵糧を必要としますが、残量は${d.grain}、本日の不足は${shortage}です。${outcome}しました。`);
    }
    case 'battle_result':{
     const outcome={victory:text('攻方獲勝','攻撃側の勝利'),defeat:text('守方獲勝','防御側の勝利'),retreat:text('攻方退卻','攻撃側の撤退')}[d.outcome]||text('戰鬥結束','戦闘終了');
     const summary=text(`${c}：${outcome}。${typeof d.lost==='number'?`合計減員${d.lost}。`:''}`,`${c}：${outcome}。${typeof d.lost==='number'?`兵力損失は合計${d.lost}。`:''}`);
     const joint=d.coalition;
     if(!joint||!validCoalitionCapture(row))return observing?summary:summary+text('請查看戰果與後續部署。','結果と次の配置を確認してください。');
     const participants=names({...row,factions:[joint.captor,joint.ally],city_ids:joint.returns});
     const capture=text(`${participants.factions[0]}占領${n.cities.at(-1)}。按交戰後雙方士兵數分配城池庫存：`,`${participants.factions[0]}が${n.cities.at(-1)}を占領しました。戦闘後の兵数に応じて都市の備蓄を分配しました。`);
     const shares=joint.shares.map((share,i)=>text(
      `${participants.factions[i]}（${joint.troops[i]}兵）分得金${share.gold}、兵糧${share.grain}、預備兵${share.reserves}。`,
      `${participants.factions[i]}（兵士${joint.troops[i]}）は金${share.gold}、兵糧${share.grain}、予備兵${share.reserves}を受け取りました。`)).join('');
     const returns=participants.cities.join(text('、','・'));
     return summary+capture+shares+(returns?text(`${participants.factions[1]}的部隊攜所得物資返回${returns}。`,`${participants.factions[1]}の部隊は分配された物資を携えて${returns}に帰還しました。`):'');
    }
    case 'duel_started':return text(`${p}展開單挑，勝負依招式與武力判定。`,`${p}が一騎討ちに臨みます。技の選択と武力が勝負を左右します。`);
    case 'duel_result':return text(`${p}的單挑已結束。${d.result?label(d.result):'體力與退場結果已結算。'}`,`${p}の一騎討ちが終わりました。${d.result?label(d.result):'体力と退場結果は処理されています。'}`);
    case 'tactic':{
     if(d.tactic===15&&d.condition==='qimen'&&d.qimen_phase==='daily'){
      const losses=d.qimen_ticks.reduce((sum,t)=>sum+t.loss,0);
      const gain=d.experience_gain?text(`諸葛亮增加經驗${d.experience_gain}。`,`諸葛亮の経験が${d.experience_gain}増加しました。`):'';
      return text(`奇門日界效果已結算，${d.qimen_ticks.length}隊合計損兵${losses}。`,`奇門の日界効果を精算しました。${d.qimen_ticks.length}隊の損兵合計${losses}。`)+gain;
     }
     if(d.tactic===15&&d.condition==='qimen')return text(`${n.people[0]||p}施放奇門遁甲。${d.success?'敵隊移動受限，施放時計數'+d.condition_count+'；諸葛亮在場時按日界倒數並損兵80–150，最後一次也損兵':'未能奏效'}。機動力消耗已結算。`,`${n.people[0]||p}が奇門遁甲を使用。${d.success?'敵の移動を封鎖。付与時カウント'+d.condition_count+'で、諸葛亮がいる間は日界に80–150兵を失い、最後の走査も損兵します':'効果なし'}。機動力は消費済みです。`);
     if(d.tactic===10&&d.condition==='chain')return text(`${n.people[0]||p}施放連環。${d.success?d.condition_counts.length+'支水上敵隊移動受限，施放時計數'+d.condition_counts.map(item=>item.remaining).join('／')+'；按日界消退，仍可攻擊或施計':'未能奏效'}。機動力消耗已結算。`,`${n.people[0]||p}が連環を使用。${d.success?'水上の敵'+d.condition_counts.length+'隊の移動を封鎖。付与時カウント'+d.condition_counts.map(item=>item.remaining).join('／')+'で、日界に減少します。攻撃や計略は可能':'効果なし'}。機動力は消費済みです。`);
     if(d.tactic===2&&d.condition==='phantom')return text(`${n.people[0]||p}施放虛兵。${d.success?'目標移動受限，施放時計數'+d.condition_count+'；按日界消退，仍可攻擊或施計':'未能奏效'}。機動力消耗已結算。`,`${n.people[0]||p}が虚兵を使用。${d.success?'対象の移動を封鎖。付与時カウント'+d.condition_count+'で、日界に減少します。攻撃や計略は可能':'効果なし'}。機動力は消費済みです。`);
     const title=label(view?.catalog?.tactics?.[d.tactic]?.name||text('計略','計略'));
     if(d.tactic===5&&Number.isSafeInteger(d.grain_loss))return text(`${n.people[0]||p}施放${title}。${d.success?'燒毀敵軍隨軍糧'+d.grain_loss:'未能奏效，損失兵糧0'}；敵軍隨軍糧 ${d.grain_before} → ${d.grain_after}。機動力消耗已結算。`,`${n.people[0]||p}が${title}を使用。${d.success?'敵軍の携行兵糧'+d.grain_loss+'を焼失':'失敗し、兵糧の損失は0'}。敵軍の携行兵糧 ${d.grain_before} → ${d.grain_after}。機動力は消費済みです。`);
     if(d.tactic===8&&d.guaranteed_failure)return text(`${n.people[0]||p}施放${title}。目標忠誠${d.target_loyalty}，依原作忠誠71以上必定失敗；已消耗10機動力。`,`${n.people[0]||p}が${title}を使用。対象の忠誠${d.target_loyalty}は71以上のため、原作の規則により必ず失敗します。機動力10を消費しました。`);
     return text(`${n.people[0]||p}施放${title}。${d.success===false?'未能奏效。':'效果與機動力消耗已結算。'}`,`${n.people[0]||p}が${title}を使用。${d.success===false?'効果はありませんでした。':'効果と機動力の消費は精算されています。'}`);
    }
    case 'march_weather':return text(`${c}行軍途中遭遇險阻或暴風雨。${typeof d.lost==='number'?`減員${d.lost}兵。`:'實際兵損已計入部隊。'}`,`${c}への行軍中に難所や暴風雨に遭遇しました。${typeof d.lost==='number'?`${d.lost}の兵を失いました。`:'実際の損失を部隊に反映しています。'}`);
    case 'march_resupplied':{
     const unit=d.unit_kind==='convoy'?text('運輸隊','輸送隊'):text('行軍部隊','行軍部隊'),
      from=d.reason==='city'?text(`由${c}取得補給`,`${c}から補給を受け`):d.reason==='cargo'?text('從本隊貨糧轉裝口糧','輸送貨物の兵糧を携行分へ積み替え'):text('收到補給隊交付的兵糧','補給隊から兵糧を受け取り');
     return text(`${unit}${from}，增加隨軍糧${d.grain}。來源兵糧已實際扣除，後續行軍與等候依目前補給狀態處理。`,`${unit}が${from}、携行兵糧を${d.grain}補充しました。供給元の兵糧は差し引き済みで、以後の行軍・待機は現在の補給状況に従います。`);
    }
    case 'march_starvation':{
     const unit=d.unit_kind==='convoy'?text('運輸隊','輸送隊'):text('行軍部隊','行軍部隊');
     return text(`${c}附近的${unit}兵糧不足，目前缺糧${d.shortage_days}日，本次減員${d.lost}兵。缺糧損失已計入兵員帳本，武將不因這項減員被判定陣亡；請安排途中補給。`,`${c}付近の${unit}で兵糧が不足しています。欠乏日数は${d.shortage_days}日、今回の兵力損失は${d.lost}です。損失は兵力台帳に反映済みで、この減員による武将の戦死はありません。途中補給を手配してください。`);
    }
    case 'march_retreat':{
     if(d.reason==='node_wait_rescue')return text(
      `部隊 ${d.unit_id} 在${c}等候補給隊 ${d.convoy_id}，按目前條件預計 ${d.eta_days} 日後會合。糧食會在實際交接後入帳。`,
      `部隊 ${d.unit_id} は${c}で輸送隊 ${d.convoy_id} を待機しています。現在の条件では ${d.eta_days} 日後に合流する見込みです。兵糧は実際の引き渡し後に加算されます。`);
     if(d.reason==='node_wait_no_exit')return text(
      `部隊 ${d.unit_id} 在${c}缺少繼續行軍的口糧，目前沒有能及時送足糧食的補給隊，也找不到能以隨軍糧抵達並接收的退路，請安排補給。`,
      `部隊 ${d.unit_id} は${c}で次の区間に必要な兵糧が足りず、間に合う補給の見込みがなく、手持ちの兵糧で到達できる受け入れ先もありません。補給を手配してください。`);
     const unit=d.unit_kind==='convoy'?text('運輸隊','輸送隊'):text('部隊','部隊');
     if(d.reason==='no_friendly_city')return text(`${unit}已無可達的本方城池，暫時原地等候。缺糧仍會按實際等候日數結算，請安排救援。`,`${unit}が到達できる自勢力の都市を失い、現地で待機しています。待機中も実際の日数に応じて兵糧不足を処理するため、救援を手配してください。`);
     if(d.reason==='completed')return text(`${unit}已完成撤退並抵達${c}，人員與剩餘物資按實際狀態入城。`,`${unit}は撤退を終えて${c}へ到着し、武将と残る物資を実際の状況に従って収容しました。`);
     if(d.reason==='node_wait_received')return text(`${unit}在${c}結束原任務，人員與剩餘隨軍糧已在當地入城。`,`${unit}は元の任務を打ち切り、${c}に入城しました。武将と残る携行兵糧は収容済みです。`);
     const reason={node_wait_return:text('滯留後缺糧且無可採信的補給','足止め後の兵糧不足と有効な補給の見込みがないこと'),shortage:text('持續缺糧','兵糧不足の継続'),route_blocked:text('行軍道路中斷','行軍経路の遮断'),origin_changed:text('出發城易主','出発都市の所属変更'),target_changed:text('目的城易主','目的都市の所属変更')}[d.reason]||text('目前補給狀況','現在の補給状況');
     return text(`${unit}因${reason}停止原任務，改向${c}撤退。撤退按實際道路與日數行走，不會立即返回原城。`,`${unit}は${reason}により元の任務を中止し、${c}への撤退に移りました。実際の経路と日数を使って移動し、出発都市へ瞬時には戻りません。`);
    }
    case 'route_discovered':return text(`${c}之間的探索航行成功，新航路已顯示於地圖。`,`${c}を結ぶ探索航行が成功し、新航路が地図に表示されました。`);
    case 'march_arrived':return text(`${p}抵達${c}。入城或戰鬥依抵達時狀態處理。`,`${p}が${c}へ到着しました。到着時の状況に従い入城・戦闘を処理します。`);
    case 'march_returned':{
     const source=n.cities[0]||text('出發城','出発都市'),target=n.cities[1]||text('目的城','目的都市');
     if(d.reason==='army_lost')return text(`前往${target}的部隊遭遇災害，帶兵全損。武將返回${source}原編制，未發現新航路。`,`${target}へ向かう部隊は災害で全兵力を失いました。武将は${source}の元の所属部隊へ戻り、新航路は発見していません。`);
     if(d.reason==='target_changed')return text(`目的城${target}已易主，調動取消。武將保留在${source}的原編制。`, `目的都市${target}の所属が変わったため、移動を取り消しました。武将は${source}の元の所属部隊に残ります。`);
     if(d.reason==='route_blocked')return text(`前往${target}的途中城池易主，調動路線中斷。部隊返回${source}原編制。`,`${target}への経由都市の所属が変わり、移動経路が途切れました。部隊は${source}の元の編制へ戻ります。`);
     if(d.reason==='origin_changed')return text(`出發城${source}失陷或行軍人員已退場，原行軍取消。武將所屬及位置依目前戰局處理。`, `出発都市${source}の陥落、または行軍中の武将の退場により、元の行軍を取り消しました。武将の所属と所在地は現在の戦況に従います。`);
     return text(`前往${target}的原行軍已取消，請核對${source}與在途部隊的現有編制。`,`${target}への元の行軍を取り消しました。${source}と行軍中の部隊の現在の編制を確認してください。`);
    }
    case 'new_year':return text(`${row.year}年到來。人物年代、各城收入與體力恢復已核對。`,`${row.year}年を迎えました。武将の年代・都市収入・体力回復を確認しました。`);
    case 'staff_candidate':return d.reason==='refreshed'
     ?text(`${c}花費60金與一張命令書，改薦${label(d.name)}。`,`${c}で金60と命令書1枚を使い、${label(d.name)}に入れ替えました。`)
     :text(`${c}推薦${label(d.name)}，已列入文吏候選池。可暫緩雇用，滿10人後新推薦替換最早入池者。`,`${c}の推薦で${label(d.name)}が文吏候補に加わりました。雇用は保留できます。定員10人を超えると最古の候補が外れます。`);
    case 'staff_hired':return text(`${label(d.name||'文吏')}受聘為${c}的地方文吏，花費${d.amount??60}金，使用一張命令書。地方人才可編兵出戰、單挑、轉屬與繼承君主，並可受任為內政官。`,`${label(d.name||'文官')}を${c}の在地文官として雇用しました。金${d.amount??60}を支払い、命令書を1枚使用しました。地方人材も編成・出陣・一騎討ち・移籍・君主継承ができ、内政担当官に任命できます。`);
    case 'staff_declined':return text(`${c}此次未錄用${label(d.name||'文吏')}，沒有支出雇用費。該城進入3個月的文吏招募冷卻期。`,`${c}では${label(d.name||'文官')}の採用を見送りました。雇用費は発生せず、この都市の次の文官募集まで3か月待機します。`);
    case 'staff_expired':{
     if(d.reason==='filled')return text(`${c}的編制已補足，${label(d.name)}留在候選池。`,`${c}の人員が充足しました。${label(d.name)}は候補に残ります。`);
     if(d.reason==='owner_changed')return text(`${c}的所屬已變更，${label(d.name)}結束本城推薦。`,`${c}の所属変更により、${label(d.name)}の都市推薦は終了しました。`);
     return d.reason==='replaced'
     ?text(`候選池已滿，入池最早的${label(d.name)}已離開。`,`候補枠が満員のため、最古の候補${label(d.name)}が外れました。`)
     :text(`${c}的本期推薦結束，${label(d.name)}轉入保留，未支出雇金。`,`${c}での推薦が終わり、${label(d.name)}を候補として保留しました。費用はかかりません。`);
    }
    case 'staff_salary':{
     const bonus=d.bonus||{},result=Object.entries({gold:text('錢','金'),grain:text('糧','兵糧'),reserves:text('預備兵','予備兵')}).filter(([k])=>bonus[k]>0).map(([k,l])=>`${l}+${bonus[k]}`).join(text('、','・'))||text('本月無額外收入','今月の追加収入なし');
     const grain=d.grain_amount===undefined?'':text(`，糧實付 ${d.grain_paid}/${d.grain_amount}`,`、兵糧は ${d.grain_paid}/${d.grain_amount}`);
     const paused=d.counts?.total_unpaid>0?text('未足額領俸者本月暫停工作。','俸給を全額受け取れなかった文官は今月の業務を休止します。'):'';
     return text(`${f}本月${d.counts?.cities??1}城共有文吏${d.counts?.staff??0}人，金實付 ${d.paid??0}/${d.amount??0}${grain}。內政成果：${result}。${paused}`,`${f}の${d.counts?.cities??1}都市、文官${d.counts?.staff??0}人分の月俸支払は金 ${d.paid??0}/${d.amount??0}${grain}。業務成果：${result}。${paused}`);
    }
    case 'staff_allegiance':return text(`${c}的行政歸屬改變，文吏${label(d.name||'文吏')}留在本城，現隨${f}管理地方事務。`,`${c}の行政上の所属が変わり、文官${label(d.name||'文官')}は都市に留任し、現在は${f}のもとで地方行政に従事します。`);
    case 'domestic_report':return d.reason==='month'?text(`${f}本月${d.cities}城的商農增收已入庫：金${d.gold}、糧${d.grain}。按實際任職旬數結算，不重複領取。`,`${f}の${d.cities}都市で、今月の商農加算を入庫しました。資金${d.gold}・兵糧${d.grain}。実際の勤務旬数で一度だけ精算しています。`):text(`${f}本旬${d.cities}城完成委任工作，花費金${d.gold}、糧${d.grain}；募得預備兵${d.reserves}，訓練度成果${d.morale}。`,`${f}の${d.cities}都市で今旬の担当業務を実行しました。支出は資金${d.gold}・兵糧${d.grain}、募兵は予備兵${d.reserves}、練度の成果は${d.morale}です。`);
    case 'transport_departed':return text(`${c}的運輸隊已出發，攜帶金${d.gold}、糧${d.grain}、預備兵${d.reserves}、寶${d.treasure??0}。貨物已從出發城扣除，正在途中，抵達或會合後才交付。`,`${c}への輸送隊が出発しました。資金${d.gold}・兵糧${d.grain}・予備兵${d.reserves}・宝${d.treasure??0}を運びます。出発都市から差し引き、到着または合流時に引き渡します。`);
    case 'transport_arrived':return cargoReceiptText(d.grain_receipt)+text(`${c}的運輸隊已抵達，金${d.gold}、糧${d.grain}、預備兵${d.reserves}、寶${d.treasure??0}已按實際狀態交付，人員與兵員帳本已核對。`,`${c}への輸送隊が到着しました。資金${d.gold}・兵糧${d.grain}・予備兵${d.reserves}・宝${d.treasure??0}を実際の状況に従って引き渡し、人員と兵力の集計を確認しました。`);
    case 'transport_returned':{
     if(d.reason==='empty_closed')return text('貨物已交付，隊中人員與物資均已結清，運輸名額已釋放。','貨物は引き渡し済みです。護送員と積荷がなくなったため、輸送任務を終了し、出発枠を解放しました。');
     const reason={army_missing:text('受補給部隊已不在途中','補給先の部隊がすでに行軍中ではないため'),army_changed:text('受補給部隊的任務或歸屬改變','補給先部隊の任務・所属が変わったため'),rendezvous_wait:text('在會合點等待受補給部隊','会合地点で補給先の部隊を待つため'),rendezvous_missed:text('未能在會合點接上部隊','会合地点で部隊と合流できなかったため'),delivered:text('途中補給交付完成','途中補給の引き渡しを終えたため'),escort_return:text('押運武將沿實際道路返程','護送武将が実際の経路で帰還するため'),retreat:text('運輸隊改向友城撤退','輸送隊が友軍都市への撤退に移ったため')}[d.reason];
     return reason?text(`${c}：${reason}。現有金${d.gold}、糧${d.grain}、預備兵${d.reserves}、寶${d.treasure??0}仍按實際位置及返程處理，不會立即送回原城。`,`${c}：${reason}、資金${d.gold}・兵糧${d.grain}・予備兵${d.reserves}・宝${d.treasure??0}を実際の位置と帰路に従って処理します。出発都市へ瞬時に戻しません。`):text(`${c}的原運輸任務已中止或折返，現有金${d.gold}、糧${d.grain}、預備兵${d.reserves}、寶${d.treasure??0}按實際返程結算。`,`${c}への元の輸送任務は中止または帰還となりました。残る資金${d.gold}・兵糧${d.grain}・予備兵${d.reserves}・宝${d.treasure??0}は実際の帰路に従って精算します。`);
    }
    case 'transport_weather':return cargoReceiptText(d.grain_receipt)+text(`${c}的運輸隊途中遇險，護送兵與預備兵合計損失${d.lost}人。剩餘資金${d.gold}、兵糧${d.grain}、預備兵${d.reserves}、寶${d.treasure??0}。同次災害只結算一次。`,`${c}への輸送中に災害が発生し、護衛兵と予備兵を合わせて${d.lost}人を失いました。現在の貨物は資金${d.gold}・兵糧${d.grain}・予備兵${d.reserves}・宝${d.treasure??0}です。同じ災害の精算は一度です。`);
    case 'campaign_victory':return text(`${f}完成天下統一。本次戰役已結算，可保存進度。`,`${f}が天下を統一しました。戦役の精算を終え、進行状況を保存できます。`);
    case 'campaign_defeat':return observing?text('各勢力已退出，觀戰結束。','すべての勢力が退場し、観戦を終了しました。'):text(`${f}已無法繼續作戰。可保存結果或重新選擇劇本。`,`${f}は戦いを続けられなくなりました。結果を保存するか、シナリオを選び直せます。`);
    default:{const attacker=n.factions[0]||f;return text(`${attacker}正規劃以${c}為目標的${d.coordinated?'多路協同':'進軍'}作戰。計畫可能包含尚未出發的部隊，實際行軍請核對在途名冊。`,`${attacker}が${c}を目標とする${d.coordinated?'複数部隊の連携':'進軍'}作戦を計画しています。未出発の部隊を含む場合があるため、実際の行軍は行軍中の名簿で確認してください。`);}
   }
  }
  function cargoReceiptText(row){
   if(!row)return '';
   return text('糧食結算　基礎口糧 '+row.escort_base_grain+'、額外後勤 '+row.escort_extra_grain+'、途耗 '+row.cargo_route_loss+'、天候貨損 '+row.cargo_weather_loss+'、送達 '+row.cargo_delivered+'、返還 '+row.cargo_returned+'。 ',
    '兵糧の精算　基本 '+row.escort_base_grain+'、追加補給 '+row.escort_extra_grain+'、輸送損失 '+row.cargo_route_loss+'、天候損失 '+row.cargo_weather_loss+'、引渡 '+row.cargo_delivered+'、返却 '+row.cargo_returned+'。 ');
  }
  function relocationEffects(row){
   if(row.kind!=='historical_dong_zhuo_relocation'||!Object.hasOwn(row.details,'moved'))return '';
   const {moved,lost,loot,town_before,town_after,damage_before,damage_after,troops_to_reserves}=row.details;
   const troops=amount=>Object.hasOwn(amount,'reserves')?`、${text('預備兵','予備兵')} ${amount.reserves} 人`:
    Object.hasOwn(amount,'troops')?`、兵士 ${amount.troops} 人`:'';
   const reserves=troops_to_reserves?text(`（其中 ${troops_to_reserves} 人編入預備兵）`,`（うち ${troops_to_reserves} 人は予備兵に編入）`):'';
   let lootRow='';
   if(loot){
    const hasGrain=Object.hasOwn(loot,'grain'),treasureName=text('寶物','宝物'),treasureUnit=text('件','点');
    const label=hasGrain?text('長安額外入庫','長安への追加搬入'):text('陵墓所得入長安','陵墓から長安に入った財宝');
    const amountList=amounts=>[
     `金 ${amounts.gold}`,`${treasureName} ${amounts.treasure} ${treasureUnit}`,
     ...(hasGrain?[`兵糧 ${amounts.grain}`]:[])
    ].join('、');
    const cappedLoot=Object.entries(loot).some(([field,value])=>value<RELOCATION_LOOT_LIMITS[field]);
    const capacityNote=cappedLoot?text(
     `（${amountList(RELOCATION_LOOT_LIMITS)}，按庫存容量入庫）`,
     `（${amountList(RELOCATION_LOOT_LIMITS)}のうち、保管できる分を収納）`
    ):'';
    lootRow=`<div data-relocation-loot><strong>${label}</strong> ${amountList(loot)}${capacityNote}</div>`;
   }
   return `<section class="event-facts" data-event-relocation-effects aria-label="${text('遷都結算','遷都の結果')}">
     <div data-relocation-moved><strong>${text('轉入長安','長安へ移転')}</strong> 金 ${moved.gold}、兵糧 ${moved.grain}、人口 ${moved.population} 人${troops(moved)}${reserves}</div>
     <div data-relocation-lost><strong>${text('洛陽損失','洛陽の損失')}</strong> 金 ${lost.gold}、兵糧 ${lost.grain}、${text('離散','離散者')} ${lost.population} 人${troops(lost)}</div>
     ${lootRow}
     <div data-relocation-facilities><strong>${text('洛陽設施','洛陽の施設')}</strong> ${text(`城町等級 ${town_before} → ${town_after}、災損 ${damage_before} → ${damage_after}`,`町等級 ${town_before} → ${town_after}、被害 ${damage_before} → ${damage_after}`)}</div>
     <small>${text('以上為遊戲內結算數值。','以上はゲーム内の処理結果です。')}</small>
    </section>`;
  }
  function historicalIntroduction(row){
   if(row.kind==='historical_wu_southern_mission'||Object.hasOwn(embassy,row.kind)){
    const stop=embassy[row.kind];
    const body=stop?text(...stop.note):text(
     '《三國志》載呂岱平交州後遣使，扶南、林邑、堂明奉貢。《梁書》另載朱應、康泰出使扶南，未明兩者是否同一行程。本作合為一事，推定227年起出航、230年十二月歸隊。呂宋築城和逐站行程為推演。',
     '『三国志』は呂岱の交州平定後の遣使と扶南・林邑・堂明の朝貢を記す。『梁書』の朱応・康泰の派遣と同一かは不明。本作では227～230年の一つの旅とし、最終年の12月に帰還する。ルソン築城と各寄港地は推定。');
    const links=[...CHAPTER_TEXT.historical_wu_funan.sources];
    if(['funan','jinlin'].includes(stop?.site))links.push(['《水經注》卷一','https://zh.wikisource.org/wiki/水經注/01']);
    if(stop?.site==='jinlin')links.push(['《太平御覽》卷七九〇','https://zh.wikisource.org/wiki/太平御覽/0790']);
    if(['panpan','langyaxiu'].includes(stop?.site))links.push(['《舊唐書》卷一九七','https://zh.wikisource.org/wiki/舊唐書/卷197']);
    if(stop?.site==='shan')links.push(['《後漢書》西南夷列傳','https://zh.wikisource.org/wiki/後漢書/卷86']);
    const sources=links.map(([label,url])=>`<a href="${escape(url)}" target="_blank" rel="noopener noreferrer">${escape(label)}</a>`).join(' · ');
    const note=row.year===244?text('本紀錄保留舊版出航年。','旧版の出航年を保存しています。'):'';
    return `<aside class="event-history"><h3>${text('史實與推演','史実と推定')}</h3><p>${escape(body+note)}</p><p class="event-history-sources">${sources}</p></aside>`;
   }
   if(row.kind==='disaster_chronicle'){
    const entry=CHRONICLE[row.details.episode];
    const links=entry.sources.map(p=>`<a href="https://zh.wikisource.org/wiki/${p}" target="_blank" rel="noopener noreferrer">${escape(p.replace('/','・'))}</a>`).join(' · ');
    return `<aside class="event-history" data-chronicle-story="${row.details.episode}"><h3>${text('史實背景','史実の背景')}</h3><p>${escape(text(...entry.story))}</p><p class="event-history-sources">${links}</p></aside>`;
   }
   const chapter=row.kind==='historical_longzhong'?CHAPTER_TEXT.historical_three_visits:CHAPTER_TEXT[row.kind];
   if(chapter){
    const links=chapter.sources.map(([label,url])=>`<a href="${escape(url)}" target="_blank" rel="noopener noreferrer">${escape(label)}</a>`).join(' · ');
    return `<aside class="event-history"><h3>${text('參考史料','参照史料')}</h3><p class="event-history-sources">${links}</p></aside>`;
   }
   if(row.kind==='historical_sun_liu_marriage'){
    const body=text('《資治通鑑》將孫權嫁妹給劉備一事編於建安十四年（209年）冬。《三國志》記她是孫權之妹，後來稱孫夫人。本作沿用「孫尚香」作為人物名稱。','『資治通鑑』は、孫権が妹を劉備に嫁がせたことを建安14年（209年）の冬に記しています。『三国志』は孫権の妹として記し、後には孫夫人と呼んでいます。本作での人物名は「孫尚香」です。');
    const sources=[['資治通鑑/卷066','《資治通鑑》卷66','『資治通鑑』巻66'],['三國志/卷32','《三國志》先主傳','『三国志』先主伝'],['三國志/卷37','《三國志》法正傳','『三国志』法正伝']];
    return `<aside class="event-history" data-event-history="sun-liu-marriage"><h3>${text('史實背景','史実の背景')}</h3><p>${escape(body)}</p><p class="event-history-sources">${sources.map(([path,tc,ja])=>`<a href="https://zh.wikisource.org/zh-hant/${path}" target="_blank" rel="noopener noreferrer">${escape(text(tc,ja))}</a>`).join(' · ')}</p></aside>`;
   }
   if(COUPS.has(row.kind)&&row.year===186&&row.month===12&&row.details.coup_id==='han-sui-coup-186-12'){
    const body=text('《後漢書·董卓傳》把韓遂殺邊章、北宮伯玉、李文侯的敘事接在中平三年冬；《資治通鑑》編入187年，《三國志·武帝紀》裴注引《典略》另記邊章病卒。本作採《後漢書》的奪權敘述，以186年12月上旬作指定遊戲月界；不是三書一致記載的確切遇害月，也不主張韓遂史實稱王。事件仍受當前主將、人物歸屬、生死及行軍條件約束。','『後漢書』の「董卓伝」は、韓遂による辺章・北宮伯玉・李文侯の殺害を中平3年冬の記述に続けて置きます。『資治通鑑』は187年に収め、『三国志』「武帝紀」の裴松之注が引く『典略』には辺章の病死という異なる記述もあります。本作は『後漢書』の主導権奪取の叙述を採り、186年12月上旬を指定されたゲーム上の境界とします。三書が一致して示す正確な殺害月ではなく、韓遂が史実で王を称したとも扱いません。事件の発生は、現在の君主と人物の所属・生死・行軍状況に従います。');
    const sources=[['後漢書/卷72','《後漢書》卷72','『後漢書』巻72'],['資治通鑑/卷058','《資治通鑑》卷058','『資治通鑑』巻58'],['三國志/卷01','《三國志》卷01','『三国志』巻1']];
    return `<aside class="event-history" data-event-history="han-sui-186"><h3>${text('史實背景','史実の背景')}</h3><p>${escape(body)}</p><p class="event-history-sources">${text('史料：','史料：')}${sources.map(([path,tc,ja])=>`<a href="https://zh.wikisource.org/zh-hant/${path}" target="_blank" rel="noopener noreferrer">${escape(text(tc,ja))}</a>`).join(' · ')}</p></aside>`;
   }
   if(FOUNDINGS.has(row.kind)&&row.year===184&&row.month===11){
    const northern=row.details.founding_id==='liangzhou-revolt-184-11',song=row.details.founding_id==='song-jian-rise-184-11';
    if(northern||song){
     const body=northern?text('《後漢書·靈帝紀》在184年十一月段記北宮伯玉與先零羌起事；《董卓傳》並列北宮伯玉、李文侯為共推的將軍，後劫邊章、韓遂專任軍政，其注亦記宋建、王國參與起事並脅邊允、韓約。本作依指定，在十一月條件符合時，以宋建、北宮伯玉、李文侯共同起事、推邊章為首領及韓遂為軍師，使用金城、漢陽節點。宋建參與起事後另據隴西自立，由其獨立事件結算，不列入邊章現役名冊。首領與軍師是本作將共任軍政角色化的安排，不自動委任內政官；金城為湟中及金城活動區域代理，上旬不是史料確切起事日。','『後漢書』の「霊帝紀」は、北宮伯玉と先零羌の反乱を184年11月の記事に置きます。「董卓伝」では北宮伯玉・李文侯が共に将軍に推され、その後に辺章・韓遂に軍政を任せたとあり、注には宋建・王国の参加と辺允・韓約への強制も記されています。本作は指定により、11月に条件がそろえば宋建・北宮伯玉・李文侯が共に起ち、辺章を指導者、韓遂を軍師とする勢力を金城・漢陽に成立させます。参加後の宋建は隴西で独立し、別の勢力として処理するため辺章の現役名簿には含めません。指導者と軍師は共に軍政を担ったことを役割化した本作の設定で、内政担当官への自動任命ではありません。金城は湟中・金城の代替拠点で、上旬は史料で確定した挙兵日ではありません。'):
      text('《後漢書·董卓傳》將宋建參與涼州亂記在184年冬；《三國志》記宋建據枹罕三十餘年，214年十月被夏侯淵討滅，未載確切建國月。本作依指定，宋建先參與同月金城、漢陽的起事，再於隴西條件符合時另立勢力，與邊章現役軍分開。隴西僅作枹罕活動區域的固定地圖代理，十一月不是已證的建國月。','『後漢書』の「董卓伝」は宋建の涼州の反乱への参加を184年冬に記します。『三国志』によれば宋建は枹罕に30余年拠り、214年10月に夏侯淵に討ち滅ぼされましたが、建国した正確な月は不明です。本作では指定に従い、宋建は同月の金城・漢陽での挙兵に参加し、その後、隴西で条件を満たした場合に独立します。辺章の現役軍とは別の勢力として処理します。隴西は枹罕の活動地域を表す固定の代替拠点で、11月は史料で確認された建国月ではありません。');
     const sources=northern?[['後漢書/卷8','《後漢書》卷8','『後漢書』巻8'],['後漢書/卷72','《後漢書》卷72','『後漢書』巻72']]:[['後漢書/卷72','《後漢書》卷72','『後漢書』巻72'],['三國志/卷01','《三國志》卷01','『三国志』巻1'],['三國志/卷09','《三國志》卷09','『三国志』巻9']];
     return `<aside class="event-history" data-event-history="${northern?'liangzhou':'song-jian'}-184"><h3>${text('史實背景','史実の背景')}</h3><p>${escape(body)}</p><p class="event-history-sources">${text('史料：','史料：')}${sources.map(([path,tc,ja])=>`<a href="https://zh.wikisource.org/zh-hant/${path}" target="_blank" rel="noopener noreferrer">${escape(text(tc,ja))}</a>`).join(' · ')}</p></aside>`;
    }
   }
   if(row.city_ids.length!==1||row.city_ids[0]!=='qiao')return '';
   const renamed=row.kind==='city_renamed'&&row.year===219&&row.month===1,
    upgraded=row.kind==='city_upgraded'&&row.year===221&&row.month===1;
   if(!renamed&&!upgraded)return '';
   const body=renamed?text('史實的小沛（沛縣）與譙（今亳州）是不同城池。劉備曾駐小沛，譙則為曹操故鄉。本作依指定設定，在219年以前以此固定節點代理小沛，219年起改為顯示譙郡；這不是史實上小沛於219年改名譙郡，也不代表城池遷移或易主。','史実の小沛（沛県）と譙（現在の亳州）は別の都市です。劉備は小沛に駐屯し、譙は曹操の故郷でした。本作では指定された設定により、この固定拠点を219年より前は小沛の代理とし、219年から譙郡と表示します。史実で219年に小沛が譙郡へ改称されたことや、都市の移転・支配変更を意味するものではありません。'):
    text('《三國志·文帝紀》裴松之注引《魏略》記載，黃初二年（221年）以長安、譙、許昌、鄴、洛陽為五都。譙亦為曹操故鄉。本作參照譙在曹魏的地位，自221年1月上旬升為大都市；「大都市」及收入倍率是遊戲設定，不是史書的都市規模分級。','『三國志』文帝紀の裴松之注が引く『魏略』には、黄初二年（221年）に長安・譙・許昌・鄴・洛陽を五都とした記録があります。譙は曹操の故郷でもありました。本作では曹魏における譙の地位を参考に、221年1月上旬から大都市とします。「大都市」という等級と収入倍率はゲーム独自の設定で、史書の都市規模分類ではありません。');
   const sources=renamed?[['卷01','巻1'],['卷32','巻32']]:[['卷01','巻1'],['卷02','巻2']];
   return `<aside class="event-history" data-event-history="qiao-${row.year}"><h3>${text('史實背景','史実の背景')}</h3><p>${escape(body)}</p><p class="event-history-sources">${text('史料：','史料：')}${sources.map(([tc,ja])=>`<a href="https://zh.wikisource.org/zh-hant/三國志/${tc}" target="_blank" rel="noopener noreferrer">${escape(text(`《三國志》${tc}`,`『三國志』${ja}`))}</a>`).join(' · ')}</p></aside>`;
  }
  function illustration(rows,speakers){
   const row=rows[0];
   const ids=[...new Set(rows.flatMap(e=>{
    const absent=['historical_three_visits_first','historical_three_visits_second'].includes(e.kind);
    return [...(absent?e.person_ids.slice(0,1):e.person_ids),...(typeof e.details.actor==='string'?[e.details.actor]:[])];
   }))].slice(0,4);
   let people=ids.map(id=>{
    const portrait=portraits?.entry?.(id);
    // The envoys are already named in the dialogue. Show portraits here once
    // artwork is available, leaving the sea scene clear of placeholder tiles.
    if(!portrait||(row.kind==='historical_wu_southern_mission'&&portrait.kind==='generic_placeholder'))return '';
    const name=names({...row,person_ids:[id]}).people[0];
    return `<figure class="event-person"${speakers.has(id)?' hidden':''}>${portraits.html(id,name,{size:'duel'})}<figcaption>${escape(name)}</figcaption></figure>`;
   }).join('');
   if(STAFF.has(row.kind)){
    const staff=[...new Map(rows.filter(e=>/^clerk-[0-9]{6,12}$/.test(e.details.staff_id||'')&&civilEntry?.(e.details.portrait)).map(e=>[e.details.staff_id,e.details])).values()].slice(0,4);
    people+=staff.map(d=>{
     const asset=civilEntry(d.portrait),name=label(d.name);
     const face=portraits?.civilHtml?portraits.civilHtml(d.portrait,d.name,{className:'event-staff-face',locale:locale()}):
      `<img class="event-staff-face" src="${escape(root.GamePaths?.asset(asset.path)||asset.path)}" width="${asset.width}" height="${asset.height}" alt="${escape(text(`${name}・架空文吏共用肖像`,`${name}・架空文官の共通肖像`))}"/>`;
     return `<figure class="event-person" data-event-staff="${escape(d.staff_id)}"${speakers.has(d.staff_id)?' hidden':''}>${face}<figcaption>${escape(name)}</figcaption></figure>`;
    }).join('');
   }
   let estimate='';
   const plan=CHAPTER_TEXT[row.kind]?.works;
   if(plan){
    const {crew,months,gold,grain,materials:m}=plan;
    const lines=[
     [text('工役','動員'),crew.toLocaleString()+' '+text('人','人')],
     [text('工期','工期'),months+' '+text('個月','か月')],
     [text('全額採辦','全量調達'),gold.toLocaleString()+' '+text('金','金')],
     [text('工糧','糧食'),grain.toLocaleString()],
    ];
    estimate=`<section class="works-estimate" data-estimate="${row.kind}">
     <h3>${text('工程簿 · 滿員估算','工事台帳・定員時の試算')}</h3>
     <dl>${lines.map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>
     <p>${text('木材','木材')} ${m.timber}　${text('鐵','鉄')} ${m.iron}　${text('工具','工具')} ${m.tools} ${text('批','組')}</p>
    </section>`;
   }
   const backdropId=sceneForEvent(row);
   const [titleTc,titleJa]=row.kind==='regional_disaster'?HAZARDS[row.details.hazard]:row.kind==='disaster_chronicle'?CHRONICLE[row.details.episode].title:KINDS[row.kind];
   const [backdropTc,backdropJa]=SCENE_ALT[backdropId]||[titleTc+'場景',titleJa+'の場面'];
   const path=sceneAsset(backdropId);
   const backdrop=`<img class="event-scene" width="2172" height="724" data-event-scene="${escape(backdropId)}" src="${escape(root.GamePaths?.asset(path)||path)}" alt="${escape(text(backdropTc,backdropJa))}" decoding="async" draggable="false">`;
   if(estimate||row.kind==='work_completed')return {backdrop,people:'',archive:'',caption:'',estimate};
   const originalUI=options.originalUI||root.GameOriginalUI,sceneId={equipment_bought:'armory',grain_traded:'market',transport_departed:'sortie'}[row.kind];
   const scene=sceneId&&typeof originalUI?.scene==='function'?originalUI.scene(sceneId,{locale:locale(),className:'event-original-scene'}):'';
   const captions={equipment_bought:['武具店 · 武具購置','武具店・武具の購入'],grain_traded:['市場 · 米糧交易','市場・兵糧の取引'],transport_departed:['運輸隊出發','輸送隊の出発'],officer_treated:['醫館 · 武將療傷','医館・武将の治療'],officer_studied:['學問所 · 學問進修','学問所・武将の学習'],city_developed:['城政 · 都市開發','都市の命令・都市開発'],civil_unrest:['城政 · 統治不穩示意','都市の命令・統治不安定のイメージ'],battle_supply_exhausted:['軍需 · 戰場缺糧示意','軍需・戦場の兵糧不足のイメージ']};
   const caption=Object.hasOwn(captions,row.kind)?`<p class="event-art-caption">${escape(text(...captions[row.kind]))}</p>`:'';
   // Use the same panorama in playback and history. Keep each original
   // capture and its provenance as an optional comparison underneath it.
   const archive=scene?`<details class="event-archive" data-event-art="scene-${sceneId}" data-event-art-use="${row.kind==='transport_departed'?'remake-adaptation':'original-context'}">
    <summary>${text('原版插圖','原版の挿絵')}</summary><div class="event-art-original original-ui-frame"><div class="event-original-stage">${scene}</div></div>
   </details>`:'';
   return {backdrop,people,archive,caption};
  }
  function eventTitle(row){
   if(row.kind==='work_completed')return text(...WORK_SCENES[row.details.project].title)+text(' · 竣工','・完成');
   if(row.kind==='regional_disaster')return text(...HAZARDS[row.details.hazard]);
   if(row.kind==='disaster_chronicle')return text(...CHRONICLE[row.details.episode].title);
   if(row.kind==='earthquake'&&row.details.aftershock)return text('餘震速報','余震速報');
   if(row.kind==='transport_returned'&&row.details.reason==='empty_closed')return text('空運隊結案','空の輸送隊の任務終了');
   if(row.kind==='march_retreat'&&['node_wait_rescue','node_wait_no_exit'].includes(row.details.reason))return text('部隊滯留','部隊の足止め');
   if(CHAPTER_TEXT[row.kind]?.alternative&&row.details.branch==='diverge')return text('改寫 · ','分岐 · ')+text(...CHAPTER_TEXT[row.kind].alternative);
   return row.kind==='tactic'&&row.details.qimen_phase==='daily'?text('奇門日界效果','奇門の日界効果'):text(...KINDS[row.kind]);
  }
  function eventDate(row){return `${row.year}年${row.month}月${{1:'上旬',11:'中旬',21:'下旬'}[row.day]}`;}
  function languagePicker(){
   return `<label class="language-picker">${text('語言','言語')}<select data-language-picker aria-label="${text('切換語言','言語切替')}"><option value="zh-Hant" ${locale()==='zh-Hant'?'selected':''}>繁體中文</option><option value="ja" ${locale()==='ja'?'selected':''}>日本語</option></select></label>`;
  }
  function show(selector){
   if(!modal.open)modal.showModal();
   modal.querySelector(selector)?.focus({preventScroll:true});
  }
  // The viewer only changes presentation. The current batch, history
  // selection, scroll position and focus all survive inspecting the image.
  function closePanorama(){
   const panel=modal.querySelector('[data-scene-mode]');
   if(!panel)return false;
   delete panel.dataset.sceneMode;
   const area=panel.querySelector('.event-panorama');
   area.removeAttribute('tabindex');
   area.scrollTo(0,0);
   panel.querySelector('[data-scene-open]').focus({preventScroll:true});
   return true;
  }
  function bindPanorama(){
   const panel=modal.querySelector('[data-event-kind]');
   if(!panel)return;
   const area=panel.querySelector('.event-panorama'),image=area.querySelector('img');
   const open=panel.querySelector('[data-scene-open]'),size=panel.querySelector('[data-scene-size]'),back=panel.querySelector('[data-scene-return]');
   function fit(actual){
    panel.dataset.sceneMode=actual?'actual':'fit';
    size.setAttribute('aria-pressed',String(actual));
    size.textContent=actual?text('符合視窗','画面に合わせる'):text('原始尺寸','原寸表示');
    area.tabIndex=actual?0:-1;
    area.scrollTo((area.scrollWidth-area.clientWidth)/2,(area.scrollHeight-area.clientHeight)/2);
   }
   open.onclick=()=>{fit(false);back.focus({preventScroll:true});};
   back.onclick=closePanorama;
   size.onclick=()=>fit(panel.dataset.sceneMode!=='actual');
   image.onclick=()=>{
    if(!panel.dataset.sceneMode)open.click();
    else if(panel.dataset.sceneMode==='fit')size.click();
   };
   // Touch panning and keyboard scrolling are native; add mouse dragging.
   let drag;
   area.onpointerdown=e=>{
    if(panel.dataset.sceneMode!=='actual'||e.pointerType!=='mouse'||e.button!==0)return;
    drag=[e.clientX+area.scrollLeft,e.clientY+area.scrollTop];
    area.setPointerCapture(e.pointerId);
   };
   area.onpointermove=e=>{if(drag)area.scrollTo(drag[0]-e.clientX,drag[1]-e.clientY);};
   area.onlostpointercapture=()=>{drag=null;};
   function unavailable(){
    closePanorama();
    open.hidden=true;
    panel.classList.add('event-no-art');
   }
   image.onerror=unavailable;
   if(image.complete&&!image.naturalWidth)unavailable();
  }
  // Only the visible, automatically presented observer event owns a timer.
  // Retain its deadline across language changes and disarm before advancing.
  const clock=options.clock||root;
  let countdown=null;
  function stopCountdown(){
   if(countdown)clock.clearTimeout(countdown.timer);
   countdown=null;
  }
  function startCountdown(rows){
   const label=modal.querySelector('[data-event-countdown]');
   const deadline=countdown?.rows===rows?countdown.deadline:clock.performance.now()+10000;
   stopCountdown();
   const entry=countdown={rows,deadline};
   function tick(){
    if(countdown!==entry)return;
    if(!modal.open||active!==rows||historyMode||disposed){stopCountdown();return;}
    const remaining=deadline-clock.performance.now();
    if(remaining<=0){advance();return;}
    const seconds=Math.ceil(remaining/1000);
    label.textContent=queue.length?text(seconds+' 秒後下一則',seconds+'秒後に次へ'):
     text(seconds+' 秒後自動關閉',seconds+'秒後に閉じる');
    entry.timer=clock.setTimeout(tick,remaining-(seconds-1)*1000);
    entry.timer?.unref?.();
   }
   tick();
  }
  function render(rows=active){
   if(!rows||!modal||disposed)return;
   const row=rows[0],birth=row.kind==='child_birth';
   const infants=birth?rows.reduce((n,e)=>n+e.details.children.length,0):0;
   const count=infants>1?` · ${infants}人`:rows.length>1?text(` · 共${rows.length}項`,` · ${rows.length}件`):'';
   const cities=row.kind==='city_harvest'?'':[...new Set(rows.flatMap(e=>names(e,false).cities))].join(text('、','・'));
   const dialogue=options.dialogue||root.GameDialogue,progress=view?.catalog?.three_visits;
   const visit=options.onVisit&&!historyMode&&row.kind==='historical_three_visits'&&progress?.can_visit&&progress.next_visit===1
    ? `<button class="primary" data-event-visit autofocus>${text('前往隆中拜訪','隆中へ訪ねる')}</button>` : '';
   const settlement=options.onSettlement&&!historyMode&&row.kind==='luzon_landing'&&view?.catalog?.southern_mission?.stage==='offer'
    ? `<button class="primary" data-event-settlement>${text('查看呂宋築城計畫','ルソンの築城計画を確認')}</button>`:'';
   const timed=!historyMode&&view?.game?.player==='observer';
   const kicker=historyMode?text('事件回顧','出来事の記録'):`${text('戰役事件','戦役の出来事')} · ${shown}/${total}`;
   const voyage=row.kind==='historical_wu_southern_mission'||Object.hasOwn(embassy,row.kind)
    ?`<button type="button" data-embassy-map>${text('使團航線','使節の航路')}</button>`:'';
   const actions=historyMode?`<button type="button" class="primary" data-event-history-back>${text('返回事件列表','一覧へ戻る')}</button>`:
    `${visit}${settlement}${queue.length?`<button data-event-skip>${text('略過本批','この一括表示を終了')}</button>`:''}<button data-event-next${visit||settlement?'':' class="primary" autofocus'}>${queue.length?text('下一則','次へ'):text('返回戰役','戦役に戻る')}</button>`;
   // Keep non-speaking participants visible, without duplicating dialogue portraits.
   const speakers=new Set();
   function exchange(e){
    if(!dialogue?.html||!dialogue?.event)return '';
    const lines=dialogue.event(e,view,locale(),i18n);
    for(const line of lines)if(line.personId)speakers.add(line.personId);
    return dialogue.html(lines,{language:locale(),portraits});
   }
   const content=birth?'<ol class="event-births">'+rows.map(e=>`<li>${escape(description(e))}</li>`).join('')+'</ol>'+exchange(row):
    rows.map(e=>`${relocationEffects(e)}${exchange(e)}<p class="event-facts">${escape(description(e))}</p>${harvestEffects(e)}${historicalIntroduction(e)}${e.kind==='battle_result'?options.battleExperience?.(e.details.experience,{details:true})||'':''}`).join('');
   const {backdrop,people,archive,caption,estimate=''}=illustration(rows,speakers);
   const title=escape(eventTitle(row))+escape(count);
   modal.innerHTML=`<div data-event-root data-event-kind="${row.kind}" data-l10n-native="${locale()}">
    <header class="event-heading">
     <p class="event-kicker">${escape(kicker)}${timed?'<span role="timer" data-event-countdown></span>':''}</p><h2 id="event-title">${title}</h2>
     <p class="event-date">${eventDate(row)}${cities?`<span class="event-location"> · ${escape(cities)}</span>`:''}</p>
    </header>
    <div class="event-art event-art-scene">
     <div class="event-panorama" id="event-panorama">${backdrop}</div>
     <div class="event-overlay" role="region" aria-labelledby="event-title" tabindex="0">
      ${people?`<div class="event-people">${people}</div>`:''}
      <div class="event-copy"><div id="event-description" class="event-description">${content}</div>${caption}${archive}</div>
     </div>
     ${estimate}
    </div>
    <footer class="event-footer">
     <div class="event-display">
      <button type="button" data-scene-open aria-controls="event-panorama"><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2" d="M2 8V2H8M12 2H18V8M18 12V18H12M8 18H2V12"/></svg>${text('看全圖','全体表示')}</button>
      ${languagePicker()}
     </div>
     <div class="dialog-actions event-actions">${voyage}${actions}</div>
    </footer>
    <div class="event-view-tools">
     <button type="button" data-scene-size aria-controls="event-panorama" aria-pressed="false">${text('原始尺寸','原寸表示')}</button>
     <button type="button" data-scene-return>${text('返回事件','出来事に戻る')}</button>
    </div>
   </div>`;
   modal.scrollTop=0;
   bindPanorama();
   const chart=voyage&&modal.querySelector('[data-embassy-map]');
   if(chart)chart.onclick=()=>root.GameMapHistory.openEmbassy(text,view?.game?.extension?.southern_mission,embassy[row.kind]?.site);
   if(historyMode){
    const back=modal.querySelector('[data-event-history-back]');
    if(back)back.onclick=backToHistory;
    show('[data-event-history-back]');return;
   }
   modal.querySelector('[data-event-next]').onclick=advance;
   if(settlement)modal.querySelector('[data-event-settlement]').onclick=()=>{
    if(isBusy())return;
    active=null;closeModal();options.onSettlement();
   };
   if(visit){
    const button=modal.querySelector('[data-event-visit]'),group=active;
    button.onclick=async()=>{
     if(active!==group||isBusy()||button.disabled)return;
     button.disabled=true;
     if(await options.onVisit(1)){if(active===group)advance();}
     else if(active===group)render();
    };
   }
   const skip=modal.querySelector('[data-event-skip]');if(skip)skip.onclick=clear;
   show(visit?'[data-event-visit]':settlement?'[data-event-settlement]':'[data-event-next]');
   if(timed)startCountdown(rows);
  }
  function harvestEffects(row){
   if(row.kind!=='city_harvest')return '';
   const {cities}=names(row,false);
   const receipts=cities.map((city,index)=>`<tr><th scope="row">${escape(city)}</th><td>+${row.details.bonuses[index]}</td></tr>`).join('');
   return `<div class="event-harvest-cities" tabindex="0" role="region" aria-label="${text('豐收都市','豊作の都市')}"><table>
    <thead><tr><th scope="col">${text('都市','都市')}</th><th scope="col">${text('增加的糧','増加した糧')}</th></tr></thead><tbody>${receipts}</tbody>
    </table></div>`;
  }
  function renderHistory(focus='[data-event-history-filter]'){
   const player=view?.game?.player,hasFaction=!!player&&player!=='observer';
   const filters=Object.entries(HISTORY_FILTERS).filter(([id])=>id!=='own'||hasFaction);
   const rows=historyRows(view).filter(row=>{
    if(historyFilter==='own')return row.factions.includes(player);
    if(historyFilter==='historical')return HISTORICAL.has(row.kind);
    if(historyFilter==='battle')return BATTLE_HISTORY.has(row.kind);
    return true;
   });
   const entries=rows.map(row=>{
    const {cities,factions}=names(row,false);
    const locations=row.kind==='city_harvest'?text(`${cities.length} 座都市`,`${cities.length} 都市`):cities.join(' → ');
    const context=row.kind==='child_birth'?description(row):[locations,factions.join(text('、','・'))].filter(Boolean).join(' · ');
    return `<li><button type="button" data-event-history-entry="${row.id}"><span class="event-history-entry-title">${escape(eventTitle(row))}</span><span class="event-history-entry-context">${eventDate(row)}${context?` · ${escape(context)}`:''}</span></button></li>`;
   }).join('');
   modal.innerHTML=`<div data-event-root data-event-history-list data-l10n-native="${locale()}"><div class="event-heading"><h2 id="event-title">${text('事件回顧','出来事の記録')}</h2>${languagePicker()}</div><div class="event-history-tools"><label class="event-history-filter">${text('篩選','絞り込み')}<select data-event-history-filter>${filters.map(([id,caption])=>`<option value="${id}"${id===historyFilter?' selected':''}>${text(...caption)}</option>`).join('')}</select></label><button type="button" data-event-history-close>${text('返回戰役','戦役に戻る')}</button></div>${entries?`<ul class="event-history-entries">${entries}</ul>`:`<p class="event-history-empty" role="status">${text('沒有符合條件的事件。','該当する出来事はありません。')}</p>`}</div>`;
   const close=modal.querySelector('[data-event-history-close]'),filter=modal.querySelector('[data-event-history-filter]');
   if(close)close.onclick=closeModal;
   if(filter)filter.onchange=({target})=>{
    if(!filters.some(([id])=>id===target.value))return;
    historyFilter=target.value;historyScroll=0;renderHistory();
   };
   for(const row of rows){
    const button=modal.querySelector(`[data-event-history-entry="${row.id}"]`);
    if(button)button.onclick=()=>{
     historyScroll=modal.scrollTop;historyRow=row;
     if(portraits?.load&&!portraitAttempted){portraitAttempted=true;portraits.load();}
     render([row]);modal.scrollTop=0;
    };
   }
   show(focus);modal.scrollTop=historyScroll;
  }
  function backToHistory(){
   const focus=`[data-event-history-entry="${historyRow.id}"]`;
   historyRow=null;renderHistory(focus);
  }
  function blocked(){return !modal||disposed||isBusy()||isPreview()||parent?.open;}
  function pump(){
   scheduled=false;if(active||historyMode||!queue.length||blocked())return false;
   if(portraits?.load&&!portraitAttempted){portraitAttempted=true;Promise.resolve(portraits.load()).then(requestPump,requestPump);return false;}
   active=queue.shift();shown++;render();return true;
  }
  function requestPump(){if(disposed||scheduled)return;scheduled=true;schedule(pump);}
  function closeModal(){stopCountdown();if(modal?.open)modal.close();}
  function advance(){stopCountdown();if(queue.length){active=queue.shift();shown++;render();}else{active=null;closeModal();}}
  function clear(){queue=[];active=null;historyMode=false;historyRow=null;closeModal();}
  function observe(next,{baseline=false,newGame=false}={}){
   const nextKey=campaignKey(next),rows=eventRows(next),latest=rows.at(-1)?.id||0;view=next;refreshHistoryLabel();
   if(baseline||!nextKey||key!==nextKey||latest<cursor||newGame){clear();key=nextKey;cursor=newGame?0:latest;shown=0;total=0;}
   if(!nextKey||baseline)return;
   const fresh=rows.filter(row=>row.id>cursor);cursor=Math.max(cursor,latest);
   const visible=fresh.filter(row=>automatic(row,next.game.player,!!(options.dialogue||root.GameDialogue)));
   if(visible.length){
    if(!active&&shown===total){shown=0;total=0;}
    // Several commands can complete while a parent menu is still open.
    const previousSize=active?.length;
    const batches=groupRows(clone(visible),active?[active,...queue]:queue);
    queue=active?batches.slice(1):batches;
    total=shown+queue.length;
    if(active&&active.length!==previousSize)render();
   }
   // The city dialog may stay open through hiring and immediate dismissal.
   // Keep the historical receipt but don't announce a stale hire on close.
   if(queue.some(batch=>batch[0]?.kind==='staff_hired')){
    const released=new Set(Object.values(next.catalog?.civil_staff?.people||{}).filter(p=>p.discharge).map(p=>p.id));
    if(released.size){
     const before=queue.length;
     queue=queue.map(batch=>batch[0]?.kind==='staff_hired'?batch.filter(e=>!released.has(e.details.staff_id)):batch).filter(batch=>batch.length);
     total-=before-queue.length;
    }
   }
   requestPump();
  }
  function history(){
   if(blocked()||modal?.open)return false;
   view=getView()||view;if(!historyRows(view).length)return false;
   historyMode=true;historyFilter='all';historyRow=null;historyScroll=0;renderHistory();return true;
  }
  function onCancel(event){
   if(closePanorama()){event.preventDefault();return;}
   if(historyMode){if(historyRow){event.preventDefault();backToHistory();}return;}
   stopCountdown();queue=[];active=null;
  }
  // Native close events are dispatched later. A previous close must not erase
  // a fresh history/new-game queue created before that event reaches us.
  function onClose(){
   if(modal?.open)return;
   stopCountdown();
   if(historyMode){historyMode=false;historyRow=null;doc?.querySelector?.('#event-history')?.focus?.();}
   else if(active){active=null;queue=[];}
   requestPump();
  }
  function onLanguage(){
   refreshHistoryLabel();if(!modal?.open)return;
   if(historyMode&&!historyRow){historyScroll=modal.scrollTop;renderHistory('[data-language-picker]');}
   else if(historyRow){render([historyRow]);modal.querySelector('[data-language-picker]')?.focus({preventScroll:true});}
   else if(active)render();
  }
  modal?.addEventListener?.('cancel',onCancel);modal?.addEventListener?.('close',onClose);
  parent?.addEventListener?.('close',requestPump);doc?.addEventListener?.('game-language-change',onLanguage);
  refreshHistoryLabel();
  return Object.freeze({observe,pump:requestPump,history,clear,description,
   snapshot:()=>({key,cursor,pending:queue.map(group=>group.map(row=>row.id)),active:active?.map(row=>row.id)||null,historyMode,shown,total}),
   dispose(){clear();disposed=true;modal?.removeEventListener?.('cancel',onCancel);modal?.removeEventListener?.('close',onClose);parent?.removeEventListener?.('close',requestPump);doc?.removeEventListener?.('game-language-change',onLanguage);}
  });
 }
 const proposals=Object.freeze(Object.fromEntries(Object.entries(CHAPTER_TEXT).filter(([,entry])=>entry.works)));
 const choices=Object.freeze(Object.fromEntries(Object.entries(CHAPTER_TEXT).filter(([,entry])=>entry.alternative)));
 if(typeof module==='object'&&module.exports)module.exports={create,validEvent,eventRows,historyRows,campaignKey,groupRows,KINDS,sceneForEvent,sceneAsset,choices,proposals,WORK_SCENES};
 else root.GameEvents={create,choices,proposals,sceneForEvent,sceneAsset,story:kind=>CHAPTER_TEXT[kind],chronicles:CHRONICLE,shockCauses:SHOCK_CAUSES,damageLabels:DAMAGE_LABELS};
})(typeof window==='object'?window:globalThis);
