# 渤海南汊改線與九處河口核查

[開啟離線對照圖](index.html) · [全域畫面](after-north.jpg) · [核心畫面](core.jpg) · [勘察頁](survey.jpg) · [關閉道路](after-off.jpg) · [手機橫屏](after-mobile.jpg)

[範圍與門檻](plan.md)以 e85f0c48bfe41cba012987cf220665e9bd1dc4bf 為基準，開發分支為 codex/bohai73。新開局採用綠色試線，沿南岸出海。未修改河寬、岸線、城界、底圖、陸路、港標、泊位、通行權或原始地理封存。這是遊戲水面上的選線，未作古代水深或真實通航能力推斷。

## 實裝的航程與航時

| 渤海原泊位至外海西接點 | 改前公里 | 改後公里 | 差額公里 |
| --- | ---: | ---: | ---: |
| 內河 | 79.7097 | 67.1446 | −12.5651 |
| 外海 | 91.6492 | 93.7555 | +2.1063 |
| 合計 | 171.3589 | 160.9001 | −10.4588 |

- [分期增量](transport.geojson)適用 30 個開局。從既有泊位出發，與南汊兩岸斷面相交於圖上 (1180.232941136, 337.722940966)，此處起改畫海線。改動範圍截止於原海線第六個頂點，此後沿用共線。北海、濟南、下邳、新都、丹陽、建安、南海、交趾八個方向與返程使用新線。遼西、遼東仍走北汊。17 條渤海探索服務仍用原泊位。
- [水段試算](sailing.tsv)按未取整的段長及原速度換算。平靜海況出港省 5.31 小時，返港省 14.36 小時。出港順風省 5.61 小時，逆風時增加 0.71 小時，因外海逆風速度僅 7.5 公里／日。以上均指西接點前的水段。[整線分項](service_hours.tsv)先按原規則把全線海程取至 0.1 公里，時間差略有不同。
- [逐月結算](timing.tsv)涵蓋核心和全域共 60 組開局，900 個南汊方向與 240 個北汊方向，各查 12 個出發月。13,680 組新舊結果以 Rust、Python 及分段手算交叉驗證。分別對進出內河、全線海程、陸路進港向上取整，再加裝載、津渡與轉乘。沒有跨過整天門檻。例如四月渤海往北海由 516.4 縮至 505.9 公里，仍為去程 16 天、回程 18 天。這是常規航時，實際進度另受冰情或封航影響。[未配對](unavailable.tsv)為 20 組尚無新都、10 組尚無建安，各少兩個方向。
- 在建圖或讀檔時，每條改線服務只計價一次。重複查詢同一份目錄不重算。開局、地圖範圍、原始目錄或測線版本變更會重建相應資料。舊存檔依摘要對應原路徑、價目及冰區，含更早的單汊版。新版更新冰區長度權重，兩條引道各自描繪，[重合段只畫一次](marine.tsv)。

## 其他河口的繞行篩查

[航次清單](services.tsv)中，88 條常設海運有 53 條經過登記的河口引道，142 條探索有 15 條經過珠江探索口門。其餘 162 條無此類引道，未把整條遠洋航線當作河口。按[九組口門](../../../tools/map-556/mouths.json)固定分段端點和河海交點，對各段以 5% 為步長試算 21 種收束程度。逐格排除碰陸、對角斷水、回環及低於最小留距的候選，再核對四季核心、全域及近景。

| 口門 | 試算可省公里 | 比例 | 主要位置 |
| --- | ---: | ---: | --- |
| 淮水 | 11.68 | 6.99% | 內河約 11.65 公里 |
| 遼水與玄菟支流 | 11.11 | 5.68% | 外海約 9.21 公里 |
| 長江 | 10.50 | 6.65% | 內河約 9.23 公里 |
| 錢塘江 | 9.24 | 5.08% | 內河約 6.91 公里 |
| 渤海北汊 | 8.61 | 4.93% | 兩段內河合計約 6.79 公里，保留原線 |
| 濟南 | 2.85 | 2.60% | 未達 3% |
| 珠江 | 0.14 | 0.37% | 未達 1 公里及 3% |

上述均為局部幾何試算，尚未調整共用線、核定水深、潮汐或重新分配其他服務。八個在用口門的實裝軌跡及畫線都通過檢查。渤海南汊另試過進一步拉直至 151.37 公里，在春季核心及秋冬全域總覽各遇 3 個非水面採樣點，已排除。實裝綠線在四季均無此問題。

新河至右北平的預留引道有 33 個穿格區間落在陸地，四季近景各有 47／518 個取樣不符水面。無航次使用該段。兩側現行海線均在水上，啟用引道前應先校正。

[口門結果](mouths.tsv) · [各段](sections.tsv) · [所有試算](trials.tsv) · [GIS、畫線與四季](surfaces.tsv) · [水面連續](channels.tsv) · [局部連通](local.tsv) · [港標](ports.tsv) · [30 期冰情](ice.tsv)

## 驗收與復算

[檢查記錄](checks.txt)含環境、原試線及原海圖雜湊。原試線已截取至第一個共用點，存入 [south.json](../../../tools/bohai73/south.json)。改線前的海圖與原分支輸出逐位元相符。兩汊五段共 1,403 個穿格區間均在水上。49 個地圖腳本、31 項 Python 測試、30 期涉冰海路 2,340 個方向通過。網頁包核對 26 個前端與素材檔及 7 個 Python 模組，版本欄為打包時的基準提交。遊戲畫面使用 Chromium 1580 × 910 和 844 × 390，對照圖另測 1190 × 808 和 390 × 844，未用實體手機。

第一次共線測試多計一個描繪識別碼，改為由首條可見航線繪製共用尾段，原斷言保留。回讀測試的舊開局選項改為省略未啟用欄位。對照圖輸出改用原生整數座標。三項均已重跑。全域道路原有第 480 號路 0.020688 圖上單位岸邊偏差仍保留，未改路。

在倉庫根目錄使用既有測繪快取、Rust 核心及瀏覽器測試依賴。先核對 [SHA-256](SHA256SUMS)，復算時僅重建本輪派生資料。

```sh
set -e
source tools/map-502/env.sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
export PYTHONPATH="$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$NODE_PATH"
b=build/bohai73
mkdir -p "$b"
shasum -a 256 -c docs/verification/bohai73/SHA256SUMS
python3 tools/gis/physical.py before
python3 tools/bohai66/measure.py --check
python3 tools/bohai73/compile.py --check
python3 tools/map-555/compile.py --check
python3 tools/bohai66/check.py
python3 tools/bohai66/check.py --current
python3 tools/bohai66/water.py
python3 tools/punjab/check.py --roads
python3 tools/bohai73/mouths.py
python3 tools/bohai73/timing.py
python3 tools/map-555/audit.py
node tools/bohai66/ink.cjs "$b"
node tools/bohai73/preview.cjs
bash tools/map-545/check.sh
python3 -m unittest test_remake_bohai test_remake_terrain_fields test_remake_historic_roads test_remake_survey_march test_remake_coastal_ice
python3 -I -S -B game/build_web.py --output "$b/site"
python3 tools/bohai66/bundle.py "$b/site"
python3 tools/gis/physical.py after
```

驗證預覽時，在另一終端以 `python3 -m http.server 19073 --bind 127.0.0.1 --directory build/bohai73/site` 啟動本地靜態站。以 `node tools/bohai66/views.cjs http://127.0.0.1:19073/ after build/bohai73/shots-full full` 擷取全域畫面，再把末兩個參數換成 `build/bohai73/shots-core core` 擷取核心畫面。
