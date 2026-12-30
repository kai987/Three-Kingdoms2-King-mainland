# Map 2.8　山川與城址驗收

[玩法與參考來源](../../map-28.md) · [事前範圍](plan.md) · [重現腳本](verify.sh) · [SHA-256](SHA256SUMS)

基線使用 `codex/map-2-7` 的 `0beb3851ab7c9b54d2d620a431e588b1c661b180`。靜態版在此基線加上本輪工作樹變更後打包，所以 [建置日誌](build.log) 顯示基線提交。測試只用本機位址，無線上帳號或玩家存檔。

## 山川、顯色及行政區

- [河道檢查](rivers.json) 單獨列出 24 段上游、下游、主要走向與匯入口。舊水系按 `historic-water.svg` 的具名河湖核對，舊圖標為長江上段的北支在本版當雅礱江。另驗證金沙江局部轉向。初畫錢塘江越過海岸後又折回，終點縮至第一處入海口。以 [水系編譯](water.json) 核對河道與湖泊連通，新增 3,348 個內陸水格，保留全部既有水格。未做逐格海拔單調性或歷史水文模型推算。
- [底圖像素](audit.json) 逐格抽取 676 × 512 個格心，251,186 陸地、12,072 內水、82,854 海面，顏色誤判 0。[季節覆蓋](seasons.json) 另逐像素驗證 1352 × 1024 四季與水面。底圖 8,921,610 位元組，四季及遮罩共 3,425,592 位元組。重跑建置器與輸出一致，見[底圖](repaint.json)與[四季](reseason.json)。
- 以 219 年 7 月相同桌面視窗比對[舊版](../map-27/summer.png)、[初版](summer-initial.png)及[定稿](summer.png)。[初版](colour-initial.json)成都 44.44%，未達 46.06% 的門檻。單獨將疆域模式底圖的 CSS 飽和度係數由 1.04 調到 1.23，其他專題沒有這道濾鏡。[定稿](colour.json)成都 46.54%、中原 45.12%，上一版分別為 46.06%、32.40%。[純底圖](terrain_colour.json)另取固定世界座標，成都由 53.89% 至 59.68%，中原由 60.31% 至 67.53%。兩種口徑均為 HSV 飽和度算術平均，與手繪參考圖沒有逐像素對照。
- [城址](positions.json) 29 個劇本的 158 個城址全數配對。依原始高程圖的平滑投影在兩單位網格取最近經緯度，海島使用各自的比例。略去高程取樣專用的汾河局部形變。城址本身也是投影控制點，殘差只量對齊程度。調整 23 處後平均 8.13 → 4.25，最大 77.32 → 30.08。超過 15 的由 16 處降至 3 處。廣魏保留在渭北，建平與巴東、樂安與齊留出城標空間。城陽、汶山、武陵為避海面與水道略偏離投影點。所有中心落在陸地，相距至少 26 單位。初次廣魏和新平僅距 25.96，向西移一單位後通過。
- [中研院 262 年圖](https://gis.sinica.edu.tw/showwmts/index.php?s=ccts&l=ad0262)僅供人工對照，[檢視區域雜湊](reference.sha256)記錄圖層、層級及欄列。可用中研院服務的 `https://gis.sinica.edu.tw/ccts/file-exists.php?img=` 接上記錄名稱查閱。未打包第三方圖磚。比較相同城址下有無 10 段分界引導的分區，[15 套版圖、29 個劇本](border.json)各有 428 至 531 格調整。圖形掃描無漏填、重疊、誤覆海面或錯置城心。最長直線 6 單位。首次 Node 驗證發現瀏覽器物件為空，已統一從 globalThis 讀取校正。
- [橋面](bridges.json) 466 條陸路筆畫，166 次跨水，去重後 157 座。清河舊港和城址重合，首次校正導致一條入港接線反向，已分開處理兩個方向。[路徑測試](../../../tests/test_remake_road_paths.cjs)逐一核對 513 條路線的兩端、各段連接、軍事圖與預覽一致及原水路不變。首次單測缺少新顯示函式的 [VM 載入記錄](first-node.log)，已補上載入並保留舊斷言。

## 重現

環境為 Node 24.18.0、Python 3.13.16、NumPy 2.2.2、SciPy 1.15.2、Pillow 11.1.0、dwebp、專案鎖定的 Playwright 與 Chromium 156.0.8078.4。橋面取樣使用本機 Chrome。保留基線 Git 物件以便量測原圖，先依專案說明安裝瀏覽器測試和靜態執行環境，再從倉庫根目錄執行 `sh docs/verification/map-28/verify.sh`。腳本串行執行，預設單一瀏覽器工作程序。下列為各組獨立執行結果。

- [17 組 Node 檢查](node.log)及 [47 項 Python 測試](python.log)。只跑地圖、道路、顯示、打包、HTTP 等相關回歸。
- [本機桌面](desktop.log)、[觸控模擬](touch.log)、[靜態版兩種裝置](static.log)各讀四季存檔。檢查城郭、旗幟、積雪、災情、專題切換、存檔前後等值、頁面錯誤及外連。[四次觀測](observations.json)內容相同，桌面夏季全圖兩種入口的檔案雜湊亦相同。
- [8 項瀏覽器操作](core.log)涵蓋開場、城池點選區、道路、疆域與專題。河東、河內、襄陽檢查實際點選框和道路。參見[西北](hexi.png)、[西南](sichuan-rivers.png)、[中原](plains.png)、[荊州](jingzhou.png)、[冬季](winter.png)、[觸控模擬](touch.png)。未逐城實際點擊，未在真機 Safari 或全量 CI 驗證。
- [HTTP](http.json)比對本機 8880 入口與實際檔案，檢查 200 及帶 ETag 重取的 304。可在本機啟動遊戲後執行 `python3 -B docs/verification/map-28/local_assets.py 8880`。

如需更新地理資產，依序執行下列命令，再執行驗收。這些命令會重建工作樹中的輸出。

```sh
python3 -B game/build_atlas_water.py
node game/render_regional_map.cjs
node game/render_seasons.cjs
NODE_PATH="$PWD/tools/browser-tests/node_modules" node game/build_map_bridges.cjs
python3 -B game/build_map_presentation.py
```
