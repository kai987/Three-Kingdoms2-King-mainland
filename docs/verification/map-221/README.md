# Map 2.21　上郡、定襄與戰役地圖

[開局等積圖](static-laea.jpg) · [戰役城名](static-campaign.jpg) · [觸控人口圖](static-touch-population.jpg) · [逐城核對表](names.csv) · [驗收基線](plan.md)

在「定位」搜尋臨戎、膚施或善無，可分別找到朔方、上郡、定襄。地圖用普通城的郡名，巨城與大城沿用當時城名。雙字郡名省略郡字，例如定襄郡顯示定襄。上郡、齊郡等單字地名保留郡字。沒有單獨對應郡的關隘、港口與海外據點沿用原名，避免同郡數個據點重名。史圖保留治所，事件與存檔仍用原識別碼。

## 年代與遊戲設定

- [《後漢書·郡國五》](https://zh.wikisource.org/zh-hant/後漢書/卷113)列膚施、善無與臨戎，分屬上郡、定襄、朔方。地圖以上郡膚施（榆林魚河一帶）、定襄善無（右玉舊城一帶）作近似定位，並州區域及人口圖隨之重算。邊郡治所及人口有內遷情形，參考[鄂爾多斯高原歷史地理研究](https://www.nopss.gov.cn/n/2015/0623/c360196-27195595.html)。
- [《三國志·武帝紀》建安二十年](https://ctext.org/text.pl?if=gb&node=601875)記載省定襄等郡合置新興。後期劇本仍顯示舊郡地名，保留可佔領的邊城。29 個劇本均設中立普通城，人口與庫存為遊戲估計。兩城沿用現有出征、佔領、內政、災害和戰場規則，沒有新增換旬階段。
- 新增上郡通馮翊、朔方、西河及定襄通雲中、雁門共五條陸路。路徑依地形推演。馮翊往上郡經北地，雲中往定襄經雁門，仍依途經據點是否存在及其當時歸屬判定借道。
- 逐城表以[史圖治所表](../../../game/config/atlas/seats.txt)、[建置沿革](../../../game/config/campaigns/commandery-history.json)和各劇本當月規模交叉核對。沿用[史圖來源與推定說明](../map-218/README.md)，另參照[《後漢書·郡國二》](https://zh.wikisource.org/zh-hant/後漢書/卷110)、[郡國四](https://zh.wikisource.org/zh-hant/後漢書/卷112)、[《晉書·地理志》上](https://zh.wikisource.org/wiki/晉書/卷014)及[下](https://zh.wikisource.org/wiki/晉書/卷015)。W、S、U 指魏、蜀、吳後期對照，H 為早期或替代治所，P 為代用點，問號標示約址。表中保留轉換前字形，繁中及日文界面沿用本地化。
- 29 個開局涉及 157 個不同據點、4,111 筆活動城名，未發現同一開局短名重複。另按遊戲內建置年月檢查始興、始安、吳興的名稱，這三筆只檢查命名函式。總表共 160 處，不代表某一劇本同時開放全部城池。

## 實作與驗收

- [同地點像素比對](delta.json)以廣域等距圓柱圖為母圖。建置時對戰役等積圖反投影取樣，離線產生 5408 × 4096 底圖、預覽、四季和陸地遮罩。比較相同的 86,528 點，舊圖與新圖相對本次母圖的 RGB 平均絕對差為 22.5167 與 1.5879（0–255），第 95 百分位為 82 與 5。季節及海陸透明度最大差 1。此數值只衡量兩圖一致性，不衡量古址精度。
- 每個劇本的開局名稱表首次建立一次，每次回傳副本。現役表每次回應用當月規模與沿革重新產生一次。瀏覽器只按城市陣列記錄 ID 對應的位置。更換陣列、長度或命中位置的 ID 時重建索引，查找時即時讀取該位置的名稱。搜尋開啟時合併地名與舊治索引。
- [實際出征](arrival.txt)以 194 年 6 月袁紹、種子 221，同旬從雁門和西河各派一隊。第 3 回合定襄、第 4 回合上郡歸袁紹。核對駐將、兵力、三次 AI 換旬、行軍及佔領後重讀。沒有為佔領測試改寫歸屬。
- [存檔升級](restore.txt)從上一版程式生成玩家及觀戰開局 58 份，另存 194 年袁紹西河出兵至上黨途中的普通與緊湊格式各一份。60 份均通過。只在完整目錄雜湊與已知舊版相符時，補上兩城及各帳本一次。舊檔新增城池金、糧、預備兵均為零，保留既有資源與兵力。移除新增紀錄後比對全部舊狀態，再以緊湊格式存讀驗證。當前版本缺城、舊版重複城市及未知版本均拒讀，保留當前進度。
- [瀏覽器實測](browser.txt)使用單一 Chromium 工作程序，依次測本機 Python 與靜態 Pyodide 的桌面、觸控配置。217 年 7 月開局，檢查兩種投影的郡界含城點、史圖、舊名查找、開始遊戲、城標及 145 個人口密度值。未接觸線上帳戶或雲端存檔。
- [最初失敗](first-pass.txt)包含未更新的地圖展示清單，重建後核對確定性。另有三項[對照組亦失敗的道路測試](baseline.txt)。修正檢查，使其區分未獲借道與可通行的報價、計入過橋日數，並分辨動態水路及靜態路網。保留原有路線、座標與過境規則。[額外回歸](cache-first.txt)發現同一陣列改名仍取舊字串，調整為只索引位置並增測原地更名、替換整筆與郡名增刪。共通過 [131 項 Python](recheck.txt)、[9 組前端](checks.txt)及[另 4 項建置與 6 組前端](layers.txt)。[建置復核](verify.txt)與[校驗清單](SHA256SUMS)記錄核對資訊。未執行全量回歸、所有劇本長期演進或線上存讀。

## 復算

使用 Python 3.13.16、NumPy 2.2.2、SciPy 1.15.2、OpenCV 4.13.0、Node 23.7.0、專案 Playwright 的 Chromium 156.0.8078.4。從倉庫根目錄執行。安裝專案的 browser-tests 及 web-runtime 鎖定依賴後，將既有地形快取（tiles 和向量壓縮檔）放到 build/m221，或用 build_geography.py 及 build_extent.py 的 --fetch 取得鎖定輸入。[網頁建置摘要](build.json)記錄的是提交之前的父版號和候選內容雜湊。

```sh
set -eu
v=docs/verification/map-221
b=build/m221
base=e2f59aaba8bb47a589c275710086659c42112335
mkdir -p "$b"
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 CARGO_BUILD_JOBS=1
export PYTHONDONTWRITEBYTECODE=1 RUSTUP_TOOLCHAIN=1.93.0 PYTHONHASHSEED=0
shasum -a 256 -c "$v/SHA256SUMS"
old=$(mktemp -d)
git archive "$base" source game | tar -xf - -C "$old"
python3 -B "$v/names.py" "$old/game/data/campaigns" >"$b/names.csv"
cmp "$b/names.csv" "$v/names.csv"
python3 -B "$v/compare.py" "$old/game/assets/map-regions.webp" >"$b/delta.json"
cmp "$b/delta.json" "$v/delta.json"
PYTHONPATH="$old/source:$old/game" python3 -B "$v/legacy.py" "$old/game/data/campaigns" "$b/legacy"
python3 -B "$v/restore.py" "$b/legacy" >"$b/restore.txt"
cmp "$b/restore.txt" "$v/restore.txt"
python3 -B "$v/capture.py"
nice -n 14 sh "$v/checks.sh"
nice -n 14 sh "$v/layers.sh"
nice -n 14 sh "$v/verify.sh"
nice -n 14 python3 -B game/build_web.py
for static in 0 1; do
  MAP221_STATIC=$static nice -n 12 node tools/browser-tests/node_modules/@playwright/test/cli.js test --workers=1 --reporter=list --config "$v/browser.config.mjs" --output "$b/chart"
done
```

重製圖層時，先建置導航、道路及劇本，將新城座標與道路清單一併刷新。按以下次序重建，最後一項在關閉廣域圖繪製程序後，依次裁製戰役圖與四季。遊戲執行期不需要地形快取或製圖工具。

```sh
node game/build_navigation_geometry.cjs
node game/build_route_geometry.cjs
for pass in 1 2; do
  node game/build_map_bridges.cjs --passages
  python3 -B game/build_campaigns.py
done
node game/build_map_bridges.cjs
python3 -B game/build_map_presentation.py
python3 -B game/build_terrain_art.py
python3 -B game/build_map_relief.py
python3 -B game/build_geography.py build/m221
node game/build_map_bridges.cjs --geographic
python3 -B game/build_history.py
python3 -B game/build_canals.py
python3 -B game/build_extent.py build/m221
node game/render_extent.cjs build/m221
```
