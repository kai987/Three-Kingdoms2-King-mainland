# 滹沱河與漳水原寬復原

[凍結範圍](plan.md) · [來源摘要](inputs.sha256) · [地圖回歸](maps.txt) · [實裝檢查](checks.txt) · [輸出摘要](SHA256SUMS)

對照版本為 `59c0f97301d9dcdde07900e08e5d196a24129c2d`。開發分支 `codex/river64` 保留原分支上的交易試驗設定。核對時遠端 main 為 `f8eba4b3467745a682cad26ad4e9bf3e007d53ab`。本次只改河北水面及與其直接相接的地圖資料。

| 279 年 11 月 | 原圖 | 修訂 |
| --- | --- | --- |
| 河北 | ![河北，改前](before-hebei.jpg) | ![河北，改後](after-hebei.jpg) |
| 真定 | ![真定，改前](before-changshan.jpg) | ![真定，改後](after-changshan.jpg) |
| 河間 | ![河間，改前](before-hejian.jpg) | ![河間，改後](after-hejian.jpg) |

另見[關閉陸路](after-hebei-off.jpg)及 [844 × 390 橫向瀏覽器視窗](after-zhang-mobile.jpg)。以上為本地遊戲畫面，行動尺寸採 Chromium 模擬。

## 兩條河的寬度

此前河網把部分通航的整條水系套用 1.5 倍河寬。現在從 [4.23、4.25、5.00 的四層裁片](masks.tif)和 5.54 實裝格網復算，只剔除這兩條河獨有的加寬帶，補回原寬河床。保留天然水域、交匯水系及昌亭以下的衡漳。原始地理封存及舊版驗收資料未改。

| [上中下游](reaches.geojson) | 舊名義寬度 | 新名義寬度 | 滹沱河實測中位數 | 漳水實測中位數 |
| --- | ---: | ---: | ---: | ---: |
| 上游 | 3.15 | 2.10 | 3.594 → 2.375 | 4.016 → 2.766 |
| 中游 | 3.825 | 2.55 | 4.406 → 3.281 | 3.844 → 2.531 |
| 下游 | 4.50 | 3.00 | 4.344 → 2.906 | 4.359 → 2.906 |

單位為遊戲圖距。每隔 0.5 圖距沿河心法線取樣，兩端各留 2，單側探測至 4。真實水面保留彎道、天然寬段和匯口，實測會偏離名義值。[78 組剖面](widths.tsv)全部變窄。新格網移除 15,855 個加寬格，恢復 741 個原寬水格。真定附近原有 32 個河心採點落在乾地，現在全部落水。

## 渤海為何繞北口

[200 年 1 月原圖](before-bohai.jpg) · [同一視角複查](after-bohai.jpg) · [實際航次與停靠點](routes.json)

圖中南汊 `941,165:992,184` 有 73 個測繪點，區界也有沿用這段線形。遊戲按航次登記的分段畫航線。全部 10 條渤海常規海運經 `941,165:956,135` 接 `956,135:993,155`，在北口轉海線。南口外的 `bohai@992,184` 只供 17 條探索航次停靠，沒有一條航次採用南汊內河段。兩口水面均連海。保留原航次、海程、泊位與通航條件，以上描述僅適用於遊戲路網。

## 驗收和調整

- [局部連通](local.tsv)與[通海檢查](channels.tsv)覆蓋 GIS、四季近景、核心及全域總覽。13 條檢查線 × 13 個視圖共 104,143 次採點。各段在河心兩側各一像素的走廊內四鄰連通，且都連入海水。另核對[實裝圖](assets.tsv)、[原畫接縫](seams.tsv)、[其他水系](other-windows.txt)、[油畫層](paint.txt)和[四季運河](canals.csv)。
- 初切時 279 年真定坐標落在恢復後的河床，舊點保留為地理參照，顯示點與五條道路接向南岸。首次跨期檢查發現真定至中山與代郡至太原有一對近重複津口，調整後共用同一渡線。120 組路網場景均無殘留。現有江夏第 480 號路在舊津口擦岸 0.0206883 圖距，與本次範圍無交集。
- [17 條道路](crossings.json)對固定水面重切。首輪疊加通水後的魯口渠發現河間舊港標距岸 0.835，改接通水前後共用的岸點，保留原水上泊位。[12 處港標](ports.tsv)開通及末期距岸均不超過 0.125。全圖 146 處註冊港標維持寬度 2.8。
- [30 期城區](districts.tsv)按不變的共邊重算 29 種區形的乾地面積，更新 52 格題名取樣。舊戰場索引維持不變。45 組地圖測試與 16 項 Python 測試通過。[網頁構建](build.json)使用上述對照版本加工作區變更，[打包抽檢](bundle.sha256)比對 47 份檔案。

## 復算

在倉庫根目錄執行。離線比對已提交圖檔只需第一組。完整重繪另需歷版勘察工作臺、5.07 高程、5.54 繪圖快取、Python GIS 套件、Clang、libwebp、Node.js、Sharp 與 Playwright。重建請在獨立工作區執行，roads.py 會讀取對照提交重新生成道路。

```sh
shasum -a 256 -c docs/verification/river64/SHA256SUMS
bash tools/map-545/check.sh
```

```sh
export PYTHONPATH=".:source:tests:tools/shore:tools/river-oil:tools/map-558:$PYTHONPATH"
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$NODE_PATH"
python3 tools/gis/catalog.py
python3 tools/gis/physical.py before
shasum -a 256 -c docs/verification/river64/inputs.sha256
# 已有 masks.tif 時可省略 --sources
python3 tools/river64/basin.py --sources
python3 tools/river64/render_tiles.py
sh tools/river64/control.sh
node tools/estuary/tiles.cjs build/river64
sh tools/oil-ui/relief.sh
python3 tools/river64/roads.py
python3 tools/river64/districts.py
python3 tools/river64/battles.py
node tools/rain36/render.cjs
python3 tools/river64/verify.py
python3 tools/river64/other_windows.py
python3 tools/punjab/check.py --roads
python3 tools/map-531/build.py --check
python3 -m unittest test_remake_canals test_remake_historic_roads test_remake_yangtze_headwaters
python3 game/build_web.py --output build/river64/site
python3 tools/shore/audit.py build/river64/site
node tools/oil-ui/check.cjs build/river64/site
python3 tools/gis/physical.py after
# 另開終端運行 python3 -I -S -B game/serve.py --port 18964
PORT=18964 node tools/rain36/verify.cjs build/river64/site
node tools/river64/views.cjs http://127.0.0.1:18964/ before
node tools/river64/views.cjs http://127.0.0.1:18964/ after
```
