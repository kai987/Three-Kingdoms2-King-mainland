# Map 2.5　驗收紀錄

[範圍及門檻](plan.md) · [地貌依據](../../map-25.md) · [原始量測](audit.json) · [重跑腳本](verify.sh) · [SHA-256](SHA256SUMS)

在 `codex/disaster-1-16` 的 `bf01470cd78d5349751fa8ca937b83ce7c952149` 上開發，保留劇本、河海格網、疆域、道路、橋梁和存檔格式。以下均在本機候選工作樹執行，按順序單工驗證。沒有比較換旬速度或推算玩家幀率。

## 最終結果

| 項目 | 實測及證據 |
| --- | --- |
| 高程 | 49 張帶雜湊的數值圖磚重建成功，無未覆蓋陸地。1352 × 1024 小端序無號 16 位公尺，解壓後 SHA-256 為 `3a3d3020ccd9ff87375b33d48b7ecef93c25784ca56e06851754e2dcf319487d`。 |
| 地貌 | [獨立量測](audit.py) 檢查 18 處 11 × 11 鄰域高程中位數。沿 y=180 取呂梁、汾河谷、太行、常山、冀中，依次為 1677、771、1169、73、24 公尺。這是投影剖面取樣，不能當作古城實測海拔。另列出 11 區色彩取樣。 |
| 成品 | [繪製紀錄](../../../game/map-source/regional-render.json) 與重繪結果逐位元相同。2704 × 2048 WebP 共 2,201,012 位元組。 |
| 水陸對位 | 用 dwebp 解碼，以每格中央四像素的平均藍紅差 35 判別水陸，陸地最大 27，河湖最小 90，海洋最小 67。254,534 陸格、8,724 河湖格、82,854 海格，合計 346,112 格，分類差異 0。驗證與遊戲水陸對位，不衡量古河道真實誤差。 |
| 劇本 | 29 篇均驗證世界尺寸、起點與背景別名。沒有逐一遊玩所有劇本。 |
| 定向回歸 | [Python](python.log) 30 項及 [Node](node.log) 14 組通過，涵蓋舊素材、顯示、載入失敗與重試、靜態建置和專題圖。 |
| [靜態建置](build.log) | 5,160 檔。執行時 HEAD 仍為上述基線，紀錄中的 commit 來自當時 HEAD，建置包含尚未提交的地圖變更。執行版本資訊隨提交改變，整站雜湊會隨之改變。 |
| [瀏覽器](browser.log) | 1280 × 800 桌面、390 × 844 觸控模擬，各 4 項通過，單一工作程序。檢查 9 個河段像素、道路與城標、專題、全螢幕及存檔。各裝置專題切換案例中只收到一次新底圖回應。未測真機或其他瀏覽器。 |

[北方放大](north.png) 的測試視窗固定在世界座標 (304, 0, 776, 388)，上緣黑色為視窗留白。[桌面](campaign.png) 和[觸控](touch.png) 保留疆域填色、按鈕及當時的提示訊息。未修改截圖。

## 試作與停止原因

- 純繪畫試作中，海岸及狹窄陸格受色差影響。[第一輪](initial.json.gz)、[第二輪](second.json)、[第三輪](third.json) 分別有 15,355、11、2 個未通過樣本，[摘要](early-checks.json) 及各輪原始座標保留。第一輪[瀏覽器測試](first-browser.log) 兩種裝置均在涪江 (316,462) 失敗，藍綠差 6，要求大於 8。加深水色並保護狹窄岸線。原畫把高山延伸到河北平原，停止直接採用繪畫佈局。
- 引入高程後，[第一輪](dem1.json) 仍有兩處海格色差不足，調整岸線後[第二輪](dem2.json) 為零。再將汾河谷與現有河道對齊，最終結果見 [audit.json](audit.json)。中間試作只保存量測，未保留每版點陣圖。
- 建置預檢曾拒絕城標摘要。JavaScript 與 Python 的 JSON 結尾換行不同，統一後重建及回歸全通過。測試記錄移除終端色碼、行末空白與工作目錄前綴。

## 復算

在本次提交的專案根目錄執行。測試環境為 Python 3.13.16、Node 24.18.0、dwebp 1.6.0、Chromium 156.0.8078.4。準備專案鎖定的 `tools/web-runtime` 和 `tools/browser-tests` 依賴及 Playwright Chromium。瀏覽器或影像編碼器版本差異可能影響逐位元重建。首行只做獨立取樣，第二行執行完整的本輪定向檢查，會重建本地 build/web。

```sh
python3 -B docs/verification/map-25/audit.py
sh docs/verification/map-25/verify.sh
```

一般復算從已封存的公尺格網開始。若要從原始公開圖磚重新投影，需 NumPy 2.2.2 與 SciPy 1.15.2。以下第一個命令僅供首次取得缺少的固定圖磚。後續可用相同快取離線復驗。

```sh
env OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B game/build_regional_relief.py build/map25-tiles --fetch --check
sh docs/verification/map-25/verify.sh build/map25-tiles
```

有意更新地理資料時，先執行 `python3 -B game/build_regional_relief.py build/map25-tiles`，再執行 `node game/render_regional_map.cjs`。繪圖使用保存的區域紋理原檔，無需重新生成。[原畫提示](land-prompt.txt) 只記錄美術來源，精確重繪採用雜湊固定的 PNG。
