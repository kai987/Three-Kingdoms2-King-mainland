# 普通劇本近景驗證

前版普通劇本沿用相機的預設上限 4 倍，僅全域戰役可到 24 倍。現在主地圖的劇本和戰役共用 24 倍上限，其他獨立相機的預設值不變。切換全域模式時重建場景，繼續由地圖快取複用同一場景。

「近景」以選定城池為中心，區域檢視時以查看中的區域為準。目標倍率為每圖面單位 8 個顯示像素除以全圖比例後四捨五入，最高 24 倍。保留本城、全圖、滑鼠滾輪、觸控和加減按鈕。沒有改變戰役規則、計算階段、存檔或隨機序列。

## 重現

使用專案瀏覽器測試環境，在根目錄執行以下指令。驗證腳本使用 8947 的遊戲網址，若已啟動該服務可沿用。

```sh
export PYTHONPATH=source:game:tests
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web
```

另開終端執行

```sh
export PYTHONPATH=source:game:tests
shasum -a 256 -c docs/verification/map-30/geometry.sha256
for f in tests/test_remake_map_{navigation,render_cache,detail,history}.cjs tests/test_remake_road_paths.cjs
do
  node "$f" || exit 1
done
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g 'map mouse/touch pan|World campaign toggles'
node docs/verification/map-30-zoom/verify.cjs
shasum -a 256 -c docs/verification/map-30-zoom/SHA256SUMS
```

## 結果

- 地理檔案比對與五個腳本詳見 [checks.txt](checks.txt)。第一次測試發現普通與全域模式同倍率後可能錯誤複用快取，已明列模式差異。相機參數在建立相機時傳入，保留原世界物件。
- [四項瀏覽器測試](browser.txt) 驗證放大、縮小、平移、觸控、全域開局與存讀。
- 從 8947 的普通赤壁劇本實測。第一次觸控戰役在倍率 2400% 時底欄超出 19 像素，因此改為窄屏日期分行。最終 [六組測量](results.jsonl) 記錄視窗、倍率、城池、高清圖塊及底欄溢出量。每次點擊後確認圖塊可解碼、選中城池在畫面內、戰局序列化內容不變、兩個原有視角可復位。畫面截圖由驗證腳本輸出至 build/zoom30。
