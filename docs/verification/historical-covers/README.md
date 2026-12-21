# 史實劇本封面驗收

基準為 `c645ee11`，保留開場的四幅畫及經典封面。以劇本目錄內的編號和假想標記核對 23 個史實與 6 個假想劇本，未更動劇本、存檔或戰役規則。

## 圖片與驗收條件

每個史實劇本需有一張獨立預覽及一張大圖。兩者均取自同一張細化稿。先以原稿為參考補畫材質、建築及遠景，再由 1672 × 941 細化稿等比例取樣至 3838 × 2160，左右各延展一像素至 3840 × 2160。這是細化後輸出的 UHD 圖片。原始生成解析度記於 `index.json`。原稿、細化稿與兩種 PNG 大圖留在本機，網頁包只用 WebP。

`index.json` 記錄參考圖、生成說明、各張原稿、細化稿及細化版 PNG 的 SHA-256。可按雜湊查找本機 PNG，從細化稿重新輸出到空目錄。下列指令使用 FFmpeg 9.1 及 cwebp 1.6.0，`detail` 指向細化稿，`id` 是劇本檔名去掉副檔名後的部分。

```sh
ffmpeg -nostdin -loglevel error -n -threads 1 -i "$detail" -filter_threads 1 -vf 'scale=3838:2160:flags=lanczos,format=rgb24,pad=3840:2160:1:0,fillborders=left=1:right=1:mode=smear' -frames:v 1 -threads 1 "$id.png"
cwebp -quiet -m 5 -q 90 -metadata none "$id.png" -o "$id-4k.webp"
cwebp -quiet -m 5 -q 86 -metadata none -resize 1672 941 "$detail" -o "$id.webp"
```

## 本機複驗

在專案根目錄執行。瀏覽器驗收需可載入 Playwright 與 Chromium。靜態版沿用專案鎖定的 Pyodide。

```sh
shasum -a 256 -c docs/verification/historical-covers/sha256.txt
node tests/test_remake_loading_cover.cjs
PYTHONPATH=tests:source python3 -B -m unittest test_remake_web_build
node docs/verification/historical-covers/browser.cjs
python3 -I -S -B game/build_web.py --output build/historical-covers/static/Three-Kingdoms2-King-mainland
python3 -I -B -m http.server 18984 --bind 127.0.0.1 --directory build/historical-covers/static
```

另開終端執行 `node docs/verification/historical-covers/browser.cjs http://127.0.0.1:18984/Three-Kingdoms2-King-mainland/`。測完可停止該靜態伺服器。

兩次實測的輸出保存在 `browser.jsonl`。本機服務實測前兩張史實輪播與經典切換，兩個入口均逐張檢查 46 個圖片網址及解碼尺寸，假想劇本不顯示按鈕。檢查放大前無該劇本的 4K 請求、下載失敗回退、關閉保留選擇、390 像素視窗的對話框寬度及赤壁全域開局。網路故障測試僅攔截一次 184 年大圖。未逐幀檢查完整輪播，也未連線至正式站。
