# 家族時序、姓名字簿、選單與合肥

開發分支 `codex/kin44`，對照與遠端 main 的提交、種子及事先約定的範圍見 [plan.json](plan.json)。回歸使用種子 2026，子女測試另設指定種子與可控的多胞胎、流產及受孕判定。

## 遊戲規則

- 每旬換日後結算一次。當月首旬才處理任官、一般受孕與每月親善。孕期從受孕時刻加 28 旬，跨年不取整。第 9 旬僅判定一次流產，機率未調整。預產及恢復日均顯示上、中、下旬。
- 每名母親按最近一次生產加 6 旬。當月首旬仍在恢復期者，到期才補本月判定。單胎或多胞胎、分離後復婚或另嫁均沿用同一時間。當旬已分娩或流產者不再抽取。換旬、開啟家族頁或新婚時依目前子女與婚姻記錄建立恢復期索引，當次使用後丟棄。觀戰與玩家共用入口。
- 舊存檔的預產月減 8 得受孕月份，原檔缺少旬別時按上旬換算。舊生辰也按上旬。保留既有子女及已成立的妊娠。實測三種起始旬、跨年、重複結算、讀檔、多胞胎、改嫁與舊制連續生產。
- [姓名字簿](../../../source/remake/name_book.py)統一收錄本土姓氏、複姓、輩字、男女取名用字及地域姓名。沿用原有抽取順序與父姓。加入新字前以兩種語言的實際轉換結果及遊戲字型輪廓檢查，通過後更新字簿測試摘要。共 484 個原始字、355 種繼承姓氏寫法，繁中及日文各 625 個相異字，兩組缺字均為 0。見 [字集](characters.json)及[檢測結果](glyphs.txt)。
- 依[《三國志》卷十五劉馥傳](https://zh.wikisource.org/zh-hant/三國志/卷15#劉馥)，採嚴象遇害後，曹操表劉馥為揚州刺史、劉馥入合肥立州治的局面。紀傳未指明任命月份。遊戲將年內部署併入 200 年 1 月官渡劇本，不推定正月已任命，也不增設強制轉手事件。合肥保留殘破時的治理基準，劉馥自汝南調入，沿用預備兵分配與曹軍 87,000 的總額。實機劉馥領 1,384 人，原始配置為 300 人。

## 驗收

- [開局前](before.jsonl)與[開局後](after.jsonl)各 30 劇本 × 2 地圖，無未配對。只有官渡之戰兩個開局存檔摘要改變。60 局均重讀並觀戰 3 旬。另以曹操方實測新開局、載入兩份對照版存檔並原樣匯出，見 [合肥紀錄](hefei.jsonl)。這是開局及時序回歸，未做長期經濟推演。
- 前測發現合肥從空城變為有主時治理基準改變，造成舊檔驗證失敗，已保留既有基準。[舊兵力測試初驗](legacy-initial.txt)只還原兵力表，仍套用了新的劉馥部署，未套用固定總額時得 49,990。改以舊部署和舊兵力表共同重建對照，保留原 49,553 斷言，同時核對讀檔與重開後歸屬。見 [複驗](opening-tests.txt)。
- [家族](python-family.txt) 136 項、[戰役](python-game.txt) 133 項、[開局與姓名複驗](opening-tests.txt) 77 項均通過。戰役組與複驗組有重複，複驗組加入姓名字簿測試。[JavaScript](javascript.txt) 124 支腳本、[雙語資料與劇本審核](locales.txt)通過。
- [介面](ui.jsonl)實測日文傳統及繁中油畫版，桌面 1440 × 900、1280 × 720，手機 390 × 844。兩版選取前後字重 400，去掉勾號。桌面對照三個捲動位置，頂底框線內各 18 或 6 像素未變，詳見[像素範圍](checks.txt)。手機維持頁面捲動。
- [河道對照](rivers.txt)用 279 年 11 月 7 座城配準截圖。兩線各取 6 點，至對應河道中心線的最大偏差為 11.3 畫面像素。上為滹沱河，下為漳水。兩條河的 6 段在 GIS 的 navigable 圖層均按 1.5 倍繪製，三段依序寬 3.15、3.825、4.5 地圖單位。均關聯同一段鉅鹿往河間的航路，未沿兩條河全長鋪設可行軍的航線。這是目前圖層關聯範圍的差別。配準僅供辨認遊戲內河段，未改 GIS、航路、地圖或素材。

## 復算

從專案根目錄執行。測試環境為 Python 3.13.16、Pillow 11.1、FontTools 4.57（含 Brotli）、Shapely 2.1.2、Node 24.18、Playwright 1.64.1，使用專案的 Rust 行軍核心和 Chromium。下列對照目錄使用乾淨的 build/kin51，原始遊戲資料與對照提交相同。

```sh
export PYTHONPATH=source:tests PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=rust
B=build/kin51
mkdir -p "$B/build"
git archive e3efe45d2c01201a14766e86e1f945cfca610819 source/remake | tar -x -C "$B"
ln -s ../../game "$B/game"
ln -s ../../march-core "$B/build/march-core"
node tools/realm47/options.cjs
PYTHONPATH="$B/source:$PYTHONPATH" python3 tools/kin50/openings.py > "$B/before.jsonl"
PYTHONPATH="$B/source:$PYTHONPATH" python3 tools/kin51/hefei.py --baseline
python3 tools/kin50/openings.py --check > "$B/after.jsonl"
python3 tools/kin50/compare.py "$B" > "$B/summary.json"
python3 tools/kin51/hefei.py > "$B/hefei.jsonl"
node tools/kin51/names.cjs > "$B/characters.json"
python3 tools/kin51/glyphs.py
python3 tools/kin51/rivers.py
sh tools/kin51/check.sh
# 獨立終端執行 python3 -I -S -B game/serve.py --port 18947
node tools/kin51/ui.cjs 18947 > "$B/ui.jsonl"
python3 tools/kin51/compare.py
shasum -a 256 -c docs/verification/kin51/SHA256SUMS
```
