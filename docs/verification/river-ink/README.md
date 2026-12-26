# 勢力界與內河航道共線

[改動前](../shore/estuary.jpg) · [長江口](estuary.jpg) · [關閉河運](hidden.jpg) · [遊戲中](campaign.jpg) · [窄屏](mobile.jpg) · [遠景](overview.jpg)

## 判定與畫法

沿用[凍結對照](plan.md)和[原始輸入](inputs.sha256)。同一條航道上，舊圖另描勢力外框、城界和省界，實線透過點線之間的空隙。現在只在兩岸歸屬不同的區段切開這些描邊。填色、點選、題名及區域面積繼續用完整輪廓。易主或換圖時重建描邊，僅開關圖層時重用原路徑。

- 內河航道可見時，沿用原航道的顏色、點距和冰情。關閉河運或該局沒有對應航段時，以金色點線保留勢力界。出海口外的海岸、只橫穿航道的陸界、無航線的[鴨綠江下游](yalu.jpg)仍是實線。
- [勘察圖](survey.jpg)可[隱藏航道](survey-hidden.jpg)核對外框。進港支線折離行政界的短段仍以實線相接。[錢塘江](qiantang-transfer.jpg)在獨立勘察頁將會稽暫交魏以檢查易主，208 年原劇本兩岸同屬吳。
- 定點核對包含[全圖](atlas.jpg)、[洛陽](luoyang.jpg)、[遼東灣](liaodong.jpg)及[東萊](donglai.jpg)。瀏覽器以 208 年十月開局，在預覽、遊戲中和窄屏核對長江口兩段。河運關閉與冰情以切換顯示屬性測試，不改存檔。

## 復算結果

[分段表](spans.tsv)中，209 條校訂共邊有 159 條含重合段，合計 208 段，另外 50 條全部保留實線。每條共邊頂點從 0 起算，表內區間包含兩端，相鄰段共用一個端點，部分重合時未列出的區間仍為實線。每段完整落入同一條內河航道的 1/32 地圖單位容差內。上版登記的 186 筆河界配對全部覆蓋。初查時兩筆由另一條共用航段代表，現為全部 12 段共用區間各自保留所有可用航段編號，任何一條可見即不重描。

[分期表](openings.tsv)逐期列出有重合段的共邊、實際異主共邊、點線段及其中的多航段共用數。各期共用同一套資料，不可將分期數量相加當作地圖總數。30 期無缺樣。208 年十月有 12 條異主共邊涵蓋 15 段點線。[42 組地圖腳本](maps.log)通過，含 6,580 個城點、雙視圖、60 次易主，以及缺航段、全線關閉、同旬易主及快取重用。另通過[23 項存讀、海運及行軍回歸](python.log)與[瀏覽器檢查](browser.log)。打包核對[六個前端檔案](bundle.sha256)。

## 復算指令

於專案根目錄使用既有 GIS 依賴、Playwright 及 Chromium。先核對 SHA-256，再分別重建幾何索引、歸屬、測試、網頁包及截圖。畫面含動態船隻，截圖雜湊僅供核對本次歸檔。

```sh
shasum -a 256 -c docs/verification/river-ink/SHA256SUMS
shasum -a 256 -c docs/verification/river-ink/inputs.sha256
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
source tools/map-502/env.sh
mkdir -p build/shore build/river-ink
python3 tools/shore/passage.py
python3 tools/shore/openings.py
python3 tools/shore/audit.py
bash tools/map-545/check.sh
python3 -B -m unittest test_remake_island_weather test_remake_survey_march test_remake_coastal_passage
python3 -B game/build_web.py --output build/river-ink/web
python3 tools/river-ink/audit.py build/river-ink/web
bash tools/river-ink/browser.sh
```
