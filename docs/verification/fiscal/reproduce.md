# 留俸試行的重算與重跑

## 開局與門檻

[事前方案](plan.json)固定對照程式為 `c86fe8eaaaf7eadeb946bf63dce8b24c500c187b` 的⑰。三個種子 18402、20810、26305 分別跑[相同的 30 個開局](../tax-long/scenarios.txt)，含 29 個正式劇本與補充的 279 年十一月。沿用[戰略規則](../map-567/rules.json)與[全圖觀戰參數](../tax-long/plan.json)。兩組皆用內部賦役檔 5，⑰改另帶 `fiscal_balance=1`。同一劇本、種子、日期逐旬配對，開局記作第 0 幀，之後 180 旬正好五年。各種子分開報告，也合併原始分子分母。開局一、二城按實際非中立城池計，失城指該旬結束時已無城池。

- 全圖金、糧、人口每旬各允許相對差 5%，單勢力各 15%。分母用對照值與 1 中較大者。僅一方有城的勢力另列 `oneSided`，不以零替代，也不跳過這筆差異。
- 十二月至二月缺糧城旬比例、每百城旬欠俸官員人次、五年期末小勢力失城率，各局允許惡化 2 個百分點或相應單位。欠俸是每旬仍掛帳的官員數，包含未清的前月欠俸。實際金糧缺額只計發薪月一次。兩個統計口徑不得相加。
- 調整目標另看總體。每百城旬欠俸至少減 2 人次，首年、五年失城率至少減 5、2 個百分點。例行減負不得用令，未備足工料的工程不得開工。無樣本的檢查不算成功。即使總體達標，任何一對越界仍不准預設啟用。
- 原始資料必須逐日相連，開局一致，無重複、漏旬、負庫存、未配對或存讀錯誤。觀戰逐旬共用正式指令、AI、交戰、交通與驗證，略過中途回傳畫面。終局或執行失敗即保存原因與已完成幀，保留所有樣本。即使經濟越界也照跑其他局。
- 第一個種子的對照沿用[已核對的⑰原始資料](../tax-long/raw/5/)，其餘對照在隔離的舊程式上重跑。沿用舊資料不重複計局。五個短測在 18402 下依序加入預留與折俸、命令書調整、守備與勸降。首尾兩步引用長測的前 12 旬，中間兩步獨立重跑，設定只在各自子程序生效。另將原版 AI 的五個短測重播，核對前 13 幀逐值一致後再取[命令書計數](control-prefix.json)。
- [早期試跑](pilot/report.json)在加入折俸及補齊城鎮開發檢查前進行，保留兩個長測與兩組短測。此診斷不併入驗收，不據此變更門檻。遇到戰局分歧後，現金、糧食和人口差異可能包含領土、官員與戰事的影響。三個種子只描述這組觀察，無法證明任意開局或更長期間都穩定。

## 從原始記錄重算

切到本輪提交，從儲存庫根目錄執行。報表生成只用 Python 標準庫。原始檔按組別、種子、檔位和劇本識別。每個 `rows` 元素含年、月、日、按勢力彙整的數列，其欄位順序由 `fields` 給出。觀測計數另存於同一種子的 `audit` 目錄。[欠俸惡化分解](report/arrears.json)將各勢力欠俸人次除以該組當期全圖城旬，同一期間所有勢力的差值之和即全圖差，僅列正負貢獻前三。年序自開局每 36 旬計一個測試年。逐局存檔摘要取自回讀再匯出的緊湊存檔，JSON 鍵排序後計算 SHA-256。固定 Python 3.13、`PYTHONHASHSEED=0`。不同 zlib 版本產出的壓縮位元可能不同，跨版本須比對解壓後內容。

```sh
set -e
d=docs/verification/fiscal
b=build/fiscal
p=tools/fiscal
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 PYTHONPATH=source:tests
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/report.py" "$d/raw" "$b/rebuild/report"
python3 "$p/exceptions.py" "$d/raw" "$b/rebuild/report"
diff -r "$d/report" "$b/rebuild/report"
cmp "$d/index.html" "$b/rebuild/index.html"
node "$p/viewer.cjs" "$d"
```

[逐局表](report/cases.csv)的旗標表示局內至少有一次越界。[逐筆例外](report/exceptions.csv.gz)按種子、比較步驟、劇本、旬、旗標、勢力、欄位、對照、試行和差值記錄。星號表示全圖。只有 `full` 計入五年總表。短測及先導局不重算一遍。[停止原因與存檔摘要](report/runs.csv)列出完整局和中間兩步獨立短測。任意一筆異常應先看該組對應的原始檔。

## 重跑觀戰

在全新的本地建置目錄下執行，保留已歸檔資料。舊程式只從前一版的 source 載入，劇本、資料目錄與新組相同。重跑會覆寫 build/fiscal 底下相應樣本。並行數可依可用記憶體調整。可在並行數後列出個別 `種子/劇本`，例如 `18402/208-10`。每局使用獨立程序，避免種子或快取跨局共用。必要時先依專案說明安裝測試依賴。一般重跑不建 queue 目錄。如需多批程序共同領取任務，僅可在本次開始前建立空的 build/fiscal/queue/組別，保留每局的原子領取標記到本次收尾。舊標記會使已領取的任務被跳過。

```sh
mkdir -p "$b/base" "$b/current"
git archive c86fe8eaaaf7eadeb946bf63dce8b24c500c187b source | tar -xf - -C "$b/base"
ln -s "$PWD/game" "$b/base/game"
PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/observe.py" baseline 8
PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/count_control.py"
cmp "$b/control-prefix/counts.json" "$d/control-prefix.json"
ln -s ../baseline "$b/current/baseline"
python3 "$p/observe.py" budget 2
python3 "$p/observe.py" books 2
python3 "$p/observe.py" candidate 8
python3 "$p/report.py" "$b/current" "$b/rerun/report"
python3 "$p/exceptions.py" "$b/current" "$b/rerun/report"
diff -r "$d/report" "$b/rerun/report"
```

[停工重播](engineering.json)另記 26305 的 202-06 試行局。對照每一幀、結局存檔摘要和總缺工量後，才輸出有缺額的役簿。gold 為當旬支付前庫金，keep 為三個月俸給，staffed 表示人手已齊，worked 表示實際獲准動工。此重播不增加配對數。

```sh
python3 "$p/diagnose.py"
cmp "$b/diagnostic/engineering.json" "$d/engineering.json"
```

診斷版可用 `gzip -dc docs/verification/fiscal/pilot/early.patch.gz` 取得相對本輪最終版的差異，僅在獨立目錄套用。用原始觀戰器 `tools/tax-long/run.py` 的 `run(5,path)`，選項另設 `fiscal_balance=1`。兩個五年開局為 184-02 與 208-10，短測同事前方案，分別指定 `fiscal.FEATURES=1`、`2` 及 12 旬。診斷結果可複製 pilot 目錄後用 `python3 tools/fiscal/pilot.py 複本路徑` 重算。

## 技術檢查

瀏覽器測試使用專案的 Playwright 與 Chromium，構建識別使用對照提交加上實際內容摘要。這是本機構建，未發佈。CI 規則測試含故意損壞樣本以檢查校驗失敗的案例，結果以末行為準。分片清點只核對檔案覆蓋。

```sh
python3 -B game/build_campaigns.py --check
python3 -m unittest -v test_remake_fiscal test_remake_tax_service test_remake_tax_stages test_remake_city_development test_remake_domestic test_remake_faction_domestic test_remake_industry test_remake_mining test_remake_civil_staff test_remake_civil_staff_campaign test_remake_command_books test_remake_command_books_services test_remake_facilities test_remake_diplomacy test_remake_strategic_ai
python3 -m unittest -v test_remake_city_revenue test_remake_ten_day_calendar test_remake_strategy test_remake_food test_remake_production_trade test_remake_events test_remake_dated_events test_remake_economy_supply_events
python3 -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards
for i in 1 2 3 4 5 6; do
  python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only | diff "$d/tests/shard-$i.txt" -
done
for f in strategy development_supply_ui order_confirm command_books preview_factions; do
  node "tests/test_remake_$f.cjs"
done
GITHUB_SHA=c86fe8eaaaf7eadeb946bf63dce8b24c500c187b python3 game/build_web.py --output "$b/site"
python3 -m http.server 8957 --bind 127.0.0.1 --directory "$b/site" &
web=$!
trap 'kill "$web"' EXIT
TAX_URL=http://127.0.0.1:8957/ node "$p/browser.cjs"
```
