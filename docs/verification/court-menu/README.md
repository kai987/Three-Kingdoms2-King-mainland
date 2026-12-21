# 封面、劇本與戰役選單

對照分支 `codex/chibi-zhou-yu` 的 `748a1c6d9c79612d28b9b453dcd47c69e68869ca`。開發時 main 為 `5d157e46ffd27769c218a6608f5e563e40a1cbaa`。本次限介面呈現與導覽，沿用原本的地圖、下拉選單、命令分組、讀檔與戰役入口。沒有修改換旬、戰役狀態或存檔格式。

## 圖像與對照

`art-sources.sha256` 的前三筆依序為主選單、劇本及城池構想圖，最後兩筆為本次產生的三位君主合圖及六枚命令圖示原稿。原稿留在本機。可執行版本只包含兩張 WebP，使用 CSS 選取對應位置。曹操、劉備、孫權以人物 ID 匹配，繼任者及其餘君主沿用人物庫。強制色彩模式顯示原有命令圖示。人物與武將的資料來源不變。

桌面為繁中 1280 × 800，觸控為日文 390 × 844，皆以 Chromium 單工測試實際靜態版，關閉輪播動效以固定開場。既有封面測試另行檢查動畫。驗收要求兩種尺寸都能進入設定、開啟 40 幅歷史圖鑑並放大一幅、返回封面、切到赤壁、切換全域和劉備／曹操、進出全螢幕工具列、編兵取消及繼續原戰役。劇本頁不得超出水平視口，桌面地圖需寬於城池欄，四組命令可用，頁面例外與素材 HTTP 錯誤均需為零。沒有以這次測試估算速度或改動 CI 範圍。

## 復驗

在倉庫根目錄，使用專案既有 Python 與 Playwright 環境。測試輸出與操作截圖分別在 `build/browser-results`、`build/court/browser`。輸入與測試檔可用 `shasum -a 256 -c docs/verification/court-menu/SHA256SUMS` 核對。構想圖與原稿的本機雜湊另列，無需原稿即可建置。

```sh
export PYTHONPATH=source:tests
set -e
for t in loading_cover preview_factions capacity_ui original_ui portraits civil_portraits; do node tests/test_remake_$t.cjs; done
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries.test_local_script_and_stylesheet_versions_hash_the_published_contents
python3 -B game/build_web.py --output build/web
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/court-menu/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list --project=desktop-chromium -g 'succession updates|map mouse/touch pan|city road beds|dialogs, language, limits|pixel loading cover'
```


## 實測結果

六組 Node 測試及五項 Python 檢查通過。初次五項桌面整合中，四項通過。全螢幕開啟戰報時，劇本版面隱藏戰報的規則仍然生效。已將規則限制於非全螢幕，並將戰報開關納入兩種尺寸的回歸。赤壁縮圖亦已改用可區分的短題，放大時仍顯示完整題注。重新建置後，兩項選單實測及先前失敗的地圖整合均通過。其餘四項未在最後兩處調整後重跑。詳見 `results.txt`，建置資訊中的提交為當時的 HEAD，包含尚未提交的介面變更。未跑全量 CI，未接觸線上帳號或進度。
