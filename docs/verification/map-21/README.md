# Map 2.1 疆域驗收

## 對照和門檻

開發基線為 `codex/map-2-0` 的 `ff01acb2`。換旬對照用同版已驗收建置 `42f3f994`，兩個提交的 `game`、`source`、`tests`、`tools` 完全相同。Map 2.1 的實作提交為 `08f3c049`。完整提交及建置雜湊列在 [versions.json](versions.json)。靜態站差異限於地圖、介面與建置識別，使用相同遊戲引擎。

地理驗收要求 29 個開局全數通過。每個活動據點要落在自己的分區，分區必須不重疊、不越過海面，臺灣、海南、呂宋不得接上大陸。相同快照反覆查閱只掃一次行軍資料，換城不得重新計算幾何。顯示或隱藏疆域與清單操作不得改變遊戲存檔。沿用 Map 2.0 的門檻，觀戰及玩家各自的代表換旬耗時增幅須在 3% 以內，同輸入逐旬存檔校驗碼差異須為零。

## 操作和幾何

- 使用專案的本機 Playwright Chromium，在桌機與觸控各跑 4 個情境，8 項通過。繁中與日文、本據篩選、關閉著色、全螢幕定位、切換災情、鏡頭與存檔不變均已驗證。
- 觀戰逐城核對勢力表本據。208-10 長沙案例先載入已有盟軍在途的測試進度，確認未顯示他方隊伍。吳軍實際出發後產生斜紋與交劍。再載入同場聯軍戰鬥的布陣及攻城測試進度，實際進營、結算後核對城主為吳、爭奪標記消失。中段使用既有測試進度，沒有從開局連續玩到攻陷。
- [coverage.cjs](coverage.cjs) 讀取原始開局檔，將 SVG 輪廓按掃描線還原成格網，比對分區、各據點及所有海格。29 個劇本有 15 種幾何配置，合計 4,053 個活動據點樣本，2,402,766 次海格檢查。城陽為唯一需移動分區起點的城，未改其地圖位置。
- 本機通過 70 個 Node 測試檔、111 項 Python 測試、語系重建與君主資料稽核。未手動執行遠端全量 CI。

## 實測結果

使用 Node v24.18.0、Python 3.13.16 及 Chromium 156.0.8078.4。每輪以單一瀏覽器、1280 × 800 視窗依序測試兩版。A 為 Map 2.0，B 為 Map 2.1，三輪順序為 AB、BA、AB。每版每輪先暖機一旬，再重新載入各組輸入。使用災害資料版本 12。

- 觀戰採 190-01（種子 63996）和 194-06（種子 151514），各連續三旬。玩家採 190-01 馬騰（種子 63996）一旬。
- 排除 3 對暖機，共 21 對正式樣本。所有輸入均已配對，逐旬存檔校驗碼差異為零。三輪的原始時間均保留。
- 對每一版、劇本、席位和旬次，先取三輪中位數，再對同組各旬取算術平均。以命令開始至換旬命令完成的 `ms` 判定 3% 門檻。`request` 和 `map` 是分段計時，無法直接加總還原全程。`visible` 含命令結束後的兩次動畫幀回呼等待。表內單位均為毫秒。

| 席位 | 版本 | 換旬 | 命令請求 | 地圖繪製 | 等待顯示後 | 換旬增幅 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 觀戰 | 2.0 | 805.68 | 760.02 | 26.03 | 816.43 | — |
| 觀戰 | 2.1 | 829.40 | 774.58 | 30.38 | 841.10 | +2.94% |
| 玩家 | 2.0 | 1667.40 | 1024.80 | 53.20 | 1688.10 | — |
| 玩家 | 2.1 | 1689.40 | 1033.20 | 61.60 | 1710.90 | +1.32% |

兩組均通過，觀戰僅餘約 0.06 個百分點。個別旬次增幅較高，例如 194-06 觀戰第二旬由 1364.6 增至 1437.6 毫秒。命令請求時間也有波動，無法將全部耗時差歸因於疆域著色。玩家只測一個開局的一旬，未涵蓋長局、其他瀏覽器或各種實機。

另以 1366 × 855 視窗新開頁面，讀取同一馬騰進度三次。每次均有 129 個據點與 29 個本據。`mapRealms.paint` 首次耗時 41.0 毫秒，重用幾何後兩次分別為 1.1 和 1.2 毫秒。這次取樣只測疆域圖層函式，未包含整頁載入與瀏覽器合成畫面的時間。

## 復算

先在專案根目錄核對歸檔，再用原始紀錄重算。重跑需兩個實作提交、同版專案依賴、Chromium 及行軍核心。重跑會列印暫存目錄，保留新的樣本。

```sh
dir=docs/verification/map-21
shasum -a 256 -c "$dir/SHA256SUMS"
python3 -B "$dir/report.py"
bash "$dir/repeat.sh"
```

功能回歸使用下列命令。

```sh
python3 -B game/build_map_relief.py --check
python3 -B game/build_message_locales.py
python3 -B game/build_locales.py
python3 -B tools/scenario-history/ruler_audit.py --check
python3 -B game/build_web.py
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_map_presentation test_remake_http_server test_remake_web_build test_remake_ci_scope
for f in tests/test_remake_*.cjs; do node "$f" || exit 1; done
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
 --config tools/browser-tests/playwright.config.mjs --workers=1 --reporter=list \
 --grep 'Map 2.1 |Map 2.0 |allied columns share|observer speed changes'
```
