# 聯姻親屬核對

[計畫與輸入](plan.json)採用 `5bdce11cff7218ec6daf705fb71e5735434cd9f5` 為對照，種子 2026。先核對主目錄 29 個劇本各兩種地圖，再納入 279 年 11 月的附加劇本，用相同配置重新配對。兩輪主目錄記錄按相同欄位核對。驗收限定於本作收錄的家譜與已知關係，未考訂家譜以外的人物或史料。

| 輸入 | 開局 | 同勢力君主與人物配對 | 有血親記錄或可推導 | 修正血親漏列次數 | 去重後血親組合 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 主目錄 | 58 | 20,654 | 1,343 | 627 | 51 |
| 279 年 11 月 | 2 | 210 | 4 | 2 | 1 |
| 合計 | 60 | 20,864 | 1,347 | 629 | 52 |

[對照逐局資料](baseline.jsonl)、[修改後逐局資料](final.jsonl)、[配對結果](result.json)均由腳本產出。無未配對樣本或中止，原有身分無遺失，補回近親 358 次、其他血親 271 次。另補入遊戲家譜中的丁原、呂布義父子，共 4 個開局。去重按君主及人物組合計，同一關係在不同劇本、地圖重複出現只計一次。這些數值反映宗室判定，實際婚配還須滿足婚姻狀態、年齡、名額、在城、外交及報價規則。

## 資料邊界

- 以 `game/lineage-data.js` 已核定的人物識別碼及關係為準，含作品既有的演義設定。由 `tools/kin45/generate.py` 產生離線查詢資料，沒有從姓氏或語言顯示名推定親屬。補充家譜後須執行產生器，回歸會比對輸出。
- 查詢按同一父親或母親、已登記的手足、祖孫、叔姑舅姨與姪甥、堂表親核對。已故或僅存在於參考資料的人物可連接兩位在籍者，不會自行成為聯姻候選。養子女沿用既有的有效年份限制，僅認直接收養。撫養、婚姻、親善和結義都不推導出血緣。結義限現任君主與本勢力當事人。保留馬騰與馬岱的專案既有旁系認定。
- 每次報價共用一個親屬索引，固定資料可重用。換君、調動、出征、婚育、結義、登場或讀檔後，重新按當前人物與所在地查詢。新婚配同步用更新的直系與手足資料核對，既有婚姻讀檔仍按原規則驗證。未將新資料注入繼承、初始親善或入仕分配。
- 家譜核對程式直接從遊戲家譜讀取關係，按每一對人物計算，與正式的宗室索引分開。逐局確認查詢前後存檔一致。兩份官渡私人存檔另按上一輪工具重跑，逐旬結果、聯姻及兩種介面結果與上一輪一致，未收錄原檔。

## 復算

Python 3.13.16。使用專案原有 Rust 行軍核心。在倉庫根目錄執行以下指令，對照與新版共用遊戲資料及同一行軍庫。可先核對 SHA-256 再執行產生器。

```sh
export PYTHONPATH=source:tests PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
shasum -a 256 -c docs/verification/kin45/SHA256SUMS
python3 tools/kin45/generate.py
mkdir -p build/kin45/parent/build
git archive 5bdce11cff7218ec6daf705fb71e5735434cd9f5 source | tar -x -C build/kin45/parent
test -e build/kin45/parent/game || ln -s "$PWD/game" build/kin45/parent/game
test -e build/kin45/parent/build/march-core || ln -s "$PWD/build/march-core" build/kin45/parent/build/march-core
PYTHONPATH=build/kin45/parent/source:$PYTHONPATH python3 tools/kin45/audit.py >build/kin45/baseline.jsonl
python3 tools/kin45/audit.py >build/kin45/final.jsonl
python3 tools/kin45/compare.py build/kin45/baseline.jsonl build/kin45/final.jsonl >build/kin45/result.json
for f in baseline.jsonl final.jsonl result.json; do cmp "build/kin45/$f" "docs/verification/kin45/$f"; done
python3 -m unittest -v test_remake_lineage test_remake_households test_remake_officer_bonds test_remake_family_ages test_remake_family_ai test_remake_family_changes test_remake_succession_depositions test_remake_diplomacy test_remake_officer_relations test_remake_strategy
```

兩份授權存檔的重播方法見[上一輪紀錄](../kin44/README.md)。本輪在同一台機器以 18946 埠另啟測試伺服器，將 `ui.cjs` 的階段參數改成 `kin45`，將該埠作為兩個瀏覽器測試的最後一個參數。兩份存檔的雜湊均在讀取前確認。

本輪 [Python 回歸](python.txt)共 177 項通過。兩份官渡存檔均完成遊戲指令與瀏覽器重播，四份輸出均以 cmp 核對，與上一輪相同。

## 語系重建

第一次遠端檢查在繁中詞表重建後發現未同步的差異。新增的家譜識別碼包含「周氏」，觸發詞表收錄原字保留規則。執行 `python3 game/build_message_locales.py` 與 `python3 game/build_locales.py` 後，只有此詞條新增，再次產生的檔案完全相同。已重跑[八組 JavaScript 檢查](javascript.txt)和兩份官渡存檔的瀏覽器驗收。

詞表更新也會改變君主歸屬報告中的語系檔摘要。第二次遠端重建指出摘要過期，已執行 `python3 tools/scenario-history/ruler_audit.py --write`。報告僅變更 locale_sha256。其餘欄位逐一比對無異，audit、ruler_audit、retainer_audit 三項 --check 均通過。
