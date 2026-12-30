# Map 3.6　統一底圖色彩與近景筆觸

依[事前基準](plan.md)與分支 codex/chibi-zhou-yu 的 d2aa1d2e2e25ec7e8d90ecbc62ed0c288a3d760d 比較。對照總圖、許昌與江陵[三張概念稿](concepts.sha256)。沿用同一張 14976 × 14400 母圖。地理格網、城址、地圖投影、河道及道路連接與 3.5 相同。[幾何摘要](geometry.sha256)與[回歸測試](checks.txt)核對地理資料及施工狀態。新繪製都在離線建置階段或既有的城池圖示定義內完成，沒有新增回合計算或城市掃描。

## 色差定位

[檢查腳本](colour.cjs)在全圖、區域、近景讀取圖層樣式。固定近景相機，暫時隱藏地形以外的圖層，切換底圖與近景，對 RGB 各通道分別取全幅均值，以下列出差值最大的通道。數字為 0 至 255 色階，並非逐像素誤差。比較[原版](before.jsonl)、[僅換樣式](tones.jsonl)及[定稿](after.jsonl)。

| 視圖 | 3.5 | 僅改樣式 | 3.6 |
|---|---:|---:|---:|
| 劇本全域 | 7.595 | 0.469 | 0.596 |
| 劇本蘭伯特 | 7.454 | 0.490 | 0.479 |
| 戰役疆域 | 7.677 | 0.515 | 0.674 |
| 軍事 | 32.151 | 0.311 | 0.370 |
| 糧運 | 31.881 | 0.309 | 0.367 |
| 人口 | 31.678 | 0.305 | 0.362 |

舊版另對遠景套用 0.77 倍飽和度、12% 褐色及 0.93 倍亮度，軍事等專題為 0.48、0.72 倍飽和度與亮度。高清圖塊未套用。劇本選擇的覆色透明度參數從 0.54 變成 0.22，戰役從 0.50 變成 0.09。定稿取消舊底圖濾鏡，專題圖兩層同步調色。勢力色使用保留明暗的混色模式，劇本選擇固定 0.46，戰役固定 0.14，可關閉。保留隨相機漸入的頂部薄霧，縮圖仍會合併很細的顏色與筆觸。

## 美術取樣及驗收

- 全圖調整山脊、岩層和林地的取樣尺度，限制兩種尺度的亮度增益。依實際河床位置與坡度散布岸石及草木，利用水陸遮罩避免遮住河心。巨城、大城、普通城與據點共用一張[透明素材](../../../game/map-source/riparian.png)，城腳灌木避開各自城門，保留原圖示與旗幟。
- [第一輪](first-contrast.json)已增加岸邊的局部對比，但魏地麥田偏灰，城牆前的植被輪廓有鋸齒。降低覆色、微調城腳位置，讓岸石與樹叢使用平滑取樣。首輪展示程式與定稿差異見 [first.diff](first.diff)，首輪樣式與色值見 [first-colour.jsonl](first-colour.jsonl)。
- [全圖量測](tiles.json)以兩像素間的水平與垂直絕對亮度差衡量紋理。每塊各取原版 32 × 32 區塊的最低四分位與其餘部分，用相同位置對照新版。共 296,616 個完整區塊，52 張圖塊均有改善。[弱紋理區均值的中位數](tiles.txt)在全域由 5.365 升至 8.267，蘭伯特由 5.257 升至 7.654。各投影圖塊平均亮度的絕對差均值為 0.448、0.478。84 組[接邊](seams.json)均不透明，最大平均色頻差 3.67。
- [20 組取景](captures.json)未配對 0 組，城址點擊區及航線座標一致，陸路與橋數相同。[實機明暗細節](contrast.json)在相同視框用共同水色遮罩取樣。岸側指距離共同水色八像素的陸色樣本。鄴、江陵、巴東、蒼梧岸側均值由 26.72 升至 29.44，阿爾泰、杭愛、肯特、祁連陸色均值由 14.97 升至 18.46。各取景的三類均值沒有退步。此指標包含畫面上的標註和疊色，不能代表每個像素的主觀清晰度。最高倍率仍會放大局部筆觸。實機保留可移動的俯視相機、歷史城址密度以及既有河網，概念稿的固定地平線與疏朗布局未移植。
- 首輪瀏覽器收尾時，另一批測試共用相同輸出目錄及連接埠，出現[追蹤檔缺失與埠衝突](interrupted.txt)。關閉重疊工作後依原門檻單獨執行，定稿[桌面與觸控 10 項](browser.txt)、[操作 6 組](controls.txt)、[失敗重試](retry.json)、[展示頁 21 組](gallery.txt)通過。第 21 組只切換解析度，使用同一視框和圖層。

## 復算

在有專案建置依賴的乾淨工作樹執行。使用 Node 24.22.3、Chromium 156.0.8078.4、Python 3.13.16 及 cwebp 1.6.0。概念稿只供本機目視參照，不參與地形計算。圖塊輸入來源與雜湊記於 game/map-source/extent.json。取景時兩版使用同一瀏覽器與字型，換平台後文字光柵可能不同。截圖留在 build/m36，各 PNG 摘要在 contrast.json 及 [local.sha256](local.sha256)。

```sh
export PYTHONPATH=source:game:tests
d=docs/verification/map-36
b=build/m36
mkdir -p "$b" build/m30
git worktree add --detach "$b/base-tree" d2aa1d2e2e25ec7e8d90ecbc62ed0c288a3d760d
(cd "$b/base-tree" && python3 -B game/build_web.py)
cp -R "$b/base-tree/build/web" "$b/base"
cwebp -quiet -resize 768 512 -m 6 -q 95 game/map-source/riparian.png -o game/assets/map-riparian.webp
python3 -B game/build_extent.py "$b" --fetch
node game/render_extent.cjs "$b"
python3 -B game/build_web.py
bash "$d/check.sh"
node "$d/tiles.cjs"
node docs/verification/map-30/seams.cjs
node docs/verification/map-35/probe.cjs
shasum -a 256 -c "$d/SHA256SUMS"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base" &
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
node "$d/colour.cjs" --base
node "$d/colour.cjs"
node "$d/capture.cjs" --base
node "$d/capture.cjs" --reuse
node "$d/compare.cjs"
node "$d/controls.cjs"
node docs/verification/map-35/retry.cjs
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g 'map mouse/touch pan|dated Xiaopei|World campaign|city road beds|Map 2.1 realm'
```

另行複製定稿工作樹到試算目錄並套用 `git apply --unidiff-zero docs/verification/map-36/first.diff` 可重現第一輪展示樣式。保留 3.5 圖檔、只把試算的 court.css 和 style.css 放進對照靜態站副本，以 8952 埠啟動後執行 `node docs/verification/map-36/colour.cjs --tones`。本機對照頁另需[概念稿](concepts.sha256)，在未占用的埠執行下列命令。

```sh
shasum -a 256 -c "$d/concepts.sha256"
mkdir -p "$b/review/map36"
cp "$d/gallery.html" "$b/review/map36/index.html"
cp "$b"/*-old.png "$b"/*-map.png build/m33/{grand,xu,yang}-concept.png "$b/review/map36/"
python3 -m http.server 8949 --bind 127.0.0.1 --directory "$b/review" &
node "$d/gallery.cjs"
```
