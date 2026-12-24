# 雙語介面批次更新驗收

對照為 origin/main 的 `d9c87dcd160e17fa2a1a4258cf5c40ec0118d734`，參考[合併後驗證](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51666623143)。本輪分支 `codex/ui-localization-batches-524`。對照已通過現有的 `test_remake_i18n_runtime.cjs`。依 AGENTS.md 和 docs/testing.md 同時檢查顯示值與次數。

## 固定輸入與通過條件

- 僅替換 game/i18n.js。Node 24.18.0 使用相同三份正式語系檔與最小 DOM 模型。每種語言在同一批加入 128 列，子節點和文字先回報、父容器最後回報，包含重複屬性及文字通知。各語言最多走訪一棵新增子樹，每個元素和文字最多處理一次。獨立批次的文字與屬性修改須立即生效，切換語言可還原。新舊可見輸出摘要須完全一致。
- 分別輸入 16,000 條繁中動態文字和 16,000 條受保護日文網址。每次寫入後翻譯快取至多 12,000 筆。另預填 12,000 筆缺譯診斷後觸發新缺譯，診斷集合不超過 12,000 筆且保留新項。劇本字典改變後必須失效。原雙語回歸測試必須通過。
- 記錄原始計數和摘要。兩側都通過顯示檢查才對照，任何錯誤須保留失敗原因，不剔除不配對的資料。僅量測工作次數及項目數，不推算瀏覽器常駐記憶體或換旬耗時。未改戰役結算、AI、存檔格式或發佈設定。

## 復算

在含對照提交的倉庫根目錄執行以下指令。一般回歸不需要 Git 歷史。

```sh
shasum -a 256 -c docs/verification/ui-localization-batches/SHA256SUMS
node --check game/i18n.js
node tests/test_remake_i18n_runtime.cjs
node tests/test_remake_i18n_batches.cjs
node tests/test_remake_i18n_batches.cjs --compare | diff -u docs/verification/ui-localization-batches/results.json -
```

## 獨立瀏覽器複核

模型對照後，追加一次 Chromium 原生 MutationObserver 檢查。兩版均使用同一份簡單 HTML 與正式語系檔。每種語言在已連接的清單中加入 128 個按鈕，同批設定標題及文字，將其中一個移入保留原文的繁中區，另一個先移除、下批才插回。再切換語言。逐一斷言所有可見文字及標題，兩版輸出摘要相同，候選每批只掃新增子樹的最外層。僅檢查雙語模組，不載入遊戲引擎。

```sh
node docs/verification/ui-localization-batches/browser.cjs | diff -u docs/verification/ui-localization-batches/browser.json -
```

使用 tools/browser-tests 已鎖定的 Playwright 和 Chromium。瀏覽器版本不同時請另比對版本欄以外的結果。
