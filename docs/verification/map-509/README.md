# Map 5.09　城圖方向及同級尺寸

[實機滑動對照](index.html) · [江夏](after/desktop-jiangxia.jpg) · [伊都](after/desktop-islands.jpg) · [成都](after/desktop-shu.jpg) · [邊塞](after/desktop-outpost.jpg) · [觸控](after/touch-jiangxia.jpg)

原本全域方圖額外順時針旋轉 5°。鄰距同時影響城牆與近景圖幅，岸邊另有逐城縮放，舊投影也讀取個別比例。208 年 10 月近景普通城邊長介於 3.4537 和 9.4678 地圖單位。現在沿用原畫，移除旋轉和逐城縮放。全域圖只在整張地圖縮放時改變螢幕像素大小。舊投影保留原矩形素材與各級邊距。地名避讓依實際顯示位置及圖框計算。已登記的城址直接使用既有索引。

|級別|原圖像素|全域城圖邊長（地圖單位）|
|---|---:|---:|
|邊塞據點|288 × 288|3.0375|
|普通城|384 × 384|5.4|
|大城|480 × 480|6.75|
|巨城|576 × 576|8.1|

圖幅以原圖邊長除以 16，再乘投影 0.375 和圖框 0.6。邊塞另乘 0.75。未築城菱形、旗幟及城名不計入城圖邊長。驗收針對登記的開局狀態，未推算自訂存檔中任意改變等級的排列。密集地區旗幟與鄰城輪廓仍可能靠得很近。

## 驗收與中止紀錄

1. [原版](before.log)與[首次統一](first.log)各有桌面及觸控的 1,191 筆量測。首次試跑把相機快照當成完整相機讀取，未切入全圖即停止，改由實際 SVG 螢幕比例換算後重新測量。原始構建檢查先在河口、再在運河輸入雜湊停止。依專案產生器重建後只有兩份清單的 project-map.js 輸入雜湊改變。[河口](estuary.log)及[運河](canals.log)產物與原版逐位元組相同。
2. [首次全圖檢查](first-survey.log)仍有兩組相交，故暫停交付。[第二步](plan.md)僅移動伊都與不彌普通城圖心，分別改取相對測繪點 (0,4) 與 (4.5,4)，使自動產生的城內短接路隨圖心更新。30 個開局共 60 筆顯示偏移改變。兩個圖框與接路的[水面取樣](shore.log)均為 0。城池測繪點、行軍資料、航道、道路網和底圖未變。
3. [最終量測](after.log)涵蓋 208 年 10 月 195 圖與 221 年 7 月 202 圖，含桌面 1440 × 930、觸控模擬 880 × 430，三種視圖。逐筆比較實際 SVG 變換矩陣、原圖框、城圖中心與可見路端。[配對](pair.log)每裝置 1,191 筆，缺配 0，同級極差 0，最大中心誤差 0.000121。桌面和觸控逐筆相同，[兩裝置雜湊](devices.sha256)對應同一份各階段 TSV。最後另外檢查觸控伊都點選，此張截圖沒有舊版對圖。
4. [回歸](tests.log)涵蓋 35 個 JS 測試檔、全域資產解碼、資料核對和建置快取。30 個日期共 5,890 筆，城圖框相交 0、圖心落在自身點選格外 0，22,986 個城側路端失配 0。舊投影另核對登記點、點選與重複讀取。

## 重算

在儲存庫根目錄使用 Node 23.7、Python 3.13、NumPy、專案原有 Sharp 及 Playwright Chromium 環境。基準和門檻見 [plan.md](plan.md)。在基準提交驗證 inputs.sha256。新提交執行下列命令。

```sh
shasum -a 256 -c docs/verification/map-509/SHA256SUMS
bash tools/map-509/test.sh
python3 -B game/build_web.py --output build/m426/site
```

按原有本機服務將上述輸出掛在 8976 埠的 /Three-Kingdoms2-King-mainland/。可用 PORT 指定其他埠。基準測量使用同一路徑在基準版本執行 live.cjs --before。重放最新畫面及核對資料可用下列命令。

```sh
node tools/map-509/live.cjs
python3 -B tools/map-509/pair.py build/m509/after/desktop.tsv
python3 -B tools/map-509/pair.py build/m509/after/touch.tsv
```

城址分級參照已驗收的 map-506/roads.tsv。全量重建依 map-506/replay.sh。岸線摘錄是 shore.raw 在 (1510,489) 起 21 × 14 單位的正值位元遮罩，每單位八格，可用 python3 -B tools/map-509/shore.py --extract 重新擷取。投影檔重建採 node game/render_estuaries.cjs 及 node game/render_canals.cjs build/m324/native，後者使用 map-324/replay.sh 的原始網格。
