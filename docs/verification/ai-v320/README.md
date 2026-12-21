# V3.2.0　外交決策與換旬驗證

基線為 `f7e3450d982610770b5269cb54cd18aff0f0720b`，只改計算複用的對照為 `c90f032f888f83080cca7c9f4a032526a0478286`。正式版另調整親善、停戰決策。兩項實驗分開驗證，沒有用改變玩法後的時間宣稱加速。

## 判定方式

- 從赤壁一般、赤壁全域、天下歸晉全域開局，種子 2026，Python 行軍後端。各連續觀戰四旬，時間包含整個 observe_turn 命令和回傳畫面。指紋另外計算。對照與複用版分三輪交錯執行，次序為 AB、BA、AB。每旬的介面資料、精簡存檔 SHA-256 和亂數讀取次數必須全部相同。另用獨立執行統計呼叫，四項共同工作次數都須下降。正式版允許戰局改變，同一發送方對同一對象重複在途的親善使團須為零。
- 外交提案只在開啟 AI 佇列時共用同一份城池歸屬、勢力實力、邊界、交戰、在途使節與歷史戰線資料。每次外交命令成功便棄置，下一勢力重讀。實際下令仍檢查即時條件。計算結果不進入存檔，讀檔或換旬後不沿用。
- 原先只查看已完成的外交紀錄。現在只要己方使節仍帶禮物在途，電腦便暫停向同一對象重複送禮。反方向的使節、玩家手動派遣不受限。糧荒時先考慮結盟，再對較強的敵對鄰國考慮停戰。同類停戰優先處理實力較強的對象。只從近期不缺糧且有使節的城市中選擇，支付 300 金後至少留下 500 金，對方也要收得下。交戰中、史實重點戰線、玩家及最後一本命令書仍受原有限制。

## 實測

三輪每旬平均耗時的中位數如下。12 旬中每一個對照都有配對。首次隔離基線未接入共用遊戲設定，開局前即失敗，補上相同設定後重跑。微小差異可能受系統負載影響。

| 場景 | 原耗時 | 複用後 | 降幅 |
|---|---:|---:|---:|
| 208 一般 | 237.7 ms | 233.3 ms | 1.8% |
| 208 全域 | 535.3 ms | 519.7 ms | 2.9% |
| 279 全域 | 344.2 ms | 329.2 ms | 4.4% |
| 三場景合計取每旬均值 | 371.3 ms | 364.4 ms | 1.9% |

獨立計數共 12 旬。戰線判斷 21,653 → 965，邊界掃描 436 → 151，實力計算 26,359 → 6,533，禮物容量查詢 5,858 → 2,778。正式策略的同向重複使團峰值由 8 降為 0。這些數字只代表所測開局，沒有測量長期勝率。

## 重現

在儲存庫根目錄，以新的臨時目錄解出兩版 source/remake，將各自的 game 指向同一份遊戲配置。original、shared 為計數，帶數字的檔案為計時，policy 為正式策略。每輪輸出另存至對應的 JSONL，再以 report.py 比對。SHA256SUMS 包含基線測試資料與正式規則。

```sh
export MARCH_CORE_BACKEND=python PYTHONPATH=source:tests
tmp=$(mktemp -d)
for rev in f7e3450d c90f032f; do
  mkdir "$tmp/$rev"
  git archive "$rev" source/remake | tar -xf - -C "$tmp/$rev"
  ln -s "$PWD/game" "$tmp/$rev/game"
  PYTHONPATH="$tmp/$rev/source" python3 -B docs/verification/ai-v320/bench.py --counts
done
# 計時時按上述次序移除 --counts 執行。
python3 -B docs/verification/ai-v320/bench.py --counts
python3 -B docs/verification/ai-v320/report.py
shasum -a 256 -c docs/verification/ai-v320/SHA256SUMS
python3 -B -m unittest test_remake_ai_council test_remake_diplomacy test_remake_strategic_ai test_remake_history_arc test_remake_jin_opening test_remake_historical_campaigns test_remake_browser_runtime
```

以上七個 Python 測試模組在本機共通過 169 項測試。
