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

瀏覽器以 217 年 7 月魏開局檢查人物對答，以 190 年董卓遷都檢查長篇史料、看全圖、返回及回顧。112 張場景需全部可解碼。此次僅新增斷路、復通兩幅 2172 × 724 場景，其他插圖換版暫停。主圖依視窗等比例填滿，手機直向可能裁去左右，點圖可查看全幅。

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
