# 域外文吏與子女肖像擴充階段

這是[初始計畫](plan.md)的第一階段記錄。後續追加全部人物左右轉頭最多 25° 與俯仰複核，這裡的示例和量測保留作為更換前對照。復算第一階段時使用本目錄首次提交的工作樹。

[文吏轉頭示例](angles-clerks.jpg) · [武將轉頭示例](angles-officers.jpg) · [對應鍵、水平與垂直角度](examples.json) · [四組獨立作品](four.jpg) · [全組名冊](cards.jpg) · [初版超過 30° 的複核](wide.jpg)

以 3ed4206ef54522dbb6400c36e742983555fed857 為基準。州胡及西薩特拉普、百乘、案達羅甘蔗均有專屬繪像。61 組各六男六女，每人一個獨立的姓名與圖檔鍵。沿用 246 幅，另繪 486 幅，共 732 個不同檔案。舊鍵不重用，原五張中的替換位依序另編為 13 至 17。人物均為架空成年角色。使用內建 ImageGen 原創，依[分組](sheets.json)與[提示詞](prompts.json)繪製。當版基準實測見[結果](results.json)。

- [原畫](local.json)、[新稿](tiles.json)與[常服對照](officers.json)各列方向、左右、仰角、SHA-256。方向從 0 至 5 為左上、正上、右上、左、正面、右。左右正值朝畫面右側，仰角正值為抬頭。畫像角度以臉部標記估測，並非攝影機實測參數。
- [採用清單](selected.json)先列來源鍵，最後一項為萬分比。每性別每地六張合計一萬。以各地等權、男女分開計算，與 1,245 名常服武將方向相差最多 0.000324 個百分點。單獨一個地區或先排除親屬已用肖像時分布會不同。
- [未採用](unused.json)中 5 個州胡舊鍵包含 1 張低頭圖，另有 33 張低頭、74 張抬頭過多、89 張備選。643 張新稿全數檢出。初選後有 65 對跨區相似度達 0.85。[調換](review.json)按每一步調整前後的最高分記錄。改用 15 幅同區備選後有 [43 對跨區圖](near.jpg)仍達到複核值，[明細](near.json)列出雙方鍵值。同區含男女互比 4,026 對均低於 0.85。此值為插畫篩選參考。
- [30 個劇本](replay.json)含 279 年補充開局，種子 228，開啟全域及家族。兩種招募入口合計對照 4,768 筆 ID、性別、來源、能力及專長，未多消耗亂數，逐局核對精簡存檔復原。初次掃描誤讀 index.json，改為只選劇本並納入 supplements 後重跑。
- [靜態建置](build.json)記工作樹內容與父提交，遊戲不載入美術工具和原稿。[瀏覽器](browser.json)由 Chromium 讀取建置成品，使用遊戲肖像函式顯示中日文文吏、事件及家族圖。初次寬版預覽受容器高度限制，調整驗收頁並增加逐圖邊界檢查後重跑。[回歸](regression.log)含七組 Node 及 125 項 Python 測試。

## 獨立復算

沿用[5.20 的兩個模型及下載校驗](../map-520/README.md#從歸檔原稿複算)。Python 3.13.16，MediaPipe 0.10.35，OpenCV 4.13，NumPy 2.2.2，SciPy 1.15.2，libwebp 1.6，Node 24.18，Playwright 依 tools/browser-tests 安裝。從空白 build/clerks 開始，模型放入 build/m520。以封存 PNG 為固定輸入，重新生成插畫不保證相同。各平台的編碼和浮點運算可能不同。

```sh
set -e
export PYTHONPATH=source
d=docs/verification/frontier-clerks
t=tools/frontier-clerks
b=build/clerks
mkdir -p "$b/raw"
git fetch origin codex/frontier-clerk-validation-archives
git archive e85a344cc3f959ab153b6ac967ec20d19dcda65a | tar -xf - -C "$b/raw"
cmp "$d/SHA256-raw" "$b/raw/SHA256-raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
python3 -B "$t/pack.py" > "$b/cuts.log"
python3 -B "$t/measure.py" local officers tiles
python3 -B "$t/choose.py"
for file in cuts.log local.json tiles.json; do cmp "$b/$file" "$d/$file"; done
python3 -B "$t/audit.py" | diff - "$d/results.json"
python3 -B "$t/replay.py"
bash "$t/regression.sh"
python3 -B game/build_web.py --output "$b/site"
node "$t/browser.cjs"
node "$t/angles.cjs"
shasum -a 256 -c "$d/SHA256SUMS"
```

已從歸檔重切、重新估測與選圖，切線、兩組輸入、武將對照、調換紀錄、採用清單及權重均相同。初次隔離複算漏帶州胡兩位武將，補齊後再驗。圖集採內容邊界切分，前兩組 1536 × 1024，其他 1484 × 1060，去除格線處預留像素後統一輸出 224 × 224 WebP。切線詳見 [cuts.log](cuts.log)。
