# Map 5.48　全域植被與水系

[遊戲定位印度河](http://127.0.0.1:8602/#map5=indus)　[古吉拉特](http://127.0.0.1:8602/#map5=gujarat)　[旁遮普](http://127.0.0.1:8602/#map5=punjab)　[GIS 新舊對照](http://127.0.0.1:8610/map548/)

## 結果

[印度河實機](game-entry.jpg) · [古吉拉特全景](game-gujarat.jpg) · [河口近景](close-gujarat.jpg) · [GIS 對照](gis.jpg) · [生態分區](ecology.jpg) · [驗收紀錄](checks.txt) · [回歸測試](regression.txt)

- [全圖生態區](ecoregions.tsv)有 232 種 ECO_ID 在遊戲網格落點。對照 [生態區柵格](ecoregions.tif) 與 [GeoPackage](world.gpkg) 的 vegetation。原始 ECO_ID 0 表示圖資未覆蓋，畫面岸邊按最近鄰補色。塔爾、塔克拉瑪干等保留沙地，戈壁荒漠草原、柴達木半荒漠、旱生疏林、刺灌林、中亞河岸林及紅樹林分開。卡奇用鹽殼、潮濕淺灘和草叢過渡。吉爾地區加強乾性林，沿河減少連片黃沙。這是現代生態潛勢對古地表的近似，沒有將現代農地與水利設施回填至漢末。
- [水面](water.tif)每單位 8 格，每格對應 2 × 2 畫素，1 為水，0 為陸。各帶共用一個有符號距離場。地形在保留道路、城池、港津位置後繪製，岸邊保留原有畫筆、色調與水紋。沿用實機秋色底圖和原有季節表現，沒有改寫 5.06 的獨立四季樣張。全圖 34,944 × 33,600 有效畫素，196 張近景各 2,496 × 2,400 加四邊出血，另有主圖與擴圖總覽。[364 條邊](seams.tsv)的未壓縮出血皆逐像素相等，包含 24 條新舊邊。表中是壓縮後相鄰兩列或兩行的自然色差。
- [河寬實測](widths.tsv)沿河每半個地圖單位取垂線，取距中心不超過 3 單位、兩側岸線均落在 ±10 內的水段。75–78°E 印度河上游中位寬從 3.325 調為 2.475。接縫東西各取 72.1–72.5、71.5–71.9°E，西側從 1.40 調至 3.825，東側 4.10，含既有渡段與彎道。下游 25–28.5°N 的 342 個斷面中 312 個合格，中位寬從 1.40 調至 5.513。未雙側截岸等不合格樣本剔除。拉維河西側僅有 8 條斷面，靠近匯流，不能單獨推斷河段長期均寬。從阿拉伯海做八鄰域連通檢查，兩條最長印度河線上的 3,049 個採樣點均可通海。
- [20 處近岸候選](outlets.tsv)有 16 處依海岸、地勢與水系末端補合，包含馬希、訥爾默達及塔皮河。恆河三角洲 1 處候選偏離過遠，洛東江 1 處、湄南河 2 處與保護帶相交，沿用原圖。清單只表示本次選出的短接候選，不能據此斷定整條河不通海。沒有增設航線。各處插值是畫面推定，非 208 年岸線定論。
- [交通複測](network.tsv)中 30 個開局 6,310 筆城點未移位。569 條主圖道路、16 條擴圖路線、145 個港、522 段道路渡水、3 組具名津渡、6 段擴圖跨河、328 條水路幾何（含 16 條條件段）合計連城點 1,357,185 個取樣的水陸屬性與基線一致。這項檢查驗證相對變化，原有岸際取樣、海陸轉接、條件運河依舊局規處理。交通保護帶 4,254,127 格無變動，收窄後回接 61 處，重查沒有發現新增斷口。
- [行軍](epochs.tsv)重新按經緯度折線和海拔抽樣。788 條定義中有當期幾何的 21,027 筆核對通過，其中陸路 12,745，水路 8,282，計入海拔 5,316，另 2,613 筆當期無線位的備選不計入。路線與渡次未改，保留原里程、天數和既有存檔。雙向和季風樣本 4,722 筆在 Python、原生 Rust 和 WebAssembly 相同。

## 資料口徑

沿用 5.45 的區界、城址和時序，新增 channel_profiles、vegetation、tidal_reaches，另將 rim_hydro.width 更新為沿線多點模型中位數，previous 保留原名義值。channel_profiles.width32 是逐頂點的整數序列，除以 32 得目標圖寬，0 代表沿用原圖。最終水面以 water.tif 為準。既有 navigable 層的 1.5 倍考訂寬度作為約束，保護港池、渡段和事件運河。生態向量僅供瀏覽，以網格為準。

候選包含 222 條專案史地調查和 441 條現代參考幾何。222 條調查及 250 條參考至少有一段取得模型值。其餘 191 條現代參考中，138 條完全位於史地優先範圍，另 53 條因範圍重疊、匹配距離或原岸線差異未單獨採用，保留 unmatched 記錄。不同來源不能直接相加當成河流數。部分原調查線不適合回推古河流量。

每半單位採樣，近鄰比對上游集水面積 A（平方公里）與多年平均流量 Q（立方米每秒）。目標寬為 0.42 + 0.62 × (A/10000)^0.39 + 0.40 × (Q/300)^0.35，裁至 0.8–6.6 單位後作中值、保序和緩變處理。河段方向依沿線趨勢推定，印度河口分汊另縮窄。係數是遊戲顯示尺度，非水文學實測公式。保留水域、橋津、短距回接及河曲可能局部更寬或更窄。

- 生態潛勢取自 [Dinerstein 等，RESOLVE Ecoregions 2017](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，已裁切、簡化、重分類及網格化。
- 水系參照 [Natural Earth 1:10m](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/) 與 [HydroRIVERS v1.0](https://www.hydrosheds.org/products/hydrorivers)，亞洲、西伯利亞、歐洲、大洋洲。Lehner & Grill (2013), [Hydrological Processes 27, 2171–2186](https://doi.org/10.1002/hyp.9740)。僅使用推定寬度和末端定位，原始大洲資料庫不隨遊戲分發。
- 地表判讀另參 [NASA 塔爾](https://science.nasa.gov/photojournal/thar-desert/)、[卡奇](https://science.nasa.gov/earth/earth-observatory/rann-of-kutch-india-85883/)、[吉爾保護區](https://girlion.gujarat.gov.in/AboutGirNationalPark.aspx)、[FAO 印度河流域](https://www.fao.org/4/w4356e/w4356e0o.HTM)。

## 重現

[基線與門檻](plan.md) · [輸入 SHA-256](inputs.sha256) · [面板 SHA-256](panels.tsv) · [核查輸出](outputs.sha256)

在倉庫根目錄使用 5.45 已安裝的 GIS 工具環境、Node、Sharp、Playwright、Clang 及原生行軍庫。重用 [5.06](../map-506/)、[5.10](../map-510/)、[5.11](../map-511/)、[5.12](../map-512/)、[5.44](../map-544/) 以及 [5.45](../map-545/) 的中間檔，具體路徑見輸入清單。5.48 會依摘要下載缺少的 HydroRIVERS 壓縮包。安裝命令覆蓋本地遊戲與 GIS 產物。預設兩個低優先級繪製執行緒，亦可設 MAP_JOBS=1。已提交實機面板及 GIS 資料，執行遊戲無需重新繪製。

```sh
bash tools/map-548/replay.sh --install
python3 -I -S -B game/serve.py --port 8602
# 另開終端
python3 -I -S -B -m http.server 8610 --bind 127.0.0.1 --directory build/m503/public/map545
# 兩個服務就緒後
source tools/map-502/env.sh
node tools/map-548/browser.cjs
python3 tools/map-548/manifest.py
```

若要只恢復對照頁，可用同一環境執行 python3 tools/map-548/install.py --gis-only。遊戲服務用 #map5=indus 等片段選擇定位，毋須修改登入回呼或查詢參數規則。
