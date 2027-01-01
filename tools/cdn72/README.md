# 網頁版圖像發布

原始素材、GIS 和自包含版都留在專案內。獨立儲存桶為 Cloudflare R2 的 `tk2-public-art-v1`，只放公開插圖。Worker `tk2-art-cdn-v1` 使用 R2 綁定讀取，以 GET、HEAD 提供七組 WebP 原檔。網站用 `no-referrer`，合成 Worker 的跨站讀取不帶憑證。只對公開圖像回應 CORS。沒有上傳網址或帳戶操作端點。

## 發布有變動的圖片

1. 先依[美術規則](../../docs/art-development.md)和[地圖規則](../../docs/map-development.md)完成來源驗證，建置自包含版。專案使用 Node 24，以下示範使用 Wrangler 4.171.0 的本機登入和遠端 R2 綁定。憑證留在本機。一般 Pages 建置不需要任何 Cloudflare 密鑰。
2. 只在首次建立時執行 `wrangler r2 bucket create tk2-public-art-v1`。變更 Worker 時先在本機執行 `node tools/cdn72/test-edge.mjs`，再以 `wrangler deploy --config tools/cdn72/wrangler.jsonc` 發布。既有儲存桶及 Worker 可以直接使用。
3. 在專案根目錄執行下列命令。發布程式驗證清單與本機圖檔，對已存在的物件比對大小和 SHA-256 中繼資料，保留舊版物件。物件名稱含集合雜湊，單一集合的內容改變會產生該集合的新目錄。舊網址可繼續使用。

```sh
npm ci --prefix tools/web-runtime --ignore-scripts
npm install --prefix build/art-tools --no-save wrangler@4.171.0
export NODE_PATH="$PWD/build/art-tools/node_modules"
build/art-tools/node_modules/.bin/wrangler whoami
python3 -I -S -B game/build_web.py --output build/complete
node tools/cdn72/publish.cjs build/complete build/art-release upload
```

4. 將 `build/art-release/catalog.json` 的 `sources` 寫入待審核的 `game/config/art-delivery.json` 的 `groups`，保留固定網域。執行下列完整下載檢查，確認全部圖像、CORS 與 SHA-256 相符才提交新清單。只讀檢查 R2 時可將上一步末尾的 `upload` 換成 `audit`。

```sh
node --use-system-ca tools/cdn72/audit.cjs build/art-release/catalog.json build/art-release/remote.json
python3 -I -S -B game/build_web.py --cdn --output build/web
node tools/cdn72/check-routes.cjs build/web
```

5. 比對 `runtime/build.json` 內的網站檔案及 `runtime/art.json`，再執行瀏覽器驗收。CI 依現有素材重算七組雜湊，差異會停止建置。網站檔案清單涵蓋 `runtime/art.json` 本身。若更換網域，需同步更新建置端、遊戲端、測試及以下驗收工具的允許清單。

## 恢復服務

回復上版提交與清單即可重新使用既有版本的圖片。CDN 無法連線時，已下載的地圖快取和仍在網站的總覽可用，尚未載入的高清圖像與肖像可能缺失。完整自包含版可用不帶 `--cdn` 的建置指令產生，適用本機、離線分發或替代靜態主機。地圖快取最多 160 個項目、96 MiB，圖像解碼前的 Worker 記憶體另有 24 MiB 上限。

本版的[驗收記錄](../../docs/verification/cdn72/README.md)列有對照版本、測試參數、量測結果和重現步驟。
