# 渤海雙汊、兩處共渡與河間港

[同視角對照](index.html) · [範圍與門檻](plan.md) · [派生圖層](transport.geojson) · [分期與冰情](ice.tsv)

本輪以 d669f23a484986c454475887af295552b6717c2b 為對照，分支 codex/bohai66。開局使用新版，舊檔沿用原航程、渡點、港路與冰情。共線只描一次的顯示修正同樣適用於舊檔。新路線沿用既有水面、分期城址及通行權，渡點與航次分配為遊戲推定。

| 地點 | 實測與處理 |
| --- | --- |
| [渤海](after-bohai.jpg) | 原來南汊已測繪至口門，但沒有常設航次。十條常設關係全保留。遼西、遼東走北汊，北海、濟南、下邳、新都、丹陽、建安、南海、交趾走南汊。按目的地分配，未增加手動選汊。 |
| [南汊](survey.jpg) | 從原渤海泊位走 79.7097 公里內河，到 (1180.3125,336.1875) 轉海線，沿既有兩條有向海弧走 91.6492 公里至外海西接點。探索仍須解鎖。南汊沿用上游漳水冰區，北汊使用海渠冰區，出海後共用渤海灣冰區。 |
| [常山北](after-changshan.jpg) | 原常山至中山、代至太原兩線分別登洲換渡。兩期常山治所的道路都改走小島西側，兩條路共用一對岸點。 |
| [山陽東](after-shanyang.jpg) | 至魯、東海原有的兩條引道在分汊處各自過河。共用匯流處下游的渡口，過河後分道。 |
| [河間港](after-port.jpg) | 鉅鹿至河間的內河港。舊港標在一格孤島上，末段乾路約 0.088 單位。進港路在東南岸收束，刪去最後一次短渡，保留原泊位。新港標距岸 0.0625 單位。 |
| [北汊](after-north.jpg) | 三段共用 50 個頂點，其中兩段共用 72 個頂點。按當前可見航段及同向、反向座標取共線，停筆於分岔點。各航次的完整行軍軌跡仍可單獨查詢。 |

## 驗收

- [分段水陸](cells.log)檢查包含五條改線道路及共用的山陽至魯線，兩汊至外海的五段共 1,390 個格網區間，全在水上。全域獨立檢查 570 條道路，保留原第 480 號路的 0.02068829 單位岸邊偏差，無新增偏差。沒有更動任何河寬、岸線、原始 GIS 或底圖。
- [水面連續性](channels.tsv)、[逐汊連通分量](local.tsv)、[河寬](widths.tsv)、[港標岸距](ports.tsv)核對八格 GIS 和四季核心、全域、近景。128 處非渠港、218 個原始海圖段重建，海圖位元相同。外海 232,566 個取樣無上陸。關路見[截圖](after-off.jpg)。
- 30 日期、兩種投影共 60 個場景均有兩個出口。1,140 個有效去回方向逐點反向相符。未設新都的 20 個場景及未設建安的 10 個場景各排除兩個方向。另在 30 個全域劇本核對每局 39 條涉冰海路、78 個方向及兩種冰情設定的存讀，合計 2,340 個方向。冰況開關測試與跨版本舊檔回讀分別執行。
- 46 個地圖腳本、30 項 Python 測試通過。打包 6,319 個檔案，獨立核對 25 項前端與四季素材、6 個 Python 模組。打包版本欄為工作樹基底提交。桌面瀏覽器 1580 × 910 與[行動橫屏](after-mobile.jpg) 844 × 390 為 Chromium 模擬，沒有實體手機測量。五個對照窗口、關路、行動視窗及勘察圖在本機與打包站逐檔相符。另以本機 208 年十月新局核對八條南向服務和一條南汊航道圖形。
- 早期失敗記錄見 [檢查記錄](checks.txt)。5.59 的全套封存輸入有四份已換版，5.54 的舊圖雜湊也不再適用，未將原封存套件計為通過。按新版水陸與分期港標重跑海岸、河道、舊窗口、冰情、地圖及打包檢查。另有六項歷史道路測試初次因新里程尚無地形分段失敗，重新採樣後通過。

## 復算

在倉庫根目錄使用專案 Python GIS 依賴、Node、Playwright Chromium 和行軍核心。高度及氣候快取、勘察頁的 owners.js 與輸入檔見 inputs.sha256。由 tools/shore/openings.py 可生成 owners.js。使用 tools/map-502/env.sh 或已配置同等依賴的環境。

```sh
export PYTHONPATH="source:tests:tools/shore:tools/river-oil:tools/map-558:$PYTHONPATH"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
b=build/bohai66
mkdir -p "$b" build/m555
shasum -a 256 -c docs/verification/bohai66/inputs.sha256
python3 tools/gis/physical.py before
python3 tools/bohai66/measure.py --check
python3 tools/bohai66/check.py
python3 tools/bohai66/water.py
python3 tools/river64/other_windows.py
python3 tools/rain36/roads.py
python3 tools/map-559/coast.py --installed
cmp build/m559/atlas/map-coasts.js game/map-coasts.js
python3 tools/map-559/gap.py
python3 tools/map-559/measure.py
python3 tools/map-555/compile.py --check
python3 tools/map-555/audit.py
cmp build/m555/calendar.tsv docs/verification/map-555/calendar.tsv
cmp build/m555/openings.tsv docs/verification/bohai66/ice.tsv
bash tools/map-545/check.sh
python3 -m unittest test_remake_bohai test_remake_terrain_fields test_remake_historic_roads test_remake_survey_march test_remake_coastal_ice
python3 -I -S -B game/build_web.py --output "$b/web"
python3 tools/bohai66/bundle.py "$b/web"
python3 tools/gis/physical.py after
# 另開終端運行 python3 -I -S -B game/serve.py --port 18966
# 另開終端運行 python3 -m http.server 18967 --bind 127.0.0.1 --directory build/bohai66/web
node tools/bohai66/views.cjs http://127.0.0.1:18966/ before "$b"
node tools/bohai66/views.cjs http://127.0.0.1:18966/ after "$b"
node tools/bohai66/views.cjs http://127.0.0.1:18967/ after "$b/site-shots"
shasum -a 256 -c docs/verification/bohai66/SHA256SUMS
```
