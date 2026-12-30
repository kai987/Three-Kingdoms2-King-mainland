# 勢力與城池共邊柔化預覽

[桌面](start-1440.jpg) · [手機](start-390.jpg) · [原線對照](trace.jpg) · [山地折角](bend-1440.jpg) · [觸控近景](bend-390.jpg) · [永昌](yongchang.jpg) · [遼東灣](liaodong.jpg) · [東萊](donglai.jpg) · [全域](all.jpg)

本機服務開啟後，使用 [互動地圖](http://127.0.0.1:18837/) 或 [交趾與興古的對照視角](http://127.0.0.1:18837/#v=50&x=839&y=833&z=48&raw=1)。可選 30 個劇本的核心與全域開局。滑動、方向鍵調整及點選刻度都會同步更新城池、勢力著色與外框。「按住看現行」放開後還原選值。「複製連結」保留百分比、開局、範圍、圖層、疊線及視角。複製的本機網址須在同一部電腦使用。

## 系數定義

沿用[既有四檔比較](../han-autonomy/README.md)的量尺。0% 直接採用 GIS 折線，100% 直接使用遊戲當前的貝茲控制點。中間每 1% 以原線等弧長樣本 P 和已受岸線限制的平滑樣本 S 計算 P + (S − P) × 百分比，再按 5.58 的誤差門檻 0.045 擬合三次曲線，控制點量化至 1/64 單位。採樣間距 0.125、內陸及近岸的高斯 σ 15 和 3.4、位移限制參數 0.85 和 0.19 維持不變。65% 是本頁預覽起點。

* 直接讀取開局目錄及遊戲分期共邊。只匯出邊界檢視所需的城名、治所、歸屬、題名、填色、外框及界河。採用遊戲同月份總覽與近景圖，無道路、港標、軍隊及在途資訊。本頁沒有進行中存檔的易主資料。
* 同一係數按弧號擬合一次，兩側反向使用。切換視角、縮放、圖層時複用。只有係數改變才丟棄中間值，端點表保留。換開局重新取得城池和勢力，延遲回應不覆蓋新開局。點選沿原線，界河沿用實裝分段。介面不回寫遊戲及地理資料。

## 驗收

[基準與門檻](plan.json) · [來源](inputs.sha256) · [派生輸出](derived.sha256) · [分期核對](verified.json) · [係數](check.log) · [拓撲](topology.log) · [瀏覽器](browser.json) · [地圖回歸](maps.log) · [地理快取](physical.log)

* 60 組、10,862 個城池樣本。逐一復原原線點選路徑和現行著色路徑，另比對勢力實線與河界。未匹配 0。812 條有控制點的弧共 400,499 對樣本，101 檔共 82,012 次端點檢查。50% 和 75% 的 798 條共用弧均逐值對上舊表。另 14 條為擴圖區域補入，現行版全部 812 條對上。
* 開局實際出現 780 條可調弧及 563 段固定線，未使用的 32 條表項不列作開局樣本。曲線以弦誤差上限 0.001 展平，各檔檢查自身和同圖可能相交的線段。共 248,552 組候選對，無線內部交叉，容許共用端點。正式 GIS、城址、格網、水面及遊戲程式均保持原狀。
* 首輪檢出放大後外框隨之增厚，改在被引用的路徑鎖定筆寬。離線 SVG 路徑在瀏覽器未命中漢中，改由原線建立 Path2D 判定。320 像素下精簡兩端文字，解決刻度重疊。最終以 Chromium 在 1440、390、320 像素驗證拖動、縮放、觸控、選城、切換圖層和連結回讀。手機尺寸使用瀏覽器模擬。

## 復算與啟動

從專案根目錄執行。Python 3.13、Node 24、Playwright 1.64.1。樣本產生使用 NumPy 2.2.2、SciPy 1.15.2、OpenCV 4.13、Rasterio 1.5.2。拓撲驗證使用 Shapely 2.1.2 及 NumPy 2.5.5。以下沿用本機已有的兩組套件路徑，其他環境可指向對應套件。

```sh
export PYTHONPATH=source PYTHONDONTWRITEBYTECODE=1
mkdir -p build/border-slider build/han-autonomy
shasum -a 256 -c docs/verification/border-slider/inputs.sha256
python3 tools/border-slider/openings.py
node tools/border-slider/compile.cjs
PYTHONPATH=build/han-autonomy/gis python3 tools/border-slider/samples.py
shasum -a 256 -c docs/verification/border-slider/derived.sha256
python3 tools/border-slider/serve.py
```

資料已備妥時僅需啟動最後一行。在另一個終端執行驗收。

```sh
export PYTHONPATH=source:tests:tools/economy-balance PYTHONDONTWRITEBYTECODE=1
PYTHONPATH=build/han-autonomy/gis python3 tools/han-curves.py
node tools/border-slider/check.cjs --geometry
PYTHONPATH=build/ui33/deps python3 tools/border-slider/topology.py
node tools/border-slider/browser.cjs
bash tools/map-545/check.sh
python3 tools/gis/physical.py after
shasum -a 256 -c docs/verification/border-slider/SHA256SUMS
```
