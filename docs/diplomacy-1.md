# Diplomacy 1.0　動態外交

赤壁全域戰役選劉備，從「外交 → 友好貿易」選韓玄，普通 50 即可向長沙買糧。展開「查看各勢力的外交感情」可看分數、條約與外交圖，白圈標示目前選擇的勢力。空城不參與外交。友好仍是 70，請求盟軍出兵的門檻不變。

## 交涉和結算

- 各版本貿易門檻均為 50。仍須有可用商路、庫存、金錢、容量與使者。商路經第三方時仍要求共同盟友或無主領地。雙方交戰或攻勢預警期間不能交易。玩家不會被 AI 自動賣出庫存。
- 以下動態規則適用於現行外交版本 2。舊存檔缺少的新欄位視為空，不補算過去交易，不重寫開局。未升級的舊版外交保留原來的其他指令和感情範圍。
- 每旬每對勢力只有第一筆成交加分，雙向共用。成交後至第三個後續旬為近期往來，可簽 12 旬通商協定。每旬首次成交從 +1 改為 +2，買入兵糧每批少付 1 金、寶物每件少付 5 金。交易金錢由買方移至賣方，不另發固定收入。
- 非盟友感情達 60 可互相借道 12 旬。感情低於 50 時可從派出城支付 300 金給對方資金最少的城，停戰 6 旬。停戰阻止雙方互攻和勸降，單獨借道不保證互不攻擊。交戰中不可簽訂上述協定，也不會召回已出發的部隊。
- 解除一般同盟時雙方 −40，解盟者與其他仍有城池的勢力各 −5。自然到期不扣分。史實及共同防禦同盟不能單方解除。敵對戰鬥結算清除雙方往來及協定，感情歸零。
- AI 選擇一般出征目標時，按雙方關係和近期交易調整優先順序，君主德望越高影響越大。指定支援與歷史目標仍優先。AI 可在有命令書和資源餘裕時向其他 AI 提議通商，或在缺糧時向強鄰求和。

## 月末與效能

玩家和觀戰共用 `_complete_turn`。每月第三旬在收穫之前只建一次已知路線的相鄰關係，對有路相接、同盟或停戰的每對勢力最多結算一次。交戰中、當旬史實破盟及無城者跳過。下列條件由上至下取第一個符合項目。

| 條件 | 感情變化 |
| --- | --- |
| 同盟 | +2，至多升至 100 |
| 停戰 | +5，至多升至 50 |
| 敵視 0 | 不自然恢復 |
| 強鄰至少五城且城數達己方三倍，近期沒有往來 | −2，最低降至 30，已低於 30 不變 |
| 雙方相鄰且面臨同一強鄰 | +2，至多升至 70 |
| 其他相鄰勢力 | +1，至多升至 60 |

一次報價先掃描交戰狀態一次，再從所有起點共同篩選可能到達的勢力，最後驗證買賣方向及雙方通行權。不跨命令保存報價。城主、聯盟、商路、交戰、協定、庫存、容量和價格都可能在同旬變動。通行權變更同時更新 Python、原生行軍與瀏覽器路徑快取。讀取視圖和讀檔不推進外交。

## 史料與遊戲估計

全域新開局增補邪馬臺與狗奴、伊都與邪馬臺、沃沮與高句麗、夫餘與挹婁、頓遜與扶南五組關係。依據[《三國志》卷三十](https://zh.wikisource.org/wiki/三國志/卷30)及[《梁書》卷五十四](https://zh.wikisource.org/wiki/梁書/卷54)記載的衝突、從屬與交往。分數、挹婁反叛分界取 224 年、跨劇本沿用範圍及費用均屬遊戲設計。其餘未設定的配對仍從 50 開始。

## 重現驗收

基線 `6868983f`。赤壁全域、新局種子 2026。49 分拒絕且資產不變，50 分可交易，同旬重複交易最多加分一次，每三旬僅掃一次月末邊界。全域江夏單起點的買賣搜尋合計少於 20 次。觀戰六旬每旬存讀後必須完全相同。保留固定開局的 1,653 對，包括後來滅亡的勢力，方便逐旬比較。[逐旬數據和存檔 SHA-256](verification/diplomacy-1/observer.txt) 僅供短期回歸，未評估長期平衡。

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
PYTHONPATH=source:tests python3 -B -m unittest test_remake_diplomacy test_remake_strategic_ai test_remake_march_preview test_remake_march_core test_remake_view_transport test_remake_ten_day_calendar test_remake_allied_travel test_remake_allied_settlement test_remake_route_transit test_remake_events test_remake_message_locales
node tests/test_remake_diplomacy_ui.cjs
node tests/test_remake_march_worker.cjs
node tests/test_remake_events.cjs
# 已安裝專案 Playwright 與 Chromium 時，在隔離的本機測試服驗證交易取消、成交及簽約
NODE_PATH=tools/browser-tests/node_modules node docs/verification/diplomacy-1/browser.cjs
python3 -B tools/scenario-history/ruler_audit.py --check
PYTHONPATH=source python3 -B docs/verification/diplomacy-1/observe.py | diff - docs/verification/diplomacy-1/observer.txt
```
