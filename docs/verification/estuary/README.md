# 珠江水系、城區與商運

[拖動比較新舊地圖](index.html) · [南岸舊圖](before-loop-off.jpg) · [南岸新圖](after-loop-off.jpg) · [口門](after-delta-close.jpg) · [廣陵](after-guangling.jpg) · [實際訂單](ui.json)

[範圍和追加的西段驗收](plan.md)以 69b8fba773e2610f9abd68d0c324c416bdf6253f 為對照。原始封存和已驗收版均不回寫。[輸入](baseline.sha256)、[本版檔案](SHA256SUMS)及 [Web 包](bundle.sha256)分列。瀏覽器舊圖在同一介面載入對照版底圖、油畫層、道路和區界。無路圖另隱藏道路、渡口及航線向量。

## 蒼梧以南

舊水面在西江以南繞過山區，兩端均接幹流。依[雲浮市河流資料](https://www.yunfu.gov.cn/nyncj/zdht/zwgk/ghjh/content/post_377425.html)及封存 HydroRIVERS 的 NEXT_DOWN，羅定江在南江口、新興江在高要入西江。以兩條原線分別追蹤至匯口，移除跨山誤接。沿用蒼梧至南海的北側主航跡。支流從原河網中選取的起點畫起，不推定漢代各處精確發源點、水深或通航等級。

[派生水面](delta.tif)在 5.54 及廣信修訂上新增 22,595 格、移除 17,936 格，每地圖單位八格。[推定區、原河線及繪製範圍](inference.geojson)用 WGS84，遊戲座標轉換為 x = 26 × (經度 − 72)，y = 30 × (50 − 緯度)。先定水面，再沿原有走向切分道路 16、17、19、20、64、119、405，[起訖及原渡次](crossings.json)可逐條核查。[全路網檢查](rd.log)覆核 569 條道路，唯一既有例外是江夏 480 號路與 324 號路共用登岸點的 0.02069 單位擦岸，未改其容差。

[分水嶺驗證](divide.tsv)檢查 GIS 與四季的細節、核心及全域總覽。每版取羅定江及匯入段 1,478 點、新興江 869 點、蒼梧航道 1,949 點，均在水上且四鄰接海。南側 y=811 至 830 窗內兩支分離。誤連西臂 x=1014 至 1025、y=815 至 829 的 GIS 全乾，各版均無貫通水道。

[首輪失敗](attempts.log)及[診斷](alias.tsv)記錄了縮圖令幾個急彎取不到水色。支流簡化容差由 0.18 收至 0.09，繪圖半寬由 0.52 調至 0.70。第二輪夏季核心總覽有 78 個鄰水像素通過藍色判別，未南北貫通。圖像檢查改為檢查原西臂有無貫穿分量，同時保留色值計數。GIS 仍須全乾。兩支實際中心線樣點及通海不得缺失。

## 三角洲與區界

依 [Tang 等的兩千年前復原圖 6](https://www.mdpi.com/2077-1312/11/10/1986)與[廣州市的番禺資料](https://www.gz.gov.cn/zlgz/whgz/content/post_9196337.html)，在遊戲尺度重建番禺東南的海灣、西側潮道及洲島，保留十個離岸區塊。現代河網提供流向和河谷參照，不能直接給出三國某年的岸線。海灣控制點、島形與可見寬度屬推定。[疊圖](pearl.svg)和[偏差](offsets.tsv)保留現代線不吻合處。GIS 中西江現代樣點覆蓋 504/530，流溪河 78/86，北江、東江、潭江全部覆蓋。共用幹流不得重複計長。[四條局部通道](channels.tsv)與[既有航跡](shipping.tsv)共檢查 13 版，各版 2,582 個航跡樣點全在水上。另按 5.59 步距重測外海，232,566 個樣點無落陸。

- [岸段](arcs.json)記錄弧號、原點數、新點數和兩次平均取樣誤差。只改外沿及河口。沿法線搜尋零水位，避開河道共邊，保留接點，採每 0.1 單位取樣、距離封頂 1 單位。61 段改善，其中廣陵 402 號由 71 點增至 102 點，誤差 0.29172 降至 0.13892。33 號在低柔化比例及 1004 號原始輪廓的改稿出現自交，保留原線。
- [逐期郡界](districts.tsv)有 6,310 筆，重算 71 個幾何版本的陸地面積或輪廓。新增水扣除，退水補回。原始比例與非本次區域沿用舊面積。共邊反向、城點在區、無新增重疊，11 處既有縫隙和 185 個河道接觸有回歸。[核心與全域](top.log)覆核 60 次開局、10,862 個城點，複查柔化 0 至 100，預設仍為 75%。
- [河網比對](thin.tsv)覆蓋 847 組內陸共邊與鄰郡，對照原始流量欄至少 20 的 113,567 段河軸。逐弧報告距離和樣點數。近河不等於歷史上必以河為界。現有[合肥與壽春、北海與東萊的考訂](../river-oil/README.md)在[全部 30 期](epochs.tsv)成立，未依現代河道強改未確證的郡界。
- 標題與互市按 5.56 取樣，從 2 單位格中心東南方半單位方格的 16 個子格中取至少 8 個水格判水。補回 67 個乾格，更新 86 個水格，恢復蒼梧與高涼、蒼梧與南海的乾地相鄰。交易仍須滿足通行與市場條件。

## 交易規則

玩家在「商路」或「物產」選己方城池進貨、出售或查合同。無完整貨市的舊規則仍按已開啟的區域互市辦理。普通貨市支持單次、三、六、十二個月。以貨易貨、專用食品交易及使用運輸器具的單據限單次。每局至多十二份有效合同。首批即發，之後每三旬同一旬位再報價。採買按簽約到岸價上限，出售按最低貨款，逐筆扣一命令書。貨源、道路、資金、配額、勞力或命令書等條件不符便跳過當期，不積欠。任一城易主終止，解約不扣命令書、不撤回在途貨。舊存檔可無 contracts 欄位。

換旬在命令書更新後由 Campaign._complete_turn 處理，玩家和觀戰共用。每期只判一次，只有成功派出才使在途預留、庫存及人力索引失效。商隊標記隨戰役快照更新，按運單所在路段與已走天數定位，停運、回程和到貨讀同一筆狀態，點圖不推進結算。234 年蜀漢試局用廣漢至蜀郡的三個月供糧、解除續約及巴東向宜都的六個月售絲走完桌面和窄屏操作。[完整回歸](tests.log)與[交易和存讀相關測試](economy.log)是功能檢查，未用作多年經濟平衡結論。

## 復算

先核對對照工作樹的 [baseline.sha256](baseline.sha256)，再在有基準提交歷史的本版獨立工作樹操作。[圖 6](https://mdpi-res.com/d_attachment/jmse/jmse-11-01986/article_deploy/html/images/jmse-11-01986-g006.png)用於人工解讀，程式使用已列出的控制點。依 [5.54 重建](../map-554/README.md)準備 5.48 地形、5.53 氣候、5.54 繪圖快取，依 [5.64](../map-564/README.md)保留廣信疊層。依[雙畫風](../oil-ui/README.md)準備 5.07 高程。安裝專案瀏覽器測試及 Chromium，Node 24.18、sharp、libwebp、clang++，Python 3.13、NumPy 2.2.2、OpenCV 4.13.0、Shapely 2.1.2、SciPy 1.15.2、Fiona 1.10.1、Rasterio 1.5.2、Pillow。從倉庫根目錄執行，下列命令會覆蓋本版派生檔和測量紀錄。

```sh
export PYTHONPATH="source:tests:tools/shore:tools/river-oil:tools/map-558:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MAP_JOBS=2
mkdir -p build/estuary
python3 tools/gis/physical.py before
python3 tools/estuary/delta.py
python3 tools/estuary/render.py
node tools/estuary/tiles.cjs
sh tools/oil-ui/relief.sh
python3 tools/estuary/roads.py
python3 tools/punjab/check.py --roads
python3 tools/estuary/borders.py
python3 tools/estuary/review.py
python3 tools/shore/markets.py --write
python3 tools/shore/markets.py
python3 tools/estuary/verify.py
python3 tools/border-slider/openings.py
node tools/border-slider/compile.cjs
python3 tools/border-slider/samples.py
python3 tools/han-curves.py
node tools/border-slider/check.cjs --geometry
python3 tools/border-slider/topology.py
bash tools/map-545/check.sh
for t in command_books order_confirm strategy map_topics; do node "tests/test_remake_$t.cjs"; done
python3 -m unittest -v test_remake_supply_contracts test_remake_industry test_remake_granary_resilience
python3 -m unittest -v test_remake_production_trade test_remake_grain_market test_remake_regional_market test_remake_island_weather test_remake_grain_delivery test_remake_command_books test_remake_locales test_remake_message_locales
python3 -I -S -B game/build_web.py --output build/estuary/web
node tools/oil-ui/check.cjs build/estuary/web
python3 tools/shore/audit.py build/estuary/web
python3 tools/gis/physical.py after
```

用另一終端執行 `python3 -I -S -B game/serve.py --port 18872`，只對本機執行下列檢查。前後兩次均採同一測試入口。重建頁面時將兩組 loop、loop-off、guangling、delta-close 的 JPG 與 sign、caravan、phone、sale 四張實單截圖放到本目錄，再驗證頁面。瀏覽器記錄與測試耗時不作跨機器位元相同的要求。

```sh
node tools/estuary/views.cjs http://127.0.0.1:18872/ before
node tools/estuary/views.cjs http://127.0.0.1:18872/ after
node tools/estuary/ui.cjs http://127.0.0.1:18872/
node tools/estuary/compare.cjs
```
