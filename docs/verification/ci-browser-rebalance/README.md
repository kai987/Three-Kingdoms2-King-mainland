# 全量瀏覽器分片校準結果

[對照 #931](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50728526745) 與 [候選 #933](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50732554012) 各執行一次，皆首次通過。遊戲來源、工作流與用例不變，兩份計時表分開維護。候選提交為 `8819daa36b69df38e8f73cbbb33b641068de89ad`，僅供開發分支驗證。

| 指標 | #931 | #933 | 節省 |
| --- | ---: | ---: | ---: |
| 工作流建立至結束 | 16:31 | 16:14 | 17 秒，1.72% |
| 首份工作前等待 | 0:20 | 0:10 | 10 秒 |
| 首份工作啟動至結束 | 16:11 | 16:04 | 7 秒 |
| 建立至全體測試完成 | 15:55 | 15:12 | 43 秒，4.50% |
| 最慢瀏覽器工作 | 13:20 | 12:44 | 36 秒，4.50% |
| 最早啟動至最後完成的瀏覽器工作 | 13:21 | 12:46 | 35 秒，4.37% |
| 八份瀏覽器工作累計秒數 | 5460 | 5106 | 354 秒，6.48% |
| 全部成功工作累計秒數 | 12644 | 12171 | 473 秒，3.74% |

- 時間以分、秒表示。桌面分片依序從 799、495、655、800 秒變為 604、610、764、665 秒。觸控分片從 695、625、634、757 秒變為 605、576、574、708 秒。跨八片的最大差距從 305 秒降為 190 秒。
- 最後完成的測試從桌面第 4 片改為桌面第 3 片。最終關卡耗時由 29 秒增至 54 秒，其中下載網站候選包由 17 秒增至 38 秒。計入前後等待，測試完成到整體工作流結束從 36 秒增至 62 秒。
- 兩者各有 36 份必要工作通過，每種裝置 84 個用例各一次，全部 29 個開局、六局完整回放與兩個後端均保留。未發現跳過、缺漏、重複或重試。兩次回放結果一致。各自驗證本次的網站憑證，建置時寫入提交編號，所以網站內容雜湊不同。
- [事前目標](plan.md) 的執行秒數預算通過，整體與最慢瀏覽器工作的兩項 5% 目標未達。沒有未配對或中止的實測。依計畫在一組完整配對後停止。含執行器與下載變動，無法據此保證固定提速。未量測 PR 等待時間。

## 校準與復算

`timings.json.gz` 來自六次成功全量的 `browser-timing-summary-<SHA>` 原始分片報告，含各自的 run ID、提交、裝置與案例時間。以每次保留一輪做檢查，另五輪估重。十二個裝置與輪次組合的最高分片案例累計時間均下降，降幅中位數 14.32%。此回放沿用各案例原本的執行器速度，僅用來檢查工作量分配。實測節省以表內 GitHub Actions 時鐘為準。

`931.json.gz` 沿用[上輪歸檔](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/f7d93ce05ccb85989439cd0e206200c01b17e128/docs/verification/ci-spot-independent)的原始資料，`933.json.gz` 為本次工作與步驟時鐘、瀏覽器分片報告、回放與驗收憑證。報告到期前可執行 `python3 -B "$d/report.py" --fetch 933 <已有目錄>` 取回資料。下列復算需包含兩個提交的 Git 歷史、Python 3 與 Node 24。

```sh
set -eo pipefail
d=docs/verification/ci-browser-rebalance
shasum -a 256 -c "$d/SHA256SUMS"
node "$d/calibrate.cjs" "$d/timings.json.gz" fit | diff -u tools/browser-tests/full-case-durations.json -
node "$d/calibrate.cjs" "$d/timings.json.gz" replay | diff -u "$d/replay.json" -
python3 -B "$d/report.py" | diff -u "$d/summary.json" -
```

本機通過 106 項 CI 契約測試、3 項抽查測試，以及瀏覽器範圍與計時測試。契約測試中的校驗失敗訊息來自故意損壞的測試資料。固定版 Playwright 逐片列舉結果見 `discovery.jsonl`。已有專案測試依賴與原生行軍庫時，可在根目錄重跑。

```sh
PYTHONPATH=source:game:tests:tools/ci python3 -B -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards
GITHUB_RUN_NUMBER=929 python3 -B tools/ci/test_spot.py
node tests/test_remake_browser_timings.cjs
node tests/test_remake_browser_scope.cjs
for p in desktop-chromium touch-chromium; do
  node tools/browser-tests/verify-shards.mjs "$p"
  TK2_TEST_PLAN=docs/verification/ci-full-226/scoped.json node tools/browser-tests/verify-shards.mjs "$p"
done
```
