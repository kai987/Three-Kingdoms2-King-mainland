# Map 3.5　水岸、河海船與漠北山系

分支 codex/chibi-zhou-yu，以 6150779a96e0f1613733d33e1d13321b16e38751 為[對照](plan.md)。沿用 3.4 的[地理資料](geometry.sha256)，160 城、615 條註冊路徑、河床格網、橋及道路連接均未改動。沒有新增換旬計算、存檔欄位或航行規則。

## 同一幅山河圖

以 14976 × 14400 近景作唯一繪製來源。全域縮圖為 5616 × 5400，戰役區域圖由 16 塊蘭伯特投影近景裁去重疊邊後縮成 5408 × 4096。兩種投影共 52 塊，近景按視框載入，底下保留同源縮圖。檢查了 [84 組接邊](seams.json)，均不透明，相鄰邊的最大平均色頻差為 3.66。圖塊請求失敗時僅對現存節點重試一次。[瀏覽器攔截實測](retry.json)涵蓋首次失敗後復原，以及重試仍失敗而保留全域縮圖，兩者均未改變遊戲狀態。

鄴城東側白溝的實色線蓋住了原有水面。取景腳本另存隱藏渠道的 plain-before.png 與 plain-after.png 便於分辨。四處疏浚水道沿用原河床，十處新開水道在完工後加岸線、淺灘和水紋，保留未開工與施工狀態。調整河床反光、碎石、草叢與水陸交界的明暗。河道使用單帆篷船，海線使用高舷雙桅船，原始透明圖見 [merchant-vessels.png](../../../game/map-source/merchant-vessels.png)。每次建立地圖掃描一次通航路段，切換劇本或重建地圖時依新路段重繪，平移縮放共用原節點。

漠北沿用[原始高程圖塊摘要](../../../game/map-source/extent-tiles.sha256)限定的格網，北界為北緯 50°。地貌與植被分帶參考 [FAO 的蒙古地形與氣候資料](https://www.fao.org/4/w8302e/w8302e03.htm)。依起伏和坡向調整山陰與積雪，西部高嶺突出岩面，北部保留部分林地，南部過渡到戈壁，東部增加開闊草原。[98 處山峰筆觸](relief.txt)的中心均通過四向高程檢查，鄰域取樣高差至少 268 米。圖上用筆仍有概化，取樣區的筆觸數不代表真實山峰總數。四季蒙皮維持關閉。

## 分階段驗收

1. 預拍發現 4.1 倍的漠北全景仍在遠景，保留此樣本，另用同中心 7.10 與 7.20 倍檢查切換。[首輪](first-browser.txt)瀏覽器 8 項通過、2 項未過。河流點 (490,414) 的藍減紅為 59，低於原門檻 65，停止採用。[首輪色值](first-colour.txt)與[細節比較](first-contrast.json)留存。
2. 恢復河心的藍綠色與窄河採樣後，[全域縮圖再投影](wide-reproject.txt)仍在 (944,392) 失去水色。[五種編碼品質](quality.json)的最小藍減綠為 5 到 8，均未達大於 8 的門檻。改由原投影高清圖塊合成。[定稿](native.txt)前 23 點最低藍減紅 91、最低藍減綠 19，最後兩點舊河床仍為陸色。各列依序為 x、y、紅、綠、藍、藍減紅、藍減綠。
3. 建置測試的樣板少兩個前置空格，修正後重跑 38 項。首次故障注入重用同一已解碼圖塊而逾時，改用兩個獨立位置。原遊戲門檻及瀏覽器測試未放寬。[地圖與建置](checks.txt)、[10 項瀏覽器功能測試](browser.txt)、[6 組桌面與觸控操作](controls.txt)均通過。
4. [14 組實機視框](captures.json)全部配對，未配對 0 組。城池點擊區、航線座標與道路數量一致。選單切換、原圖載入、滑桿在 [1440 與 390 像素寬度](gallery.txt)各驗 14 組。以 [compare.cjs](compare.cjs) 取兩版共同水色像素，以及距其八像素的岸側樣本，計算相隔兩像素的水平及垂直亮度絕對差均值。結果只反映局部對比，色選可能包含旗幟等物件。[全取景數據](contrast.json)含每張 PNG 的摘要。蒼梧等非指定取景略降，未以全圖一致提升作結論。

| 指定取景 | 水面 3.4 | 水面 3.5 | 岸側 3.4 | 岸側 3.5 |
|---|---:|---:|---:|---:|
| 鄴城 | 8.383 | 10.031 | 26.846 | 27.691 |
| 江陵 | 10.302 | 12.040 | 25.117 | 27.667 |
| 巴東 | 10.188 | 11.512 | 27.311 | 29.309 |

## 復算

使用專案建置依賴、Node 24.22.3、Chromium 156.0.8078.4、Python 3.13.16、NumPy 與 cwebp 1.6.0。在根目錄執行，使用空白工作目錄及未占用的本機埠。對照和定稿可由原始輸入重建，未採用的試算保留診斷紀錄。截圖與完整對照頁保存在本機，平台字型及光柵處理可能影響截圖雜湊。

```sh
export PYTHONPATH=source:game:tests
d=docs/verification/map-35
mkdir -p build/m35 build/m30
git worktree add --detach build/m35/base-tree 6150779a96e0f1613733d33e1d13321b16e38751
(cd build/m35/base-tree && python3 -B game/build_web.py)
sh "$d/materials.sh"
python3 -B game/build_extent.py build/m35 --fetch
node game/render_extent.cjs build/m35
python3 -B game/build_web.py
bash "$d/check.sh"
python3 -B "$d/relief.py"
node "$d/probe.cjs"
node docs/verification/map-30/seams.cjs
diff build/m30/seams.json "$d/seams.json"
shasum -a 256 -c "$d/SHA256SUMS"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs build/m35/base-tree/build/web &
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
node "$d/capture.cjs" --base
node "$d/capture.cjs" --reuse
node "$d/compare.cjs"
node "$d/controls.cjs"
node "$d/retry.cjs"
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g 'map mouse/touch pan|dated Xiaopei|World campaign|city road beds|Map 2.1 realm'
mkdir -p build/m35/review/map35
cp "$d/gallery.html" build/m35/review/map35/index.html
cp build/m35/*-old.png build/m35/*-map.png build/m35/review/map35/
python3 -m http.server 8949 --bind 127.0.0.1 --directory build/m35/review &
node "$d/gallery.cjs"
```
