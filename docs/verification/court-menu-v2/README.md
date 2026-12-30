# 劇本選擇與日文選單複驗

對照為 `codex/chibi-zhou-yu` 的 `c8cb815c55dbfa7dbaa62d0d2bd119789ec5e98a`，核對時遠端 main 為 `5d157e46ffd27769c218a6608f5e563e40a1cbaa`。三張設計稿與人物、圖示原稿的本機雜湊見 [前次紀錄](../court-menu/art-sources.sha256)。本次沿用遊戲素材，六個假想劇本以相關歷史圖作縮圖，標示 IF，未插入史實輪播。

## 範圍與判準

- 重現日文 2048 × 991、197 年 7 月皇帝呂布、曹操、地圖 400%。檢查陳留、4 城、72,000 兵及 250,000 糧、曹字旗與勢力色。各劇本都有圖，切換勢力可用搜尋或鍵盤，圖與按鈕在視窗內。
- 領域預覽沿用開局歸屬，沒有讀取進行中的戰役歸屬。主要城名保留焦點、本據及巨城，放大至 1.9 倍後也顯示所選勢力的城名，該視窗下數量低於地區數的一半。檢查領域無重複 ID、全部城名數與地區數相同，切換區域圖時隱藏領域。戰役中的城名等級規則不變。
- 封面選單、劇本、地圖、搜尋、戰役命令及彈窗的日文計算字族一致。優先採用 Hiragino Mincho ProN，依裝置回退至游明朝、Noto Serif 等字型。保留標題字標。僅驗證 CSS 字族，未保證不同平台的字形一致。
- 1280 × 800 及 390 × 844 進入戰役，四組原有頁籤與兩項捷徑排成三欄兩列，各按鈕至少 44 × 44 CSS 像素。日文赤壁案例實際開啟並取消外交、支援。另以 1280 × 720 檢查徵兵鍵底端不越過結束本旬欄頂端。無新結算、存檔欄位或新行動。
- 預覽使用既有領域幾何與名稱排版。地圖測試涵蓋同場景重用、日期及地形變化、切換開局與回到戰役，並檢查戰役狀態與亂數未變。未做效能比較。

## 重新執行

在倉庫根目錄使用既有套件。本次使用 Python 3.13.16、Node v24.22.3、Playwright 1.64.1，Chromium 單工。前次驗收資料保持原樣，本次檔案以本目錄的 `SHA256SUMS` 核對。

```sh
set -e
export PYTHONPATH=source:tests
shasum -a 256 -c docs/verification/court-menu-v2/SHA256SUMS
for t in loading_cover preview_factions capacity_ui original_ui portraits civil_portraits map_realms map_render_cache; do node tests/test_remake_$t.cjs; done
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries.test_local_script_and_stylesheet_versions_hash_the_published_contents
node --check game/app.js
node --check game/map-realms.js
python3 -B game/build_web.py --output build/web
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list -g 'dialogs, language, limits'
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/court-menu-v2/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/court-menu/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list --project=desktop-chromium -g 'succession updates|map mouse/touch pan|city road beds|city size labels|pixel loading cover|observer speed changes|city intelligence shows'
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list -g 'map mouse/touch pan|city size labels' --project=touch-chromium
```

Playwright 畫面在 `build/court-v2/browser`、`build/court/browser` 及 `build/browser-results`。後者由每次標準回歸覆寫。測試用本機靜態站，未連接正式帳戶。

## 本次結果

[逐項結果](results.txt)保留各輪測試摘錄。第一次桌面整合 6 過 1 敗，徵兵鍵底端為 707.64，超出底欄頂端 645。改用矮屏橫排圖示後，原來的邊界斷言通過。桌面及觸控的對話／存檔測試、既有選單測試和新增日文重現均通過。

收斂城名後再測，桌面 5 過 2 敗。190 年劉焉的漢中城名未顯示，另有舊測試要求劇本地圖佔滿底欄，與三欄畫面相差 99 像素。局部放大時已恢復所選勢力城名。新版測試檢查三欄、設定列和按鈕列互不重疊，檢驗實際 SVG 橫縱比例，戰報定位檢查移到進入戰役後。

最後一次建置重測八組 Node、五項 Python、桌面和觸控的兩個失敗案例及日文重現，全數通過。其餘九項瀏覽器案例沿用前一輪通過紀錄，未在最後一次城名調整後重跑。未執行全量 CI 或原生 Safari。建置記錄中的 commit 為測試當下的父提交，工作區內容以檔案雜湊為準。
