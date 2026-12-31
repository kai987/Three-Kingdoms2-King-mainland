# 婚配候選排序

在「軍議 → 人事委任 → 家族」更換我方人選，右側表格和下拉選單一起回到第一名。先列符合婚配條件的史實配偶，其他人接在後面。各組都依子女統率、武力、智力、政治、魅力的預估合計由高到低排列。合計相同時依親善較高、年齡差較小、原名單順序處理。可暫時改按年齡、單項能力或親善排列。更換我方人選時會重設右側搜尋及排序。

以史實家譜的人物編號雙向查找正妻及側室。排除演義關係，不加入只見於家譜的虛位人物，也不把戰局中結成的婚姻自動認作史實。原有婚配資格、外交費用、血親及宗室限制維持不變。隨機招親尚無指定對象，隱藏預估。修正了外交婚預選結義身分時無法顯示報價、切換語言時左側清單可能收合、油畫介面懸停時文字與底色對比不足的問題。

## 算法與範圍

依據 [出生屬性](../../../source/remake/households.py) 的 abilities 和 _parent_stats 計算。以父母目前能力為準。統率缺值取 50。單項兩人均未達 85 時使用普通繼承，僅一人達標時高值繼承機率 80%，兩人同時達標時為 95%。納入整數取整、17 種隨機偏移及上下限。比較時使用分母為 1,700 的整數分子，僅顯示時取至小數第一位。

這是每名子女出生時的能力期望，不含受孕機率或子女人數。實際分娩時依雙親屆時能力和原有隨機規則生成。此版不修改生育、戰役結算或存檔。打開軍議後，第一次查詢配偶時才建立史實索引。每次切換我方人物、名分或方式時重新取得符合條件的對象，單次建立每組五項預估。搜尋、排序與預覽共用結果。切換語言重繪列表，執行命令後的新軍議重新讀取當前資料。

## 驗證結果

[計畫和基準](plan.json) · [公式與身分比對](compare.json) · [介面紀錄](ui.jsonl) · [原有家族操作](kin48.jsonl) · [校驗清單](SHA256SUMS)

- 1 至 100 的單項能力共 5,050 對不重複組合。用 Python 實際出生函式逐一代入 1,700 個抽值，8,585,000 個結果加總後與前端逐對比對，兩個方向差異均為零。原始加總表 SHA-256 為 `4afb226a7f030cee077f72ff3c7ab80ea3f9ac8fa23c7984db3c291a6b7b97db`。
- 核對 111 筆史實配偶關係，其中 58 筆雙方均有實體人物編號。9 筆演義關係全部排除。候選篩選條件與基準相同。
- 208 年 10 月全域、劉備、種子 2026。僅在排序測試省略開局配婚，讓史實配偶留在候選池。黃月英的 50 名候選中諸葛亮 387.0 排首，關羽 402.3 和趙雲 389.8 隨後。反選諸葛亮時黃月英排首。劉備的兩位本勢力史實配偶均在前，外交婚以孫尚香為首。換成關羽時沒有把孫尚香誤列為史實配偶。
- 1440 × 900 日文與 390 × 844 繁中分別啟用宮廷、油畫介面並互換語言。每組均驗證兩側選單、預覽、搜尋、手動排序、前次選擇失效、無結果、外交報價及隨機招親。未送出婚配命令。50 人測例一次建索引，250 次單項估算，搜尋與重排新增零次估算。另以正常開局覆核過繼、家譜與招親實際命令。
- [106 項 Python 測試](python.txt)、[124 個 JavaScript 測試檔](javascript.txt)、[語系與史料檢查](locales.txt) 通過。沒有未配對的樣本。首輪瀏覽器檢查遇到結義身分報價例外，擴大切換語言驗證時發現左欄不可操作，均修正後以相同輸入重跑。

## 重現

使用專案測試依賴、Rust 行軍核心、Node 24、Python 3.13、Playwright Chromium。另開終端機以 `python3 -I -S -B game/serve.py --port 18947` 啟動拋棄式測試伺服器，瀏覽器腳本會建立新戰局。

```sh
set -e
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
B=build/kin49
D=docs/verification/kin49
mkdir -p "$B" build/kin48
python3 tools/kin49/reference.py > "$B/reference.json"
shasum -a 256 "$B/reference.json"
node tools/kin49/check.cjs | cmp - "$D/compare.json"
node tools/kin49/ui.cjs 18947
node tools/kin48/ui.cjs 18947
python3 -m unittest test_remake_strategy test_remake_lineage test_remake_family_ages test_remake_officer_bonds test_remake_households
for file in tests/test_remake_*.cjs; do node "$file"; done
python3 game/build_message_locales.py
python3 game/build_locales.py
for file in audit ruler_audit retainer_audit; do python3 "tools/scenario-history/$file.py" --check; done
shasum -a 256 -c "$D/SHA256SUMS"
```
