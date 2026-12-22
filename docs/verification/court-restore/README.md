# UI 3.7 分層稿與實機

基準為 e9b9c2e1ace48c99ac73e1db2ea3a6a794f437a6，設計輸入取 UI 3.7 交付目錄的圖層資料、素材與畫面 001–003。比對使用 Chromium、1672 × 941、繁中、減少動態、赤壁封面、曹操、軍務頁。只改顯示層，沿用劇本資料、指令與結算。實機保留其他劇本、存檔、壽命、觀戰、戰報、救災、備兵及地圖操作。

驗收目標在上述視窗中，開始遊戲與開始戰役按鈕寬高各距 402 × 73 與 339 × 70 不超過 10 px。城池肖像寬高比距 205/240 不超過 0.04。題字與兩個主要按鈕的設計區域平均絕對 RGB 差值應各自下降。桌面與手機不得新增水平溢出、遺失資產或頁面錯誤。按鈕、地圖與人物身分沿用 court-mirror、court-alignment、court-kai 的回歸門檻。

## 重現

在專案根目錄安裝專案鎖定的瀏覽器測試及 Web runtime 依賴，使用 Chromium、Node 24、Python 3 和 cwebp。將原 UI 3.7 交付包解壓至 build/ui44/delivery，或把替代路徑作為 export.cjs、compare.cjs 第一個參數。遊戲執行與建置不依賴交付包。

```sh
d=docs/verification/court-restore
node "$d/export.cjs"
cmp build/restore37/export/title.webp game/assets/ui20/title.webp
for asset in emblems.webp finial.webp gilt.webp standard.webp main-selected.svg portrait-knot.svg; do
  cmp "build/restore37/export/$asset" "game/assets/controls/$asset" || exit 1
done
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
server=$!
node "$d/capture.cjs" && node "$d/compare.cjs"
node "$d/layout.cjs"
kill "$server"
for suite in court-alignment court-mirror court-kai; do
  node tools/browser-tests/node_modules/@playwright/test/cli.js test --config "docs/verification/$suite/playwright.config.mjs" --workers=2
done
for suite in capacity_ui loading_cover portraits civil_portraits; do
  node "tests/test_remake_$suite.cjs"
done
shasum -a 256 -c "$d/SHA256SUMS"
```

capture.cjs 在兩個空白瀏覽器環境使用同一靜態包。對照組用 git show 換回舊版 app.js、court.css、title.webp、main-selected.svg。舊樣式沒有引用新增素材。兩組均正常跳過開場事件後點選軍務，保留圖層、城池選取及真實遊戲數據。compare.cjs 將畫面依原大小讀入 Canvas，對凍結矩形內每個像素的 R、G、B 三通道求絕對差之平均。此數字只描述局部，不能換算為整頁還原率。瀏覽器字體、抗鋸齒及場景動畫可能造成差異。build/restore37/review/index.html 可離線切換對照。

未配對的舊服務截圖含已有戰役，未計入評分。第一次靜態取樣在事件彈窗打開前嘗試操作軍務，沒有取得戰役圖，改為等候事件可見並使用略過按鈕後重新取樣。日文手機卡片首測發現「華北の覇者・袁紹」超高 18 px，調整日期字級和欄寬後重跑。螢幕寬度不足、全螢幕地圖、無 CSS 錨點定位或有其他頁腳命令時，下一旬留在原命令列。未改動回合規則、存檔格式及 AI。

補充檢查使用 tools/browser-tests/playwright.config.mjs 的 desktop-chromium 與 touch-chromium 設定，分別執行「dialogs, language, limits」及「Map 2.0 switches live topics」，另以桌面測試「succession updates live faction names」。本次前兩項用 8947 的同一個靜態包，後者使用預設測試伺服器。結果見 results.txt。SHA256SUMS 核對納入版本管理的檔案，evidence.sha256 記錄外部設計輸入與本地驗收樣本。

| 1672 × 941 取樣範圍 | 修改前 RGB 平均絕對差 | 修改後 |
| --- | ---: | ---: |
| 題字 498 × 163 | 20.304 | 7.447 |
| 開始遊戲 402 × 73 | 48.455 | 16.457 |
| 開始戰役 339 × 70 | 74.028 | 12.662 |

版面與設計稿的差異包含劇本卡片的月份與假想標記、可操作的地圖工具、原有的救災與都市情報，以及隨戰役狀態變化的城池與資源。圖中曹操的肖像仍使用無印版本，印文由實際武將資料產生。
