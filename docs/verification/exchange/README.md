# 綜合交涉與聯姻報價

從「外交 → 綜合交涉」選擇勢力、交割城與使者。城池地圖、雙方條件、出兵或聯姻選項和即時成功率共用一個彈窗。桌面可滾輪縮放、拖曳，手機可雙指縮放。也可用按鈕定位雙方、各自領地或全圖。點擊城域或城點即可增減交易城池，亦可從城價清單勾選。金色為我方，青色為對方，灰色第三方只能檢視。

## 一次交易

- 金、糧、寶可單獨使用或搭配其他條件。「拉滿」只改該欄，受可用庫存、單位及收方交割城容量限制。單一物資只可單向交付。單純贈與金糧寶改善感情仍走親善指令。
- 預設由交割城支付。勾選「全勢力調集」才可動用我方其他保留城池的可用金、糧、寶，先本城再按城池識別碼順序扣除。割讓城不參與調集，已承諾的糧食不可重複支付。未額外預留玩家未來開支，拉滿可能耗盡可用庫存。對方只從其交割城出資，保留必要現金、口糧和最後一件寶。外交交割即時結算，不建立商隊。
- 每方可選一名可轉仕武將、一名本方扣押且原屬對方的戰俘、一件交割城裝備。使者與在位君主不得轉仕。所部歸原城預備兵，歸俘回到原勢力。裝備列出持有人，佩用中的會先卸下，收方君主已有的同款不可再選。交割城更換後重查來源。
- 可同時割讓多座城，雙方各留至少一座原有城池。府庫、糧、寶和預備兵隨城移交，武將及所部撤往保留城。綜合交涉割讓交割城後改由保留城接替。撤防安置不足時，預告超額人數，確認後低忠誠者轉為在野，所部歸預備兵。君主、簽約人、執勤者等受保護，無法妥善安置則整筆取消。
- 附加條款可選同盟、宗室聯姻、聯姻結盟或請盟軍立即出兵，受當前外交與戰局限制。綜合交涉中的聯姻雙方各留原勢力，須啟用家族試行。「軍議 → 家族」另有接入、送出和收編降將，資格見[宗室聯姻](../political-weddings/README.md)。收編降將仍採個人安置費與確定成交制。
- 盟軍出兵會檢查目標、出兵名額、命令書、兵力、路線、糧秣及軍費。交涉成功率只表示對方同意的機率。無法派兵則回滾整筆指令。AI 回合未新增主動賣城或買將。

## 算價及邊界

聯姻主因為外交感情、雙方實力差距及相對戰爭壓力，另算身分、能力和個人親善。實力合計每城 1000 加預備兵與武將兵力。依出征中的攻擊和反攻聯軍辨認其他交戰勢力，同一對手只計一次。對方承受較大壓力時讓價，我方壓力較大時反向調整。感情越好，實力差和戰況權重越低。

金 20、糧 100 基本單位（本輪劇本顯示 1000）各一分，每寶五分。城價考慮人口、預備兵及城內金、糧、寶。聯姻另收本城 100 金，不折算聘禮。家族指令割讓本城時扣除隨城移交的重複估值。

淨分大於零必成。其餘以「我方出價 − 淨分 + 1」作為必成價。成功率為「向下取整（200 × 我方出價 ÷ 必成價）− 100」，最低為零。低於或等於半價不能交涉。介於 1% 與 99% 需明確同意冒險，改價後重新確認。拒絕只消耗該次命令書及一般外交使者行動，物資、人員、婚姻和領土均不交割。指令無效或執行失敗則完整回滾。

報價只供本次視圖或命令使用。勢力強度、敵手與庫存按當次狀態建立，共用掃描放在候選人配對之外。同旬內的易主、人事、出征、庫存、親善或外交變動均在下一次報價生效。送出時由戰役端覆核，預覽不消耗亂數或命令書。

## 驗收與復算

[範圍與門檻](plan.json)保留最初的確定成交規則及後續單項冒險出價變更。[結果](results.json)記錄已跑項目與中途修正。[逐期開局](openings.jsonl)包含零配對樣本。以種子 2026 各取劇本第一個持城的非中立勢力，對照前版同一批檔案雜湊、勢力及家族配對。配對數只檢查資格，不保證付得起。未進行長期經濟模擬。

使用專案的 Python、Node 和 tools/browser-tests 的 Chromium 環境，在根目錄執行下列命令。控制版可在計畫指定的 control 提交執行同一份 openings.py 並用 cmp 比對。網頁打包的版本欄位會隨提交改變。

```sh
set -eu
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests:tools/economy-balance
d=build/exchange
mkdir -p "$d"
shasum -a 256 -c docs/verification/exchange/SHA256SUMS
sh tools/officer-bonds/check-exchange.sh
python3 tools/officer-bonds/openings.py >"$d/openings.jsonl"
cmp docs/verification/exchange/openings.jsonl "$d/openings.jsonl"
for group in diplomacy_ui order_confirm strategy events civil_staff command_books economy_supply_events equipment
do
  node "tests/test_remake_$group.cjs"
done
bash tools/map-545/check.sh
node tests/test_remake_map_survey.cjs
python3 tools/officer-bonds/captive.py
python3 -B game/build_web.py --output "$d/site"
python3 -m http.server 18372 -b 127.0.0.1 -d "$d/site" >"$d/http.log" 2>&1 &
server=$!
trap 'kill "$server"' EXIT
curl --retry 5 --retry-connrefused -fsS http://127.0.0.1:18372/ -o /dev/null
node tools/officer-bonds/exchange.mjs
node tools/officer-bonds/marriage.mjs
```
