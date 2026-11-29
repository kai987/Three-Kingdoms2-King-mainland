# 資料字典與獨立複算

從驗收分支根目錄，以 Python 3.11 以上讀已封存的原包和本輪的證據。受測遊戲和瀏覽器不用啟動，也不需要使用者的存檔或絕對路徑。

~~~sh
(cd validation/v3055 && shasum -a 256 -c SHA256SUMS)
summary=validation/v3055/summary
result=$(mktemp -d)
python3 -B "$summary/sources/v3055_verify.py" "$summary" validation "$result"
cmp "$result/independent-decision-audit.json" "$summary/data/independent-decision-audit.json"
python3 -B "$summary/sources/v3055_archive_csv.py" "$result/verified-daily-meals.csv"
cmp "$result/verified-daily-meals.csv" "$summary/data/verified-daily-meals.csv"
python3 -B "$summary/sources/v3055_timeline.py" "$summary" "$result/military-four-track-timeline.csv"
cmp "$result/military-four-track-timeline.csv" "$summary/data/military-four-track-timeline.csv"
python3 -B "$summary/sources/v3055_road_counts.py" validation "$result/roads"
python3 -B "$summary/sources/v3055_archive_csv.py" "$result/roads/"*.csv
for name in road-counts.json road-planner-calls.csv road-target-opportunities.csv; do
  cmp "$result/roads/$name" "validation/v3055/corrections/v3054/$name"
done
~~~

歸檔 CSV 統一使用 LF 行尾，複算在比較位元組前做相同規範化。欄值及列序保持一致。

完整歷史重放另從開發提交中的工具執行，使用來源索引記載的 ARM64 Rust、CPython 3.13.16 和 PYTHONHASHSEED=0。兩個 ZIP 及各 **40** 個成員在凍結前核對大小和 SHA-256，重放及獨立複算再次核對所讀成員。重放工具只用明列的檔名取出資料，拒絕不合法 ZIP 路徑。原始運行保存於 V3053 歷史 ZIP，前版倉帳及配對表另按 V3054 歷史來源索引復用。

| 欄位／檔案 | 單位及意義 |
| --- | --- |
| arm、command、tick、phase | 獨立原運行臂、成功提交的命令編號、物理或結算時計、實際階段。決策資料依程式呼叫中觀測的次序排列 |
| sequence、ledger_cursor、call | 新診斷全局序號、此前最後一筆原帳序號、該命令中的真實呼叫編號。一次呼叫可有多個里程碑。兩臂序號不得互代 |
| source_file、line、stack | 原始執行源及行、確切呼叫鏈；短路只表示該行取得的檢查結果，未執行的後續分支不補算 |
| actual_needs、node_windows、remaining、booked | 普通軍糧 Planner 當時計出的武將行軍、截止、會合窗及扣抵對象。實收、預估與觀察請求分開 |
| episode、legacy_observer_request | 原測量器行軍 ID 和觀察序號。調整截止不改寫歷史數字，也不建立 AI 任務 |
| route_safety Planner | 只在適用模式且實際獲得規劃窗口才進入。機會、搜尋、條件命中、可行候選、真實接濟和實交單位見修訂字典 |
| Road、雪、speed、rate、work | 實際路況指標、雪嚴重度、規則定點速度、日糧權重、進度。644,000 工作單位對應標準路日，5,000,000 定點量對應本批一糧 |
| 來源与目標倉、cargo、bag、credit | 實際糧金、運送貨糧、獨立隨軍口糧和固定精度餘數。貨糧不等於袋粮，也不等於到貨 |
| original_stream_audit | 每筆原事件所有欄位與次序不變，語義雜湊按各原事件內物件鍵排序並用反斜線和 n 的兩字元分隔，無跨事件重排 |
| 本輪 absence | 明示零值、空候選、未進規劃器、短路能看到但未檢查、歷史從未記錄分開；在同命令循環中剩下的區域變數需依當次執行行解讀 |

[原軌與映射](../checks/sources-and-input-map.json) · [回放計量](../checks/run-manifest.json) · [道路修訂](../../corrections/v3054/)
