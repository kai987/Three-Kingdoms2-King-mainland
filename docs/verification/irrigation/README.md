# 十項水利竣工驗收

[工程成本、受益範圍及歲修規則](../../historical-works.md) · [凍結條件](plan.json) · [原始測值](results.json) · [檢查紀錄](results.txt) · [輸入校驗](SHA256SUMS)

開發分支為 `codex/irrigation-fields-upkeep`。對照版本為 `82e11e4b62bb50c4edf3ddb65bea38a7c10e8394`，當時遠端 main 為 `99a29041fdd73883d82abb06de1ca67969b1f343`。上一輪的[工程驗收](../works2/README.md)保留在原處。此輪以玩家指定的十列百分比為對照，效益按工程逐一隔離。史料支持工程用途，跨城權重、減損、開墾與歲修成本是遊戲設定。

## 測量範圍

- 開局採種子 2026。依兩份劇本目錄各載入核心與全域，30 劇本共 60 局。24 個史實劇本的兩種範圍各有 10 案、13 組工程與城市配對，6 個假想劇本均無史實工程。讀兩次工程簿、比較存檔校驗值。原始資料 `openings` 每列列出劇本雜湊與兩種範圍的城市數、水利項數、受益配對數。
- 完工實驗固定 234 年 2 月的核心地形，開啟農牧面積及第 13 版災害。每案獨立把月份移到開放日，以魏方接管工程城，設 20 萬人口、1 萬金、8 萬糧，將受益城整備設為本城上限，隔離既有整備增益。每旬連續兩次呼叫軍議結算。原始資料 `fields` 列出竣工前後的已墾總面積、耕地上限、每平方公里單產及滿開發潛力。10 案的已墾總面積與牧地上限均不變。
- 每對以七月極端乾濕條件各遍歷 0 至 99 的防災判定，檢查第三旬的成災數，合計 2,600 個受益城判定。以 100 單位原損失核對減損。此為窮舉條件測試，不用隨機天候推估年災率。
- 推進至完工後第 36 旬，核算無庫存時的購料與工費，重入不重付。每一筆 `upkeep` 依序記錄結算旬、失修級數、付款旬、金額、所用庫存木材與工具。沒有漏配、效益誤差超限、免費開墾、重複付款或額外戰役亂數消耗。單產因顯示取整容許絕對差 0.002，其餘以整數核對。
- 專項測試另含實際 45 旬蜀方戰役，在第 9、44、45 旬結束時存讀比對。另用控制情境檢查失修四次、先付款後缺工、重修復產、跨城疊加、工役共用、混合災情、災損遞延及舊檔接續。建置後在 Chromium 桌面和橫屏觸控檢查軍議、開工確認、收益、鄰城、歲修、日文顯示及存讀。彈窗檢查沿用呈現用事件樣本。停在技術驗收，未做多種子長期經濟平衡推論。

## 復算

從本次提交的專案根目錄執行。使用 Python 3.13.16、Node 24.18.0 以及專案瀏覽器測試所用的 Playwright Chromium。校驗清單涵蓋本次變更，遊戲共同輸入由對照提交及各劇本 SHA-256 定位。復算預設只比對，僅重建驗收資料時才給 `verify.py` 加上 `--write`。

```sh
shasum -a 256 -c docs/verification/irrigation/SHA256SUMS
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests:tools/economy-balance
python3 tools/irrigation/verify.py
python3 -m unittest -v test_remake_irrigation
python3 -m unittest test_remake_diannong test_remake_refugees test_remake_ci_shards test_remake_locales test_remake_ten_day_calendar
bash tools/historical-works/check.sh
python3 -B game/build_web.py --output build/irrigation/review
python3 -m http.server 18369 -b 127.0.0.1 -d build/irrigation/review
```

在另一個終端執行 `node tools/historical-works/smoke.mjs http://127.0.0.1:18369/`。畫面輸出到 `build/works2`，不覆寫舊版驗收歸檔。
