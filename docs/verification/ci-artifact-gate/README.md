# 全量 CI 候選包傳輸實測

[對照 #933](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50732554012) 與 [候選 #934](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50735638128) 的 36 份必要工作皆首次通過。候選提交為 `3e139339307510bd568d3bbf6d08ba4d1c31d853`。完成[事前約定](plan.md)的一次配對後停止，沒有未配對、中斷或重跑的工作。

| 量測項目 | #933 | #934 | 變化 |
| --- | ---: | ---: | ---: |
| 網站候選包下載次數 | 10 | 9 | 少一次 |
| 閘門下載候選包 | 38 秒 | 0 秒 | 減少 38 秒 |
| 回放後檔案複驗 | 0 秒 | 1 秒 | 增加 1 秒 |
| 最終閘門工作 | 54 秒 | 14 秒 | 減少 74.07% |
| 最後測試結束至工作流完成 | 62 秒 | 20 秒 | 減少 42 秒 |
| 建立至測試齊備 | 15:12 | 16:26 | 增加 74 秒 |
| 工作流總時間 | 16:14 | 16:46 | 增加 3.29% |
| 成功工作累計秒數 | 12171 | 12687 | 增加 4.24% |

- 最終閘門縮短 40% 的目標與累計秒數預算均通過，整體縮短 2% 的目標未達。首份工作前等待分別為 10 秒與 9 秒。整體時間以分、秒表示。排程、執行器與下載速度有波動，這組手動執行沒有量測 PR 或發佈速度。
- 候選省去一份 710698366 位元組的壓縮包。八個瀏覽器工作及 WASM 工作各自保留完整下載。按 GitHub 中繼資料計算省去的封存大小，不包含協定、中繼資料及網路重試。所有完整網站下載步驟的累計時間從 293 秒降為 183 秒，包含同時執行的工作及網路變化。
- 最後完成的測試從桌面第 3 片改為 Python 第 4 片。後者開始時間從建立後 424 秒變為 531 秒，本身執行從 339 秒變為 455 秒。瀏覽器全部完成從 912 秒變為 959 秒。這兩輪沒有改動測試分配。
- 兩次的遊戲來源、瀏覽器範圍及分片設定相同，兩種裝置各 84 例與 29 個開局完整，六局回放結果一致。各自核對含提交編號的網站憑證。#934 確認回放後檔案複驗成功、閘門直接下載步驟跳過、實際查詢 GitHub 中繼資料且驗收紀錄吻合。局部、沿用、重跑、外部 PR 與發佈路徑沒有在 GitHub 另行執行。

## 復算

在此封存提交的根目錄，使用 Python 3、Node 24 及含兩個提交的 Git 歷史。下列命令只讀本地資料。

```sh
set -eo pipefail
d=docs/verification/ci-artifact-gate
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$d/report.py" | diff -u "$d/summary.json" -
```

`933.json.gz` 與 `934.json.gz` 包含工作、步驟、實際瀏覽器報告、長局比對、候選驗收紀錄與 GitHub 封存中繼資料。僅收錄必要欄位。`confirmation.txt` 只擷取 #934 閘門成功核驗的兩行日誌。報告到期前可使用 `python3 -B "$d/report.py" --fetch 934 <已有目錄>` 或改用 933 取回。計算時使用 `verify.cjs` 逐一執行專案既有的計時驗收。

本機使用已安裝的專案依賴與行軍原生庫。108 項 CI 契約及 3 項抽查測試通過。校驗失敗警告來自故意破壞的反例。

```sh
PYTHONPATH=source:game:tests:tools/ci python3 -B -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards
GITHUB_RUN_NUMBER=929 python3 -B tools/ci/test_spot.py
```
