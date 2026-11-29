# 技術門禁與本次停止範圍

## 執行邊界

九個獨立進程均完成 1–51 的歷史前綴，共 459 旬。第 52 條執行九次，B1 的第 53 條僅用於對照及檢查延遲殘留，共四次。總計嘗試 472 條、實算候選前進 472 旬、遊戲提交 471 條、逐命令證據核對 469 條。其中六個完整成功會話共 316 條。三個受控失敗會話的 153 條前綴亦已核對，三個會話未發出成功封口。輕量 fixture 有三次開發期設定錯誤，實際歷史重放沒有非預期失敗。 [執行清單](../checks/execution-manifest.json) · [本地測試 ID](../checks/local-focused-tests.log) · [門禁拒絕缺測實證](../checks/local-failure-propagation.json)

## 實測

九個臂／位置配置，各只實測一次。執行進程的 CPU 時間 38.155–42.584 秒，wall 38.823–46.154 秒，峰值 RSS 288.3–559.2 MiB。數據包含輸入驗證、前綴、世界及觀察器摘要、序列化和壓縮檔關閉。最終收據寫出、直譯器初始化及後續獨立復算在此區間之外。獨立復算及寫出證明使用 CPU 1.832 秒、wall 1.896 秒，峰值 RSS 204.4 MiB。收據含 PID、開始及結束時間、原輸入與程式指紋。只計數端仍使用既有 Capture 和新呼叫計數；本輪未量 P3 的完整工具開銷。 [執行及測量](../checks/execution-manifest.json) · [獨立復算原始測量](../checks/independent-performance.json)

## 復用與結論

V3.0.5.5 的丹陽與劉璋行軍案例、既有歸隊關聯、已關閉需求、後續交付及道路計數沿用固定原證。丹陽補袋 1,828，城餐應付 819、缺 655。190／219 補袋 139／2,777，實際缺糧 24／207、饑損 12／199，舊觀察未解 23／373。道路機會 1,629，搜索 299，條件命中 1,631，實際訂單與交接均為 0。 [V3055 原帳及決策](../../../v3055/summary/docs/decisions.md) · [來源摘要](../checks/sources-and-input-map.json)

引擎及遊戲資料樹保持 V3.0.5.3 的精確身份，無新策略比較或經濟試驗。45 場及 3,240 旬是既有經濟試驗，原結論為未准入。四筆城市短缺 2,439，較 V3052 多 1,846，冬季未解量 462。五年、二十年、種子 2047 及 2048 的驗收維持未執行。 [V3053 經濟原證](../../../v3053/summary/docs/economy-24-months.md) · [既有階段狀態](../../../v3055/summary/checks/stage-status.json)

## GitHub 全量回歸

獨立開發提交 a30e7d4aae3a25be75553cba8ec36a40a6904a66 於第 1 次完整 GitHub 執行通過。33 個作業成功，2 個依計畫跳過，發布設定為 false。本地固定差異規劃因新路徑無法分類選擇全量。遠端手動事件的規劃同樣選擇全量，原因為「Fail closed: Missing trusted commit」。沒有縮減 144 旬或跳過任何必要作業。 [執行記錄](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46271673389) · [本地規劃](../checks/local-test-plan.json) · [遠端規劃](../checks/github-test-plan.json)

- 離線回歸 20 項全數通過，也覆核舊旅程七項與舊決策六項。故障注入核對缺 fixture、匯入失敗、缺註冊、斷言和異常退出及 skip。
- Python 規則 2,016 通過、1 項按原規格只由 Rust 跑。Rust 規則 2,017 項均通過。十二個規則分片逐項核對實際 ID 且各型的並集一致。
- 原生 Rust 測試 16 項，Node 腳本 66 個。WASM 比對 24,689 項，Pyodide 314.0.7 的實際瀏覽器引擎驗證通過。
- 桌面繁中及觸控日文各 58 項通過，前序失敗重試 0 次。專項補給另外有 4 項通過及 2 項原有 V2.1.1 模式條件跳過。
- 後續匯合下載並核驗原候選製品 15314755400。候選壓縮摘要（SHA-256）為 d1a1b4e21b0f1c786479ceee82d28bce265206df1e9a6e8a6b7e4bcb60c36f83，與 GitHub 製品記錄相符。桌面及觸控測試使用同一受測候選製品。

[技術核對與實際測試 ID](../checks/github-acceptance.json) · [離線步驟](../checks/github-offline-step.log) · [跨後端並集](../checks/github-soak-index.json) · [瀏覽器用例](../checks/github-browser-case-sets.json) · [候選製品證書](../checks/verified-candidate.json) · [可重驗 CI 原材料](../checks/github-inputs.zip)

兩項 P2 均通過，本次補證階段結束。分項判定記錄在 [stage-status.json](../checks/stage-status.json)。
