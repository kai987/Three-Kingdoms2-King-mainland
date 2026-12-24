# Map 5.25 至 5.30　軍議

選 208 年 10 月赤壁劇本的劉備，點江夏的「軍議」。先看戰況，再到水軍選樓船和主將。出航另耗一封命令書。切到商路可設立工坊。只有己方都市能下令，其他都市只顯示戰況。操作的結果會出現在軍議紀要。

| 版本 | 玩法與規則入口 | 檢查 |
| --- | --- | --- |
| 5.25 | 軍情、在途糧、受阻和守軍共用已提交的地圖視圖。發放命令書按勢力一次分組。 | 525.txt，28 項 |
| 5.26 | 走舸、艨艟、斗艦、樓船、糧船、海船各有航區與消耗。巡弋、運糧、封港和水戰以航段按旬自動結算。 | 526.txt，17 項 |
| 5.27 | 一城限屬一個軍團。結束命令或開啟 AI 佇列時執行授權，每軍團每旬至多一道命令。 | 527.txt，7 項 |
| 5.28 | 同盟雙方能通往同一敵城時可約期、撥糧。發兵前重新檢查條約、守軍與路線。 | 528.txt，48 項 |
| 5.29 | 史實劇本對照既有 58 章條件。改寫後可選守城或復建。人脈頁可舉薦、斡旋和看繼承順位。 | 529.txt，69 項。529-confirmation.txt 另核對付費命令 |
| 5.30 | 八種地方貨品、三級工坊、直達商路與遷戶。下旬交易先核對買方、路權、庫存、金額與開發上限。 | 530.txt、530-final.txt、530-shared.txt 逐次加測，勿加總 |

## 規則和失效

新命令透過 Campaign.command 提交。初次成功下令才建立 strategy_council。玩家與觀戰共用 _complete_turn，在日曆推進前以 settled 防止同旬重算。水軍先結算，商路只共用物理路線，依戰後封鎖重新判斷通行。城主、主將、條約、冰封、災害、資源或版本改變後，下一個命令或視圖重新查詢。商路限定同勢力或通商對象，遷戶另限己方。地方物產、收支和戰力為遊戲參數，尚無長期經濟平衡結論。

## 對照及重現

[凍結計畫](plan.md)列出日期、種子和門檻。各階段文字記錄含父提交與當時遠端，依提交順序重現。527-first 的第一版只數預備兵，漏算分配到武將的兵力，守備判斷和驗收改計實際守軍與預備兵。528-first 在抵達結算後檢查已移除的行軍隊列，現檢查抵達前的兩隊與讀檔後同場參戰的兩個來源。首次桌面操作發現造船缺命令確認名稱，補齊後再驗收。

replay.jsonl、replay-market.jsonl、replay-final.jsonl 分別記錄發書、商路和最後的共用路線版本。每個檔案有三輪三旬，兩組只替換發書函數。無未配對樣本，九對的視圖、存檔和亂數逐旬一致。最後一輪版本的三旬總耗時分別約為 655、621、617 毫秒和 604、597、593 毫秒。僅限此機、此開局及 Python 觀戰與匯出存檔，不外推到整體遊戲。全城掃描每次從 16 次降至 1 次。另見[介面複用測試](../ui-localization-batches/README.md)。

在含對照提交的完整 Git 倉庫根目錄，以 Python 3.13、專案固定版本 Playwright 和 Chromium 執行。browser.cjs 自行開關兩個臨時伺服器。browser-final.jsonl 是最後一次桌面與觸控模擬，檢查七頁寬度、頁面錯誤、造船和設立工坊。node.txt 保留全部前端腳本結果。

```sh
set -e
D=docs/verification/map-525-530
shasum -a 256 -c "$D/SHA256SUMS"
PYTHONPATH=source python3 -B "$D/replay.py"
PYTHONPATH=source:tests python3 -B -m unittest test_remake_strategy test_remake_map_military test_remake_city_development test_remake_regional_market
PYTHONPATH=source:tests python3 -B -m unittest test_remake_command_books test_remake_strategic_ai test_remake_diplomacy test_remake_history_arc test_remake_officer_relations
for file in game/*.js; do node --check "$file"; done
for file in tests/test_remake_*.cjs; do node "$file"; done
node "$D/browser.cjs"
```
