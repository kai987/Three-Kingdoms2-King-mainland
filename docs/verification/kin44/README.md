# 城市名冊、姓名顯示與聯姻資格驗收

本輪對照為 `7767233e94d9c2d060470f81cd4efcd43bdaadc5`。分支、存檔摘要、測項及通過條件見 [plan.json](plan.json)。不收錄私人存檔與截圖。測試資料來自官渡全域第 159 旬，未修改原檔。Python 3.13.16、Node 24.18.0、Playwright 1.64.1。

## 實測

[舊版前端](before.json)與[修改後](after.json)均用本輪本地伺服器讀同一檔，對照組僅換回基準的六個前端檔案。傳統介面 1440 × 900、油畫介面 390 × 844 都切換日文與繁中。兩次早期試跑在手機版讀檔尚未解鎖時開啟名冊，等待名冊 25 秒後停止，未配對，不計入結果。加入讀檔完成條件後重新跑完兩組，無遺漏。

| 測項 | 對照 | 修改後 |
| --- | --- | --- |
| 城市名冊捲動 31 像素，表頭與頭像重疊處最上層 | BUTTON | TH |
| 未入仕篩選的狀態欄含標籤列數，每語言每版面 | 1 / 1 | 0 / 1 |
| 日文家譜 | 刘徳英、劉建恭 | 劉徳英、劉建恭 |
| 繁中家譜 | 劉德英、劉建恭 | 劉德英、劉建恭 |
| 家族面板 | 馬岱不在候選中，無押運說明 | 顯示押運路線與返城條件 |

[逐旬紀錄](replay.json)以玩家不另下令為條件。第 159 至 160 旬馬岱在去程，第 161 至 163 旬在回程，第 164 旬回到扶風後重新列入候選。當時同勢力相容人選 12 人，外勢力宗室相容人選 3 人。人數為配對條件初篩，成交另受外交、聘禮等條件限制。在兩份獨立記憶體副本各完成一次內婚及外交聯姻，沒有把兩次結果疊加。逐次比較查詢前後存檔與原始檔案。

[Python 回歸](python.txt)共 161 項通過，另有 [8 組 JavaScript 回歸](javascript.txt)通過。劉備麾下關羽、張飛各自完成一次外交聯姻測試。宗室查詢每次只建一次家族索引，結義按當時的君主、在籍人員及直接結義紀錄判斷。換君、結義、出勤或回城後重新查詢，結義不傳給下一代，不改血親與繼承序。

## 重現

從倉庫根目錄執行，使用專案原有的 Rust 行軍核心與瀏覽器測試環境。私有存檔路徑由執行者提供，兩個重播工具會先核對 SHA-256。無此檔案仍可獨立執行 Python 及 JavaScript 回歸。測試耗時隨機器而異。

```sh
shasum -a 256 -c docs/verification/kin44/SHA256SUMS
export PYTHONPATH=source:tests PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -m unittest -v test_remake_officer_bonds test_remake_family_ages test_remake_family_ai test_remake_family_changes test_remake_diplomacy test_remake_lineage test_remake_strategy test_remake_officer_relations
sh tools/kin44/check-js.sh
mkdir -p build/kin44
python3 tools/kin44/save.py "$SAVE" > build/kin44/replay.json
cmp build/kin44/replay.json docs/verification/kin44/replay.json
# 另開終端執行 python3 -I -S -B game/serve.py --port 18944
for phase in before after; do
  node tools/kin44/ui.cjs "$SAVE" "$phase"
  cmp "build/kin44/$phase/report.json" "docs/verification/kin44/$phase.json"
done
```

## 孫策在位的官渡後續存檔

[第二輪條件](sun-plan.json)固定第 237 旬（206 年 7 月 21 日），玩家為劉備，吳方君主為孫策。兩次讀取相同輸入，無未配對樣本。[對照](sun-before.json)缺少孫尚香。[調整後](sun-after.json)引用已審定家譜 `tools/kin37/relations.txt` 的孫堅父女關係，僅補在本次聯姻查詢的親屬索引。兩輪均只建一次索引，未變更原檔、入仕年齡、君主繼承或外交限制。

[日文實機結果](sun-ui.json)顯示「沛」的家族面板與外交交易面板均能選到孫尚香。以家族面板的接受聯姻試算，無額外聘禮時總分 +35，成功率 100%，固定費用 100 金。在獨立記憶體副本下令並重新讀檔後，糜氏仍為正妻，孫尚香仍未入仕，兩勢力不可同時再結第二段婚盟。

重現時沿用前述環境，`SAVE2` 指向第二份原檔。對照組使用 `8187af0cdaccbec4a175d5cc8c2696da8c79cd49` 的 Python 模組。請在另一個終端以本輪程式啟動 `python3 -I -S -B game/serve.py --port 18945`。

```sh
mkdir -p build/kin44/parent/build
git archive 8187af0cdaccbec4a175d5cc8c2696da8c79cd49 source | tar -x -C build/kin44/parent
test -e build/kin44/parent/game || ln -s "$PWD/game" build/kin44/parent/game
test -e build/kin44/parent/build/march-core || ln -s "$PWD/build/march-core" build/kin44/parent/build/march-core
PYTHONPATH=build/kin44/parent/source:$PYTHONPATH python3 tools/kin44/sun.py "$SAVE2" before
python3 tools/kin44/sun.py "$SAVE2" after
node tools/kin44/sun-ui.cjs "$SAVE2"
python3 -m unittest -v test_remake_officer_bonds test_remake_family_ages test_remake_family_ai test_remake_family_changes test_remake_lineage
```

[本輪 Python 回歸](sun-python.txt)共 85 項通過，涵蓋兩兄弟在位時的資格、年齡、家族異動與家譜。前一份官渡存檔也從第 159 旬重新跑至第 164 旬，逐旬輸出與 [replay.json](replay.json) 完全相同。復算對照時，曾因隔離目錄缺少遊戲配置與行軍動態庫而在載入前停止。按上面指令連結相同的資料與動態庫後，對照結果與原先輸出逐位元組相同。
