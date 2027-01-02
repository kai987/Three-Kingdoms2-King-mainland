# 貂蟬、大喬、小喬的登場與壽命

本次以 `bf5fcf1cd17de810fc378c563dd32c5976c6a158` 為基準，保留原始劇本、人物識別碼和出生年。下表的卒年是遊戲設定，年齡按遊戲年減出生年計算。

| 人物 | 出生 | 13 歲登場 | 15 歲可入仕 | 原卒年 | 新卒年 | 壽命 | 新增在野開局 |
|---|---:|---:|---:|---:|---:|---:|---|
| 貂蟬 | 176 | 189 | 191 | 198 | 232 | 56 | 下邳 16 個 |
| 大喬 | 177 | 190 | 192 | 210 | 237 | 60 | 廬江 11 個 |
| 小喬 | 178 | 191 | 193 | 210 | 239 | 61 | 廬江 12 個 |

劇本讀入時一次更新人物、在野名冊與安置紀錄。只為超過舊卒年、仍在新壽命內且原先因死亡被排除的人物增設居城。貂蟬沿用 198 年劇本的下邳，二喬沿用早期登場地廬江。這些開局不指定雇主或增加兵力。新設定隨劇本載入，回合內不增加查詢。玩家與觀戰共用原本的月初登場及跨年退場邏輯。史實壽命下，存活至卒年年底的人物在次年正月結算一次。無壽命模式不觸發自然退場。

## 驗收

- 使用種子 2026、觀戰席位、史實女性擴充及實裝路線。逐一比較關閉與啟用本次壽命調整的 30 個劇本，每個各測核心與全域。要求 60 組全數配對，三人的出生、登場與可入仕年零偏差，延長期間以外的實際居城與歸屬零變更，全部通過戰役狀態驗證。
- [原始結果](openings.csv)共 60 組，無漏測。19 個劇本增加至少一人。每行附原始劇本 SHA-256，`-` 表示未在冊，箭頭表示開局差異。首次回歸發現安置統計未隨在野名冊更新，修正後 106 項既有回歸與 5 項新增測試全部通過。
- 從 188 年 6 月逐月推進到 194 年。從 227 年及 235 年推進，核對 233、238、240 年退場與事件次數。從 238 年推進至 240 年檢查無壽命模式。測試只推進遊戲日曆和勢力狀態，不執行 AI 的自主決策。
- 以舊設定建立 210 年 11 月與 211 年正月存檔，驗證在世者延壽、已故者不復活、原本缺席者不補入。另由 198 年 3 月推進至 240 年，以舊版壓縮存檔連續讀寫兩次，三人各保留一次退場記錄。

在專案根目錄用 Python 3 和 Node.js 複驗。

```sh
export PYTHONPATH="$PWD/source:$PWD/tests"
shasum -a 256 -c docs/verification/lifespans/SHA256SUMS
python3 docs/verification/lifespans/verify.py | diff -u docs/verification/lifespans/openings.csv -
python3 -m unittest test_remake_women_lifespans test_remake_placement_completion \
  test_remake_historical_scenarios test_remake_historical_succession test_remake_family_ages \
  test_remake_officer_bonds.Bonds.test_women_debut_before_service_without_pay_or_military_eligibility \
  test_remake_save_transfer
```
