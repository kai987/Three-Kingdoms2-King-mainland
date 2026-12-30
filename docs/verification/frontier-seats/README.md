# 域外開局、婚配與蜀道驗收

[逐城核對表](cities.md) · [取名與估算依據](../../frontier-openings.md) · [婚姻規則](../../domestic-delegation.md) · [金牛道截圖](touch-jinniu.png) · [陳倉故道截圖](touch-chencang.png)

本次從 `codex/works-scenes-irrigation` 的 `0825e9a4bb6f70451931570af4d4676f01227d39` 建立 `codex/frontier-seats-shu-roads`。以同一組劇本比較舊全域第 13 版與新全域第 14 版。未改動核心城市邊界、原始底圖、水面、勢力歸屬或劇本原檔。資料與程式摘要見 [SHA256SUMS](SHA256SUMS)。

## 範圍與結果

| 項目 | 通過條件 | 本次結果 |
| --- | --- | --- |
| 全域開局 | 每個劇本核對城名、發展、資源、駐軍、規模、收入、歸屬及舊版識別碼，缺漏為零 | [30 個劇本](openings.json)各 77 處，共 2,310 筆。全部配對，77 套初值互異，11 處變更顯示名 |
| 路線 | 核心、全域每期均含完整七段，新增北段僅一份，扣除後還原原路網 | 全部符合。另測雙向行軍、竣工前後加成及舊檔重建 |
| 水系 | 新北段不踏水，關路後渭河五點相通，原圖與派生圖同版 | [910 個柵格區間](water.json)均在陸地，渭河見證點均通海。四季近景、核心與全域總覽共 12 組均通過 |
| 婚配 | 同一旬依當前親善判定，失敗不扣費。AI 孕期保護且同月重入不重複決策 | 親善 49 拒絕，50 可復婚，保留舊婚姻及存讀狀態。另測新婚解除、扶正、同月再婚審議及懷孕 |
| 月結與存檔 | 每局推進三旬，讀回時存檔及狀態相符，兩個 Python 雜湊種子下邏輯狀態一致 | [184 年二月、234 年二月、279 年十一月](observer.json)均至下月初一，分別有 207、228、238 城 |
| 操作 | 新局點選兩路、畫面內可見、最長邊超過 130 像素，收起路網取消標示，無主控台或請求錯誤 | [桌面及觸控結果](browser.txt)均通過。繁中全域另核對赤谷城、務塗谷與不耐城 |

使用遊戲種子 2026，觀戰選項見 `observer.json`。本次檢查開局與月結，不推論多年後的經濟平衡。曾在不同程序間直接比對壓縮檔摘要，184 年樣本不一致。解壓後按鍵排序的狀態相同。現按邏輯存檔校驗跨程序重現，同程序另要求壓縮檔讀回再輸出逐位元相同。沒有更動壓縮格式。

[北段初稿](rejected-survey.json)有六處穿過孤立水面，四季小比例尺下難以判讀，故捨棄。改用[實裝線位](chencang.geojson)繞行，依相同取樣法重算為 307.5 公里、61 段。未沿用初稿的里程。水面以 GIS 為準，另在未疊加道路的 16 張原圖檢查線位及河面。夏季樹蔭通過第一道藍綠色差篩選的樣本數仍記在 `blue_green`，再排除綠色明顯高於藍色者。原路網驗收保留江夏已知岸邊接觸，本輪未新增過水點。

## 復算

[回歸結果](results.txt)收錄 297 項 Python 測試、47 份 JavaScript 測試、開局與月結檢查，以及水面判讀原始輸出。測試環境採 Python 3.13.16、Node 24.18.0。

從專案根目錄執行。使用專案的 Python、Node、Chromium 及瀏覽器測試相依套件。檢查預設比對已收錄結果。僅在需要更新基準時才對 `verify.py`、`observer.py` 或 `water.py` 加上 `--write`。各測試分組日誌寫到 `build/frontier-seats/tests`。

```sh
shasum -a 256 -c docs/verification/frontier-seats/SHA256SUMS
bash tools/shu-roads/check.sh
```

[測繪輸入與摘要](survey.json)包含 m507 高程與 m553 氣候壓縮檔。這三個本地檔案依[地形資料準備說明](../terrain-fields/README.md)和 [GIS 原始來源](../../../gis/baselines/physical-v1/sources.tsv)準備。單獨檢查實裝水面不需重建高程與氣候。`derive.py` 重寫同版派生物，復算後摘要應不變。

```sh
export PYTHONPATH=source:tests:tools/economy-balance
uv run --no-project --with rasterio --with opencv-python-headless --with pillow --with shapely --with scipy python tools/shu-roads/derive.py
uv run --no-project --with rasterio --with opencv-python-headless --with pillow --with shapely --with scipy python tools/shu-roads/water.py
uv run --no-project --with rasterio --with opencv-python-headless --with pillow --with shapely --with scipy python tools/punjab/check.py --roads
shasum -a 256 -c docs/verification/frontier-seats/SHA256SUMS
```

本地網頁建置含 6,199 個檔案，共 2,142,672,450 位元組。提交前建置的內容摘要為 `f00123cf2ee1b69090e42f099eafefd95ccdc45a66e7f33db17314318cc9edfb`。建置記錄會帶當時 Git 版本，截圖另受瀏覽器字型影響。操作判定使用遊戲狀態、畫面位置與錯誤紀錄。

```sh
python3 -B game/build_web.py --output build/frontier-seats/review
python3 -m http.server 18368 -b 127.0.0.1 -d build/frontier-seats/review &
server=$!
node tools/shu-roads/smoke.mjs
kill "$server"
```
