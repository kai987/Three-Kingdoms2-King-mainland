# Map 3.0　地圖著色與近景

本輪依 [驗收計畫](plan.md) 使用建安十三年赤壁劇本，開發分支為 `codex/chibi-zhou-yu`。新增素材 `game/map-source/valleys.png` 為生成的田野、林地、山地和水紋取樣圖。地表由原有高程、水系格與海岸距離決定，沒有從效果稿讀取城池或水系。全域與蘭伯特投影共用一幅 14,976 × 14,400 近景母圖。兩張遠景底圖大小為 11,591,578 與 7,301,980 位元組。

## 配對驗證

[captures.json](captures.json) 記錄相同視窗下，依畫面順序擷取的元素數與 SHA-256。用舊版的程式、風格表及底圖載入同一份建置資料，再與新版本對照。三個視窗全部配對，四組幾何摘要完全相同。陸路按實際繪製的複合路徑統計，一條路徑可含多段道路。水路包含海路和運河。

|視窗|城池及點擊區|陸路|水路|橋位|近景分塊|
|---|---:|---:|---:|---:|---:|
|總覽 250%|142|215|123|336|0|
|許縣 1600%|196|300|138|415|1|
|江陵 1578%|196|300|138|415|2|

放大至每圖面單位 3.5 像素時，依視窗載入分塊。原底圖在分塊下方保留。跨四塊交界平移時，仍在視窗內的節點保持不變。縮小後剩餘分塊為零，戰局序列化資料未變。舟船僅作水運點景，每個地圖實例第一次載入近景時讀取一次有效航線，場景、航線或投影重建後一併失效。城名避讓沿用當次版面的空間索引，平移不重排。沒有新增結算階段、戰局欄位或亂數讀取。

[seams.json](seams.json) 依次記錄相鄰分塊、兩列或兩欄重疊像素的 RGB 絕對差總和、通道取樣數。全域 60 邊、蘭伯特 24 邊都不透明。WebP 獨立壓縮後，逐邊平均絕對差最大為 5.114 級，量程為 0 至 255。52 塊合計 60,096,352 位元組，按需載入。

## 修正記錄

- 第一版有窄河受壓縮染色，調整淺水配色後，23 個原有測點通過。
- 第一輪瀏覽器檢查有城牆與外框比例偏差，以及邊境君主方形肖像未填滿的問題。外框現與城牆共用縮放中心，邊境肖像使用裁切填滿。
- 第二輪發現同等級都城與普通據點圖示尺寸有差，改為只調整旗幟顯示。第三輪發現檢視區域時下拉定位會切換陣營，現由直接點圖切換勢力，區域定位保留選擇。
- 行軍預覽測試的獨立環境漏載既有高原風險函式，補載原函式，沿用所有斷言。檢查結果見 [checks.txt](checks.txt) 和 [browser.txt](browser.txt)。

## 獨立復算

從專案根目錄執行。原始地理快取依 `game/map-source/extent-tiles.sha256` 及地理向量清單取得。已持有對應快取可省略 `--fetch`。重繪需使用收據所列 Chromium 156.0.8078.4。若只驗證已提交的圖檔，可從網頁建置開始。截圖的歷史對照需本地可讀取基線提交。

```sh
export PYTHONPATH=source:game:tests
mkdir -p build/m30
python3 -B game/build_extent.py build/m30 --fetch
shasum -a 256 build/m30/extent.json
node game/render_extent.cjs build/m30
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web
```

另開終端執行以下命令。測試使用本機連接埠 18917，截圖使用 8947。畫面時間、字型和瀏覽器版本可能影響像素摘要，幾何比較以實際 DOM 資料為準。

```sh
bash docs/verification/map-30/check.sh
diff docs/verification/map-30/captures.json build/m30/captures.json
diff docs/verification/map-30/seams.json build/m30/seams.json
shasum -a 256 -c docs/verification/map-30/SHA256SUMS
```
