# 旁遮普五河、物產分布與漢廷開局

對照為 `54fef0f3d7d6dbdee3319052b19f628966e1f32b`，開發分支為 `codex/kushan-crossings-products`。本輪校正河面、渡口與新局通行時間，增加物產篩選。劇本歸屬、礦藏、庫存、交易及產量未改動。[地圖開發規則](../../map-development.md#道路跨河規則)適用於域內外所有道路。

| 拉維河與比亞斯河原圖 | 恢復後，同一範圍隱藏道路 |
| --- | --- |
| ![舊圖兩條河槽中斷](before.jpg) | ![修復後兩條河槽連通](after.jpg) |

[實機開啟道路及津渡](punjab.jpg) · [鹽場分布](salt.jpg) · [窄螢幕日文版](mobile.jpg)

## 先恢復水文，再定津口

舊水面在兩處路口已經中斷。5.48 的 `protect()` 保留道路和渡口附近的舊水陸像素，後續加寬沒有修復這兩處。隱藏道路也能看到缺口。本次無法由舊資料判定缺口最早在哪一版產生。

先按現有 5.54 派生水面，在旁遮普窗口（左上 29、511，寬 75、高 68，每單位 8 格）獨立還原河道。使用封存的 Natural Earth 1:10m 河心線及 5.48 寬度模型，將每條河的 129 個取樣點保存於 [channels.json](channels.json)。[局部水面](punjab.tif)不讀道路，只補入缺失水格。這是現代地理資料支持的遊戲推定，五處津口沒有逐一對應到公元二世紀的遺址。

| 河流 | 原圖上下游局部連通 | 模型全寬（1/32 單位） | 補回水格 |
| --- | --- | ---: | ---: |
| Jhelum | 是 | 63 | 63 |
| Chenab | 是 | 63 | 87 |
| Ravi | 否 | 46 | 180 |
| Beas | 否 | 53 | 136 |
| Sutlej | 是 | 70 | 270 |

- 水面只增 736 格，原有水格減少 0。每條河在本地窗口用四鄰接檢查上下游，全部河心樣本須在同一水體。另由外海回溯五個渡點。GIS 的 645 點及四季近景、兩種總覽的 7,740 個解碼樣本全部通過，無缺樣。詳見[各河取樣](probes.tsv)。
- 保持道路 520 的原折線，偏移上限為 0.0000001 地圖單位。只在岸線插入分段點。五段過水均超過設渡門檻 1.1。逐格比對主圖 569 條道路，共 1,092 段陸路和 523 段涉水。江夏 480 與 324 共用舊落點，陸端接觸一個岸格 0.020688 單位。僅保留此一位置小於 0.021 的舊偏差，其他新偏差一律失敗。
- 最初直接比較有損 WebP 邊緣時出現編碼差異。改為要求重畫前後原始 RGB 外三列和三行逐像素相同，並檢查各邊解碼後平均絕對誤差小於 2 級，最大 1.210。同步複驗 5.54 四處水系與 5.64 廣信窗口。[繪製](render.txt) · [逐檔摘要](assets.tsv) · [逐格與解碼報告](check.txt)
- [30 個全域劇本](openings.txt)每期比較 801 條含變體的路線，共 24,030 對，沒有未配對項。每期只有 `taxila:mathura:land` 改變，兩向均為 902.3 公里，渡河由 2 次改為 5 次，基準行程及三月試算由 33 天增至 36 天。新全域局用第三版路網，舊存檔按原摘要載入舊耗時，地圖一律使用修復後的河面。劇本、全域版本、速度規則或勘察版本改變時重新計價，預覽與同版讀檔沿用已建路網。未新增換旬結算。

## 物產地圖

184 年二月漢廷全域新局，種子 18402，啟用礦冶。地圖下方可選整類或單品，一覽與地圖互相同步。場址按實際地點標示，城市按符合條件的行政區著色。

| 篩選 | 城數 | 獨立場址 |
| --- | ---: | ---: |
| 礦場與鹽場 | 44 | 58 |
| 金屬礦產 | 35 | 45 |
| 鹽場 | 12 | 海鹽 6、井鹽 4、岩鹽 2、池鹽 1 |
| 畜產 | 75 | 以城區表示 |
| 地方原料 | 182 | 以城區表示 |
| 工藝與造船 | 98 | 以城區表示 |

同城可有多類物產。單項與整類共用當期的城區查詢結果，切換劇本、有效城池或遊戲修訂才重新整理。[瀏覽器記錄](browser.txt)校驗各分類城數、場址 ID、一覽切換、中日文、窄螢幕、五渡及遊戲修訂不變。初測退出全螢幕時定位逾時，改用面板內的退出按鈕後完整重跑。打包記錄的提交值是修改前基準，另列實測包內容摘要。

## 184 年二月的漢廷

[實際開局讀數](openings.txt)取玩家新局的城池歸屬及當期顯示名。普通圖漢方直控洛陽、長安、鄴、陳留、廣陽、朔方、五原、雲中、東萊、琅邪、泰山、玄菟、梁國、彭城、右北平，共 15 處。全域另有西域長史府，共 16 處。

遊戲把朝廷可直接調兵收稅的地區與地方官、獨立勢力和空白城分開。考證時還須考慮漢朝郡國建制與各月的實際戰況。例如[《後漢書·郡國志一》](https://zh.wikisource.org/zh-hant/後漢書/卷109)的司隸還列河內、河東、弘農、左馮翊與右扶風。[《郡國志五》](https://zh.wikisource.org/zh-hant/後漢書/卷113)載廣陽郡薊為刺史治所。[《孝靈帝紀》](https://zh.wikisource.org/zh-hant/後漢書/卷8)載二月起事、三月京師設防、四月廣陽黃巾殺刺史與太守。四月事件不能證明二月張角已據薊。[《西域傳》](https://zh.wikisource.org/zh-hant/後漢書/卷88)記班勇屯柳中的先例，未據此推定 184 年二月的具體駐軍。

## 復算

在含對照提交的獨立工作樹中執行。按 [5.54](../map-554/README.md) 備妥 5.48 地形、5.53 氣候、5.54 水岸和繪製快取，另備 5.07 高程及專案瀏覽器測試環境。原始地理封存前後均核對 2,897 個物件。重畫會重建遊戲派生資料，使用本輪的工作樹，避免覆蓋後續版本。

```sh
source tools/map-502/env.sh
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/build/m325/node_modules" PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c docs/verification/punjab/cache.sha256
python3 tools/gis/physical.py verify
b=build/cross/control
mkdir -p "$b"/{spring,summer,autumn,winter}
cp build/m554/survey.h "$b"
sed 's@build/m554/@build/cross/control/@g' build/m554/draw.cpp > "$b"/draw.cpp
clang++ -std=c++17 -O3 -ffp-contract=off -Itools/map-512 -Itools/map-548 -Itools/map-553 "$b"/draw.cpp -o "$b"/draw
"$b"/draw 72
python3 tools/punjab/derive.py --sources --draw
node tools/punjab/tiles.cjs
python3 -u tools/punjab/check.py
python3 tools/punjab/openings.py
python3 tools/gis/physical.py verify
shasum -a 256 -c docs/verification/punjab/SHA256SUMS
```

省略 `--sources` 可使用封存的河心取樣。只檢查已安裝檔案時，可直接執行下列[地圖](maps.txt)、[行軍與存檔](python.txt)和瀏覽器測試。

```sh
bash tools/map-545/check.sh
PYTHONPATH=source:tests python3 -B -m unittest test_remake_survey_march test_remake_world_campaign test_remake_march_preview test_remake_river_routes test_remake_river_network test_remake_mining test_remake_web_build test_remake_browser_runtime test_remake_view_transport
python3 -B game/build_web.py --output build/cross/site
(
  python3 -m http.server 8954 --bind 127.0.0.1 --directory build/cross/site &
  server=$!
  trap 'kill "$server"' EXIT
  node tools/punjab/browser.cjs
)
```
