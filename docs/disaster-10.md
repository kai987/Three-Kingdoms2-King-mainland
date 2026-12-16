# Disaster 1.0　地震、道路與事件畫面

開發基準為 Map 1.1 的 `da74ced25bed4fa5ae97153f4ddc2084915f0f6c`。大圖事件適用於所有戰役。地震是單獨的實驗，開局明確選擇 `disaster_rules_version=1` 才加入。省略或選 0 時不新增狀態、不抽地震、不改舊檔。此版驗證規則和操作，尚未評估多年戰役的經濟平衡。

## 震級與各地受損程度

同一場地震只有一個震級。城池和陸路各按距離估算自己的烈度。烈度採用[中國地震烈度表](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=6FD8F9071FAC980D5B2A636A9EA79DE9)的分級，日文介面也沿用本模型的級別。

[《三國志》卷四](https://zh.wikisource.org/wiki/三國志/卷04)在正始二、三、六年記載南安郡地震，提供隴右地區的歷史背景。史書無法確定這些地震的儀器震級或各城復發週期。下表取三次現代調查為樣本，將同一門檻以上各帶面積相加，按 `r = √(面積 / π)` 取等面積半徑，計算保留 0.1 公里。這是遊戲近似，未重建斷層形狀、震源深度和局部土層。

| 參照樣本 | Ⅵ 以上 km² | Ⅶ 以上 km² | Ⅷ 以上 km² | Ⅸ 以上 km² | Ⅵ 外界半徑 km |
| --- | ---: | ---: | ---: | ---: | ---: |
| [山東平原 M5.5](https://www.ahdzj.gov.cn/content/detail/64d977a385c339e85700353b.html) | 224 | 22 | — | — | 8.4 |
| [甘肅積石山 M6.2](https://www.gsdzj.gov.cn/info/1024/20233.htm) | 8364 | 1845 | 331 | — | 51.6 |
| [四川瀘定 M6.8](https://www.mem.gov.cn/xw/yjglbgzdt/202209/t20220911_422190.shtml) | 19089 | 4393 | 785 | 280 | 78.0 |

- `source/remake/road_disasters.py` 依地理分 19 區、158 城。每區每年一次判定，機率為千分之 4 至 12，從 36 旬中選一旬，限當時有可用陸路的區域。種子、年份及區號經獨立的 SHA-256 決定結果，不消耗戰役亂數。晚開局不追溯。這些數值是本作設定，只描述足以影響交通的事件。
- `source/remake/seismic.py` 參考 [Gutenberg–Richter 頻度關係](https://www.usgs.gov/publications/entropic-explanation-gutenberg-richter-scaling)，取 b 約 1，以 M5.5 為起點，M6.2 以上約 20%，M6.8 以上約 5%。離散為 80%、15%、5% 三檔。震央取在該區可用陸路的一點，周邊受損可跨區、跨勢力。抽到的事件必定涉及道路，不能由此推算全境地震次數。
- 用城池經緯度及局部等距近似求點到路段的最近距離。中間節點缺少測量座標，按畫面各段首尾距離比例分割城際直線，重疊線段取包含它的最短路線。共用路段只算一次，畫面交叉不產生路口。烈度 Ⅵ 僅報告，Ⅶ 封一旬，Ⅷ 平地兩旬、山路三旬，Ⅸ 三旬。修復時間是本作設定。城池只報估計烈度，不扣人口、糧、金或城防。

### 斷路地震發生得多頻繁

以 190 年 1 月劇本的城池沿革與路網逐月核對，220 至 280 年共 732 個月，每月都有 18 區能選到陸路，只有海島區沒有候選段。隴右、秦巴各為每年 12‰，關中 10‰，中原與豫西 6‰，江淮與江東 4‰。以各區年機率 `p` 視為獨立抽樣，整年全圖期望值 `Σp = 0.118` 場，至少一場的機率 `1 − ∏(1 − p) ≈ 11.17%`。61 個完整年份的期望值約 7.2 場。同一震源中斷多段道路仍只計一場。這是按規則推算的交通事件頻率，沒有用史書條目數反推地震率。指定種子後結果固定，遊戲沒有按史實年份強制觸發，也沒有餘震序列。

<details>
<summary>復算各月有陸路的區域及年機率</summary>

在專案根目錄執行。每月的三旬共用同一組候選路線。若後續版本出現不同分組，年機率須依各月分布重新計算。

```sh
env PYTHONPATH=source python3 -B - <<'PY'
from math import prod
from pathlib import Path
from collections import Counter
from remake import road_disasters as rd, route_network
from remake.campaign import Catalog

cat = Catalog(Path('game/data/campaigns/190-01.json'))
sections = rd.road_index().sections
counts = Counter()
for year in range(220, 281):
    for month in range(1, 13):
        cities = cat.active_city_ids(year, month)
        routes = route_network.effective(cat.data['travel_routes'], cities, year, month)
        zones = {rd.ZONES[c] for r in routes if r['mode'] == 'land' and
                 r['from'] in cities and r['to'] in cities and sections[r['id']]
                 for c in (r['from'], r['to'])}
        counts[tuple(sorted(zones))] += 1
for ids, months in counts.items():
    p = [rd.REGIONS[i][0] / 1000 for i in ids]
    print(months, ids, sum(p), 1 - prod(1 - x for x in p))
PY
```

</details>

### 史料能確定的範圍

- 225 年，[《三國志·吳主傳》](https://zh.wikisource.org/wiki/三國志/卷47)記當年連震，[《晉書·五行志》](https://zh.wikisource.org/wiki/晉書/卷029)指向江東。[《三國志·三嗣主傳》](https://zh.wikisource.org/wiki/三國志/卷48)記永安三年（260 年）才分會稽南部置建安郡。可用江東連震作背景，未能據此鎖定福建震央或震級。
- [《晉書·五行志》](https://zh.wikisource.org/wiki/晉書/卷029)記 234 年魏京都震動屋瓦，237 年魏京都與江東分別地震，263 年蜀地也有地震記載。241 年的記錄指向南安郡，《晉書》記十一月，[《三國志·三少帝紀》](https://zh.wikisource.org/wiki/三國志/卷04)記十二月。兩書的同年異月記載不足以證明有兩次獨立事件。
- [胡秀等，2025，〈考古地震學揭示河洛地區漢代破壞性地震〉](https://www.dzdz.ac.cn/CN/10.3969/j.issn.0253-4967.2025.04.20240126)把多處液化遺跡最可能的成因指向東漢 119 年的地震，估計最小震級為 Mₛ 6.8。這項研究不能用來指定三國年間的洛陽強震。

### 震後次生災害構想（1.0 原始設計）

後續進度見 [1.2 當旬損失](disaster-12.md)、[1.3 賑災重建](disaster-13.md)、[1.4 餘震](disaster-14.md)及 [1.5 跨旬災情與人員損失](disaster-15.md)。下表保留初版的設計依據。

先讓震源與道路分離，保留「有震感但交通正常」的結果，再用各地烈度和當地條件決定影響。現行水旱由 `facilities.month_rollover` 按月獨立結算，沒有地震觸發的洪水、火災或疫病。

| 時間 | 建議判定條件 | 避免重複結算 |
| --- | --- | --- |
| 震發當旬 | 山區陡坡受強震時可滑坡、落石。城內建物受損且有火源時才判定起火，乾燥與風勢影響蔓延。[USGS](https://www.usgs.gov/publications/earthquake-induced-chains-geologic-hazards-patterns-mechanisms-and-impacts)及 [WHO](https://www.who.int/health-topics/earthquakes)列有震後風險。 | 同一路段合併封閉原因，逐段復通。受災城池按實損記錄。 |
| 震後遇雨或河道受阻 | 坡面鬆散堆積物遇強降雨可形成泥石流。滑坡堵江後，上游可能先受淹，潰決才威脅下游。參考[唐家山堰塞湖](https://www.usgs.gov/publications/landslide-dammed-lake-tangjiashan-sichuan-province-china-triggered-wenchuan-earthquake)。 | 與當地原有水災共用受淹範圍及損失上限，同批農田與庫糧不重扣。 |
| 後續數旬 | 若居民流離、安置擁擠、飲水衛生受損且救濟困難，才提高疫病風險。恢復供水或妥善安置可降低風險。[WHO](https://www.who.int/news-room/questions-and-answers/item/emergencies-myths-and-realities-in-disaster-situations)說明災後並非必然發生疫情。 | 同一批居民的遷出、安置和傷亡各自記帳，避免把遷出計作死亡。 |

## 回合與路網

1. 開局及每次上一旬十日行動結束後才結算。玩家與觀戰共用入口，以 `settled_turn` 防重。先合併新舊封路，再判定復通。每個震源播一次中斷，地圖每段一個紅叉，重疊原因全部消失後才報該段復通。紅叉可查看期限和本方可查的繞行用時。
2. 展開當時可用的分段道路後排除受損路段。反向和共用同一段的路線一併處理，獨立的平行河道及未受損段照用。Python、Rust、瀏覽器 WASM 和補給採相同過濾。已進入的路段可走完，到站後不進入封閉的下一段。等待期間仍耗口糧，恢復後沿原行程繼續。
3. 固定道路索引按圖資建立一次。封路集合變更使行程試算和瀏覽器快取失效。查看地圖、切換語言、預覽、回顧事件都不推進時鐘。載入時以種子重算仍可能生效的三旬及保留事件的起始旬，拒絕不一致的封路、日期或受災值。調整模型或道路分段時需處理舊版種子與存檔相容性。

## 其他災害的設計邊界

這一版保留現有水旱、冬季與農業規則。以下為後續設計依據，尚未把新事件或區域概率寫進這些系統。

| 類型 | 史料與約束 | 後續可驗證規則 |
| --- | --- | --- |
| 旱災 | [《吳主傳》](https://zh.wikisource.org/wiki/三國志/卷47)亦提及吳地連年災旱。[中國天氣網](https://www.weather.com.cn/drought/ghzs/04/380354.shtml)區分氣象與農業乾旱 | 分區累積水分虧缺，依作物季節及水利調整減產，南方也保留風險。 |
| 洪水 | [《關羽傳》](https://zh.wikisource.org/wiki/三國志/卷36)建安二十四年漢水漫溢。[USGS](https://www.usgs.gov/faqs/how-can-a-1000-year-rainfall-not-result-a-1000-year-flood)說明流域降雨、土壤含水與徑流關係 | 依流域、前期濕度與低地暴露決定影響，同一河段上下游可先後受災。 |
| 蝗災 | [《武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記濮陽戰事受蝗災及缺糧影響。[歷史序列研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC2042183/)顯示乾旱和洪水之後均可能有風險 | 考慮河灘與季節，保留無蝗災的乾旱年。與旱災共用當季可損收成上限。 |
| 沿海風災 | [《吳主傳》](https://zh.wikisource.org/wiki/三國志/卷47)記大風與江海湧溢。[風暴潮成因](https://www.weather.gov/phi/stormSurge)包含向岸風與海岸條件 | 限低窪海岸和河口，分開判定強風與淹水。史載大風不直接標成某級颱風。 |
| 寒害、山崩與軍疫 | 寒害沿用 V2.3 的區域與季節。[積石山調查](https://www.gsdzj.gov.cn/info/1024/20233.htm)可對照震後山區次生災害。[《周瑜傳》](https://zh.wikisource.org/wiki/三國志/卷54)記赤壁交戰時曹軍已有疾病 | 寒害不重扣冬季既有損失。山崩和地震共用同一段復通判定。軍疫僅作有史料依據的事件候選，保留病因不確定性。 |

## 重現與驗收

以 190 年 1 月劉焉為主例。比較同一戰役啟用與關閉實驗、傳統與精簡存讀、Python 與行軍核心、桌面與觸控介面。驗收要求同一旬只發生一次、路線天數相等、存讀後狀態相同、拒絕操作不扣資源、看圖返回不改閱讀位置。測試不需 ROM 或連線帳號。

| 種子 | 預期結果 |
| --- | --- |
| `44675` | 開局一次 M6.8，涉及兩段。漢中至梓潼純陸路依序 49、39、39、24 日。第 2、4 旬各一次復通。 |
| `212740` | 漢中至葭萌的共用段受阻三旬，另一段可用。可行繞路 37 日，比直達多 22 日。二月上旬復通。 |
| `14880` | 漢中至西城陸路中斷，平行水路仍可通行。 |
| `17833`、`563792` | 行程途中遇到下一段封路，分別等待 5、25 日。轉移和運輸到達各只結算一次。 |

瀏覽器以 217 年 7 月魏開局檢查人物對答，以 190 年董卓遷都檢查長篇史料、看全圖、返回及回顧。所有 112 張事件背景都需解碼為 2172 × 724（3∶1）。主圖依視窗等比例填滿，手機直向可能裁去左右，點圖可查看全幅。

插圖基準為 `e3feab3c1eaf9339b55b8a4439aa138a4bc91458`。只更新 `game/assets/event-scenes/` 內的事件主圖，沿用既有檔名與事件對應。武將肖像、可展開的「原版插圖」與考證資料另行保留。

- 20 張較高的原圖置中，使用 AI 向左右延展，盡量保留上下緣。擴圖時人物、題字等細節可能重繪。
- 以這 20 張的光線、材質與人物比例為參照，按事件內容用 AI 重繪 87 張。斷路與復通沿用同一座橋和視角。對照中日文事件名稱和場景說明，檢查主體、動作、時序與文字覆蓋範圍。人物容貌與建築屬美術詮釋。
- 保留北征烏桓、征高句麗、東吳南行、抵達呂宋及呂宋築城 5 張原有的寫實寬圖。其餘 107 張由 2172 × 724 PNG 以 `cwebp -q 90 -m 6 -sharp_yuv -metadata none` 轉為 WebP。舊版可由基準提交查閱，網頁不另留副本。

兩個入口的場景清單需相同，檔名與內容不可重複。檢查檔頭後，再以瀏覽器對建置清單中的實際檔案逐張解碼。此版 112 張 WebP 共 57,804,734 位元組。按路徑排序後，SHA-256 清單的 SHA-256 為 `05fbf729e191b812c277d8b507dd8c3cff78324158a01dea49aba7ac22fa41d6`。

```sh
git ls-files 'game/assets/event-scenes/*.webp' | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256
```

```sh
python3 -B game/build_march_core.py --check
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_road_disasters test_remake_march_preview test_remake_route_transit test_remake_supply_route_batch test_remake_march_supply test_remake_transport_emergency test_remake_view_transport test_remake_events test_remake_road_history test_remake_march_core test_remake_web_build.EventSceneStaticBoundaries
node tests/test_remake_events.cjs
node tests/test_remake_dialogue.cjs
node tests/test_remake_economy_supply_events.cjs
node tests/test_remake_march_worker.cjs
node tests/test_remake_march_supply.cjs
npm ci --prefix tools/web-runtime --ignore-scripts
npm ci --prefix tools/browser-tests --ignore-scripts
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'map mouse/touch|published event backdrops|dialogue exchanges and dated family|facility visits, trade|manual treasure transport|Dong Zhuo relocation opens' --reporter=list
```

使用 Rust 1.93.0、Pyodide 314.0.7 與專案鎖定的 Chromium。建置會在 `build/web/runtime/build.json` 寫入實際提交與各檔雜湊。以下輸入可用 `shasum -a 256` 核對。

```text
5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610  game/data/campaigns/190-01.json
1a553b38df834823a08a2febe752dc3e0523d7c22fec8d15056336a191108199  game/config/route-geometry.json
4e8464efe50a2443a9ce4fe6c5c4fbfa653f19c33a7d2d1bd14cbd64913561f9  source/remake/seismic.py
58d54ec088818e81fcb3e645092f2e5de86f3093fe671a02879d264fdd476eb7  source/remake/road_disasters.py
aae085aeef7a7779adc471364f8d293191a0617e479b6171cf002723eb318763  tests/test_remake_road_disasters.py
2184639cd9aa0a2dd94cd314e28eddee50b09af50e86c4243e99d26971c8bb88  game/wasm/march_core.wasm
```
