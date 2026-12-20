# 戰役換旬和劇本開局檢查

對照與門檻在[測試前約定](plan.md)。從同一份初始存檔觀戰到跨月。三個劇本各連續三旬，每組取九旬平均耗時，三組交替測量取中位數。首旬一列只取每個劇本的第一筆。單位為毫秒。

| 範圍 | 對照 | 優化後 | 縮短 |
| --- | ---: | ---: | ---: |
| Python 完整指令、視圖編碼與精簡存檔 | 455.99 | 418.38 | 8.25% |
| Python 首旬 | 564.86 | 505.28 | 10.55% |
| 瀏覽器指令與視圖還原 | 694.48 | 636.99 | 8.28% |
| 瀏覽器含精簡存檔 | 710.44 | 653.91 | 7.96% |
| 瀏覽器首旬含精簡存檔 | 860.77 | 730.60 | 15.12% |

瀏覽器為 Chromium 156.0.8078.4，單機串行載入真實 Worker。先預熱一旬，再讀取各劇本的初始存檔。首旬不含冷啟動、畫面繪製、音樂或網路存檔。對照採用 Map 2.26 的靜態包，已比對該提交與 e3e4b0fd 的遊戲、核心和執行環境目錄完全相同。兩版 runtime/python.zip 的 SHA-256 依序為 `d4adeec5e8b37bebc3264632fa87ba11fd6ea66161682fbc789eb9c21a90053c` 和 `a2a6f278f8825935c4bcc3e8b5055ace5d30f953cd6a9b638f11c3f9a050f77d`。

[Python](turns.jsonl) 與[瀏覽器](web.jsonl)各有 27 對，全部配對，視圖和存檔一致。Python 另核對逐旬亂數，瀏覽器只排序物件鍵，存檔含亂數。另一次不計時的 Python 回放按原順序記錄 148 次外交提案查詢、1,175 次戰略規劃、216 次戰術選擇和 36 場戰鬥結算前雙方兵力與結果。逐旬摘要見[對照](base-decisions.jsonl)和[候選](new-decisions.jsonl)。

## 共用範圍

| 九旬呼叫次數 | 對照 | 優化後 |
| --- | ---: | ---: |
| 全路網通行權查詢 | 1,416 | 715 |
| 已知道路查詢 | 14,169 | 6,032 |
| 戰場行動條件 | 44,827 | 13,391 |
| 期望傷害 | 13,330 | 1,050 |
| 市價快照 | 8,005 | 5,071 |
| 勢力經濟規劃 | 1,265 | 1,265 |

- 直達河、海攻擊只查同模式及端點的路段，保留同價時的排序和進攻目標豁免。每次重讀控制權和盟約。外交每份提案只取一次有向路網，城市歸屬仍取當前狀態。
- 計略範圍限當前部隊配對，先統一檢查行動資格、距離與機動力，再按計略判斷地形和效果。傷害估值限單次決策，用到才計算。移動、受擾、護衛和兵力變化後重新計算。
- 軍需情報在一次回應中共用城池分組、總部、缺席武將及當前道路。每城買賣欄與市場共用一次市價。行動、讀檔、災害或新回應重新取得。所有勢力仍有完整報告。沒有跨命令保存預算或新增存檔欄位。

依序見[對照](base.txt)、[直達水路](routes.txt)、[加上戰術](battle.txt)、[再加上軍需](reports.txt)、[加入外交與市場](final.txt)。末欄是 cProfile 累計秒數，子呼叫重疊。中間檔只追蹤當時選定的函式。首次戰術測試誤把沒有可用部隊的候選預期為空陣列，已依原規則改驗保留等待，重測通過。計時樣本無中斷。

## 復算

在候選根目錄使用 Python 3.13、Node 24，依 docs/testing.md 準備原生庫、固定版 Playwright 和 Pyodide。先核驗現有記錄。重新量測時，把乾淨的 e3e4b0fd 取出至另一個目錄，先在該處建置 build/web，再執行最後一行。輸出在 build/governance。

```sh
d=docs/verification/turn-speed-226
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$d/measure.py" report
python3 -B "$d/decisions.py" "$d"
sh "$d/verify.sh" ../ci-full-226
```

## 全量驗證

兩批劇本開局仍逐城讀取 Worker 預覽，透過可見操作開局和下載存檔。每批用一個 Python 行程依序產生各劇本的參考數據。按城市索引武將。已下載資料的逐欄比對使用 Node 嚴格斷言，保留劇本、城市和武將識別碼。介面等待與斷言沿用 Playwright。工作流、分片、逾時和重試未改。

用[前版的回執下載流程](../ci-full-226/README.md)收集 50653013096 及候選執行，兩者皆為每裝置四片，collect 使用預設值。執行 `python3 -B docs/verification/turn-speed-226/ci.py build/governance/50653013096.json.gz build/governance/$RUN_ID.json.gz`。兩裝置的劇本開局時間可以重疊，合計值只代表用例負荷。

[本機檢查記錄](checks.txt)包含 341 項單元與整合測試、瀏覽器範圍及耗時驗證、兩批觸控開局。觸控抽樣在建置後執行，使用三個劇本。全量涵蓋範圍另由 GitHub Actions 核對。

```sh
TK2_TEST_PLAN="$PWD/docs/verification/turn-speed-226/opening.json" nice -n 14 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --project=touch-chromium --grep 'real Worker openings'
```
