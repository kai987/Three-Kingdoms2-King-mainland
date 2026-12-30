# 城池區域統一驗收

同一開局先依全域的海岸、水面及周邊行政區建立一份分區。普通戰役按城池 ID 選取已有的區域，未開放鄰城的共邊改作外緣，其餘格點留空。選劇本、勢力色和人口密度共用輪廓與面積。舊版未載入 GIS 的地形工具和交通計算維持原流程。

## 對照結果

| 項目 | 基準 | 修改後 |
| --- | ---: | ---: |
| 開局數 | 30 | 30 |
| 本土城池記錄 | 4,270 | 4,270 |
| 未配對 | 0 | 0 |
| 輪廓不同 | 4,270 | 0 |
| 陸地面積不同 | 4,270 | 0 |
| 區域圖配色不同 | 183 | 0 |
| 城池座標落在其他區域或空白格 | 0 | 0 |

before.csv 與 after.csv 的 30 個全域 SHA-256 逐一相同，涵蓋 6,310 筆全域城池記錄。摘要輸入為依序排列的 ID、網格範圍、路徑、內外邊、州界、陸地面積和地表與分區陣列。赤壁敦煌的普通戰役顯示由 193,729 改為全域的 133,720 km²，江夏由 20,221 改為 20,072 km²。數字為遊戲估算。

- 同一開局及有序本土城池清單共用一份全域網格。更換投影、行政區、GIS 或疆域資料表會清除快取。切換可見域外城池只重排索引，縮放和易主不重分區。最多保留三份開局，單份只保留最近一次部分顯示和對應的等積投影。
- tests/test_remake_rim.cjs 逐格檢查可見編號、隱藏城、內外緣、城池落點、配色、人口密度、開局和投影切換、易主後資料與網格複用。另抽查缺少三座域外城的舊城池集合及變更本土清單。suite.log 記錄 92 個遊戲 JS 語法檢查與 104 個 Node 測試檔通過。
- browser.jsonl 為 Chromium 赤壁開局實測。桌面進入普通戰役 142 城，觸控進入全域戰役 210 城。先比對兩個預覽，檢查敦煌、江夏落在可選輪廓內，再比對開局、近景、全圖、人口圖層。第一次桌面測試未等廣域底圖解碼就讀取遼東等積投影的輪廓，於斷言停止，未進入觸控測試。browser-first.log 保留該次輸出，專案絕對路徑改為相對路徑。改為等候 GIS 圖層就緒後兩種視窗均通過。

## 獨立復算

從專案根目錄執行。使用 plan.md 的環境及 tools/browser-tests 鎖定的 Playwright 與 Chromium。瀏覽器腳本各自啟動短暫的本機服務。

```sh
set -eu
d=docs/verification/unified-districts
out=$(mktemp -d)
git show e8b5a09c5504f7fd636eeb7de6cf55fbd1fb7b3c:game/map-realms.js > "$out/original.cjs"
node "$d/audit.cjs" "$out/original.cjs" > "$out/before.csv"
cmp "$d/before.csv" "$out/before.csv"
node "$d/audit.cjs" > "$out/after.csv"
cmp "$d/after.csv" "$out/after.csv"
node "$d/browser.cjs" > "$out/browser.jsonl"
cmp "$d/browser.jsonl" "$out/browser.jsonl"
sh "$d/check.sh" > "$out/suite.log" 2>&1
shasum -a 256 -c "$d/SHA256SUMS"
```
