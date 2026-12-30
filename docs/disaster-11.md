# Disaster 1.1　地震帶、震中與各地烈度

基準為 `codex/disaster-1-0` 的 `7aba27cc5fe883272dd386891ac7b6578df7a6a4`。本版在 `codex/disaster-1-1` 開發。開局「實驗規則」可選關閉、1.1 或 [1.0](disaster-10.md)，分別對應省略欄位或 `disaster_rules_version` 為 0、2、1。預設關閉，讀檔沿用原版。未評估長期戰役的經濟平衡。

## 在地圖試玩

選 190 年 1 月劉焉，啟用 1.1，展開種子設定並輸入下表任一種子。看過地震速報後，點「路網」的 ◎ 放大當旬震中。橙色橢圓表示估計烈度達 Ⅵ 的範圍，深震可能只有震中記號。圖外震源用邊緣箭頭指示。紅叉按每段道路的復通日期各自消失，與只顯示一旬的震中分開計時。

| 開局種子 | 震源區 | 估計城池烈度 | 中斷陸路段數 |
| ---: | --- | --- | ---: |
| 179857 | 朝鮮半島西部 | 樂浪 Ⅵ | 0 |
| 19336 | 鴨綠江與半島北部 | 國內城 Ⅵ | 0 |
| 4848 | 臺灣西部 | 夷洲 Ⅶ | 0 |
| 19177 | 呂宋島北部 | 呂宋 Ⅵ | 0 |
| 5791 | 東呂宋海槽 | 呂宋 Ⅵ | 0 |
| 57748 | 雷瓊與瓊州海峽 | 朱崖 Ⅵ | 0 |
| 161504 | 紅河谷地 | 交趾 Ⅶ | 3 |
| 28106 | 越北馬江 | 九真 Ⅶ | 2 |
| 162577 | 越中北部藍江與沿海 | 日南 Ⅵ | 0 |

這些特選種子用來重現行為。自然頻度請勿由此推算。種子 161504 的第一、二、三旬分別剩 3、1、0 段封路，第二旬另有臺灣東北地震，第一場沒有重算。

## 地理依據及遊戲取捨

[震源表](../source/remake/seismic_belts.py)有 30 條手工概化的震源走廊和 1 個背景來源。折線依地理走向繪製，並未匯入實測斷層圖。震源區名、寬度、機率、震級上限和震源深度取值均為本作設定，不能用於現實危險性評估。史籍可參考 [1.0 的史料考證](disaster-10.md#史料能確定的範圍)，沒有將古代文字記錄換算成確定的儀器震級或固定發震日期。

| 地區 | 本版取捨與參考 |
| --- | --- |
| 大陸及近海 | [雲南省地震局的分布概述](https://www.yndzj.gov.cn/yndzj/_300583/cjwtjd/527540/index.html)及[南北地震帶](https://www.yndzj.gov.cn/yndzj/_300583/cjwtjd/527543/index.html)用於配置河西、隴右、汾渭、燕山渤海、郯廬、川滇、閩粵等。河洛、秦巴等按劇本地理另作簡化。朱崖有獨立的[雷瓊與瓊州海峽來源](https://www.gsdzj.gov.cn/info/1028/25953.htm)。 |
| 朝鮮半島 | [韓國國家地圖集](https://nationalatlas.ngii.go.kr/pages/page_2295.php)整理了平安道西部的歷史震例以及慶州、浦項等現代事件。分西部、東南部、鴨綠江與北部三個低頻區。北部用寬帶代表不確定性。 |
| 臺灣 | 參照[中央氣象署地震測報中心](https://scweb.cwa.gov.tw/zh-TW/Guidance/FAQdetail/54)，分西部、東部、東北部。西部採 5–18 km 淺震，東部觸發率較高，深度 6–70 km，東北部 6–28 km。只取部分深度範圍。 |
| 呂宋與巴士海峽 | 分島內北部、馬尼拉海溝與巴士海峽、東呂宋海槽。參照 [PHIVOLCS 菲律賓斷層圖](https://www.phivolcs.dost.gov.ph/philippine-fault-zone-maps/)、[1990 呂宋震例](https://www.phivolcs.dost.gov.ph/destructive-earthquake-of-the-philippines/1990-july-16-ms7-8-luzon-earthquake/)及[呂宋兩側構造研究](https://doi.org/10.1002/2016JB013082)。 |
| 越南及鄰近地區 | 參照[越南地震危險性區劃](https://vjs.ac.vn/jmst/article/view/6083)、[西北部主要斷層](https://vjs.ac.vn/jse/article/view/10269)和[中北部沿海研究](https://vjs.ac.vn/jse/article/view/7844)。萊州與奠邊、紅河、馬江、藍江與中北部沿海分開取樣，滇西與緬北亦可跨區波及。只涵蓋遊戲圖幅及可波及邊緣的鄰域。 |

## 震源與受損計算

1. 每個來源每年獨立判定一次。用 SHA-256 處理版本、種子、年份與固定來源代碼，選擇全年 36 旬中的一旬。晚開局不補發，不受勢力、建城、道路或戰役亂數影響。各來源年機率以萬分比設定，合計期望每年全圖 0.6775 場。背景來源在東經 94.6–126.4 度、北緯 17–42 度均勻取樣。
2. 沿折線依公里長度取點，橫向以兩個獨立均勻數之差乘半寬，偏向走廊中部。震中存至百分之一度，走向按正北順時針取整度。深度在各自區間均勻取整。震級從 M5.5 至來源上限（最高 M8.0），每 0.1 級一格，依截斷的 [Gutenberg–Richter 關係](https://www.usgs.gov/publications/entropic-explanation-gutenberg-richter-scaling)取 b=1。
3. 以 [1.0 的三組調查面積](disaster-10.md#震級與各地受損程度)為錨點。相鄰兩點都有該烈度時對面積 A 作對數插值。新增的 Ⅷ、Ⅸ 級分別由 M6.0、M6.6 開始線性增加到下一錨點。高於 M6.8 時，面積按 `A₆.₈ × 10^(M−6.8)` 外推，強度最高合併為 Ⅸ 及以上。這是遊戲外推，缺少更大震級的逐區校準。
4. 深度 h 以 km 計。非空烈度帶等效半徑 `r = √max(0, A/π + 12² − h²)`，零表示不達該烈度。令長短半軸為 `r × √1.7` 與 `r / √1.7`，軸向沿震源段。以局部經緯度換算公里，旋轉並縮放後求城點和實體路段的最近距離。事件的 major、minor 存半軸，以 0.1 km 為單位，速報顯示全軸長。手繪地圖用最近四個城址加權投影，名義比例為每公里 0.4 圖面單位，圖示與實際判定可能有偏差。
5. 城池從 Ⅵ 起報告，陸路 Ⅶ 封一旬、Ⅷ 平地兩旬或山路三旬、Ⅸ 以上三旬。共用路段依實體線段去重，跨勢力、跨來源皆可受震。沿用原有路線中點近似、繞路、等待與復通規則。水路、海路不封。沒有新增人口、城防、倉糧損失，亦未模擬海嘯、餘震或其他次生災害。

## 結算與讀檔

玩家和觀戰共用 `road_disasters.settle`。開局和 `_complete_turn` 推進十天後，以新旬的有效城池和路網結算，更新 closures 與 settled_turn。重入同旬無效。每個震源發一則世界事件，零受損也記錄。舊封路到期且無其他震源仍阻斷該段才發復通通知。

同旬多震共用一次事前路網掃描，無震或全部未達 Ⅵ 時跳過。城池開放名單僅在同次驗證內按年月複用。年曆只依種子、年份及程式內固定來源表，投影依劇本固定座標、畫面城址與震中。動態通行狀態不跨旬沿用。讀檔重算最近三旬及事件紀錄提及的各發震旬，每旬一次，校驗震源、城池烈度、斷路與復通。地圖從已結算日期取震源，即使同旬超過 100 則事件也可定位，檢視不重算受損。

## 驗收與復算

通過條件為指定開局的來源、城池烈度、斷路數全數符合，重複檢視及讀檔前後存檔差異為零，同旬多震僅掃描一次有效路網，玩家與觀戰的封路及復通序列相同。桌面與觸控需能操作實際靜態版。下面的發生次數是觀察值，不是平衡准入門檻。

### 成對抽樣

固定 190 年 1 月劇本，種子 1 至 4096，逐月使用當年有效城池與道路。每個種子比較兩組規則的全年 36 旬，零事件年份保留，未配對 0。兩個版本的亂數流獨立，配對單位是種子年，沒有逐震強行配對。只評估地震與當時路網的相交情況，未模擬全年 AI 或財政。

| 規則 | 無震年份 | 地震 | M7.0 以上 | 至少一城達 Ⅵ | 造成斷路 | 受阻段次 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1.0 | 3661 | 455 | 0 | 125 | 455 | 700 |
| 1.1 | 2038 | 2830 | 59 | 228 | 209 | 336 |

1.1 的 31 個來源都曾觸發。朝鮮半島三區共 74 場，臺灣三區 495 場，呂宋、馬尼拉海溝與東呂宋海槽共 374 場，越南四區共 187 場。這些是來源計數，不代表各地受損次數。同一次地震波及多段路只算一場。兩版斷路事件的抽樣差為 −54.1%，不推論為實際歷史災害率。

```sh
python3 -B tools/check_disaster_11.py > /tmp/disaster-11.jsonl 2> /tmp/disaster-11-summary.json
shasum -a 256 /tmp/disaster-11.jsonl /tmp/disaster-11-summary.json
```

原始 JSONL 每行依序為種子、1.0 列表、1.1 列表。每筆含 0 起算的旬序、事件代碼、震級乘十、受震城池、受損路段。每段記錄實體代碼、烈度與封路旬數。1.1 末欄另存震中、深度、走向及半軸。兩次輸出逐位元組一致。

| 輸入或輸出 | SHA-256 |
| --- | --- |
| game/data/campaigns/190-01.json | `5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610` |
| game/config/route-geometry.json | `1a553b38df834823a08a2febe752dc3e0523d7c22fec8d15056336a191108199` |
| source/remake/seismic_belts.py | `dee58ee5ae7021dd77bf4550f7d6098da890c0b49073a2d69ce67bbb1ad2c3fd` |
| source/remake/seismic.py | `79c628876b3036a896570f712870a9ba78ff32b7c435b995ba818601175c7b79` |
| source/remake/road_disasters.py | `96e230a1fb3c6ec559923400598bb187a4bcc5a74728517a30518369f7db9b1d` |
| tools/check_disaster_11.py | `05e4d65dd5fb4bdc7d2c4228277be5dc1adaff6f0cd2ba121c4061599dd07007` |
| disaster-11.jsonl | `8fc1b5cfa20466c954464b1d4794221b2da51d219e1d06743f8f57dcd5356069` |
| disaster-11-summary.json | `128b7b784ff149cd51ecfccedae533b6f2582ebcf728db2b4dc652ee42b4ceda` |
| game/assets/event-scenes/earthquake.webp | `90f93fdb382d92c653125fc7cdc6005fb90a7d1d2704ddf878f319c86d887bf1` |

### 操作與相容性回歸

```sh
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_road_disasters test_remake_march_preview test_remake_web_build.EventSceneStaticBoundaries
node tests/test_remake_browser_scope.cjs
node tests/test_remake_events.cjs
node tests/test_remake_dialogue.cjs
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Disaster 1.1|published event backdrops|map mouse/touch|new campaigns select the latest experiments' --reporter=list
```

- Python 31 項通過。含 9 組地理開局、同旬兩震、深震、旋轉後的道路交點、城池按月查詢次數、兩版存讀、拒絕竄改、日誌輪替和復通。初測發現紅河樣本次旬另有臺灣東北地震，修正只預期一場的測試，改為逐旬核對來源及復通。
- Node 驗證 61 個瀏覽器案例的註冊、112 種事件及雙語對白。Playwright 單一 worker，桌面 Chromium 5 項及觸控模擬 5 項通過，含越北兩段斷路、臺灣無斷路、切換日文、下載後重載、1.0 地圖回歸與 113 張 2172 × 724 事件圖解碼。首輪誤開 184 年劇本，指定 190 年後發現日文標記被重譯為繁中，修正原生語系標記後重測通過。未做實機 iOS 或全套 CI。
- 190 年 1 月劉焉、種子 44675，使用測試的 `CampaignSession` 開局。開發前後的完整存檔 checksum 相同。關閉為 `4a0ae5651c579bd84b19741f6655d74a34324d027fd0d9bca9216202c941fbdc`，1.0 為 `eb00922fae9859f3ef805429629452b5fd3c832e289a215f28e06240cdf0ff2f`。
