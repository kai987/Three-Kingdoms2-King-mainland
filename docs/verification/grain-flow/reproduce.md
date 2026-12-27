# ⑱ 五年觀戰的復算方法

固定[本輪配置](plan.json)、[⑰再改](../reserves/plan.json)、[種子與劇本清單](../fiscal/plan.json)以及[原始賦役設定](../tax-long/plan.json)。以完整版本庫根目錄為工作目錄。保留 Python 的斷言。復算程式沿用已凍結的讀檔與門檻比較方法，不匯入遊戲引擎。互動圖驗收需要安裝專案的 Playwright 及 Chromium。

```sh
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
d=docs/verification/grain-flow
p=tools/grain-flow
b=build/grain-flow
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/report_flow.py" "$d/raw" "$b/rebuild/report"
diff -r "$d/report" "$b/rebuild/report"
cmp "$d/index.html" "$b/rebuild/index.html"
node "$p/viewer.cjs" "$d"
```

## 資料欄位

- [逐局清單](report/runs.csv)記錄版本、停止原因與存讀 SHA-256。original 為⑰，18402 取自 tax-long，另兩個種子取自 fiscal 的 baseline。candidate 為 reserves 的 final，即⑰再改。四個指定樣本各加入 households 和 markets。final 為⑱。對照組沿用已驗證的原始幀，另以[舊版回放](diagnosis/)逐幀核對四局，包含存檔摘要。
- [每局原始資料](raw/)依組別、種子、5、劇本存放。5 指賦役階段。每幀為年月日與各勢力數列，欄名在 fields。第 0 幀為開局，累積量從第 1 幀算起。audit 是該幀發俸、施政、開工、投降等實際操作。沿用第 37 幀起的蜀漢追蹤，兩版同時持城才列入 pairedLeft 和 pairedRight。
- flow 內 rows 與主檔同幀，balance 為期末尚欠金額，其餘為當旬增量。private、procured 是民購、官購的糧量。cost、borrowed、repaid 是現付、新賒及歸還的金額。processed、sold、earned 是加工量、官售量及官售收入，small 前綴取當時一、二城勢力。sent 和 ordered 是發運量和訂入量，freight 含護送。missedWork 是當旬未能排足的人數，與工資不足分開核對。每個缺工局另用 workers.py 重播並核對每幀和存檔。按整班到位、可用口糧、專款是否充足的順序辨別原因，缺工人旬加總必須與主樣本相同。
- orders 每列為遊戲旬號、訂單號、來源城、目的城、賣方、買方、糧量、貨款、含護送運費及預定天數。deliveries 為遊戲旬號、訂單號、返程旗標及原貨款。pending 為末旬尚未結案的訂單號。月初派單在旬號遞增後記錄，發運幀為 start 減一。結案在旬號遞增前記錄，結案幀為 end。只統計新規則安排的糧運，排除手動交易及舊有商隊。復算檢查每局訂單唯一、貨物去向、賒欠餘額和兩端糧量。已送達按引擎結案判定，易主後可能進入待領。
- [逐項例外](report/exceptions.csv.gz)以 full 對照⑰再改和⑱，original-final 對照⑰和⑱，其餘是分步樣本。星號為全圖，oneSided 表示同日只有一版仍持城。每年十二月至二月計入冬季。全圖各率先合計分子與分母，期末相對差則逐局求百分比後取中位數。
- 每筆工程開工核驗資金與雇金預存，工程進度另須有整班人手及口糧。舊版診斷 gap 在民戶原有儲糧補足前記錄，最終缺糧依餐後缺額計。分步結果只比較同四局，不併入全劇本主樣本。

## 從遊戲重新跑

使用乾淨的建置目錄，先按專案文件準備 Python、Rust、Node 及瀏覽器依賴。下列命令接續上方變數。並行數可按主機調低。比對資料時排除執行時間、輸出路徑及併行日誌次序。

```sh
export PYTHONPATH="source:tests:${PYTHONPATH:-}" MARCH_CORE_BACKEND=rust
python3 game/build_march_core.py --check
mkdir -p "$b/base/build" "$b/tests"
git archive 8cc7f2e60151949d1e2e176e93de58deec83d7f5 source | tar -xf - -C "$b/base"
ln -s "$PWD/game" "$b/base/game"
ln -s "$PWD/build/march-core" "$b/base/build/march-core"
for pair in 26305/194-06 18402/215-08 20810/219-07 26305/202-06; do
  PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/diagnose.py" "$pair"
done >"$b/diagnose.log" 2>&1
python3 "$p/observe.py" steps 8 >"$b/steps.log" 2>&1
python3 "$p/observe.py" final 8 >"$b/final.log" 2>&1
python3 "$p/workers.py" >"$b/workers.log" 2>&1
python3 "$p/report_flow.py" "$b/raw" "$b/fresh/report"
diff -r "$d/report" "$b/fresh/report"
sh "$p/check.sh"
sh "$p/browser.sh"
```

瀏覽器檢查使用控制版識別字作為本機建置的固定輸入。實際建置內容由 [web.json](tests/web.json) 的 content_sha256 識別。歸檔時先執行 archive.py，再將 report_flow.py 的輸入和輸出分別指向本版 raw、report。完成圖表及文件驗收後執行 manifest.py。不得用重跑資料覆寫既有對照。
