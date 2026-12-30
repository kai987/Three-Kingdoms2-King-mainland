# 家譜卡片與跨代查閱

開發分支為 `codex/kin40-family-cards`。原始紀錄在 `codex/kin40-family-cards-validation-archives` 的同目錄 `archive/`。基線與輸入條件見 [plan.json](plan.json)，採用前版的 208 年 10 月合成家庭，沒有使用個人存檔。

子女卡片由 142 回到一般卡片的 120 CSS 像素，生父母保留在分支連線和無障礙描述中。父母分支的婚配身分保留。空間足夠時，視圖同時容納焦點的父母及其子女。沒有新增結算或家譜查詢。

- 曹操的本局家譜保留五個分支，含兩段測試婚姻、另一名有血緣記錄的母親、生母未載和收養。四名新增子女對應的生母與從母親頁讀到的生父均符合出生日誌。
- 史實家譜依次點選曹操、曹丕、甄氏、曹叡，再點回曹丕、卞氏，以上一步回曹丕並點曹操。可看到婚姻紀錄和父母。只在所選家譜有資料時顯示。另以合成本局關係檢查已婚子女、配偶和下一代雙向連結。
- 本機與靜態 WASM 各核對 1410 × 900 油畫與 390 × 844 宮廷畫面，四組均通過。每組補充查詢一次，戰局前後一致，沒有缺樣或瀏覽器錯誤。Node 家譜及在地化檢查、兩個 Python 家譜測試通過。靜態版另複驗頭像及公主封號，子女畫面以後一次頭像檢查的截圖為準。

依照[雙家譜測試環境](../kin38/README.md)準備原生核心及 Playwright。下列命令於專案根目錄執行，兩個服務各用獨立終端。

```sh
export PYTHONPATH=source:tests:build/perf31/pydeps PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
mkdir -p build/kin40/native build/kin40/wasm
python3 tools/kin38/family.py
shasum -a 256 build/kin38/family.json
python3 -B game/build_web.py --output build/kin40/site
python3 -I -S -B game/serve.py --port 18938
python3 -m http.server 18939 --bind 127.0.0.1 --directory build/kin40/site
```

```sh
SHOTS=build/kin40/native/ node tools/kin38/ui.cjs
SHOTS=build/kin40/wasm/ node tools/kin38/ui.cjs http://127.0.0.1:18939/
sed -e 's|build/kin39/|build/kin40/|g' -e 's|../browser-tests/node_modules|../../tools/browser-tests/node_modules|g' tools/kin39/portraits.cjs > build/kin40/portraits.cjs
node build/kin40/portraits.cjs wasm
node tests/test_remake_lineage.cjs
node tests/test_remake_i18n_runtime.cjs
node tests/test_remake_i18n_batches.cjs
python3 -m unittest -v test_remake_lineage
shasum -a 256 -c docs/verification/kin40/SHA256SUMS
# 歸檔分支
shasum -a 256 -c docs/verification/kin40/archive.sha256
```
