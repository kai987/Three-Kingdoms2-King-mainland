# 獨立重算與觀戰重跑

## 對照及範圍

[事前方案](plan.json)以 `caebf50cd5c066f91e0f84c8a5dfb9677c2f4192` 的⑰改為直接對照。開發前核對該版清單 618 項，沿用[上一輪的劇本與種子](../fiscal/plan.json)、[全圖規則](../map-567/rules.json)及[觀戰參數](../tax-long/plan.json)。本輪新局的差異是 fiscal_balance 從 1 變成 2。⑰是未啟用這兩個版本的歷史對照，供獨立檢查庫糧是否接近調整守備前的水平。所有組別均使用同一套完整戰役流程，包括 AI、交戰、運輸、換旬、存檔校驗與終局回讀。

- 全部 29 個正式劇本與 279-11 補充開局，各用 18402、20810、26305。對照按相同種子、劇本及年月日配對，每個開局 180 旬，第一幀為開局。前兩版的 180 局直接讀取已凍結的原始檔。新版本的 90 局及兩步各 4 局獨立執行。診斷重播另計。每局一個程序。自然終局或錯誤寫入狀態與停止原因，保留當時的幀。不得以其它局補位。
- 首先在河南工程停滯和三個蜀漢欠俸開局加入專款，接著加入協餉，再使用完整試行組對應的四局量取例行折俸效果。三段比較一共 12 對，沒有重複計入全圖 90 對。隔離開關只在測試程序內變更。
- 完整調整目標為缺工人旬不超過 4,799，未足額備款仍開工 0 次，第二年至第五年蜀漢每百城旬欠俸人次至少降低 25%，全圖期末庫糧相對⑰偏差的中位數落在 ±5% 內，較⑰改冬季缺糧及五年末開局小勢力無城率分別不得增加超過 0.05 與 2 個百分點。各項以原始分子、分母合併計算，期末中位數使用各局百分比。
- 逐局經濟檢查沿用兩版的嚴格門檻。所有旬的全圖金、糧、人口各相對差不得超過 5%，單勢力各不得超過 15%，以對照數值和 1 中較大者為分母。僅一組仍持有城市也要報告。各局欠俸、冬季缺糧和五年小勢力無城率至多惡化 2 個同口徑單位。預設開放需通過所有技術與整體目標，且兩種對照均無逐局越界。
- 每百城旬欠俸為每旬仍掛帳官員的人次除以非中立城旬，持續欠款會重複出現。每月少付金額只在發俸時統計。蜀漢使用勢力代號 shu，時間為開局後第 37 至 180 旬。未持城的日期記為缺席，不在分母內。pairedLeft 與 pairedRight 另限雙方皆持城的日期。兩邊城市未必相同。冬季按觀測日期的十二月至二月，開局小勢力指一、二城勢力，無城按第 180 旬的狀態。這些資料無法隔離戰局分歧的全部影響。

## 直接從資料重算

從這次提交的根目錄執行。報表只需 Python 標準庫。本機為 Python 3.13，UTF-8，固定雜湊順序。viewer 使用專案既有的 Playwright 和 Chromium。跨版本若 gzip 位元不同，應再比較解壓後資料。

```sh
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
d=docs/verification/reserves
p=tools/reserves
b=build/reserves
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/summarize.py" "$d/raw" "$b/rebuild/report"
python3 "$p/local.py" "$d" "$b/rebuild/report"
diff -r "$d/report" "$b/rebuild/report"
cmp "$d/index.html" "$b/rebuild/index.html"
node tools/fiscal/viewer.cjs "$d"
```

[每局原始檔](raw/)按組、種子和劇本識別。5 為內部賦役階段。rows 每幀依次為年、月、日和各勢力的陣列，順序見 fields。audit 為同順序逐幀累計前的增量，發俸前後核對金糧、異地代發與抵扣。[例外表](report/exceptions.csv.gz)包含種子、對照、劇本、旬次、旗標、勢力、欄位、兩組值與差異。full 代表⑰改與⑰再改，original-final 代表⑰與⑰再改。星號代表全圖。其它對照是分步樣本。對照表中的金僅含城庫，未含獨立保管的工程雇金。issued 為例行折俸額外替代的金，包含在折俸總額內。

## 從頭執行遊戲

建議使用新複本的空白建置目錄。保留現有歸檔。先按專案文件安裝相關測試與 Rust 工具鏈。下列程序只寫入 build/reserves，最後兩步比較既有報表。每個組別可以將 8 改成當地合適的並行數。

```sh
export PYTHONPATH="source:tests:${PYTHONPATH:-}"
export MARCH_CORE_BACKEND=rust
python3 game/build_march_core.py --check
mkdir -p "$b/base/build" "$b/tests"
git archive caebf50cd5c066f91e0f84c8a5dfb9677c2f4192 source | tar -xf - -C "$b/base"
ln -s "$PWD/game" "$b/base/game"
ln -s "$PWD/build/march-core" "$b/base/build/march-core"
for arm in projects salaries final; do
  python3 "$p/observe.py" "$arm" 8 >"$b/$arm.log" 2>&1
done
for pair in 26305/202-06 18402/215-08 18402/217-07 20810/219-07 18402/279-11 20810/263-05; do
  PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/diagnose.py" 1 "$pair"
  python3 "$p/diagnose.py" 2 "$pair"
done
python3 "$p/summarize.py" "$b/raw" "$b/rerun/report"
diff -r "$d/raw" "$b/raw"
```

[第一次診斷](python/)從舊程式隔離目錄啟動，當時未掛入原生行軍核心，回退至 Python 後端。六局的 181 幀均與⑰改歸檔相同，壓縮存檔摘要不同，故未採用該次發俸細表。用 Rust 行軍核心重跑並核對幀與存檔摘要。保留第一次結果供 local.py 核對。若重算 local.json，可將歸檔的 python 目錄複製至空的 build/reserves/python，再依下文完成兩項追查與重算。原生核心的來源見 crates/march-core。按月診斷採發俸試算完成、本地扣款之前的快照。新版付款城此時已扣異地款。重播不重算進正式樣本。

## 技術檢查

```sh
python3 -m unittest -v test_remake_reserves
sh tools/reserves/check.sh
sh tools/reserves/browser.sh
```

[測試輸出](tests/)保留本機執行紀錄。清點六個分片只核對模組收錄。CI 規則內有故意破壞校驗的測例，須看末行結果。瀏覽器測試構建以對照提交為識別並另記實際內容摘要，不發佈。archive.py 供維護者核對執行名單及收錄證據，manifest.py 為本輪來源與成果建立校驗清單。一般重算不需要修改歸檔。

## 冬季缺糧追查

前二十組完成時，冬季缺糧城旬比例增幅最高的是 20810 的 219-07 與 18402 的 215-08。額外重播這兩局，逐旬核對快照與存檔摘要，記錄每次缺糧前九旬的同城、同勢力發俸記錄。同旬跨月時，新月的發俸在上旬用餐之後，故不計入。戰局可能影響軍隊和糧運，這項追查只辨識近期是否動用餘糧，不能單獨證明原因。這兩局的選擇只用於追查，不影響事前門檻和整體樣本。

```sh
python3 tools/reserves/winter.py 20810/219-07
python3 tools/reserves/winter.py 18402/215-08
diff -r docs/verification/reserves/winter build/reserves/winter
```

## 年度分解

[年度表](report/annual.csv)只用來解讀總量，沒有加入新的准入條件。每個開局以⑰第一幀持有一至二城的勢力為固定名單。每年末分別加總這些勢力現有城池的存糧和其他城池的存糧，兩者須等於同幀全圖存糧。smallRealms 是當年末仍有城池的名單內勢力數。城池易主、擴張、滅亡都會改變兩組的庫存分布。這項分解只能說明糧食落在哪組，無法單獨量出守備規則造成的增產。shuPresent 為該年蜀漢持城的旬數，shuCityTurns 和 shuArrears 分別是該年的城旬和欠俸人次。三組依次為原⑰、⑰改及⑰再改。

## 協餉餘缺追查

對仍有較大欠俸的兩個蜀漢樣本，另外記錄發俸當時各城可出資額和本地付款後的待補金額，直接讀取既有結算使用的連通區，不再查路或扣款。每個連通區的代付額、領取額都應等於可出資額與待補額的較小值。[追查結果](report/trace.json)將剩餘金額拆成兩部分。insufficient 是同月全勢力合計待補超過可出資額的部分。isolated 是兩者較小值減去當月已代付額，代表有餘款但無法跨區使用的部分。這是當月帳面分解，沒有假定道路開通後戰局不變。記錄在正式長測之外，與冬季重播一同檢查 181 幀及存檔摘要。從頭重跑時，先完成下列兩局和前述冬季追查，再重建 local.json、trace.json 及重播表。

```sh
python3 tools/reserves/districts.py 18402/217-07
python3 tools/reserves/districts.py 20810/219-07
diff -r docs/verification/reserves/districts build/reserves/districts
python3 tools/reserves/local.py build/reserves build/reserves/rerun/report
diff -r docs/verification/reserves/report build/reserves/rerun/report
```

內部回合從 1 起算，開局是第 0 幀。第 36 幀的發俸記錄屬首年末。原始計數器 shuCovered、shuMissing 和連通區追蹤從內部回合 37 開始留存。重算第二至五年時，依幀號排除這一筆，取第 37 至 180 幀，含 48 次發俸。local.py 以六個樣本的實付、應付明細獨立核對兩項計數。早期追查曾計入 49 次，現已統一按此範圍重算。
