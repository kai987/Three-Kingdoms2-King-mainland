# UI 2.0 主選單、劇本與城池

對照分支 `codex/chibi-zhou-yu` 的 `97a015c3f1557987564c0cd19d153920cfcd9e93`，開發時 main 為 `5d157e46ffd27769c218a6608f5e563e40a1cbaa`。三張構想圖的指紋見 [前版原稿](../court-menu/art-sources.sha256) 前三行。此次只更新外觀和靜態資源清單，沿用真實選單、劇本資料、人物 ID、地圖與存檔。設計圖是視覺參考，動態地圖、字型和內容依裝置與戰況排版。

## 素材

[sources.sha256](sources.sha256) 列出四張本機原稿，由上到下是漆金紙材、題字、六格選單圖示和三位君主的選人圖。下列指令按此順序重製 WebP，需有本機原圖及 cwebp 1.6.0。瀏覽器執行與驗收只需要版控中的 WebP。城池小像沿用近景，其他君主及繼任者仍用人物庫。

```sh
shasum -a 256 -c docs/verification/ui-2.0/sources.sha256
set -- surfaces 88 title 90 menu 86 court-rulers 88
while read -r digest source; do
  cwebp -quiet -q "$2" "$source" -o "game/assets/ui20/$1.webp"
  shift 2
done < docs/verification/ui-2.0/sources.sha256
```

## 驗收範圍

- 四份素材合計小於 1,600,000 位元組。本機服務、靜態建置與來源檔內容一致，實際瀏覽器須載入四份素材。正常路徑頁面例外及素材 HTTP 錯誤均為零。
- 繁中桌面 1672 × 940、日文觸控 390 × 844。另在 1920 × 1080、1280 × 720、844 × 390 檢查封面，六個圖示位置皆不同、按鈕不超出視口、水平溢出不超過 1 px。經典封面、強制色彩、故意阻擋題字時保留文字。阻擋測試限桌面。
- 赤壁劇本魏蜀吳選人圖對應三個不同欄位，進入戰役、選軍務、開關外交。既有測試另驗日文字型、地區圖、圖鑑、全螢幕、編兵取消、回到戰役及存讀對話框。
- 本機單工 Chromium，觸控為模擬裝置。沿用既有瀏覽器相依套件及靜態站設定。新檢查固定輪播畫面。無像素相似度或速度評分。

## 重跑

在專案根目錄執行。保留的工作區驗收摘要見 [results.txt](results.txt)。五組 Playwright 的截圖分別輸出至 build/court/browser、build/court-v2/browser、build/browser-results、build/ui20/browser。兩組標準測試共用 build/browser-results，後者會覆寫前者。

```sh
export PYTHONPATH=source:tests
mkdir -p build/ui20
set -e
for t in loading_cover preview_factions capacity_ui original_ui portraits civil_portraits; do node tests/test_remake_$t.cjs >build/ui20/$t.log 2>&1 || { head -c520 build/ui20/$t.log; exit 1; }; echo "$t PASS"; done
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries.test_local_script_and_stylesheet_versions_hash_the_published_contents
node tests/test_remake_map_realms.cjs
node tests/test_remake_map_render_cache.cjs
node --check game/loading-cover.js
node --check game/app.js
node --check game/map-realms.js
python3 -B game/build_web.py --output build/web >build/ui20/design-build.log 2>&1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/court-menu/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/court-menu-v2/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list -g 'dialogs, language, limits'
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/ui-2.0/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list --project=desktop-chromium -g 'pixel loading cover'
wc -c game/assets/ui20/*.webp
for f in game/assets/ui20/*.webp; do cmp "$f" "build/web/${f#game/}"; done
shasum -a 256 -c docs/verification/ui-2.0/SHA256SUMS
```

如需比對本機服務，另開 `python3 -I -S -B game/serve.py --port 8921`，在根目錄執行下列唯讀檢查。

```sh
for f in game/assets/ui20/*.webp; do curl -fsS "http://127.0.0.1:8921/${f#game/}" | cmp - "$f"; done
```
