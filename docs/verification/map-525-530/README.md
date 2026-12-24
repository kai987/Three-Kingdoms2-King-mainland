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

## 靜態網頁與 CI 複核

以 08427b25 為修正前對照。第一個靜態網頁包在造船確認後被瀏覽器的命令清單拒絕，沒有提交任何變更。worker-first.txt 用同一個入口重現 400。補登 strategy 後，worker-final.txt 的 40 項涵蓋首次扣金、過期指令拒絕及壓縮存檔復原。static-browser.jsonl 是修正後在提交前建置的網頁包，兩種視口都經過真實 Worker 和確認對話框。另有 140 項命令書、AI、外交、人脈和史事回歸，見 expanded.txt。

openings.py 依兩份劇本索引和封面人物逐一開局。openings.jsonl 每列為資料檔、勢力、該勢力都市數、可出航都市數、史事數、設立工坊的都市。30 個劇本均重讀兩次軍議並核對存檔不變，再設立工坊和讀回壓縮存檔。史實 24 個、假想 6 個均通過。

首次 PR 驗證 51684921501 的戰役分片在收集階段停止，見 ci-first.txt。補登測試檔後，ci-inventory.txt 保存兩個後端各六個分片的清單，各自完整覆蓋 221 個模組，無重複。ci-checks.txt 記錄登記後的規則測試。touch-first.txt 是舊版合併用例在攻城階段耗盡 240 秒的記錄。編隊、野戰與攻城現在各開一個頁面，沿用原本時限、畫素、傷亡和亂數驗證。browser-scope-first.txt 和 browser-scope.txt 記錄用例數從 84 增加到 86 後的登記檢查。

```sh
PYTHONPATH=source python3 -B "$D/openings.py"
PYTHONPATH=source:tests python3 -B -m unittest test_remake_browser_runtime test_remake_strategy
PYTHONPATH=source:tests python3 -B -m unittest test_remake_ci_shards test_remake_ci_scope test_remake_ci_scoped_runner
for backend in python rust; do
  for n in 1 2 3 4 5 6; do
    MARCH_CORE_BACKEND=$backend python3 -B tools/ci/run_campaign_tests.py --shard "$n" --shards 6 --list-only
  done
done
python3 -B game/build_web.py --output build/web
node "$D/browser.cjs" build/web
tools/browser-tests/node_modules/.bin/playwright test -c tools/browser-tests/playwright.config.mjs --project=touch-chromium tests/browser_soldier_ui.spec.mjs --grep 'field soldier formations|renders four attack frames'
```

修正 2388111e 的命令對話登記。第 51686247998 次驗證及本機重跑都查出網頁多了 strategy 命令、對話清單尚未宣告其回饋模式。見 dialogue-first.txt。軍議以自己的面板和紀要回饋，避免重複彈出對話。node-final.txt 為修正後全部 104 份前端檢查，static-final.jsonl 為重建後的桌面及觸控驗收。touch-final.txt 為拆分後三項實機模擬，均通過。ci-final.txt 額外加入 test_remake_ci_gate，108 項通過。日誌中的 observation 校驗失敗來自刻意竄改臨時樣本、確認驗收閘門拒收的測試。
