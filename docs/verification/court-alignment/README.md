# 三個選單的實機校稿

對照為 `codex/chibi-zhou-yu` 的 `5740752dd27097a662e096c174a518f244b683b1`，查核時遠端 main 為 `5d157e46ffd27769c218a6608f5e563e40a1cbaa`。本次採用使用者確認的三張 1672 × 941 素材還原稿。原始構想圖見 [美術紀錄](../court-menu/art-sources.sha256)，本機輸入指紋見 [sources.sha256](sources.sha256)。未加入設計稿、ROM 或使用者存檔。

## 選單行為

- 一般入口按年代輪播。網址加上 `#red-fleet` 可停在周瑜赤壁封面。開始遊戲沿用該畫的劇本和勢力，208 年 10 月、孫權。切換曹操才會使用設計稿的選人像和城池近景，按人物 ID 匹配。圖檔失敗保留舊圖。
- 初次切換一般劇本時，在尚未縮放的廣域底圖上取中原和長江中游的視窗。主要城名模式在 300% 起補入所選勢力的城名。保留手動選擇、全圖、城名切換、全域戰役和已進行的戰役。戰役地圖仍顯示真實路線、城池與歸屬。
- 城池保留戰報、民政提案與所有原有命令。寬螢幕可用 CSS 定位時，將同一份資源與命令書移入頂欄。其他裝置保留在側欄。本次不加結算、不改存檔、不新增城池或武將查詢。

## 驗收與重測

以 Chromium 單工作程序測試。1672 × 941 的開始按鈕相對設計稿左上角 (78,304) 偏差分別小於 8 和 10 px，寬度相對 402 偏差小於 12 px。劇本標題距中心小於 15 px，君主像高度大於 340 px，兩行命令區高度大於 240 px。七種桌面尺寸的水平溢位不超過 1 px，徵募鍵與換旬欄間距不得為負。量測條件及原始數值見測試與 results.txt，未設定全畫面相似度。

使用專案的瀏覽器測試相依套件，從倉庫根目錄執行以下命令。對照版使用同一份 alignment.spec.mjs 與設定檔，設 READ_BASE=1 記錄量測，不適用的新封面連結案例跳過。所有遊戲用圖已納入本地及靜態版本，重測不需本機設計稿。

```sh
export PYTHONPATH=source:tests
python3 -B game/build_web.py --output build/web
cli=tools/browser-tests/node_modules/@playwright/test/cli.js
for suite in court-alignment ui-2.0 court-menu-v2 court-menu; do
  node "$cli" test --config docs/verification/$suite/playwright.config.mjs --workers=1
done
node "$cli" test --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list -g 'dialogs, language, limits|city size labels and the report|facility visits, trade'
for suite in loading_cover preview_factions capacity_ui original_ui portraits civil_portraits map_realms map_render_cache; do
  node tests/test_remake_$suite.cjs
done
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries.test_local_script_and_stylesheet_versions_hash_the_published_contents
```

素材包存在時可在空目錄重製三張 WebP，使用 cwebp -q 90，原尺寸不變。frame.svg 直接來自 04-vector/ruler.svg。對話框與控件共用青漆、金框和紙紋。地圖底畫與範例軍糧數字僅供校稿。

## 本次量測說明

先前的 5740752d 對照在七種桌面尺寸中有六種出現徵募鍵被換旬欄覆蓋的情況。首次校稿的劇本標題中心為 862.0625 px，超出門檻，因此當次沒有徵募鍵距離資料。去除額外左內距後，中心為 835.484375 px，七種視窗的徵募鍵距離皆為正。最小值 6.578125 px，出現在 1280 × 720。以 1672 × 941 為例，從負 60.765625 px 改為正 19.109375 px。

results.txt 的 build commit 指建置時的 HEAD，候選改動仍在工作區。靜態檔內容指紋依該次建置所列，重測請使用本次提交。既有選單、日文及圖集測試在最後一輪設施與專題按鈕配色前執行。字標失敗案例依既有設定只在桌面執行。未實測 Safari、實體觸控裝置、線上雲端帳戶或所有劇本。
