# 珠江下游、分期共邊及油畫地圖

[實機對照頁](index.html)可離線開啟。對照為 20ebd337858624f0d09f900901f7f45c5665a195。[驗收計畫](plan.md)與[原始對照指紋](baseline.sha256)保留初始範圍。按地圖開發規則復算乾地鄰接後，發現兩組互市接壤資料須跟隨 GIS 更新。只同步這兩組地理資格，未改報價、經濟結算或存檔結構。

## 珠江核查

[疊圖](pearl.svg)的青底為現用水面，金線為遊戲航線，紅線取自原封存的 HydroRIVERS 亞洲版。取東經約 111.65 至 114.58、北緯 21.4 至 23.8，按 NEXT_DOWN 沿五條下游河段追至各自終點，每 1/8 地圖單位取一點，包括終點。西江、北江下段共線，不能累加成互不重疊的長度。

|樣線|落在遊戲水面|總樣點|最近水面距離大於一地圖單位|
|---|---:|---:|---:|
|西江|331|530|175|
|北江|172|357|159|
|東江|0|180|174|
|流溪河|78|86|0|
|潭江|0|120|120|

現代下游水系與遊戲確有差異。西、北江合流後往南的汊道在格網提早收束，番禺東側缺少相應的東江下游段。舊版[河口線](../../../tools/map-421/water.py)以高程約束補入番禺至近海的通道，[目錄](../../../tools/map-422/catalog.py)未確定同期各分口位置。現代三江八口可參見[中國科學院地理資源所](https://www.igsnrr.cas.cn/cbkx/kpyd/zgdl/cndm/202009/t20200910_5692354.html)，古海灣與洲島環境見[廣州市政府資料](https://www.gz.gov.cn/zlgz/whgz/content/post_9196337.html)。本輪僅核對，未補造古河汊。命中比例只能衡量現代參照樣線與遊戲的空間差異。

[分季統計](pearl.tsv)及[未命中樣點](offsets.tsv)保留原結果。ocean_connected 是樣點最近水格經四鄰通達海域的數量，不能據此判定缺失河段本身通海。GIS 使用全圖外海種子，色圖使用視窗東南角海水。實裝季節色圖沿用 5.54 的紅綠藍閾值，陸地反光可能誤判。

[航道另驗](shipping.tsv)從西江段接入珠江口段，按 1/32 單位取樣。GIS 和四季兩種總覽的 2,582 點全部落水通海。近景春夏秋冬分別有 6、4、8、6 點偏離色彩水面一像素，最近水格全部通海。未改河寬、水面、航道或岸線。[道路核查](roads.log)保留既有 480 號道路岸邊的次像素接觸，未擴大例外範圍。

## 分期區界與商路

[後漢書郡國志](https://zh.wikisource.org/zh/後漢書/卷112)將壽春、合肥列在九江郡下，合肥為縣級侯國。保留兩城可操作，將淮南北部腹地劃回壽春，合肥保留南淝河谷與巢湖方向。依[山東省志](https://shandong-chorography.org/database/a/section/20/article/156/)，南北貫通運河開鑿於元代。北段用 40440933 河谷的控制點，南段依分水嶺及後期城陽轄境分期推定。未新增運河。面積為遊戲格網估值，沒有精確到縣的當年實測界圖。

|劇本|合肥 km²|壽春 km²|
|---|---:|---:|
|184 年 2 月|10,266|19,823|
|208 年 10 月|10,696|18,033|
|234 年 2 月|6,755|10,549|
|263 年 5 月|6,755|12,536|

[逐期面積](areas.json)、[地理輪廓](districts.geojson)與[共邊差異](changes.json)同源。30 劇本分別驗證城點、反向引用、乾地差集、格網唯一歸屬與區域聯集。各組新增縫隙及重疊均為零。保留 75% 柔化，另驗 [0 至 100 全部檔位](topology.log)，含核心與全域 60 組。中間重算曾發現後期 993 與 772 雙重描邊及預覽曲線仍引用舊版，已改為共用 772 並讓預覽跟隨分期曲線。[地圖回歸](maps.log)含 43 組腳本、6,580 城點及 60 次易主檢查。原 186 筆航道接觸中，409 改陸界，735、952 的西段移到 1147、1148，保留 185 筆水面對位。另核對 11 個歷史縫隙及實裝檔。

[互市](markets.tsv)重算 30 期。北海、東萊原本僅前八期接壤，現為三十期。廣陵、九江新增前二十一期。互市仍要求實際陸路、可通商關係和雙方控制，沒有增設任何道路。目支與伽倻仍按原存檔版號獨立啟用。

## 油畫與貨市

原來油畫層以六張小景取樣，放大時還繼承像素化顯示。等距圓柱改為一次繪出 4,368 × 4,200 全域地貌，以全圖高程、坡向、植被色及水陸遮罩決定顏色與筆觸。蘭伯特按獨立遮罩投影。兩版受保護水岸著色均為零。四季高精度底圖按需載入，保留獨立疆界、道路、城旗與命中區。油畫層由程式合成，沒有使用生成圖片取代地理資料。新局沿用所選劇本畫作，精簡邊飾、加強選中章節，近景區域點縮至螢幕固定大小。[樣式](views.log)實測壽命左框為 0、平滑取樣、無橫向溢出。[切換實測](switch.json)含 1440、390、320 像素寬各兩種語言。

[戰役實測](campaign.json)在獨立服務啟動 234 年 2 月蜀漢全域完整經營，測試軍議的貿易運輸及貨市比價。成都農具採購及銷售均沒有報價，糧食採購 84 筆，同一來源可有不同方案。廣漢調入 100 糧運費 2 金、7 日。只查價，未下單。運送、阻路、付款、民市與生產另以測試核對。三組分別 [30](trade-final-1.log)、[52](trade-final-2.log)、[56](trade-final-3.log) 項通過。

首次回歸的九州地震舊測試在[未改動基線](baseline-kyushu.log)也失敗。種子 1164，208 年不彌現有 4,600 人，烈度六、整備 40，按 4600 × 20 × 74 ÷ 1000000 向下取整為 6 人，原斷言基於舊人口 5,400 的 7 人。補驗留城 4,594 人與待安置 6 人，災損算法未改。首次戰役服務未就緒時連線失敗，重試先等本機服務開始監聽，再在新局執行。

## 復算

從專案根目錄執行。依[原始地理封存](../../../gis/baselines/physical-v1/sources.tsv)、[油畫工具](../oil-ui/README.md)及[舊岸線](../shore/README.md)恢復亞洲河網、高程快取及建置相依。Python 3.13，NumPy 2.2.2，Shapely 2.1.2，Rasterio 1.5.2，Fiona 1.10.1，OpenCV 4.13，SciPy 1.15.2，Node 24.18.0，Playwright 1.64.1，libwebp 1.6.0。校驗原始對照指紋時須在原提交進行。新一輪的計時、瀏覽器版本及截圖可能因平台而變動。建置收據中的 commit 是打包時的基線，修改後檔案以實際內容雜湊核對。

```sh
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:tests:tools/shore:tools/map-558
mkdir -p build/river-oil build/shore build/han-autonomy
python3 tools/gis/physical.py before
python3 tools/river-oil/hydro.py
python3 tools/shore/valleys.py
python3 tools/shore/markets.py --write
python3 tools/shore/markets.py
sh tools/oil-ui/relief.sh
python3 tools/border-slider/openings.py
node tools/border-slider/compile.cjs
python3 tools/border-slider/samples.py
python3 tools/han-curves.py
node tools/border-slider/check.cjs --geometry
python3 tools/border-slider/topology.py
bash tools/map-545/check.sh
python3 tools/punjab/check.py --roads
python3 -I -S -B game/build_web.py --output build/river-oil/web
python3 tools/shore/audit.py build/river-oil/web
python3 tools/river-ink/audit.py build/river-oil/web
node tools/oil-ui/check.cjs build/river-oil/web
python3 -m unittest test_remake_coastal_passage test_remake_industry
python3 -m unittest test_remake_food test_remake_mining test_remake_city_revenue
python3 -m unittest test_remake_production_trade test_remake_grain_market test_remake_regional_market test_remake_island_weather test_remake_grain_delivery
python3 tools/gis/physical.py after
```

如無 build/shore/owners.js，先在獨立工作區執行 tools/shore/openings.py 並取回該檔。另開兩個終端分別啟動靜態目錄和空白戰役服務。等待兩者開始監聽，避免觸動進行中的遊戲。

```sh
python3 -m http.server 18858 --bind 127.0.0.1 --directory build/river-oil/web
python3 -I -S -B game/serve.py --port 18866
```

```sh
node tools/river-oil/views.cjs http://127.0.0.1:18858/ after
node tools/oil-ui/verify.cjs http://127.0.0.1:18858/ build/river-oil/verify
node tools/oil-ui/campaign.cjs http://127.0.0.1:18866/ build/river-oil/probe
shasum -a 256 -c docs/verification/river-oil/SHA256SUMS
```
