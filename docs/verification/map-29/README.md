# Map 2.9 驗收與重建

[事前條件及複核意見](plan.md) · [遊戲內效果及史料](../../map-29.md) · [重現](verify.sh) · [輸入與產物校驗](SHA256SUMS)

基線為 `codex/map-2-8` 的 `a48e3492e88d1fe8fbafc9f78f44ee69b4ddff0b`。本版在同一工作樹延續該次地理校正，最新打包日誌的 Git 欄位指向本地中間稿 `6bc9b6bc`，工作樹包含第二次複核修改。[打包日誌](build.log) 記錄內容雜湊。所有測試只連本機，沒有用玩家帳號或線上存檔。

## 海岸、低地與水系

- [原始高程取樣與斷面](south.json) 使用解壓後的 1352 × 1024 公尺高程網格。卡加延、中央平原、紅河下游的樣點分別為 38、49、10 公尺。相鄰的中央科迪勒拉、馬德雷、三描禮士、越北山地分別為 1,595、572、1,110、833 公尺。這是單點對照，沒有將地圖格當作整個平原的平均高程。
- [初稿](southern-first.png) 的半島偏短。[第二次](leizhou-before.png) 拉長了半島，兩側向北凹入過深。參照使用者地形圖及 [Natural Earth 1∶1,000 萬海岸線](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-coastline/) 的 `ne_10m_coastline.zip`，SHA-256 為 `bfa04cdbcbef07ef90dfca1dabb48062eca29900a113df0f389303e255484017`。最新一輪改為依使用者提供的交州圖人工描錄，雷州、海南及珠江口三處都以遊戲座標 (588,949) 對應參照圖 (1379,691)，每像素 0.352 單位。海岸左端、西江口與遊戲原圖相接。沿 x=598，徐聞最南格為 y=904，海峽在 y=906、908、910 皆通。[實機近景](leizhou-matched.png)與[全景](leizhou.png)並列保留。對位數據按參照像素、遊戲座標、中間稿及新版至最近水陸格邊距離記錄。13 處平均距離從 11.39 降至 1.05，最大為 2.26。只衡量與參照輪廓的吻合，沒有把遊戲單位換算成實地公里。先前曾修圓[接縫版](leizhou-join.png)的西側轉角。[底圖](gulf.png) 以 `dwebp game/assets/map-regions.webp -crop 1704 2980 1700 1096 -o gulf.png` 匯出。
- 琉球島弧按臺灣中心向東每度 20、向北每度 22 單位投影。島岸以 Natural Earth 1∶1,000 萬資料概化，沖繩及奄美主島相對自身中心放大 1.2 倍，小島約 1.44 倍，最小圖斑按 2 單位格保留。按八重山、宮古、沖繩與奄美四處抽樣，皆為原海面上新增的島嶼。
- [臺灣本島](taiwan-strait.png)與基線依四鄰格逐點配對，1,086 個陸地格皆東移 12、南移 8，8 處海峽斷面都較寬。[泰東北](isan.png)在南部邊緣以北緯 17.5 度、東經 103.5 度為中心，每度 36 × 19.5 地圖單位。沙功那空與呵叻的低地樣點為 173、133 公尺，中間普潘山脈兩處為 413、405 公尺。為覆蓋外緣，原有 49 張高程圖磚追加同源的 `49-29.png`、`55-26.png` 和 `55-27.png`，共 [52 張](../../../game/map-source/elevation-tiles.sha256)。河流走向另參考 [Natural Earth 河流](https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_rivers_lake_centerlines.zip)，SHA-256 為 `ded71b01870855ccfe19b51f2ec14c9bb48fae23c0e9f3c11974d426433b5c38`。
- 重建資料在 [southern-29.json](../../../game/config/southern-29.json)。參考圖僅供比對。經人工取捨的控制點是可重建輸入，沒有聲稱能由現代海岸唯一推出古岸。[水系](water.json) 33 組附加河線、8 個湖泊。另以[河道控制點](../../../game/config/river-bends-29.json)覆蓋部分既有幹流，參考 Natural Earth 河網圖徵 553、697、721、746、764，以城池、峽口、渡口、匯流點及古海岸約束曲線。按來源 SVG 的河流分組移除舊線，保留重疊的湖泊與支流。輸出的範圍表同時記錄增、減及最終水面。地表、遮罩、橋梁和陸路高程採樣共用最終水面。重繪的 57 段遊戲內河航線在 15,522 個子格取樣點未發現穿陸。[位置](positions.json) 覆蓋 29 劇本、158 個城址，無漏配或城心落水，圖示中心至少相隔 26 單位。[疆域](border.json) 以獨立掃描線核對所有劇本的圖形，無空隙、重疊、染海、城址歸屬錯誤。
- [河流連通性](south.json) 依驗收網格八鄰域從金城、江陽、蒼梧水面分別搜尋。檢查黃河河套、晉陝、下游及渤海出口，漢中和襄陽水面與漢口、長江幹流及江口同屬一片連通水域，西江接到珠江口。僅檢查圖上河岸和水線，沒有改動原有 29 劇本的可通航資格、距離、流速或天數。
- [逐格測量](audit.json) 依實際解碼的 5408 × 4096 地圖抽樣 346,112 個格心。[季節遮罩](seasons.json) 核對四時水面不著色。[窄灣首測](inlet-first.json) 位於 (706,820) 的一格海水在波紋及岸邊平滑後顏色過淺。提高海面格心的最小海水覆蓋後，在相同藍紅差值門檻下錯置 0 格。另存[底圖重建](repaint.json)及[四時重建](reseason.json)的逐項雜湊。

## 道路、軍旗與存檔

- [計算結果](atlas.json) 列出 414 個不同陸路段端點對，其中 22 段採指定山口、渡口和海岸引導點，309 段沿舊線每 9 單位內取一斷面，在各側 8 單位內比較坡度、水面、城址、轉向和偏移。其餘短接線與既有指定橋面保留。顯示曲線離線產生。城池歸屬、封路、AI 或玩家行動都不重新尋路繪圖。改動海岸、高程、水系、城址投影或邏輯路徑後需重建。
- [實測航道及起伏](lanes.json) 固定同一地表與端點，按四分之一單位以下的間距採樣 155 段海路在修改區域的陸地格。每條路保留原邏輯身份。對 331 對陸路另取每段首個方向，累加沿線相鄰高程格絕對差。這是地表起伏指標，並非實際爬升量、歷史里程或行軍速度。226 段下降、72 段增加、33 段不變，合計由 976,711 降至 807,165。由原畫法的 71 段海路壓陸降至 0。航道核對僅限重新畫過的海岸。檢視[實機畫面](pearl-approach-before.png)還發現出海後西行的船繞回舊岸外，西江碼頭的接城道路橫切小灣。[修正後](pearl-estuary.png) 6 段西行航路從河口外分流，沿岸陸路走西岸，檢查離碼頭 2 單位以外不穿海。[橋面](bridges.json) 校驗包含橋面對齊與港口排除。
- [前版比對](catalogs.json) 從 Git 取出 29 個原始劇本，逐一比對舊雜湊，另驗證只改一年即拒絕。保留 513 條原有路徑的所有幾何和中轉記錄。新增兩條選項可單獨封閉、恢復。初次讀檔因目錄雜湊改變而被拒絕，現僅在已知幾何版本下重算移除兩條新增通道後的完整雜湊，按劇本快取，仍經完整性與遊戲狀態校驗。驗收未遍歷所有可能的舊行軍組合。
- 使用[前版劇本](fixtures.py)生成 219 年 7 月第 1、7、19、28 旬測試檔，與 [Map 2.6 原始對照](../map-26/samples.jsonl) 完全相同。桌面與觸控模擬以單一 Chromium 依序測試本機 Python 和靜態瀏覽器版。用[相同觀測程式](observations.py)核對[四季結果](observations.json)與每個客戶端。曾遇到[靜態桌面版](observations-static-desktop.json)重用開局冬季圖，少一次重複下載。保留這份樣本，允許相同圖重用，仍檢查所有圖片種類、狀態碼、各旬只載入當季圖、解碼尺寸、狀態與網路錯誤。
- 實際城框對 SVG 城郭圖像的外接矩形四邊量測，間距皆為 1 單位，容差 0.1。旗面採勢力色，寬 16 單位，邊塞據點沿用 0.75 比例。保留可點擊的 42 單位方框。[實際滑鼠懸浮](hover.png) 和 [開局列](ruler-portrait-centered.png) 使用遊戲截圖。局部鏡頭僅調整 SVG 視窗，沒有改動戰役。

## 測試紀錄

- [首次後端檢查](tests-first.log) 的一項失敗源於按 475 個道路實體檢查。兩條新增路徑核對為各一個獨立實體，補測封路的作用範圍及同旬解除。[後端回歸](tests.log) 165 項通過。南移及海岸修圓只修改顯示，另複驗[展示與靜態邊界](final-tests.log)。
- [首輪打包](build-first.log) 發現備用地表清單過期，按新路網重建清單，備用底圖本身不變。用[舊檔](desktop-first.log)確認拒讀後修正劇本兼容。初次[航道量測](lanes-first.json)顯示呂宋靠岸時穿過兩格陸地，已移接至岸外。珠江口加入島嶼後，長航線只適用海峽修正，會穿過河口島嶼。先插入進港水道再處理海峽後，逐段複驗。疆域單測曾直接把舊合浦座標傳給新版海岸，改為和實際頁面相同的顯示座標，另保留[原失敗](units-first.log)。
- [Node 檢查](node.log) 19 組。[靜態選單、地圖和互動](core.log) 每種裝置 4 項。四季與讀檔在[本機桌面](desktop.log)、[本機觸控模擬](touch.log)及[兩種靜態客戶端](static.log)各 1 項。觸控測試使用 Chromium 模擬 iPhone 13，沒有使用實體手機或 Safari。

## 重現

在此提交與完整歷史下，按專案測試文件安裝瀏覽器、Python 和 Web 依賴。執行 `sh docs/verification/map-29/verify.sh`。來源檢查不接觸遠端。若需從既有[圖磚](../../../game/map-source/elevation-tiles.sha256)重建高程，將已核對的本機目錄指定為 `DEM`，在倉庫根目錄依序執行下列命令。

```sh
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
node game/build_route_geometry.cjs --output game/config/route-geometry.json
python3 -B game/build_campaigns.py
python3 -B game/build_terrain_art.py
python3 -B game/build_map_relief.py
python3 -B game/build_atlas_water.py
python3 -B game/build_regional_relief.py "$DEM"
python3 -B game/build_road_atlas.py
node game/render_regional_map.cjs
node game/render_seasons.cjs
node game/build_map_bridges.cjs
python3 -B game/build_map_presentation.py
python3 -B game/build_web.py
```
