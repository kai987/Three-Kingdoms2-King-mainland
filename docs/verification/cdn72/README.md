# V3.7.5　圖像分發與地圖操作驗收

對照版本為 [V3.7.4](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/67bee6e7df3626be30ede427606b2d5be9e6cec1)。範圍與目標見[事前計畫](plan.json)和[原始資料樹](inputs.txt)。測試平台為 Apple M1 Pro。幀率使用本機 Chromium 的畫面更新回呼量測，手機採觸控、視口、橫豎屏及像素比模擬，另以 WebKit 驗證畫面。數據無法代表實體手機的發熱、記憶體壓力或行動網路。

## 部署與畫質

Pages 清單從 8,922 個檔案、3,146,486,404 B 降至 1,331 個檔案、321,712,576 B，減少 **89.78%**。此口徑為 `runtime/build.json` 所列未封裝檔案大小，不含清單自身。R2 另存 **7,592 張、2,825,787,234 B**。網站新增一份圖像清單。兩邊的總儲存量並未減少。自包含版保留全部資產。

| 獨立供應的圖片 | 數量 | 位元組 |
|---|---:|---:|
| GIS 底圖、高清切片 | 3,370 | 2,047,216,698 |
| 舊版細節底圖 | 52 | 126,230,072 |
| 武將肖像 | 1,183 | 93,868,408 |
| 地方與域外人物 | 2,368 | 65,787,102 |
| 君主肖像 | 155 | 71,978,606 |
| 事件插圖 | 259 | 170,238,060 |
| 4K 歷史開場圖 | 205 | 250,468,288 |

公開端點使用 Cloudflare R2 與 Workers 邊緣快取。已部署的 Worker 版本為 `175079c8-37a7-4b34-8f0d-c1b9c0ebe7c5`。逐張下載核對 HTTP 狀態、WebP 類型、跨站讀取、大小和 SHA-256。2 次重試後全部通過。站內 1,137 個資源路徑及全部 CDN 路徑另由產物中的路由程式實際解析。WebP 未經轉碼、縮圖、重新裁切，GIS、城港標示、道路、水體、遊戲規則與存檔格式不變。

原始證據包含[舊版](before.json.gz)、[新版](after.json.gz)、[初測版](draft.json.gz)的清單、[圖像清單](art.json.gz)、[R2 寫入](upload.json.gz)及[公開端點逐檔回讀](remote.json.gz)。本機建置時尚未提交，清單中的 commit 為當時的 HEAD，請以 content_sha256 辨識樣本。正式版會寫入合併提交。

## 首次進入

同機兩個靜態伺服器均以 Pages 子目錄供應，HTTP 回應使用 no-store。每種視口各三對新瀏覽器環境，先舊後新、先新後舊、先舊後新。按鈕時間從導覽開始計到「開始遊戲」可按。地圖時間包括按下按鈕，等到封面隱藏且 GIS 地圖有 130 個可點城市。每格取中位數。啟動流量按按鈕可用時已收到回應標頭的 Content-Length 加總，包含專屬 Worker，排除 Service Worker 合成回應及封包開銷。這是請求正文規模估計，部分傳輸可能尚未完成。

| 本機未限速 | V3.7.4 | V3.7.5 |
|---|---:|---:|
| 4K 啟動請求正文 | 68.66 MB | 57.30 MB |
| 4K 按鈕 | 4.645 秒 | 4.606 秒 |
| 4K 地圖 | 4.937 秒 | 4.945 秒 |
| 440 × 956 啟動請求正文 | 67.35 MB | 55.98 MB |
| 440 × 956 按鈕 | 4.602 秒 | 4.613 秒 |
| 440 × 956 地圖 | 4.854 秒 | 4.873 秒 |

GIS 開場不再預讀 11,370,062 B 的舊地圖。頁面提早啟動戰役 Worker，使初始化與後續資源載入重疊。未限速時手機啟動和兩種視口的地圖就緒時間均有小幅增加，未達兩端全面提速目標。[原始樣本](cold.json.gz)取自初測版。最終版本再為繪圖 Worker 補上不傳來源頁的設定。

追加[限速測試](limited.json.gz)使用[修正 Worker 來源頁設定後的建置](pre-canvas.json.gz)。後續只為戰鬥頭像與放大切片補上匿名跨站圖像設定，保留原始計時樣本。兩個網站各由代理將所有本機請求共用的傳送預算設為每 10 毫秒 62,500 B，約 50 Mbps。公開 CDN 仍由獨立連線直取。未模擬電信商延遲、丟包或使用者整條線路限速，此組比較針對網站來源受限的情形。

| 網站限速 | V3.7.4 | V3.7.5 | 中位數縮短 |
|---|---:|---:|---:|
| 4K 按鈕 | 12.986 秒 | 11.344 秒 | 12.65% |
| 4K 地圖 | 13.335 秒 | 11.622 秒 | 12.84% |
| 440 × 956 按鈕 | 12.918 秒 | 11.288 秒 | 12.61% |
| 440 × 956 地圖 | 13.172 秒 | 11.526 秒 | 12.49% |

## 地圖互動

使用本機同源素材隔離 GPU 與鏡頭修改，避免網路改變拖曳結果。保留九檔解析度和 3200% 上限。Worker 在已解碼紋理被逐出後，仍可從原有的 24 MiB 壓縮圖片池重用位元組。四張切片反向回看需再解碼三張，測試確認總請求仍為四次。已有繪圖執行緒且圖塊就緒時移除額外的 16 毫秒等待，滾輪連續輸入後的合併等待從 48 降至 36 毫秒。

七檔各三對，單次拖曳 120 次畫面更新。核對相同縮放停點、相機、城市和標記。三種 4K 顯示設定分別是 3840 × 2160、2560 × 1440、1920 × 1080，DPR 依序為 1、1.5、2。每檔達到預設的 59.5 FPS 和 P95 不超過 17 毫秒目標。1920 及 402 的主執行緒工作量上升，手機雙指縮放也未縮短。完整樣本見 [4K](uhd.json)、[桌面與手機](map.json)、[鬆手恢復](settle.json)。

| CSS 寬度 | 原 FPS | 新 FPS | 新 P95 毫秒 | 最長單幀毫秒 | 主執行緒工作量變化 |
|---|---:|---:|---:|---:|---:|
|3840|60.00|60.00|16.7|16.8|-1.22%|
|2560|60.00|60.00|16.8|16.8|-0.93%|
|1920|60.00|60.00|16.7|16.8|+6.33%|
|1440|60.00|60.00|16.7|16.8|-0.87%|
|440|60.00|60.00|16.7|16.8|-0.84%|
|402|60.00|60.01|16.7|16.8|+0.45%|
|390|60.00|60.00|16.7|16.8|-1.40%|

以下從放開手指或最後一次滾輪事件算到最終比例的地表完成。手勢中每次都有 12 幀即時預覽。每格列出三次實測，括號內為中位數，單位毫秒。

| 測量 | V3.7.4 | V3.7.5 |
|---|---|---|
|4K DPR 1.5 拖曳|199.2、85.2、83.7（85.2）|182.9、84.3、67.7（84.3）|
|4K DPR 1.5 滾輪|186.5、191.2、186.9（186.9）|154.4、151.1、156.5（154.4）|
|402 DPR 3 拖曳|134.7、204.4、182.9（182.9）|116.2、182.8、186.1（182.8）|
|402 DPR 3 雙指|272.3、270.5、292.2（272.3）|270.6、273.1、272.8（272.8）|

[公開 CDN 互動測試](switch.json.gz)涵蓋 81 次縮放、焦點返回及橫豎切換。每一站比對可視格網、相機與命中數。4K 與 440 寬的瀏覽器分別快取 74 與 71 項，402 寬停用 Service Worker 時為 0，全部通過。另有[畫面與降級測試](scenes.json)、[圖層重用](restore.json)、[腳本與建置測試](validation.txt)和[瀏覽器紀錄](ui.txt)。共執行 128 支 Node 測試和 21 項 Python 建置測試。

### 開發過程中保留的失敗

- 初次建置的中間層目錄匹配錯誤，群組雜湊不符，建置停止。修正目錄比對後重建。總覽路由另補保留版本參數的測試。
- 瀏覽器首輪 16 項中通過 14 項。兩個帳號復原測試原本禁止所有跨站請求，因此連公開的封面和肖像也被攔下。改為只准已登記的固定 CDN 路徑和 GET，禁止查詢參數、憑證和來源頁。重跑兩項均通過。
- [初測圖塊請求](trial.json.gz)抓到繪圖執行緒未明確省略來源頁。補上設定後重跑 81 站，未再出現異常請求。
- [首輪遠端工作](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53112242159)的戰場測試發現跨站肖像寫入畫布後，瀏覽器拒絕讀回像素。戰場與地圖切片改在指定圖片網址前先設定匿名 CORS，保留原有的逐幀、陣形、傷亡及亂數斷言。重新測試桌面、觸控的野戰、城戰和隊列，另在 81 站檢查有切片時可讀取畫布像素。這項修正增加 320 B，兩次建置的圖像清單相同。
- [第二輪遠端工作](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53114069182)的帳戶復原頁選中漢靈帝禮服版，原測試未識別 `court/rulers/ceremony` 目錄。修正測試，逐一檢查全數 155 張君主肖像的路徑規格，實際請求仍須是清單列出的精確網址且不得帶來源頁或憑證。桌面和觸控各重複兩次，遊戲檔案及部署產物未變更。

## 重現

先按[圖像發布說明](../../../tools/cdn72/README.md)安裝網頁執行環境。安裝 `tools/browser-tests` 的鎖定依賴及其 Chromium 和 WebKit。下列命令自儲存庫根目錄執行。驗證封存樣本不必重新上傳。

```sh
D=docs/verification/cdn72
B=build/cdn72
mkdir -p "$B"
shasum -a 256 -c "$D/SHA256SUMS"
python3 tools/cdn72/verify.py
python3 -I -S -B game/build_web.py --cdn --output "$B/final"
node tools/cdn72/check-routes.cjs "$B/final"
node tools/cdn72/test-edge.mjs
node --use-system-ca tools/cdn72/audit.cjs "$B/final/runtime/art.json" "$B/remote.json"
bash tools/map-545/check.sh
PYTHONPATH=tests:source:. python3 -m unittest test_remake_web_build.WebBuildBoundaries test_remake_web_build.WebReleaseArtifact
tools/browser-tests/node_modules/.bin/playwright test --config tools/cdn72/playwright.config.mjs --workers=2 --grep 'city road beds survive|map mouse/touch pan|Map 2.0 switches|pixel loading cover|original development commands|published event backdrops|recovery callback|succession updates live|combat renders four attack frames|field soldier formations expose'
```

另在對照提交的獨立工作樹，以不帶 `--cdn` 的指令產生完整網站。兩個終端分別用 `TK2_STATIC_TEST_PORT=18996 node tests/browser_static_server.mjs 舊版網站目錄` 與 `TK2_STATIC_TEST_PORT=18999 node tests/browser_static_server.mjs build/cdn72/final` 供應靜態版。用 `python3 -I -S -B game/serve.py --port 18991` 在舊版啟動遊戲，新版則用 18993。效能採樣依次執行。

```sh
node tools/cdn72/cold.cjs "$B/cold.json" 18996 18999
node tools/cdn72/limited.cjs "$B/limited.json" 18996 18999
node tools/cdn72/switch.cjs "$B/switch.json" 18999
node tools/gl61/map.cjs "$B/map.json" http://127.0.0.1:18993/ http://127.0.0.1:18991/ --phones --sustained
node tools/gl61/map.cjs "$B/uhd.json" http://127.0.0.1:18993/ http://127.0.0.1:18991/ --uhd --sustained
node tools/lod70/settle.cjs "$B/settle.json" 18991 18993
node tools/gl61/scenes.cjs local "$B/scenes.json"
node tools/fast62/restore.cjs "$B/restore.json" http://127.0.0.1:18993/
```

部署完成後，以合併提交重新建置，在相同版本上執行 `python3 tools/cdn72/live.py "$B/final" "$(git rev-parse HEAD)"` 並以 `node tools/cdn72/live.cjs "$(git rev-parse HEAD)" "$B/final"` 檢查公開站與實際地圖。
