# 史實工程簿

在史實劇本選擇自城，打開「軍議 → 工程」。先看本城的庫存、需補購的材料和可用人力，再決定是否動工。以 234 年 2 月蜀軍為例，選成都（蜀郡）即可補辦都江堰歲修。預設無材料時需 **149 金、540 糧、1 枚命令書**，滿員 1,200 人做 9 旬。若本城有 3 批可用木材，實付降至 98 金。

[劇本選單](verification/works2/touch-chapters.png) · [工程提案](verification/works2/desktop-historical_works_dujiang.png) · [竣工彈窗](verification/works2/touch-work_completed.png) · [四十幅插畫](verification/works2/gallery.md) · [驗收](verification/works2/README.md)

## 如何讀工程簿

- 40 案各有一幅插畫，於工程簿和竣工時使用。28 案有定月史事，提案時也能看全圖。12 案標註「推演」，只列在工程簿，不另發史事公告。玩家收到本勢力竣工消息，觀戰席看到各方竣工。
- 24 個史實劇本按月開放工程。到期的史事只公告一次，附史料與滿員預算。閱覽、重播、切換語言或讀檔均不收費。6 個假想劇本不啟用。
- 玩家可延後施工。較晚開局可將舊案作為一次補修，不追扣歷年費用。史事中的人名說明歷史背景，動工權與效益屬於當前控制城市的一方。
- 一城同時限一案，不同城市可並行。每案一局只可完成一次。失去城池後，已付物資與施工進度留在城中。無主時停工，有主後繼續。
- 原有 14 項運河沿用[原來的起訖、用工與分期結算](../source/remake/canals.py)。破崗瀆、廣漕渠、白溝、平虜渠、泉州渠、討虜渠與賈侯渠等均不重收費。成國渠與臨晉陂合為灌溉一案，沒有另闢漕運航道。

## 工程預算

下表的年月是遊戲開放時間。史書只記年份、季節或任期時，月份按遊戲排程選取。城名指負責供應的遊戲據點，城名會隨劇本年代變化。點工程名可查所據篇卷。**人數、材料批次、工期及收益均採遊戲估算，史料能明確支持的數字另列於下。** 全購金已含工費。木、鐵、工具以批計，工糧另計。

| 開放 | 工程及出處 | 供應城 | 滿員 | 月數 | 木 / 鐵 / 工具 | 工費 | 全購金 | 工糧 | 竣工效益 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 196.11 | [許下屯田陂塘](https://zh.wikisource.org/wiki/三國志/卷01) · [圖](../game/assets/event-scenes/works-xuxia.webp) | 潁川 | 1800 | 5 | 3 / 1 / 3 | 90 | 198 | 1350 | 整備 +32 |
| 202.10 | [劉馥修芍陂](https://zh.wikisource.org/wiki/三國志/卷15) · [圖](../game/assets/event-scenes/works-shaopi.webp) | 九江 | 3200 | 7 | 5 / 2 / 4 | 224 | 399 | 3360 | 整備 +55 |
| 210.12 | [鄴城銅雀臺](https://zh.wikisource.org/wiki/三國志/卷01) · [圖](../game/assets/event-scenes/works-tongque.webp) | 魏郡 | 5000 | 18 | 12 / 5 / 5 | 900 | 1269 | 13500 | 統治 +8 |
| 212.04 | [建業石頭城](https://zh.wikisource.org/wiki/三國志/卷47) · [圖](../game/assets/event-scenes/works-shitou.webp) | 丹陽 | 4000 | 10 | 8 / 5 / 5 | 400 | 701 | 6000 | 守軍士氣 +6、城門 +2 |
| 212.10 | [濡須口築塢](https://zh.wikisource.org/wiki/三國志/卷54) · [圖](../game/assets/event-scenes/works-ruxu.webp) | 廬江 | 2500 | 4 | 7 / 3 / 3 | 100 | 318 | 1500 | 守軍士氣 +5、城門 +2 |
| 213.03 | [鄴城金虎臺](https://zh.wikisource.org/wiki/水經注/10) · [圖](../game/assets/event-scenes/works-jinhu.webp) | 魏郡 | 3500 | 10 | 9 / 3 / 4 | 350 | 614 | 5250 | 統治 +5 |
| 214.06 | [鄴城冰井臺](https://zh.wikisource.org/wiki/水經注/10) · [圖](../game/assets/event-scenes/works-bingjing.webp) | 魏郡 | 4000 | 12 | 9 / 4 / 6 | 480 | 789 | 7200 | 統治 +5、官倉 +5% |
| 221.12 | [洛陽凌雲臺](https://zh.wikisource.org/wiki/三國志/卷02) · [圖](../game/assets/event-scenes/works-lingyun.webp) | 河南 | 4500 | 14 | 11 / 4 / 5 | 630 | 961 | 9450 | 統治 +7 |
| 225.08 | 永昌諸葛堰（推演） · [圖](../game/assets/event-scenes/works-zhuge.webp) | 永昌 | 1100 | 5 | 4 / 1 / 3 | 55 | 180 | 825 | 整備 +26、耕地單產 +5%、旱災風險 −15% |
| 226.05 | [李嚴築江州大城](https://zh.wikisource.org/wiki/華陽國志_(四庫全書本)/全覽) · [圖](../game/assets/event-scenes/works-jiangzhou.webp) | 巴郡 | 5600 | 16 | 14 / 7 / 8 | 896 | 1377 | 13440 | 守軍士氣 +7、城門 +2 |
| 226.06 | [永安白帝城江防](https://zh.wikisource.org/wiki/三國志/卷40)（推演） · [圖](../game/assets/event-scenes/works-baidi.webp) | 巴東 | 2300 | 5 | 6 / 4 / 4 | 115 | 349 | 1725 | 守軍士氣 +5、城門 +2 |
| 226.09 | [江州至永安清障](https://zh.wikisource.org/wiki/華陽國志_(四庫全書本)/全覽)（推演） · [圖](../game/assets/event-scenes/works-jiangroute.webp) | 巴郡 | 1700 | 4 | 3 / 3 / 4 | 68 | 230 | 1020 | 江運 +15 百分點 |
| 227.02 | 重修成都九里堤（推演） · [圖](../game/assets/event-scenes/works-jiuli.webp) | 蜀郡 | 2400 | 6 | 6 / 2 / 5 | 144 | 348 | 2160 | 整備 +20、水災風險 −20% |
| 227.04 | 增築漢中山河堰（推演） · [圖](../game/assets/event-scenes/works-shanhe.webp) | 漢中 | 2600 | 8 | 6 / 3 / 5 | 208 | 433 | 3120 | 整備 +46、耕地單產 +6%、水災風險 −5%、旱災風險 −15% |
| 227.06 | [整修金牛道](https://zh.wikisource.org/wiki/華陽國志/卷二)（推演） · [圖](../game/assets/event-scenes/works-jinniu.webp) | 梓潼 | 3200 | 8 | 11 / 4 / 5 | 256 | 587 | 3840 | 山路運力 +10 百分點 |
| 227.09 | [劍門關設防](https://zh.wikisource.org/wiki/三國志/卷44)（推演） · [圖](../game/assets/event-scenes/works-jianmen.webp) | 葭萌 | 2900 | 8 | 10 / 5 / 5 | 232 | 567 | 3480 | 守軍士氣 +8、城門 +2 |
| 227.11 | [都江堰置官護堰](https://zh.wikisource.org/wiki/水經注/33) · [圖](../game/assets/event-scenes/works-dujiang.webp) | 蜀郡 | 1200 | 3 | 4 / 1 / 2 | 36 | 149 | 540 | 整備 +24、耕地單產 +8%、水災風險 −25%、旱災風險 −30% |
| 228.02 | [祁山堡增防](https://zh.wikisource.org/wiki/三國志/卷35) · [圖](../game/assets/event-scenes/works-qishan.webp) | 天水 | 1900 | 4 | 5 / 3 / 3 | 76 | 260 | 1140 | 守軍士氣 +4、城門 +2 |
| 228.03 | [街亭守隘與護泉](https://zh.wikisource.org/wiki/三國志/卷17) · [圖](../game/assets/event-scenes/works-jieting.webp) | 天水 | 1400 | 3 | 4 / 2 / 3 | 42 | 188 | 630 | 守軍士氣 +3、城門 +2 |
| 228.05 | [赤岸府庫整備](https://zh.wikisource.org/wiki/三國志/卷36) · [圖](../game/assets/event-scenes/works-chian.webp) | 漢中 | 1500 | 5 | 8 / 3 / 3 | 75 | 310 | 1125 | 統治 +3、官倉 +3% |
| 228.07 | [隴右諸城與烽候](https://zh.wikisource.org/wiki/三國志/卷17)（推演） · [圖](../game/assets/event-scenes/works-longyou.webp) | 隴西 | 3300 | 8 | 9 / 5 / 6 | 264 | 594 | 3960 | 守軍士氣 +7、城門 +2 |
| 228.10 | [郝昭備守陳倉](https://zh.wikisource.org/wiki/三國志/卷09) · [圖](../game/assets/event-scenes/works-chencang.webp) | 扶風 | 2800 | 3 | 8 / 5 / 4 | 84 | 373 | 1260 | 守軍士氣 +7、城門 +2 |
| 229.05 | [整修陳倉故道](https://zh.wikisource.org/wiki/三國志/卷35)（推演） · [圖](../game/assets/event-scenes/works-chencangroad.webp) | 武都 | 2400 | 6 | 9 / 4 / 5 | 144 | 441 | 2160 | 山路運力 +10 百分點 |
| 233.02 | [成國渠與臨晉陂](https://zh.wikisource.org/wiki/晉書/卷001) · [圖](../game/assets/event-scenes/works-chengguo.webp) | 扶風 | 4000 | 12 | 7 / 4 / 6 | 480 | 755 | 7200 | 整備 +70、耕地單產 +10%、旱災風險 −20% |
| 233.05 | [滿寵築合肥新城](https://zh.wikisource.org/wiki/三國志/卷26) · [圖](../game/assets/event-scenes/works-hefei.webp) | 合肥 | 3600 | 8 | 8 / 5 / 5 | 288 | 589 | 4320 | 守軍士氣 +8、城門 +2 |
| 233.11 | [褒斜棧道與斜谷邸閣](https://zh.wikisource.org/wiki/三國志/卷33) · [圖](../game/assets/event-scenes/works-baoxie.webp) | 漢中 | 2600 | 4 | 9 / 4 / 3 | 104 | 377 | 1560 | 山路運力 +10 百分點 |
| 233.11 | [子午道備修](https://zh.wikisource.org/wiki/三國志/卷33)（推演） · [圖](../game/assets/event-scenes/works-ziwu.webp) | 漢中 | 2200 | 7 | 10 / 4 / 4 | 154 | 456 | 2310 | 山路運力 +10 百分點 |
| 233.11 | [儻駱道備修](https://zh.wikisource.org/wiki/三國志/卷33)（推演） · [圖](../game/assets/event-scenes/works-tangluo.webp) | 漢中 | 2000 | 6 | 8 / 3 / 4 | 120 | 367 | 1800 | 山路運力 +5 百分點 |
| 234.08 | [斜谷閣道搶修](https://zh.wikisource.org/wiki/三國志/卷40) · [圖](../game/assets/event-scenes/works-repair.webp) | 漢中 | 1800 | 1 | 5 / 1 / 3 | 18 | 160 | 270 | 山路運力 +5 百分點 |
| 235.04 | [曹叡大治洛陽宮](https://zh.wikisource.org/wiki/三國志/卷03) · [圖](../game/assets/event-scenes/works-luoyang.webp) | 河南 | 9000 | 24 | 24 / 10 / 10 | 2160 | 2898 | 32400 | 統治 +12 |
| 241.10 | [鄧艾淮南屯田陂堨](https://zh.wikisource.org/wiki/三國志/卷28) · [圖](../game/assets/event-scenes/works-huainan.webp) | 九江 | 6000 | 15 | 8 / 5 / 8 | 900 | 1237 | 13500 | 整備 +75 |
| 245.04 | [句容赤山塘蓄水](https://www.nju.edu.cn/info/1056/446991.htm) · [圖](../game/assets/event-scenes/works-chishan.webp) | 丹陽 | 3100 | 9 | 7 / 3 / 6 | 279 | 533 | 4185 | 整備 +42、耕地單產 +6%、水災風險 −10%、旱災風險 −15%、破崗瀆運力 +5 百分點 |
| 247.03 | [孫權改建太初宮](https://zh.wikisource.org/wiki/三國志/卷47) · [圖](../game/assets/event-scenes/works-taichu.webp) | 丹陽 | 4400 | 12 | 18 / 5 / 6 | 528 | 1011 | 7920 | 統治 +8，可抵舊材 170 金 |
| 258.10 | [漢城、樂城深備](https://zh.wikisource.org/wiki/三國志/卷44) · [圖](../game/assets/event-scenes/works-hanle.webp) | 漢中 | 4300 | 10 | 11 / 6 / 7 | 430 | 827 | 6450 | 守軍士氣 +7、城門 +2 |
| 263.04 | [陽安關口設防](https://zh.wikisource.org/wiki/三國志/卷44) · [圖](../game/assets/event-scenes/works-yangan.webp) | 漢中 | 1700 | 3 | 5 / 3 / 3 | 51 | 235 | 765 | 守軍士氣 +4、城門 +2 |
| 263.04 | [陰平橋頭設防](https://zh.wikisource.org/wiki/三國志/卷44)（推演） · [圖](../game/assets/event-scenes/works-yinping.webp) | 陰平 | 1300 | 2 | 5 / 2 / 2 | 26 | 177 | 390 | 守軍士氣 +5、城門 +2 |
| 267.06 | [孫皓營昭明宮](https://zh.wikisource.org/wiki/三國志/卷48) · [圖](../game/assets/event-scenes/works-zhaoming.webp) | 丹陽 | 12000 | 6 | 32 / 12 / 12 | 720 | 1660 | 10800 | 統治 +10 |
| 270.06 | [陸抗鎮樂鄉](https://zh.wikisource.org/wiki/三國志/卷58) · [圖](../game/assets/event-scenes/works-lexiang.webp) | 南郡 | 2400 | 6 | 6 / 3 / 3 | 144 | 345 | 2160 | 守軍士氣 +5、城門 +2 |
| 272.12 | [西陵修治城圍](https://zh.wikisource.org/wiki/三國志/卷58) · [圖](../game/assets/event-scenes/works-xiling.webp) | 西陵 | 3000 | 5 | 6 / 4 / 4 | 150 | 384 | 2250 | 守軍士氣 +6、城門 +2 |
| 304.04 | [曲阿後湖（練湖）](https://www.jsxc.gov.cn/whwy/whcc/202510/t20251015_87126.shtml) · [圖](../game/assets/event-scenes/works-lianhu.webp) | 丹陽 | 2700 | 8 | 6 / 3 / 5 | 216 | 441 | 3240 | 整備 +38、耕地單產 +5%、水災風險 −5%、旱災風險 −15%、破崗瀆運力 +5 百分點 |

## 史料怎樣影響設計

**水利與屯田。** [《三國志·武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記許下募民屯田，田間陂塘按配套工程推演，已有的屯田政令照舊。[《劉馥傳》](https://zh.wikisource.org/wiki/三國志/卷15)將芍陂等工程列在劉馥鎮合肥期間，取任內一季開工，歸壽春附近的九江管轄。[《晉書·宣帝紀》](https://zh.wikisource.org/wiki/晉書/卷001)載青龍元年開成國渠、築臨晉陂，灌溉數千頃，兩項合計一個大型工期。[《鄧艾傳》](https://zh.wikisource.org/wiki/三國志/卷28)的五萬人兼負屯田與守備，工程只估田間陂堨所需的 6,000 人，不把全軍列為築堤工役。

**都江堰與北伐。** [《水經注·江水》](https://zh.wikisource.org/wiki/水經注/33)載北征之際置堰官，徵丁 1,200 人。工程以這個人數估算一季歲修，每局辦理一次。漢中則依[《三國志·後主傳》](https://zh.wikisource.org/wiki/三國志/卷33)所記建興十一年冬儲米、修斜谷邸閣及次年用流馬轉運，將必要的棧道修補一併估工。子午、儻駱是同時開放的兩項玩家備選，未另寫成同年施工的史事。工程不贈送木牛流馬，原有器具照常生產和交易。

**設防。** [《滿寵傳》](https://zh.wikisource.org/wiki/三國志/卷26)記在合肥城西三十里依險築城。遊戲在合肥結算新城效果。建業石頭城歸丹陽，濡須塢歸廬江，分別依[《吳主傳》](https://zh.wikisource.org/wiki/三國志/卷47)與[《呂蒙傳》](https://zh.wikisource.org/wiki/三國志/卷54)的江防記載。樂鄉採陸抗移鎮後整備的推演，西陵則採平定步闡後修城，見[《陸遜傳》附陸抗傳](https://zh.wikisource.org/wiki/三國志/卷58)。依[本作城名沿革](city-history-rules.md)，西陵在夷陵的城址，與宜都分開。

**宮臺。** [《武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記建安十五年冬作銅爵臺。[《水經注·濁漳水》](https://zh.wikisource.org/wiki/水經注/10)可核對鄴城三臺方位與窖藏。南臺採當時的金虎臺名，後稱金鳳臺。三臺分案，冰井臺兼具儲備效益。洛陽凌雲臺依[《文帝紀》](https://zh.wikisource.org/wiki/三國志/卷02)列在黃初二年。另據[《明帝紀》](https://zh.wikisource.org/wiki/三國志/卷03)，青龍三年大修洛陽宮，工程涉及多座殿觀且妨農，故設定為用工最多、工期最長的一案。

**關隴與蜀道。** [《曹真傳》](https://zh.wikisource.org/wiki/三國志/卷09)與[《張郃傳》](https://zh.wikisource.org/wiki/三國志/卷17)分別說明陳倉守備與街亭水源的軍事意義。關隴各案分城出資，祁山、街亭在天水先後施工。依[《魏延傳》](https://zh.wikisource.org/wiki/三國志/卷40)將焚道後搶修列成短案，與斜谷倉儲分開。[《姜維傳》](https://zh.wikisource.org/wiki/三國志/卷44)所載陽安、陰平為請兵分守，玩家可選擇落實。九里堤、永昌諸葛堰從地方傳說取材。全表所列城防均指遊戲的備修方案，無從確定工程量者按用途估工。

**江南蓄水。** [赤山塘](https://www.nju.edu.cn/info/1056/446991.htm)列於孫吳，施工月份隨破崗瀆工期推定。[曲阿後湖](https://www.jsxc.gov.cn/whwy/whcc/202510/t20251015_87126.shtml)依西晉永興年間始鑿的記載，自 304 年開放。兩案均歸建業方向的丹陽據點出資。蓄水增益只計破崗瀆，與同起訖的大江航道分開。

**兩宮分帳。** [《吳主傳》](https://zh.wikisource.org/wiki/三國志/卷47)記赤烏十年二月遷南宮，三月改作太初宮，次年三月告成。開工時同領武昌、蘄春、廬江、丹陽且全段江路可通行，可折抵木材十批，先扣舊材，再用庫存與補購。折抵模擬材瓦拆運，沒有額外船隊或可賣出的存貨。遇封鎖、冰封或沿途拒絕通行則使用新材。[《三嗣主傳》](https://zh.wikisource.org/wiki/三國志/卷48)所記顯明宮採昭明宮為名。六月動工、十二月遷入，估工六個月。兩案均依開始日期和實際出工量推進。

## 資源與結算

1. 每月三旬，每旬十日。用工量以人旬計，等於滿員人數乘月數再乘三。工費按既有運河的每百人月 1 金進位，含土石及雜支。工糧比照開礦每 20 人旬 1 糧進位。木構棧道的木材占比較高，大型宮臺同時需要更多木材、鐵與工具。遊戲金、糧和批次沒有對應到漢末錢、斛的固定匯率。
2. 開工時重查庫存，工坊第 4 階段起先耗本城實物。缺額按[工坊基價](../source/remake/industry.py)在本地採辦，每批木材 17 金、鐵 21 金、工具 12 金。未開工坊時按全購計。開工一次付清，工糧專用，不挪用已承諾的運糧。另保留基礎金糧、俸給與適用的財政底線。若不足，拒絕整單，命令書也保留。
3. 每旬先扣同期運河用工，工程徵調以本城人口一成為總額。基礎模式另扣民屯及水利工役。第 8 階段先滿足水軍、運輸、屯田、工坊、礦場等既有職業，再動員剩餘人力。施工者暫離農作，人口總數不減。例如成都只有 500 人能出工，10,800 人旬需 22 旬，最後一旬只用 300 人。
4. 玩家和觀戰共用軍議換旬結算。每城每旬計一次實到人數，完工後釋放工役、登記實際收益及發出一則報告。水利提升整備，受本城土地上限約束。宮臺提升統治度，上限 100。啟用官倉時，冰井臺增加鄴城名義倉容，仍須扣除災損。城防工程作用於後續戰鬥的守軍初始士氣及攻城戰城門耐久。
5. 褒斜道服務漢中與扶風，子午道服務漢中與京兆，儻駱道補強兩處轉運。啟用實載時，自竣工次旬起提高對應雙向山路路段的載重比例，上限 100%，全程仍取最窄路段。舊運單以發車旬核對。漢中向相應目的地出擊，初始士氣增加運力增幅的一半，捨去小數。未變更地圖、河道與道路線形。
6. 第 7 階段起，非玩家勢力可用現有每月產業行動評估開放未滿 24 個月的工程。必須能滿員、金與糧各不逾現有存量四分之一，並保留薪俸、財政及生產預備。AI 不自動開辦十二項推演工程。
7. 耕地單產按實際耕作面積增產，也計入滿開發產量。牧地單產不受影響。舊版未拆分耕牧時按糧食收入計算。水利不增加土地面積。水旱效應是對原本會成災的判定再減免一次，剩餘災情仍按原強度結算。例如果原風險為 20%，都江堰防洪減少四分之一，結果為 15%。同城同類減免相加，上限 60%。水災與旱災分開，未開啟災害時不額外造災。
8. 同城多項設防可累加守軍士氣，城門耐久只加一次。赤岸府庫在漢中增加官倉容量。江州至永安分江州至涪陵、涪陵至巴東兩段，計入該段的縴道接駁。天候、通行限制、獨立陸路與其他瓶頸仍然有效。

## 測試及復算

本輪以 [works2 驗收記錄](verification/works2/README.md) 為準，含輸入、腳本、插畫原稿、實機截圖與已知限制。初版的十八案預算及開局記錄仍可[在此查閱](verification/historical-works/receipt.json)。
