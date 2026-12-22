# Map 3.6.1　城腳與近景取樣

對照 codex/chibi-zhou-yu 的 bb512633fc9c2aab6cab5adb990f11d7206da9bd。[事前範圍](plan.md)限定城池展示層。原始城圖保留內含的小草和石塊。移除前後兩層附加草木、土坡、漸層陰影及舊橢圓陰影，並從網頁資源移除獨立貼圖。離線地形繪製仍使用 riparian.png 作河岸筆觸。沒有重繪地形或變更模擬、行軍、存檔與地圖互動。

## 診斷與實測

- [原版](old.json)和[定稿](new.json)各兩個視框，配對兩組，未配對零組。圖塊、視框、城池點擊範圍與運河線相同。四種城圖定義內的附加植被群組數合計 8 → 0，陰影橢圓數合計 8 → 0。城圖、全域與區域底圖、全部 52 張細節圖塊及地理資料均符合[輸入摘要](inputs.sha256)。
- 右北平南側寬藍線在實機 DOM 的 data-work-channel 為 historical_canal_xin，名稱「新河」，起訖在遊戲資料中為漁陽、右北平。依據 [工程資料](../../../game/map-canal-data.js)和[繪製程式](../../../game/map-canals.js)，圖中兩側規整的描邊為 canal-bank 和 canal-shallows。城南仍有道路與水面相疊。
- 用圖中新河兩端的水平跨度約 651 像素，除以遊戲投影的 39.519 單位還原相機取景。瀏覽器以 1720 × 1180、裝置比例 2 取樣，實測每地圖單位 16.473 個畫面像素。圖塊每單位 8 個來源像素，放大約 2.06 倍。右北平城圖原寬 488 像素，畫面約 247 像素。柳城西側斜向山脊對應 [northernPeaks](../../../game/map-source/extent.json) 的 (1207,260) 筆觸，種類 2，傾斜係數約 0.40。山脊與周圍草地先以不同素材繪製，再合入同一圖塊。沒有透過調整 PPI 標籤或插值聲稱新增細節。
- [回歸](checks.txt)、[瀏覽器](browser.txt)和[本機對照頁](review.txt)均通過。實機截圖留存在本機，[截圖摘要](screens.sha256)記錄當次結果。不同字型與瀏覽器會影響畫面光柵。

## 復算

使用專案建置依賴，Node 24.22.3、Chromium 156.0.8078.4 與 Python 3.13.16。在根目錄及未占用的連接埠執行。

```sh
export PYTHONPATH=source:game:tests
d=docs/verification/map-361
b=build/m361
mkdir -p "$b/review/map361"
git worktree add --detach "$b/base-tree" bb512633fc9c2aab6cab5adb990f11d7206da9bd
(cd "$b/base-tree" && python3 -B game/build_web.py)
python3 -B game/build_web.py
shasum -a 256 -c "$d/SHA256SUMS"
bash "$d/check.sh"
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs "$b/base-tree/build/web" &
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
node "$d/sample.cjs" --base
node "$d/sample.cjs"
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=2 --reporter=list -g 'city road beds|Map 2.1 realm'
cp "$b"/*.png "$b/review/map361/"
cp "$d/gallery.html" "$b/review/map361/index.html"
python3 -m http.server 8949 --bind 127.0.0.1 --directory "$b/review" &
node "$d/review.cjs"
```
