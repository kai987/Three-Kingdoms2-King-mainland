# Map 2.5　區域地貌重繪

[完整底圖](../game/assets/map-regions.webp) · [北方局部](verification/map-25/north.png) · [全螢幕戰役](verification/map-25/campaign.png) · [觸控](verification/map-25/touch.png) · [驗收與重建](verification/map-25/README.md)

## 從河北向西看

在常山附近向西移動鏡頭，可以依次看到冀中平原、太行山、汾河谷地和呂梁山。越過黃河向陝北走，地表轉成黃褐色，平緩的塬面被深淺不同的溝谷切開。向北看薊附近，燕山沿北側延展，南面仍是低地。

| 區域 | 地圖上的處理 | 參考 |
| --- | --- | --- |
| 冀北、冀西與河北平原 | 山地收在北側燕山和西側太行。由山麓過渡到低地，信都、河間周邊保留平原。 | [河北省文化和旅遊廳，河北自然地理解讀](https://whly.hebei.gov.cn/c/2019-05-09/557248.html) |
| 晉中、晉西 | 以汾河現有河道校準谷地，保留太行、呂梁兩列山脈之間的盆地。 | [呂梁市自然地理](https://www.lvliang.gov.cn/zjll/llgl/zrdl/) |
| 陝北、隴東 | 依局部起伏區分塬面、長梁、圓丘與陰影中的溝谷，減少連片尖峰。 | [中科院地理所，塬、墚、峁](https://igsnrr.cas.cn/cbkx/kpyd/dlzs/land/202009/t20200910_5692578.html) |
| 關中至巴蜀、江漢和下游 | 區分渭河低地、秦嶺、漢中、龍門山與成都平原，減少下游平原上的山紋。 | [全圖高程取樣](verification/map-25/audit.json) |
| 西部、東北、南方與海島 | 高山、荒漠、草原、林地依高度和起伏分色。臺灣、海南、呂宋按原圖各自的比例對位。 | [投影控制點](../game/build_regional_relief.py) |

## 漢末至三國的取捨

現代高程提供大尺度地勢。河道、湖泊、海陸採用戰役已有的水系和格網。渤海西岸到萊州灣沿用[專案的漢代古岸線概化](../game/config/water-corrections.json)，其依據為[程鵬等關於海岸線演變的研究](https://opaj.napstic.cn/periodicalArticle/0120250601321751)。保留既有黃河下游走向，不從現代高程匯入海岸或新河口。

29 篇劇本共用一張背景。遊戲座標有局部拉伸，少數城標與地理參考有偏移，例如河東不宜作為河岸定位基準。沒有逐年復原改道、沖積、植被、耕地、聚落和古代海拔。圖上色彩與明暗用於辨識地貌。地表繪製不參與疆域、行軍、道路通斷、災害、收成或存讀判定。本版不切換四季。

## 繪製和載入

1. [投影程式](../game/build_regional_relief.py) 讀取 [49 張已固定雜湊的 Terrarium 數值圖磚](../game/map-source/elevation-tiles.sha256)，將高程對齊 1352 × 1024 世界座標。200 年劇本的 158 個城標取 146 個，加上 48 個人工控制點。略過的 12 個 ID 列於 `SKIP`。採平滑徑向基底函數，另校準汾河與三座島嶼，缺少任一陸地高程即停止。
2. [離線繪製程式](../game/render_regional_map.cjs) 以高程差、坡向、脊谷和局部色調塑造地表。生成的原畫僅提供田地、草地、沙礫、森林及岩石筆觸。海洋遮罩由 `map-relief.js` 取得，河湖取自未繪道路和城標的 `hydrology-ground.png`。各水域均依原格網對位。
3. 顯示用 WebP 為 2704 × 2048，每個世界單位對應兩個顯示像素。道路與城標獨立疊加。載入失敗沿用原路網圖，解碼成功才切換並移除舊遮罩。主地圖和運輸預覽共用素材，遊戲不讀取圖磚或執行高程計算。
4. [建置](../game/build_web.py) 驗證[來源及成品紀錄](../game/map-source/regional-render.json)，將成品 SHA-256 用於瀏覽器快取。修改城標、高程來源或水系時，先重建高程，再繪製底圖並執行[驗收](verification/map-25/README.md)。

### 高程資料

[Mapzen Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/) · [Terrarium 編碼](https://github.com/tilezen/joerd/blob/master/docs/formats.md) · [資料來源與署名](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)

Mapzen Terrain Tiles. SRTM and GMTED2010 data courtesy of the U.S. Geological Survey. Global ETOPO1 terrain data from the U.S. National Oceanic and Atmospheric Administration.
