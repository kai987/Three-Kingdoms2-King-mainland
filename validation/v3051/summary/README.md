# V3.0.5.1 驗收資料

- [結果和限制](docs/v3051-review.md)
- [原始決策分叉](data/entry/same-state-branches.json)
- [押運人員再發運](data/escort-reuse-postings.csv)
- [場景指標](data/matrix/scenario-scores.csv)
- [期末道路需求](data/matrix/road-demand-endpoints.csv)
- [逐項經濟比較](data/targeted-recovery.csv)
- [原帳欄位](docs/data-dictionary.md)
- [同機性能](docs/performance.md)
- [階段證據](checks/stage-status.json)
- [固定輸入、源碼與分包](checks/simulation-manifest.json)
- [SHA-256](../SHA256SUMS.txt)

將 V3051 分包解至同一個空目錄，保留 raw 下的相對路徑。V305 原矩陣分包解至另一個空目錄。獨立復算使用 Python 3.11 或更新版本，不需要遊戲引擎。

```sh
python3 -B summary/sources/v3051_verify.py /tmp/v3051/raw/matrix /tmp/v3051-recomputed/matrix --reference /tmp/v305/raw/matrix --rules summary/checks/v305-protocol.json
PYTHONPATH=summary/sources python3 -B summary/sources/reconcile.py /tmp/v3051/raw /tmp/v305 /tmp/v3051-recomputed
shasum -a 256 -c SHA256SUMS.txt
```

歷史窗口腳本接受 raw/history 及 CSV 輸出路徑。以原始輸入重跑引擎時，使用對應開發提交下的 tools/economy-balance/v3051_validation.py，相關資料路徑和選項見各組 plan.json。既有 V305 分包仍可從此分支的 validation/v305 直接取得。
