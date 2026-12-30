# 父親家譜的配偶身分

基線見 [plan.json](plan.json)。開發分支 `codex/kin41-spouse-labels`，驗收證據見 `codex/kin41-spouse-labels-validation-archives` 同目錄的 `archive/`。

父親頁的配偶卡片只列身分，無論是否有共同子女。婚配紀錄依丈夫、妻妾的順序儲存。按在局身分顯示「正妻」「側室」，婚姻結束或本人已故時另加辨別。扶正後顯示正妻，外交聯姻也依妻妾身分顯示。扶正、聯姻及婚姻解除詳情留在婚姻紀錄。史實家錄只載婚姻而未區分位次時顯示「配偶」。僅有親子關係時不推定婚姻。

本輪只改顯示，保留子女連線、定位、無障礙描述及戰局資料。先核對前版 56 份證據與合成家庭雜湊。以同一合成家庭測試本局與史實頁，檢查妻妾稱謂、跨代跳轉與讀取次數。另以單元測試涵蓋有無共同子女、外交聯姻、扶正、離異及過世。桌面 1410 × 900 與手機 390 × 844 均在本機與靜態 WASM 驗證。

使用[家譜的測試環境](../kin38/README.md)。在專案根目錄執行，兩個服務各用獨立終端。

```sh
export PYTHONPATH=source:tests:build/perf31/pydeps PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
mkdir -p build/kin41/native build/kin41/wasm
python3 tools/kin38/family.py
shasum -a 256 build/kin38/family.json
python3 -B game/build_web.py --output build/kin41/site
python3 -I -S -B game/serve.py --port 18938
python3 -m http.server 18939 --bind 127.0.0.1 --directory build/kin41/site
```

```sh
node tests/test_remake_lineage.cjs
node tests/test_remake_i18n_runtime.cjs
node tests/test_remake_i18n_batches.cjs
SHOTS=build/kin41/native/ node tools/kin38/ui.cjs
SHOTS=build/kin41/wasm/ node tools/kin38/ui.cjs http://127.0.0.1:18939/
shasum -a 256 -c docs/verification/kin41/SHA256SUMS
# 歸檔分支
shasum -a 256 -c docs/verification/kin41/archive.sha256
```

四組均通過，缺樣 0。卞氏與崔氏分別只列「正妻」和「側室」，曹丕的史實家譜兩個配偶節點均只列「配偶」。每組補充查詢一次，戰局無變更，瀏覽器錯誤 0。Node 家譜與兩組在地化檢查均通過。
