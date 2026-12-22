# 選單 D 版與戰報閱讀

基線為開發分支 codex/chibi-zhou-yu 的 8718efbff9e41f9a107278208691903c428f696d。沿用 UI 3.7 的 603 個網頁字碼，另載入不交疊的御題體補字。保留原名印及封面題圖。戰報、指令對白摘要和規則段落用霞鶩文楷，日期、數字和選單用御題體。日文用 Yuji Syuku 的日文字形與御題體數字。四個人名異體字沿用名印對照。

戰報小窗只格式化末五筆。放大時讀取當前存檔已有的紀錄，最新在前，最多 200 筆。每次格式化只解析一次各城別名，不跨畫面快取。劇本、地名、語言與讀檔變更不會沿用過期資料。沒有新增換旬、存檔欄位、隨機抽樣或指令。空列表不查城名。

## 字型與重製

御題體補字依 TW-Kai 11510.1 調整比例與筆畫，(c)2026 Ministry of Digital Affairs，採[政府資料開放授權條款第 1 版](https://data.gov.tw/en/license)。[原始字型](https://data.gov.tw/dataset/5961)與 UI 3.7 相同。日文與閱讀用字型來自設計選型檔 [Yuji Syuku](https://github.com/Kinutafontfactory/Yuji) 與 [LXGW WenKai TC](https://github.com/lxgw/LxgwWenKaiTC)，分別以 Court Brush JP 與 Court Reading 發行子集。兩者保留版權資料，字型 name 表內嵌 SIL OFL 1.1 許可全文。原始輸入指紋見 inputs.sha256。

使用 Node 24、Python 3.13、fontTools 4.57.0、Shapely 2.1.2、Brotli 1.1.0 與專案的 Playwright Chromium。在倉庫根目錄執行下列命令。補字清單應在重建繁中詞典後產生。

```sh
mkdir -p build/court-d
shasum -a 256 -c docs/verification/court-d/inputs.sha256
node tools/court-seal/menu-chars.cjs > build/court-d/chars.txt
python3 -B tools/court-seal/menu.py build/court-d/chars.txt build/ui44/delivery/TW-Kai.ttf build/ui31/fonts/YujiSyuku-Regular.ttf build/ui31/fonts/LXGWWenKaiTC-Medium.ttf
python3 -B docs/verification/court-d/check.py
python3 -B game/build_web.py
PYTHONPATH=source:tests python3 -B -m unittest test_remake_locales test_remake_message_locales test_remake_web_build
for test in journal battle_controls battle_view portraits dialogue command_books delegation_ui i18n_runtime preview_factions; do
 node "tests/test_remake_${test}.cjs" || exit 1
done
for spec in court-d court-kai court-alignment court-menu-v2; do
 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/$spec/playwright.config.mjs --workers=2 || exit 1
done
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g "dialogue exchanges and dated family loyalty"
shasum -a 256 -c docs/verification/court-d/SHA256SUMS
```

## 驗收範圍

字庫須涵蓋掃描到的文字，保留 D 樣稿「根、士」輪廓。實際渲染檢查涵蓋赤壁孫權七項數值、丁原上級開局、設施、更多、戰報及語言切換。太守與姓名框上下緣須一致，更多文字中心誤差至多 1 CSS 像素。200 筆測試資料只在隔離測試頁內替換，檢查捲動、順序、HTML 轉義及關閉還原。七組桌面尺寸要求水平溢出不超過 1 像素，命令不被底欄遮擋。手機為 390 × 844 Chromium 觸控模擬，未驗證原生 Safari、使用者自訂名稱及未來新增資料。
