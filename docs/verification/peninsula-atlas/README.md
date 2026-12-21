# 全域半島與正面人物驗收

基線為 c83711f2795570d5baac9efeb46209aa6c80275f。驗收只涉及全域戰役、人物與載入畫面。一般戰役不追加據點，歷史考證圖的兩種倭地假說維持原樣。推定的邊界、能力值、二十四秒輪播與人物服飾均為遊戲設計。

## 史料與推定

依[《三國志》卷三十](https://zh.wikisource.org/zh-hant/三國志/卷30)、[韓國國史編纂委員會三韓史料](https://contents.history.go.kr/mobile/hm/view.do?levelId=hm_003_0050)與[韓國民族文化大百科三韓條](https://encykorea.aks.ac.kr/Article/E0026922)，在狗邪韓國以外分列伯濟、月支（目支）、斯盧、東沃沮與東濊。漢江下游、天安、慶州、咸興與江陵都採候選區位，各時期政治關係有變，史料亦記沃沮受高句麗控制。可獨立操作的地方據點不代表各年均為獨立王國。遊戲中的統屬、虛構職官、音譯風格姓名及正面插畫均不作考古復原。能力取決於人物識別碼與職務，與面貌無關。

## 輸入、門檻與結果

- 逐一讀取二十九種開局，核對增加 47 城、42 個勢力、顏色、駐軍、資源與存讀。190 年與 208 年各另觀戰四旬。29/29 通過，原始輸出見 openings.jsonl。前期劇本未啟用帶方，故由樂浪連接伯濟。舊版全域存檔沿用舊路費、據點及初始能力。
- 208 年全域 189 個城心均在所屬區，每個 2 × 2 投影單元最多一個歸屬。共用界線反向閉合，人口圖按同一網格計算緯度修正面積。城市、投影和地形固定時只生成一次，易主只更新標色與標題。道路原始審查資料見 roads.jsonl 與 forks.json。依既有河湖遮罩對陸路與港口陸段取樣，31 條路線共 65 處通過河湖的橋段，各加一日。這是規則抽象，並非三國實有橋梁名錄。
- 三張新增原創場景與既有江景輪播。新人物採正面繪像，文吏依招募地抽取五對姓名和面貌，聘用後不隨遷調更換。220 位文吏、94 位全域武將、26 位烏桓與高句麗人物共 340 份相異 WebP。所有圖均經 Chromium 解碼為 224 × 224。五官、姿勢與衣飾採人工目視檢查。94 位全域武將的武力、智力、德行組合各異。
- Python 61 項、Node 七組、桌面 Chromium 兩項通過。輪播測試檢查漸變中點、循環、減少動態及經典封面切換。招募測試用固定缺員條件，檢驗候選、偽造肖像拒絕、扣款、錄用與重載。曾發現舊劇本缺少帶方、兩地姓名重複、馬圖拉河岸中心落空、舊震災測試只預期一條斷路等問題，修正後重驗。未做歷史確切疆界或人物真容認證。

## 正面肖像與相容性複驗

- 首輪分支 `b13d5124` 的[全量檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50709111789)失敗。重編路線來源校驗值及繁體用詞，舊圖 653 條過橋紀錄和 283 條通行控制紀錄未變。招募地的姓名與圖像配對獨立於舊姓名產生器。
- 逐欄核對運輸存檔回放。十二個回合中，只有葭萌案例第七、八回合的國內城候選人改為優羅。測試先驗證姓名、性別、肖像和招募地，再在副本上還原該候選人的舊欄位以比對封存雜湊。沒有重寫原始回合或隨機數預期。文吏、運輸、行軍存檔及全域四組共 41 項通過。繁體詞庫、194 邊地與宋建呂興三組共 19 項通過。不同批次有重疊，不累加。離線複查時發現道路測試的擷取範圍缺少區域道路篩選式，已校正擷取起點並加驗重複橋梁、投影切換與路線隱藏。78 個 Node 測試檔均通過。
- 二十九種開局合計 5,474 個城心均落於自身區域，沒有空面積，重取相同幾何時複用同一物件。詳見 atlas-review.cjs。
- 依原圖順序重繪 25 個第四號文吏，維持姓名、檔名與招募順序。眉眼放鬆、嘴角自然微揚，避免誇張笑容。以五官與輪廓作人工比較，雜湊只檢查檔案是否不同。圖鑑內有「重繪 25 人」及「只看五官」檢視，產物位於 `build/verify`。畫面年齡與服裝是角色美術設計，不由存檔年齡動態繪製。

## 開局稽核

[第二輪全量檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50712140482)在劇本屬性報告停下。使用原查核程式重建報告，逐一以種子 2026、相同劇本和君主進行兩次開局。對照組停用在地人名選擇，存檔須符合基線紀錄。新版須符合目前報告。兩組存檔的狀態逐欄比較，原始結果見 identities.jsonl。

29 個一般劇本中，11 個開局相同，18 個開局只有柳城文吏的姓名、肖像、招募地以及對應事件顯示改變，其中 6 個也改變性別。其餘狀態包括武將能力、兵力、資源及隨機數均相同。君主歸屬報告僅更新繁體詞庫雜湊。重算需要本機 Git 具有基線提交。

## V3.1.0.2 合併驗收

本版整合 `3e139339` 與 `da86eab2`。分支原始清單保存在 [da86eab2](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/da86eab227543913ac8b1c8e9a57de3b5a613377/docs/verification/peninsula-atlas)。本目錄校驗清單更新了說明、季風區選擇、在途人員篩選與相關測試，原始開局記錄保持不變。

- 新增五座城後，雨帶的首個地名改為東沃沮。舊版赤壁全域第 61 旬讀檔時，重算降雨與原記錄不符。現在結算與重播按存檔的城池目錄選取雨帶。舊圖使用 `monsoon-gaya`，新圖使用 `monsoon-okjeo`，同一旬每次計算每區只抽一次。災情校驗規則維持原樣。
- 用赤壁 208 年 10 月全域、種子 3127 核對兩版雨帶、邪馬臺淹水差異與區域歷史摘要。測試為 `test_remake_world_campaign.FrontierIdentities.test_monsoon_replay_uses_saved_world_catalog`。
- 從 V3.1.0.1 的種子 2026 全域觀戰重播匯出第 61 旬，讀入本版並單步推進。第 62 旬汾渭與巽他海溝兩筆地震應正常結算。以 `digest(verified_save_content(save))` 比較 V3.1.0.1 第 62 旬存檔，預期均為 `00315523d5d3d46bffca7b8c1a9ce1e2c2e608e0427ce2d2be4031d2cc69e4ff`。原始輸入的重現程式與逐旬校驗值見 [V3.1.0.1 地震驗收](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/v3.1.0.1/docs/verification/quake-latitude)。
- 全域瀏覽器案例在選取扶餘時，要求君主正面像的檔名及解碼尺寸符合 `world-buyeo-chief.webp`、224 × 224。
- 190 年全域觀戰進入第二旬，接管鮮卑後，返程援軍仍在城內名冊中。介面原先可選正在返程的武將，導致編兵由規則端拒絕。現在各名冊共用當次狀態的在途名單；指令、切換控制、讀檔及重新取得狀態時失效。以 `node tests/test_remake_officer_controls.cjs` 檢查重複查詢、更新與可選資格，瀏覽器實際核對編兵存檔及交還 AI 後的命令書。

## 重現

在根目錄使用專案的瀏覽器與 Web 依賴。修改幾何時先編譯 world chart，再編譯 land chart。橋梁在離線產製時按路徑及水域重新計算，執行期讀取常數。

```sh
export NODE_PATH="$PWD/tools/browser-tests/node_modules" PYTHONPATH=source:tests MARCH_CORE_BACKEND=python
# 修改地圖來源後以 node game/build_map_bridges.cjs --passages 更新清單
mkdir -p build
python3 -B game/build_campaigns.py --check
python3 -B tools/officer-placement/audit_campaign_stats.py --check
python3 -B tools/scenario-history/ruler_audit.py --check
python3 -B docs/verification/peninsula-atlas/check-identities.py >build/peninsula-identities.jsonl
diff -u docs/verification/peninsula-atlas/identities.jsonl build/peninsula-identities.jsonl
python3 -B game/build_world_chart.py --check
python3 -B game/build_land_chart.py --check
node docs/verification/peninsula-atlas/atlas-review.cjs
python3 -B docs/verification/world-227/check.py >build/peninsula-openings.jsonl
diff -u docs/verification/peninsula-atlas/openings.jsonl build/peninsula-openings.jsonl
python3 -B -m unittest test_remake_world_campaign test_remake_coastal_passage test_remake_civil_staff test_remake_civil_portrait_static test_remake_portrait_static
python3 -B -m unittest test_remake_locales test_remake_194_frontier_review test_remake_songjian_luxing
python3 -B -m unittest test_remake_civil_staff_campaign test_remake_transport_safety test_remake_march_save_compat test_remake_world_campaign
for file in tests/test_remake_*.cjs; do node "$file" || exit 1; done
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --project=desktop-chromium --grep 'World campaign toggles|pixel loading cover'
python3 -B docs/verification/peninsula-atlas/faces.py
node docs/verification/peninsula-atlas/check-faces.cjs
shasum -a 256 -c docs/verification/peninsula-atlas/SHA256SUMS
```
