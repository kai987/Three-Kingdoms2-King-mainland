# Map 2.7　地貌及城郭驗收

[遊戲畫面與操作](../../map-27.md) · [基線與門檻](plan.md) · [雜湊清單](SHA256SUMS) · [重建紀錄](repaint.json) · [定向復算](verify.sh)

基線為 `codex/map-2-6` 的 `1d23ea780a7edcbcd237e95309807c2115ce0056`。本輪只改地圖美術、載入與驗證。下列建置在該工作樹加入未提交變更後執行，建置日誌內的 commit 仍為基線，檔案以本輪 SHA-256 清單為準。

## 畫稿與地理

- 原[區域畫稿](../../../game/map-source/regional-land.png)提供田野、沙丘、山石和森林。以 [山脊提示](ridge-prompt.txt) 與 [透明背景修正](ridge-cleanup.txt) 產生 [九種山脊](../../../game/map-source/ridges.png)，[城郭提示](city-prompt.txt) 產生 [四座城郭](../../../game/map-source/forts.png)。使用 ImageGen。重建從這些固定原圖開始，提示詞只記錄創作過程。
- [第一版](dense.json) 放置 1,190 組山脊，目視過密。[第二版](second.json) 降至 350 組，調整漸層與水岸後，發現 [兩處狹窄陸地](banks-first.json) 在格心色彩檢查中呈水色。調整岸線平滑的最小陸地保留距離，再依水岸距離選址。終版 319 組。前兩版只存摘要與錯誤座標，未封存完整中間畫面，不能將這幾次試畫當成單一變數效能比較。
- [解碼量測](audit.json) 使用 dwebp 讀成品。以格心四像素平均藍減紅達 35 分類水面。陸地 254,534 格、內河 8,724 格、海面 82,854 格，全部符合原格網。核對 29 篇劇本的世界範圍與底圖別名及 18 處高程樣點。此檢查無法證明每個岸線子像素或個別山峰的位置與史實一致。
- 同一高程、水系及劇本資料重算的[四季遮罩](../map-26/audit.json)和[疆界](../map-26/border.json)與上一版逐位元相同。29 篇劇本共 15 套城池配置，沿用各配置的邊界曲線。沒有在每篇劇本重新玩完一局。
- 底圖 5408 × 4096，8,780,624 位元組。城郭依普通、大、巨、邊塞順序為 488 × 315、600 × 446、624 × 458、504 × 352。保留旗幟與原有點選區。圖檔解碼成一張未壓縮 RGBA 底圖需要 84.5 MiB，尚未量測行動裝置記憶體峰值。

## 測試與畫面

[初測](initial.log) 後加上城郭載入期間的城門輪廓。[第一輪](first-pass.log) 核對四組四季畫面、封面、道路、疆界和專題。檢視近景後，收窄一般地圖的橋身，為橋板和旗幟加細節。保留路網模式的樣式。終版再建置並執行以下檢查。

| 項目 | 驗證內容 |
| --- | --- |
| [重繪](repaint.json) | Chromium 依原圖重建，底圖、四座城郭和建置摘要逐位元比對。 |
| [Node](node.log) 與 [Python](python.log) | 17 組地圖及瀏覽器周邊測試、47 項地貌、定位、靜態建置與伺服器測試。Python 在第一輪和最後的純樣式調整之間執行。 |
| [本機桌面](desktop.log)、[本機觸控](touch.log) 與 [靜態網站](static.log) | 219 年 7 月劉備開局，依次載入同一組[夏秋冬春存檔](../map-26/samples.jsonl)，確認積雪、災情、題字、旗幟、城郭與存檔。四份[量測](observations.json)完全相同，只保存一份。 |
| [建置](build.log) 與 [瀏覽器回歸](core.log) | 桌面及觸控模擬各四項。檢查封面與劇本圖一致、四張城郭可解碼、有版本雜湊、河道取樣、路線、疆界及切換專題。 |
| [本機 HTTP](http.json) | 對實際預覽服務檢查十個檔案，欄位依序為 HTTP 狀態、回應長度、SHA-256、帶回 ETag 的狀態。每份內容與磁碟一致。 |

[夏季](summer.png)、[冬季](winter.png)及[觸控模擬](touch.png)為 Chromium 的實際戰役畫面。[荊州](jingzhou.png)、[成都](painted-city.png)與[秦嶺](painted-qinling.png)只固定 SVG 視窗以對照細節。[城郭圖例](forts.png)為元件截圖。日誌去除色碼、本機目錄前綴與行尾空白。未執行完整 CI，未測實體手機、Safari、Firefox 或慢速網路。

## 復算

本機使用 Python 3.13.16、Node 24.18.0、dwebp 1.6.0、Chromium 156.0.8078.4。使用本次提交及鎖定的 `tools/browser-tests` 和 `tools/web-runtime` 依賴。從專案根目錄執行 `sh docs/verification/map-27/verify.sh`，單一工作程序依序執行，會重建本機網站和測試存檔。編碼器、瀏覽器及字型差異可能影響結果。

另可在 `python3 -I -S -B game/serve.py --port 8879` 啟動後，用 `python3 -B docs/verification/map-27/local_assets.py 8879` 比對預覽服務與本機檔案。
