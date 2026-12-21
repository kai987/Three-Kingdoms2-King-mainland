# CI 獨立抽查與全量實測

本輪保留全量合併門檻。抽查只在開發分支的手動工作流啟用。測試提交為 `004ac7b30d2840a04fc93e5c87da0fd380858b85`。遊戲內容與 `47697219` 的 `game`、`source`、`crates`、`tools/browser-tests` 目錄相同。

## 實測結果

| 工作流 | 首份工作前等待 | 開始工作至測試齊備 | 建立至測試齊備 | 測試累計執行秒 | 工作流總時間 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [#930 抽查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50726069843) | 10:51 | 8:47 | 19:38 | 5779 | 19:53 |
| [#931 全量](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50728526745) | 0:20 | 15:35 | 15:55 | 12615 | 16:31 |
| [#932 補充抽查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50730512373) | 0:08 | 9:25 | 9:33 | 6054 | 9:51 |

時間以分、秒顯示。主要指標採 [事前計畫](plan.md) 的建立至測試齊備時間，以及各測試工作的開始至結束累計秒數。兩者都排除最後的憑證或報告工作。總時間包含這些工作。工作累計秒數並未套用計費進位。沒有實際 PR。

- 主對照 #930 對 #931 累計執行秒數少 54.19%，達到節省 40% 的要求。計入初次排隊後，測試晚 223 秒完成，未達縮短 45% 的要求。從首份工作開始計算，測試少用 408 秒，縮短 43.64%。
- [補充檢查](queue-check.md) #932 沿用 #931 對照。建立至測試齊備少 382 秒，縮短 40.00%，仍未達 45%。累計執行秒數少 52.01%。只比較第一份工作開始後的時間，少 370 秒，縮短 39.57%。這次在全量之後執行，無法消除快取、執行器速度等差異。
- 全量最後完成的是桌面第 4 片。桌面第 2 片耗時 495 秒，第 1、4 片分別為 799、800 秒。三者均跑 21 例。建議收集更多同版實測再平衡分片，這輪維持全量分片原設定。

## 覆蓋與限制

- 每個後端抽查 63/215 個模組，每種裝置 34/84 個案例，開局 7/29 個。保留 #929 的選集，納入前輪五次歷史失敗中列出的 12 個模組與兩項瀏覽器失敗條件。這是選集核對，沒有逐一重跑舊版的所有缺陷。
- 每次執行八份完整回放片段，合併為六局並核對 Python 與 Rust 一致性。全量 168 個瀏覽器案例執行紀錄逐項通過且無重試。全量沒有失敗，無法估計漏報率。抽查不可簽發驗收憑證。
- 獨立的地震存檔反例以相同測試替換為 `c83711f2` 的舊事件驗證函式，確實觸發 `ValueError: Campaign event JSON value`，換回候選版後通過。此測試僅涵蓋該缺陷。
- 三次均為首次執行，沒有未配對、中止或重跑的工作。網站內容 SHA-256 均為 `744a6c90cd8286898eb11291c75549bd020c4c7fc2617cebcc430c9e69d9f3ee`，六局回放的全部案例紀錄在三次執行中相同。依原先約定完成一組對照及一次佇列補充檢查，未調整合併或發佈規則。

## 復算

在本歸檔提交的工作樹根目錄執行下列命令。比較程式讀取本地壓縮資料，不需要再次觸發 CI。

```sh
d=docs/verification/ci-spot-independent
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$d/verify_inputs.py"
python3 -B "$d/compare.py" 50726069843 50728526745 | diff -u "$d/summary.json" -
python3 -B "$d/compare.py" 50730512373 50728526745 | diff -u "$d/repeat.json" -
python3 -B "$d/check_comparison.py"
MARCH_CORE_BACKEND=python python3 -B "$d/control.py" | diff -u "$d/control.txt" -
```

地震測試需要本機 Git 含有 `c83711f2` 的歷史。CI 契約與清單測試另需專案既有的 Node 與 Playwright 依賴。實測下列兩組共 111 + 3 項通過。

```sh
PYTHONPATH=source:tests:tools/ci python3 -B -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_shards test_remake_campaign_soak
GITHUB_RUN_NUMBER=929 python3 -B tools/ci/test_spot.py
```

每份 `<run_id>.json.gz` 包含 Actions 工作時鐘、步驟和實際 JSON 報告。抽查包含十份原始紀錄與彙總，全量包含八份瀏覽器計時及驗收憑證。兩者均保留合併後的回放。可在 GitHub 的報告到期前用 `capture.py sample <run_id> --output <已有目錄>` 或 `capture.py full <run_id> --output <已有目錄>` 重新擷取。每次手動執行都用 `remake.yml`、分支 `codex/ci-spot-independent`，抽查設定 `force_full=false, spot_only=true`，全量則為 `force_full=true, spot_only=false`。

`prior.json` 取自 [#929 歸檔](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/997ad1e745080d499330dae3d19618c22eb4df84/docs/verification/ci-spot) 的 `50721590630.json.gz` 首份選集及 `history-summary.json`。`weights-929.json.gz` 只保存四份 Playwright 工作日誌中的 66 行案例計時。
