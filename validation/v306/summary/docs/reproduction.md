# 原始證據與復算

## 身份

凍結開發基準為 `a30e7d4aae3a25be75553cba8ec36a40a6904a66`。初始化時遠端 main 為 `f1ac8436ddd9048a53caa92c88c5188bc06363a1`，與開發基準的 merge-base 相同於開發基準。原始比較引擎為 `10a2d0cf31a813551c3a747d8026a63f4f07cac8`。候選於 `8b51709d5285bb6117d7b919d25a7051179012d5` 預提交凍結。修正觀測器後由 `e5c1c8c9fa9755fe9cc93ad7456076d54308379f` 執行正式局部與自然對照。最終 `3e57aa98dab33c849c4f3eeb796e055bf0e527e9` 更新生成報告的訊息指紋，source 和 game Git 樹等於正式執行版本。

歷史資料使用本歸檔繼承的 V3053 B1／B2 ZIP，V3054 實餐帳、V3055 決策帳和 V3056 觀察事務驗收。凍結協議列出原開局、世界與 RNG 憑證、終局、原始事件流各 SHA-256、種子、開關、引擎、原生庫、場景和地圖。

## 純資料核驗

在歸檔工作樹根目錄執行。

```sh
cd validation/v306
shasum -a 256 -c SHA256SUMS.txt
python3 -B summary/sources/verify_v306.py raw /tmp/tk2-v306-recomputed --protocol summary/checks/frozen-protocol.json
python3 -B summary/sources/verify_performance.py raw summary/checks/frozen-protocol.json /tmp/tk2-v306-performance.json
```

驗證程式從真實時間順序、結算日、原始口糧權重、兵員折算、餘額、兵糧異動和逐官飢損獨立重算。城池新增缺口、較少活動、沒有可比容量、實際飢損及未完任務均保留各自欄位。局部額外領糧含初裝和沿途實收，返程由下一個旅程身份區分。

## 文件欄位

| 文件 | 內容 |
| --- | --- |
| `raw/<場次>/execution.json` | 情境、規則、原始成員指紋、實際世界與 RNG 憑證、監測用量、封口狀態和輸出摘要。 |
| `events.jsonl.gz` | 原順序的補給、戰鬥、命令、城市與軍隊結算，以及倉庫、金、運送和命令書流水。局部檔前綴使用歷史流參照和各命令摘要。 |
| `rations.jsonl.gz` | 實餐的實際起止位置、兵員折算、權重、除數、口糧和 credit 的前後值，以及同次節點報價和公開預測輸入。 |
| `city-purity.json` | 六場各自的觀察關閉條件、逐指令世界與 RNG 比較，以及缺糧城市逐員扣兵。 |
| `data/independent-results.json` | 獨立重算結果、各對門檻、配對暴露、未完運隊和袋糧、金糧貨流與原案對照。 |
| `data/published-observer-requests.csv` | 舊觀察的有效截止、原始截止分子，申請分母與未解、取消及未完量。每列按全期或冬季整理。 |
| `raw/timing/` | 固定命令的熱身和實際樣本、進程 RSS、候選預測查詢與命中行為。 |
| `raw/attempts/` 和 `summary/attempts/` | 已被後續封口原賬取代的觀測嘗試和必要失敗證據。 |

貨糧、城市倉、袋糧和已支付餐分開對帳。推估應領與原觀察申請不能當成真實實收。空白比較欄位表示該臂沒有可比較的城市結算。

## 實際命令復放

在開發工作樹檢出正式執行 SHA，按倉庫說明建置原生核心。正式原證使用 ARM64 macOS、Python 3.13、Rust，並核對原生核心二進位摘要。將下方的目錄替換為各工作樹根目錄即可。

```sh
PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust python3.13 -B tools/economy-balance/v306_run.py /path/to/archive/validation /tmp/tk2-v306-219-on 219 on
PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust python3.13 -B tools/economy-balance/v306_run.py /path/to/archive/validation /tmp/tk2-v306-N2-off N2 off
```

實驗 ID 為 190、219、N1、N2、N3。每個有 off 和 on 兩個預登記條件。原情境的局部復放均從有完整原事件的開局重建紀錄器，跨過可信世界、RNG 與事件邊界才切換候選。原始結果使用依序比對的事件內容，JSON 欄位的保留順序由參考程式單獨記錄。補採城市飢損和觀察純度使用同一封口開局，完整核對既有場次的世界和 RNG。補採未進入經濟矩陣計數。

```sh
PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust python3.13 -B summary/sources/check_city_garrison_and_purity.py /path/to/developer raw/N2-on /tmp/tk2-v306-N2-on-purity.json
```

歷史 V3056 骨架及兩項 P2 證據按源頭引用。原編制不擴展到 45 場矩陣、五年或二十年。自然場次窗口末的運隊及袋糧繼續作為未閉責任。

[凍結協議](../checks/frozen-protocol.json) · [數據包索引](../checks/file-index.json) · [嘗試記錄](../attempts/)
