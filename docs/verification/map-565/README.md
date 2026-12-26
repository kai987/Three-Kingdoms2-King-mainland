# Map 5.65 新增勢力實例與驗收

[本輪範圍與對照](plan.md) · [史料和推定](diplomacy.md) · [逐局核對](openings.tsv) · [新增勢力清單](../../new-faction.md)

## 南匈奴 south_xiongnu

|項目|實作與驗收|
|---|---|
|年代與轄地|全域戰役 30 局，202 至 231 個據點。14 個史實開局可選南匈奴，依期由羌渠、於夫羅、呼廚泉領導。以當時中立的西河或上郡代表南庭與在外部眾，沒有移動郡治，沒有把活動範圍畫成新郡。216 年七月後的 9 局按年份安排魏方人員，279 年一局及 6 個假想開局未加南庭。|
|對照|固定種子 2026，舊全域版本 10 與本版 11 共用同一份開局輸入。逐局比較座標、路線、舊守備、原有勢力歸屬及人員唯一性。14 局各由中立轉出一處。其餘 16 局無城池歸屬差異。逐局重讀緊湊存檔並比較再次輸出。|
|外交|表中 contacts 合計 695 筆，按劇本與配對計次，包含同一雙方在不同年份重複出場。核對實際在場雙方的開局值，保留既有條約及無資料時的預設關係。未以分數推論必然結盟或後續勝率。|
|歷史事件|188 年兵變、195 年護駕、216 年留魏沿用換旬史事入口，玩家與觀戰共用條件。檢查當事人、地點及已處理記錄，選擇後每事每局最多生效一次。留魏另檢查單一據點及在外部隊等限制，保留玩家分歧。五部分置的時間與兵數有不確定性。|
|建築|四級營地和兩種港口圖位於 game/assets/regional。地點隨劇本決定。沒有港址的區域保留圖檔供後續使用，不新增航線。比較 [184 年西河](camp.jpg)、[窄屏](camp-mobile.jpg) 和 [227 年](map.jpg)。|
|人物與文吏|羌渠、去卑使用兩幅新肖像。已有武將沿用原人物。地方文吏使用三男二女五個姓名及 local-xiongnu-1 至 5，固定來源與抽取結果。內地 10 張 274 方圖、其餘域外 255 張和本組 5 張 224 方圖均自帶底色。|
|日文|地圖上蜀漢、孫呉的兩個字都由 Court Brush JP 繪製。以 Chromium 字型查詢實測，旗印另有字型。見[實機記錄](browser.log)。|

## 復算

在倉庫根目錄按專案測試環境安裝 Python、Node、tools/browser-tests 的 Playwright 和 Chromium。執行 `bash tools/map-565/check.sh`。腳本驗證[輸入雜湊](inputs.sha256)，重建開局表並逐位元組比對，依序執行介面、規則及瀏覽器檢查。截圖在 build/m565，截圖壓縮結果可能因平台不同。輸入表涵蓋 30 局，未配對 0 局。完整 CI 與部署結果以該提交的 Actions 記錄為準。

四份新繪原稿為 [營地](camps.png)、[人物](portraits.png)、[文吏](clerks.png)、[史事](events.png)。在可載入 sharp 0.35.6 的環境執行 `node tools/map-565/art.cjs` 可重新輸出。營地與港口保留透明通道，武將裁為 768 方圖，文吏裁為 224 方圖。事件從 1024 × 341 的畫格放大至 2172 × 724。以 `shasum -a 256 -c docs/verification/map-565/SHA256SUMS` 核對本次變更檔案。

## 回歸補正

[首次檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51963881903)在 native-rules 缺少行軍 Worker 引入的 march-abi.js，連帶阻斷長期重播。補齊檢出後，在獨立目錄只複製該工作的 sparse-checkout 清單，取消外部 PYTHONPATH，再執行 `node tests/march_wasm_parity.cjs`。29,045 個向量一致。按重播工作的清單執行 `python3 -B tools/campaign-soak/run.py --backends python --seeds 3 --turns 1 --output build/soak.json`，三個劇本均可啟動。全長跨年對照仍由 CI 執行。

行軍接入修正後，原生規則檢查通過。另執行 `python3 tools/officer-placement/audit_campaign_stats.py` 及 `python3 tools/scenario-history/ruler_audit.py --write` 刷新存檔及日文文案的驗證摘要。兩份報告只變動 29 筆 opening_save_sha256 與 1 筆 japanese_sha256。該兩份舊版報告的統計範圍為 29 個基本及擴展劇本，另含補充劇本的全域表仍為 30 個開局。

[第一輪完整規則與瀏覽器檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51964792577)查出南庭預覽的資料型別、軍議章節和原有固定數量的測試未符合新內容。南庭的派駐表與說明改為 JSON 陣列，非序列化呼叫傳回副本。軍議與實際史事共用營地位置，無南匈奴的開局不顯示專屬章節。

- Python 和 Rust 分別以 `MARCH_CORE_BACKEND` 選擇，執行 `PYTHONPATH=source:tests python3 -B -m unittest test_remake_rim test_remake_coastal_passage test_remake_jin_opening test_remake_island_weather`，各 27 項通過。200 年核對去卑在冊，249 年核對不在冊。279 年同時保留原有 213 地核對，另核對 14 處邊地、州胡與 3 處印度據點，共 231 處。
- `test_remake_strategy.Council.test_history_preview_and_consequences` 和 `test_remake_world_campaign.SouthernCourt` 核對預覽、存檔、史實與分歧。另用 `test_remake_web_build.WebReleaseArtifact.test_python_paths_and_previews` 比對網頁打包前後 30 個開局的全部欄位。
- 實際建置網站後，Playwright 執行 `published event backdrops decode`，桌面、觸控各驗證 206 幅事件圖，含 63 幅歷史分歧圖。逐圖解碼，尺寸均為 2172 × 724。

[實機複核](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51967291947)另發現地圖圖示清單仍以舊的 20 城圖、7 港圖為驗收數量。修改為 24 城圖、9 港圖，逐一核對六個新增檔名，並保留去重、解碼、寬度、濾鏡與道路檢查。對同一份建置輸出以單一 worker 依序執行 Playwright 的 `city road beds survive hidden castles`，桌面與觸控均通過。
