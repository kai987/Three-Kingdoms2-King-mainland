# V3.7.4　地圖分發、快取與手勢驗收

對照為 V3.7.3 的 `8e1a44f3e54fd83663a1b36363503ea0e42c3f7f`。固定[計畫與門檻](plan.json)、[資料樹](inputs.txt)及[兩版建置清單](manifests.json.gz)。測試機為 Apple M1 Pro，macOS 27.3.1，Chromium 156.0.8078.4，Python 3.13.16，Node 24.18.0。手機採 Chromium 的觸控與裝置像素比模擬。此處的幀率取自瀏覽器動畫回呼，無實機散熱、耗電、120 Hz 或行動網路測量。

## 靜態發行與清晰度

依 runtime/build.json 的 files 加總未壓縮發行目錄內各檔的原始位元組，不含清單本身。兩版皆為自足建置。由 9,479 個檔案共 3,254,131,897 B 降至 8,922 個檔案共 3,146,486,404 B，淨減 107,645,493 B（3.31%）。總量仍超過 3 GB。保留同一套原始 GIS、分期、四季圖、九檔解析度與存檔格式。

- 發行前先驗證原檔。只在同一檔位同一格的跨季圖 SHA-256 和位元組都相同時共用路徑。558 個重複檔共 108,026,406 B。新增的網址對照表、程式與快取清單已計入新版。
- 以舊清單、原始檔和新站實檔交叉核對 4 × 5 × 14 × 14 個切片與 4 × 4 × 2 張總覽。3,952 個邏輯檔案全數配對。所有 4K 視窗在 32 倍使用 16 像素原圖。格線、圖片四邊的 1 像素外沿及鏡頭投影保留。
- 連續兩次向內放大且焦點穩定時，若切到每單位 6 或 12 像素，依後續可見範圍改取其中最多 6 格的 8 像素或 4 格的 16 像素圖。限定現有視窗，未載入鄰格。直接跳轉、節省數據模式或預估到最高倍仍不需更高解析度時，沿用原選檔。離開切片視圖、季節、顯示密度或視窗變更時重新判斷。
- 靜態版在安全來源啟用 Service Worker。快取按站台範圍隔離，按內容雜湊與長度索引，先進先出，最多 160 筆、96 MiB 圖片正文。只處理同來源當版清單的 GET 圖片，寫入前驗證雜湊。排除導覽、存檔、API、授權、分段及強制重載等請求。私有或禁止儲存的回應不寫入。一般網路路徑仍可獨立運作。

## 逐檔冷載入

[舊版](before.json)和[新版](after.json)各 133 個停點。每個視窗另開瀏覽器環境，以同一冬季、焦點 (1051,470)，由 1 倍分段到 32 倍再縮回 1 倍。逐點核對相機、實繪密度、視口、城池點擊目標數和格位，所有格位的來源解析度相同或更高。統計開場及全程底圖 HTTP 回應正文，304 計零，不含標頭、程式、快取清單或其他素材。1 MB 為一百萬位元組。

| CSS 視窗、DPR | 舊版 MB | 新版 MB | 減少 | 中途停下時累計量較高的檔位及最大差額 |
|---|---:|---:|---:|---|
| 3840 × 2160、1 全螢幕 |25.29|20.14|20.37%|10、12 倍 +1.37 MB，18 至 24 倍 +2.51 MB|
| 2560 × 1440、1.5 全螢幕 |25.52|20.37|20.18%|同上|
| 1920 × 1080、2 全螢幕 |26.94|21.79|19.12%|同上|
| 1440 × 920、1 |12.22|11.15|8.74%|16 至 22 倍 +0.90 MB|
| 390 × 844、2 |9.88|8.81|10.82%|18 至 24 倍 +0.90 MB|
| 402 × 874、3 全螢幕 |21.13|17.53|17.05%|10、12 倍 +1.44 MB，18 至 24 倍 +0.45 MB|
| 440 × 956、3 全螢幕 |23.52|19.92|15.32%|同上|

[靜態子路徑重訪](cache.json)另用代理對底圖設定每次重驗，清除瀏覽器一般 HTTP 快取後在相同環境新分頁重走全程。4K DPR 1.5 由 20,370,334 B 降至 0 B，440 DPR 3 由 19,915,570 B 降至 0 B。逐點影像清單與視圖相同。另停用 Service Worker 測試六個停點。新版本、換季、瀏覽器回收快取或移動至新區域仍可能下載圖片。保留[首輪快取樣本](trials/cache-first.json)及其[範本](trials/first-worker.txt)，收緊導覽和請求類型後重新量測。

## 手勢與快取試驗

1. 在 GPU 顯示期間暫停合成排程，拖動只移動外層已有畫面。避免在大型 SVG 切換會影響子元素樣式的類別，拖曳中維持原游標。SVG 回退保留原拖動樣式與誤觸保護。此階段的[獨立修改](gesture.patch.gz)與[每組 36 幀對照](gesture.json)顯示，440 寬的觸控視窗由 56.85 到 60.00 FPS，與前版報告的 55.39 FPS 分開記錄。
2. 合併檔位選擇及分發後，把已有圖塊的合成延遲由 32 改為 16 毫秒，連續滾輪停止合併由 64 改為 48 毫秒。[首次完整對照](trials/first/)的觸控雙指停止後等待時間由 339.0 到 341.9 毫秒，沒有改善。
3. [紋理試驗](trials/texture-plan.txt)只變更[淘汰順序](trials/texture.patch.gz)。同一畫面放不下所有解碼紋理時，優先釋放已畫完或本次不用的圖。保留圖層順序和 72/144 MiB 預算。[24 筆配對資料](trials/texture.json)中手機雙指停止後等待中位數由 337.7 到 270.5 毫秒，降幅 19.9%。其他三項均在預定的一幀容差內，故採用後重新驗收。

## 發行候選版與 V3.7.3

兩版各用獨立 Chromium 程序，在同一機器交錯量測三輪。19 倍平移，每一幀送三次移動事件，持續 120 幀。比較三輪中位數，P95 為每輪 95 百分位幀間隔的中位數。主執行緒時間含拖曳、隨後的縮放與鏡頭恢復。平移與縮放各寫入一次 viewBox。詳見[一般與手機](map.json)、[4K](uhd.json)及[鬆手到地表完成](settle.json)。

| CSS 寬度 | 原 FPS | 新 FPS | 新 P95 毫秒 | 最長單幀毫秒 | 主執行緒工作量變化 |
|---|---:|---:|---:|---:|---:|
|3840|59.02|60.00|16.7|16.8|-13.81%|
|2560|59.02|60.00|16.7|16.8|-14.27%|
|1920|59.02|60.00|16.8|33.2|-3.21%|
|1440|59.50|60.00|16.7|16.8|-9.44%|
|440|59.02|60.00|16.7|16.8|-6.66%|
|402|59.02|60.00|16.7|16.8|-6.18%|
|390|59.02|60.00|16.7|16.8|-5.69%|

以下從放開手指或最後一次滾輪事件算到最終比例的地表完成。手勢中每次都有 12 幀即時預覽。每格列出三次實測，括號內為中位數，單位毫秒。

| 測量 | V3.7.3 | V3.7.4 |
|---|---|---|
|4K DPR 1.5 拖曳|218.2、119.3、118.5（119.3）|200.1、83.5、83.2（83.5）|
|4K DPR 1.5 滾輪|203.4、209.1、186.5（203.4）|184.5、186.9、173.4（184.5）|
|402 DPR 3 拖曳|201.4、223.6、200.2（201.4）|133.4、184.3、200.9（184.3）|
|402 DPR 3 雙指|337.4、339.3、355.8（339.3）|284.3、272.7、275.4（275.4）|

七種視窗持續拖曳的中位幀率均達 60 FPS。1920 × 1080、DPR 2 的一輪仍出現 33.2 毫秒長幀。4K 首次放開後的等待高於第二和第三輪，不保證每次或每台設備都達到中位表現。雙指縮放測的是 402 寬視窗，440 寬視窗另測持續拖曳與逐檔流量。

[場景測試](scenes.json)涵蓋 Chromium、WebKit、GPU 關閉、上下文遺失、道路隱藏、切換主題與點選河南。[相機測試](restore.json)核對相同鏡頭及恢復鏡頭沒有新增合成工作，跨格平移只重畫地表。原始 GIS 與所有地圖來源檔案維持相同 Git 樹，未改動水系、區界或交通規則。

本地執行的 [127 個 JavaScript 腳本](all-js.txt)（含[地圖專項輸出](maps.txt)）、[20 個建置測試](build.txt)及[10 個桌面與觸控案例](ui.txt)全數通過。首輪與最後量測分開保留，[重算結果](results.txt)收錄全部停點中超過原版的累計量。七個視窗均有配對，未剔除慢幀或較慢的輪次。

## 重算與重跑

在完整發行原始碼根目錄執行。先以專案方式準備 tools/browser-tests 相依套件及瀏覽器。壓縮清單保留每個檔案的實際雜湊與位元組，驗算不需保留兩個 3 GB 站台。建置時尚未提交，runtime/build.json 的 commit 為當時 HEAD，用 SHA256SUMS 識別本輪候選程式。

```sh
shasum -a 256 -c docs/verification/lod71/SHA256SUMS
python3 tools/lod71/verify.py
python3 -I -S -B game/build_web.py --output build/lod71/site
python3 tools/lod71/verify.py --site build/lod71/site
bash tools/map-545/check.sh
for f in tests/test_remake_*.cjs; do node "$f" || exit 1; done
PYTHONPATH=.:source:tests python3 -m unittest test_remake_web_build.WebBuildBoundaries test_remake_web_build.WebReleaseArtifact
tools/browser-tests/node_modules/.bin/playwright test --config tools/lod71/playwright.config.mjs --workers=2 --grep 'city road beds survive|map mouse/touch pan|Map 2.0 switches|pixel loading cover|original development commands'
```

分別從對照版及候選版執行 `python3 -I -S -B game/serve.py --port 18991` 與同指令的 18992。另開程序執行 `TK2_STATIC_TEST_PORT=18993 node tests/browser_static_server.mjs build/lod71/site`。同一輪計時時避免同時跑其他瀏覽器。重測時保留原始資料，另存於 build/lod71。僅在另建驗收目錄重新收集清單時使用 `verify.py --capture 舊站台目錄 新站台目錄`。

```sh
B=build/lod71
A=http://127.0.0.1:18991/
C=http://127.0.0.1:18992/
node tools/lod70/ramp.cjs 18991 "$B/before.json"
node tools/lod70/ramp.cjs 18992 "$B/after.json"
node tools/lod71/cache.cjs 18993 "$B/cache.json"
node tools/gl61/map.cjs "$B/map.json" "$C" "$A" --phones --sustained
node tools/gl61/map.cjs "$B/uhd.json" "$C" "$A" --uhd --sustained
node tools/lod70/settle.cjs "$B/settle.json" 18991 18992
node tools/gl61/scenes.cjs local "$B/scenes.json"
node tools/fast62/restore.cjs "$B/restore.json" "$C"
```

早期 36 幀試驗可將 gesture.patch.gz 解壓後套到對照版，使用相同 map.cjs 的 --phones，省略 --sustained。紋理試驗可在候選版副本反向套用 texture.patch.gz，將副本及候選版分別以 18992 與 18995 啟動，執行 `node tools/lod70/settle.cjs build/lod71/texture.json 18992 18995`。快取首輪以 trials/first-worker.txt 取代副本中的 game/map-cache-sw.js 後重建。
