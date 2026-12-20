# 全量 CI 排程校準

[對照、量化目標及排除條件](plan.md)在測試前固定。計時資料來自 [Map 2.25](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50642610930) 和 [Map 2.26](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50649189043)。兩次最後完成的必要工作都是 Rust 第 4 片。舊表涵蓋 193 個戰役模組與 59 個桌面案例。新表按後端及裝置分開取兩次成功執行的中位數，覆蓋各 214 個模組與各 84 個案例。未見過的模組及案例保留原本預估值。

- 戰役每後端仍拆六片，各片按預估耗時分兩個行程。模組為最小單位，保留 unittest 的 load_tests、類別及模組生命週期。彙總檢查遺漏與重複，任一組錯誤即失敗。工作流同時放行上限由十片改為八片，為瀏覽器留出位置。
- 全量瀏覽器每種裝置四片，局部仍三片。每台執行器的瀏覽器數保持原設定。驗收逐片核對用例及提交，局部報告無法替代全量報告。未改動遊戲、發佈、重試、超時或選擇規則。
- [回放輸出](replay.txt) 的三欄依序為原本最重一組、只校準時間後、再加入雙行程或第四片後的最重一組。使用原始耗時重分配，同時執行的案例秒數不能直接換算成整體等待時間。
- 本機首次回歸在隔離目錄缺少原生行軍庫，194 年開局測試無法載入 Rust。補上同版本的本機編譯檔後全套 106 項通過。另以固定版本 Playwright 列舉全量及 boot 局部範圍，見 [discovery.jsonl](discovery.jsonl)。本機只列舉瀏覽器，實際操作在 GitHub 執行。

## 復算

在候選根目錄執行。使用 Python 3.13 和 Node 24，備妥專案測試要求的原生庫、網頁依賴與固定版 Playwright。兩份 gzip 原始計時均包含作業、步驟、逐模組及瀏覽器用例，不包含玩家存檔。

```sh
d=docs/verification/ci-full-226
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$d/weights.py"
python3 -B "$d/replay.py"
PYTHONPATH=source:game:tests python3 -B -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards
node tests/test_remake_browser_timings.cjs
node tests/test_remake_browser_scope.cjs
for p in desktop-chromium touch-chromium; do
  node tools/browser-tests/verify-shards.mjs "$p"
  TK2_TEST_PLAN="$d/scoped.json" node tools/browser-tests/verify-shards.mjs "$p"
done
```

候選執行完成後，用執行 ID 指定 RUN_ID 環境變數並在同一專案執行下列命令。只下載時間報告。總時間採 run_started_at 至 updated_at，另計成功作業秒數之和。前兩份輸入為舊版，重取時在 collect 加上 `--browser-shards 3`。

```sh
set -e
out=build/governance/"$RUN_ID"
mkdir -p "$out"
endpoint="repos/kai987/Three-Kingdoms2-King-mainland/actions/runs/$RUN_ID"
gh api "$endpoint" > "$out/run.json"
gh api --paginate --slurp "$endpoint/jobs?per_page=100" > "$out/jobs.json"
gh run download "$RUN_ID" -p 'campaign-timings-*' -p 'browser-timing-summary-*' --dir "$out"
python3 -B tools/ci/calibrate_campaign_shards.py collect "$out" "$out.json.gz"
python3 -B docs/verification/ci-full-226/compare.py "$out.json.gz"
```
