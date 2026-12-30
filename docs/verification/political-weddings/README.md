# 宗室聯姻與再婚

從「軍議 → 家族」安排，先啟用家族試行。沿用[談判及出價](../marriage-affinity/README.md)和[女性武將登場](../women-debut/README.md)，外交婚姻中的配偶條件以本頁為準。這是遊戲規則，測試情境中的婚配並非史實事件。

## 選擇名分

- 外交聯姻仍限兩方在位君主、符合繼承系統記錄的血親、有效收養關係和指定繼承人。女性武將滿 13 歲、男性滿 15 歲可婚配。未入仕女性武將可遷居，滿 15 歲後才可入仕。
- 有過婚史、喪偶或育有子女均不妨礙再婚，不設等待期。已有有效婚姻的女性須先解除原婚。家族頁會依本局家譜顯示「已離異」「喪偶」和子女人數。沒有遊戲記錄時不推測婚史。再婚不轉移舊婚子女，原父母、家譜、繼承與原有孕期記錄都保留。
- 君主已有正妻時可選「納妾 → 外交聯姻」或「納妾 → 聯姻收編降將」。君主共用 8 個側室名額，包含已在本勢力迎娶者。沒有正妻時只能迎娶正妻。已有配偶的普通宗室仍受外交婚配限制。本勢力內婚配按原職位名額辦理。
- 我方女性也能選擇已有正妻、尚有側室名額的對方君主。在位君主不可轉仕。聯姻結盟時雙方各留原勢力。聯姻收編的對象仍限我方俘虜或有亡國原屬記錄的在野武將，一次一人。
- 每對勢力同時限一段外交聯姻。談判及確認窗列明正妻或側室、婚後占用名額及人員去向。成交才收 1 命令書、100 金及報價，沿用正妻對納妾的親善反應。解除外交聯姻釋放名額，不自動退回人員。正妻空缺時可扶正。

## 執行與驗收

家族視圖在原有婚姻與子女迴圈中統計前婚原因及子女人數。每次視圖和每次婚配命令各建立一次家族資格索引。成交時重新查配偶、君位、空位、軍務與外交狀態。名分與現狀不符即拒絕。婚姻變動、繼位、死亡、易主、出征、財物或關係更新後，下一次命令讀取最新狀態。沿用原有家譜、外交及觀戰資料，不新增 AI 自動締結條約或割城的行為。

基線與門檻見 [plan.json](plan.json)，實測見 [results.json](results.json)。首輪兩個測例的設置有誤，分別漏掉原太守離任後的職務同步，以及讓額滿測例包含直系親屬。改用正式同步函式及八名隨機招親配偶後重測，保留職務和禁婚檢查。回歸涵蓋失敗回滾、雙向聯姻、跨國再婚、子女歸屬、額滿、唯一有效聯姻、解婚、降將收編、扶正與存讀。全劇本核對沿用上一版的逐筆結果，非長期經濟模擬。

```sh
export PYTHONPATH=source:tests:tools/economy-balance PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c docs/verification/political-weddings/SHA256SUMS
python3 -m unittest -v test_remake_officer_bonds test_remake_family_changes test_remake_family_ages test_remake_households test_remake_family_ai test_remake_clerk_pool test_remake_civic
python3 -m unittest -v test_remake_diplomacy test_remake_command_books test_remake_succession_depositions test_remake_historical_succession test_remake_save_transfer
```

按[女性武將復驗步驟](../women-debut/README.md#復驗)比對四份 JSONL、跑前端檢查和瀏覽器測試。瀏覽器使用專案安裝的 Chromium。驗收程式以 208 年十月臨時存檔覆蓋已有正妻的我方君主、喪偶育有子女的吳方宗室及我方俘虜，另直接開局檢查 13 歲遷居及金糧裝備報價。
