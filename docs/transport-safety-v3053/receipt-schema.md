# 道路需求接收證據

派生格式 `tk2-road-demand-endpoint-v2` 從已提交原始帳和同一次運行的期末存檔生成。原始 `event_schema` 和運行規則號沿用需求事件。此工具只讀取歸檔，輸出身份是原運行的修正版。

| 欄位 | 判定 |
| --- | --- |
| `received_city` | 有已提交的接收動作與收據時才填寫。行軍的直接城市接收與撤回接收保留真實餘糧。車隊依照返城接收收據。 |
| `receipt_evidence` | `confirmed` 表示有收據，`not_applicable` 表示實際終態不屬接收，`in_transit` 表示截尾仍在途，`unconfirmed` 表示證據不足。 |
| `event_city`、`origin_city`、`event_location`、`event_commit` | 分別是事件語境城市、原出發城、事件中實際位置和命令序號。 |
| `terminal_people` | 按原隊人員 ID 列出期末存檔中存在的名冊、在途、戰場與身份資料。名冊賦位本身不推導實際行軍。 |
| `origin_task_evidence`、`original_delivery_receipts` | 原目的地抵達或原貨物交付的直接證據與收據。原先的返程狀態、道路實交及原目的地獨立保留。 |

JSON 的未知值或沒有接收城市使用 `null`，CSV 使用空格位，真實數值 0 仍為 0。原 V3052 不可變提交為 `13ec4575b889b80990c90e33de07b573274cac5a`，原生成器位於其 `validation/v3052/summary/sources/v3052_lifecycle.py`。
