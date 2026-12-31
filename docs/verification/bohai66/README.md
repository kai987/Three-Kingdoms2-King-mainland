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

## 共用水路與陸路

[補充範圍及門檻](ink-plan.md) · [內河逐期數據](ink.tsv) · [海線組合](marine.tsv) · [瀏覽器樣本](ink-timing.json) · [道路實畫](roads.tsv)

- 以同一份雙汊海圖比較取消內河去重、只處理北汊及全圖去重。30 日期 × 2 套開局城址及服務，依通水日期過濾後，內河繪製邊數分別為 192,880、190,240、186,520。合計少畫 6,360 段（3.30%），相較只處理北汊再減 3,720 段。每一場景比對無向端點聯集、河界遮罩和重複邊數。部分共線會把一條線拆開，總筆數不一定變少。首輪[未套用日期門檻的對照](ink-unfiltered.tsv)少畫 6,382 段，含早期尚未開通的運河，不能當成開局結果。
- 279 年 11 月全域的河線不受上述日期修正影響。Chromium 156，macOS arm64，預編譯 Path2D，1200 × 900 畫布，圓頭不隨比例放大的短虛線。只計清空、CPU 描線及同步讀回一像素，三組交錯六種次序，暖機六輪後保留 36 輪，每輪每組 10 次。全圖視角單次中位數依序為 1.360、1.325、1.295 毫秒，渤海近景為 1.350、1.055、0.995 毫秒。未計首次建索引、GPU 上傳、其他圖層或換旬，不能推算整幀或 AI 提速。
- 常設海線按弧號去重後有 4,341 段，沒有異號重複。連同全部探索航線壓力測試，1,509 條弧中有 124 次重複引用同一對端點，66 次與常規服務重疊，58 次僅涉及探索。去重後保留 1,385 條唯一弧，繪製邊數從 5,840 降到 5,716。獨立比對實畫海圖聯集，未拿原始計程折線與修過彎的顯示海圖直接比對。225 個航段逐一單獨顯示，整組正序、逆序、反向及四組部分解鎖均無漏線。最大聯集不是單局的常態。
- 陸路按實機開局 SVG 的 gis-roads 主線計數。路緣、底色及面層使用同一幾何，排除高亮、橋渡、水線。60 份畫面累計 1,298,012 個相鄰點區間，同向或反向整段重複為零。再按共線投影交集核查不同分段，10 份各一處、28 份各兩處、22 份各三處。三處分別在鉅鹿至安平與常山至安平共段（1.375 圖上單位）、鄱陽附近（約 0.0054）、渤海至章武與燕至渤海共段（約 0.0884）。本次保留這三處的原線位。沒有測得它們影響整幀的證據。

## 南汊里程比較

[開啟可切換的水面圖](bank.html)。保留原泊位和口門。現行航線取原有 GIS 第 941,165 至 992,184 段，目的在沿用既有水路並接通外海。這條折線偏北，沒有以最短距離選線。取航段各點與直線等參數點的中點作為偏南試線，按遊戲的經緯度換算與逐格相交規則檢查。

| 試線 | 內河公里 | 逐格區間 | 碰陸區間 | 經過水格至最近陸格的最小中心距（格） |
| --- | ---: | ---: | ---: | ---: |
| 現行 | 79.7097 | 304 | 0 | 7.2 |
| 偏南 | 72.7383 | 299 | 0 | 4.5 |
| 直線 | 70.5206 | 228 | 2 | 0 |

出海後不變。格網只記水陸，無法判斷實際水深或淺灘，偏南試線只供比較，未改動新舊戰役的航程或區界。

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
python3 tools/bohai66/bank.py
node tools/bohai66/ink.cjs "$b"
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
node tools/bohai66/roads.cjs http://127.0.0.1:18966/ "$b"
node tools/bohai66/views.cjs http://127.0.0.1:18966/ after "$b/full" full
node tools/bohai66/views.cjs http://127.0.0.1:18967/ after "$b/site-full" full
node tools/bohai66/views.cjs http://127.0.0.1:18966/ before "$b"
node tools/bohai66/views.cjs http://127.0.0.1:18966/ after "$b"
node tools/bohai66/views.cjs http://127.0.0.1:18967/ after "$b/site-shots"
shasum -a 256 -c docs/verification/bohai66/SHA256SUMS
```
