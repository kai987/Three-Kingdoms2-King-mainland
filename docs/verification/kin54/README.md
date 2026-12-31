# 關羽與關銀屏的父女關係

[《三國志》卷三十六〈關羽傳〉](https://zh.wikisource.org/zh-hant/三國志/卷36)記載孫權遣使為子求娶關羽之女，沒有記載她的名字。沿用遊戲傳記所述的傳說名「關銀屏」。史載標記只適用於父女關係，不推定生母或其他親屬。

## 結果

- [基準和門檻](plan.json)以開發分支上一版為準。[修正前的斷言](before.txt)顯示史實家譜取不到父親。重新編譯後，[逐筆比對](check.txt)只有一項來源由 L 改為 W，關索等文學關係仍按原規則過濾。
- [關羽的子女](down.jpg)和[關銀屏的父親](up.jpg)可雙向點選。[繁中和日文實測](ui.txt)均通過。歷史模式檢查了[全部 612 個人物](lineage.txt)。[43 項回歸](python.txt)包含納妾身分上限、降職、婚配血緣表與家庭 AI。本次沒有更動結算、婚姻規則或存檔。
- [實際開局名冊摘錄](rosters.jsonl)只保留兩人的欄位。30 個劇本各測核心和全域，種子 2026。以同一份名冊分別建立修改前後的本局家譜，60 組皆完成，未配對 0 組。217 年 7 月和 219 年 7 月的兩種地圖均可互見，另外 56 組沒有補入缺席的人物。這項比對僅涵蓋開局，不推算後續登場或死亡。

## 復算

在專案根目錄使用已安裝專案依賴的 Python、Node 和瀏覽器測試套件。保留 plan.json 所列基準提交以便 git show 讀取原資料。

```sh
export PYTHONPATH=source:tests PYTHONHASHSEED=0
mkdir -p build/kin54 build/realm47
node tools/realm47/options.cjs
cmp build/realm47/options.json docs/verification/kin54/options.json
python3 tools/kin37/build.py
node tests/test_remake_lineage.cjs
python3 -m unittest test_remake_lineage test_remake_family_ages test_remake_family_ai
python3 tools/kin54/rosters.py >build/kin54/rosters.jsonl
cmp build/kin54/rosters.jsonl docs/verification/kin54/rosters.jsonl
node tools/kin54/check.cjs build/kin54/rosters.jsonl
python3 -I -S -B game/serve.py --port 18947 &
server=$!
node tools/kin54/ui.cjs 18947
kill "$server"
shasum -a 256 -c docs/verification/kin54/SHA256SUMS
```

截圖在 build/kin54，歸檔圖以 macOS sips 轉為 JPEG，品質 88。截圖像素隨字型與瀏覽器版本變動，測試判定以卡片、稱謂和點選結果為準。
