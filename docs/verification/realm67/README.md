# 西晉題名及 4K 近景取樣

[桌面及橫屏對照](index.html)　·　[事前門檻](plan.md)　·　[兩版逐片配對](sites.tsv)　·　[4K 原始記錄](panel.json)

開發分支 `codex/realm67`，對照 `7d58a80a375581bfae1c51c44c87ed78dff02f95`。只變更連通領土的題名字級及定位。底圖、GIS、水路、城點、圖層及快取策略維持原版。

## 題名

| 279 年 11 月 | 調整前 | 調整後 | 增幅 |
| --- | ---: | ---: | ---: |
| 西晉主區，核心 | 49 | 60 | 22.4% |
| 西晉主區，全域 | 36 | 60 | 66.7% |
| 西晉飛地，兩圖 | 14 | 14 | 0 |
| 孫吳，兩圖 | 30 | 30 | 0 |

字級採 SVG 地圖單位。原先西晉主區的目標受 50 級限制，在面積重心附近又會因城標間淨空縮字。新上限為 72，保留原面積公式及 8 級下限。目標超過 50 時，低於目標九成的候選位置承擔較大的縮字代價。實際超過 50 級才為總覽的放大效果多留空間。大面積長名及狹地仍受字數和可用空間約束。所有勢力依同一規則排字。

首次試排擴大了部分普通字級的淨空，西晉核心只增至 58，另有曹魏、孫權縮字，未採用。見 [首次差異](first-fit.log)。修正後以同一組城點、地塊、名稱及所有權執行兩版函式。30 劇本各跑核心與全域，共配對 2,199 個題名，沒有未配對項。僅表中西晉主區兩項改變字級和位置，中心均在本方乾地。合成大區測試可達 72 級。

[視口量測](views.json)取 279 年 11 月全域油畫總覽，隱藏城名，前後鏡頭相同。1840 × 1150 視口的 215% 圖上「西晉」寬度由 77.03 增至 128.38 CSS 像素。844 × 390 橫屏視口的 220% 圖上由 25.22 增至 42.05。兩者均為 Chromium 截圖。打包和本機的視口、前三大區的題名、位置、字級和寬度記錄相同。JPEG 檔案有輕微色差，單通道最大差 7/255，詳見 [對照記錄](compare.txt)。

## 27 吋 4K

3840 × 2160 配合顯示比例 100%、150%、200%，分欄及地圖全屏各測 200%、800%、1200%、1600%、2400%。開局預覽全域圖，焦點 (1010, 520)。30 項測量重跑一次，兩份 JSON 相同。初次探測只等圖檔，缺少 WebGL 畫布記錄，已改為在有切圖時等候地表畫布再採樣。

| 全屏縮放 | 每地圖單位的來源像素 | 螢幕橫向像素 | 地表畫布橫向像素 | 視窗切圖數 |
| --- | ---: | ---: | ---: | ---: |
| 1200% | 16 | 10.88–11.61 | 4.71–4.87 | 9 |
| 1600% | 16 | 14.51–15.48 | 6.28–6.49 | 3 |
| 2400% | 16 | 21.76–23.22 | 9.42–9.74 | 3 |

以 SVG 橫向變換乘裝置像素比計算螢幕佔用，以畫布寬度除顯示寬度再乘 SVG 橫向變換計算地表繪製密度。桌面地表包含視窗外緩衝，受 450 萬像素預算和單邊至多 4096 像素限制。每片 2498 × 2402，含四周各 1 像素留邊。單片解碼為 RGBA 約 22.9 MiB。JSON 的 bytes 是視窗內檔案大小之和，未測網路實際傳輸、顯存峰值或實體螢幕觀感。

200% 在六個視口均只用總覽。近景原圖的密度高於這次地表畫布實際取樣，極近時螢幕仍可容納更多細節。保留原稿，後續可試用每單位 8 像素的中景層，依實際取樣密度切回 16。此版未變動底圖或解析度。

## 驗收與復算

[地圖回歸](maps.log)共 46 個測試腳本。[瀏覽器場景](scenes.json)包含桌面及行動 Chromium、停用 WebGL 的行動 Chromium、行動 WebKit。四組無錯誤或橫向溢出。行動視口為模擬。14 個實體地理輸入核對通過。打包共 6,319 個檔案。核對兩張總覽、地圖腳本及本次涉及的 15 張近景切圖，見 [打包清單](packaged.sha256)。

從專案根目錄執行。使用 Node 24.18.0、tools/browser-tests 的 Playwright 1.64.1 與其瀏覽器、Python 3.13.16 及 Pillow。保留對照提交的 Git 歷史。若已有本機服務可沿用其埠號。GIS 封存檢查需要原始繪圖快取。

```sh
D=docs/verification/realm67
B=build/realm67-replay
mkdir -p "$B"
shasum -a 256 -c "$D/SHA256SUMS"
git show 7d58a80a375581bfae1c51c44c87ed78dff02f95:game/map-realms.js | shasum -a 256
grep -v 'game/map-realms.js' "$D/baseline.sha256" | shasum -a 256 -c -
python3 tools/gis/physical.py before
bash tools/map-545/check.sh
node tools/gl61/scenes.cjs local "$B/scenes.json"
python3 -I -S -B game/build_web.py --output "$B/web"
sed "s|  game/|  $B/web/|" "$D/packaged.sha256" | shasum -a 256 -c -
python3 -I -S -B game/serve.py --port 18966 &
local_pid=$!
python3 -m http.server 18970 --bind 127.0.0.1 --directory "$B/web" &
packed_pid=$!
node tools/realm67/atlas.cjs http://127.0.0.1:18966/ "$B"
node tools/realm67/panel.cjs http://127.0.0.1:18966/ "$B"
node tools/realm67/views.cjs http://127.0.0.1:18966/ "$B"
node tools/realm67/views.cjs http://127.0.0.1:18970/ "$B/packed"
python3 tools/realm67/compare.py "$B" "$B/packed"
kill "$local_pid" "$packed_pid"
python3 tools/gis/physical.py after
```
