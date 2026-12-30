# 郡縣協餉驗收復算

使用專案根目錄、CPython 3.13、原生 Rust 行軍核心及固定雜湊種子。這次量測使用 Python 3.13.16 與 Node 24.18.0。原始對照採用 [plan.json](plan.json) 鎖定的 Trade 34 郡縣財政組，包含該版已登記的替補重跑，沒有混用預設規則或只挑結果較好的樣本。上版結果另見 [Trade 34](../trade34/README.md)。

## 從逐旬資料獨立復算

在開發分支取得同輪驗收分支後，無須啟動遊戲便能檢查雜湊、月份、收支、入城人數、逐月發俸與缺口、物價、糧耗、失地和計時。每個劇本的兩個種子分別計算，再合計人月與城旬。

```bash
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export MARCH_CORE_BACKEND=rust PYTHONPATH=source:tests:tools/economy-balance
d=docs/verification/relief35
b=build/check-relief35
mkdir -p "$b"
git archive origin/codex/relief35-defense-validation-archives "$d/archive" | tar -xf - -C "$b"
a="$b/$d/archive"
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B tools/relief35/verify.py "$a"
python3 -B tools/relief35/table.py --verify
```

## 重新模擬

以下指令使用全新的輸出目錄。原始對照檔由上次驗收分支取得，先逐檔核對 SHA-256。開局依上輪遊戲選項加啟官倉糧齡、實體官倉第二版及郡縣財政。每局模擬 180 旬，僅省略觀戰沒有使用的畫面回傳，最後實際讀回存檔。每月檢查實領與應領，未完樣本不能納入配對。重新計時會產生不同的時間欄位。

```bash
git archive bda07d3e01c10bbbee3da078ae99a6a014ded6c1 docs/verification/trade34/archive | tar -xf - -C "$b"
python3 -B tools/relief35/prepare.py "$b/docs/verification/trade34/archive" "$b/raw"
bash tools/relief35/snapshots.sh "$a" "$b"
PYTHONPATH="$b/first/source" python3 -B tools/relief35/run.py "$b/raw" 8
PYTHONPATH="$b/market/source" python3 -B tools/relief35/replay.py "$b" 5
PYTHONPATH="$b/market/source" python3 -B tools/relief35/controls.py "$b" --run
PYTHONPATH="$b/market/source" python3 -B tools/relief35/inspect_pay.py "$b/probes"
sed "s|build/relief35/trace|$b/trace|" "$a/diagnose.py" > "$b/trace.py"
PYTHONPATH="$b/relief/source" python3 -B "$b/trace.py"
for seed in 18402 20810; do
  PYTHONPATH="$b/market/source" python3 -B tools/relief35/shortfalls.py "$b/shortfalls" "$seed"
done
```

中間試驗單獨保留。第一次異地領糧只試 207 年 9 月，第二次修正安全庫存算法後，因仍不能解決俸糧缺口而停止排入新樣本，保留已排隊的所有結果。以原始清單重跑可避免將當時未配對者事後混入試驗。對照分支標記為 `final.patch` 的是中間試驗，實際完整補糧用 `market.patch`。

```bash
for g in correction replay; do
  engine=relief
  if [ "$g" = replay ]; then engine=final; fi
  for f in "$a/$g/budget/"*/24/*.json.gz; do
    seed=$(basename "$(dirname "$(dirname "$f")")")
    case_id=$(basename "$f" .json.gz)
    PYTHONPATH="$b/$engine/source" python3 -B tools/trade34/run.py one "$b/$g" budget "$case_id" "$seed"
  done
done
```

最後一批商品變現試驗依 [cash.json](cash.json) 與 [extend.json](extend.json) 執行。舊試驗的整批售價可能高於未結清的餘額，部分樣本會依設計被薪俸檢核中止。以下腳本保留錯誤並依 [repair.json](repair.json) 從原開局重跑，核對中止前的每一旬。未中止者沒有發生新增限制所排除的交易。不能略過其他錯誤。

```bash
PYTHONPATH="$b/cash/source" python3 -B tools/relief35/cash.py "$b" 2 || test $? = 1
PYTHONPATH="$b/cash/source" python3 -B tools/relief35/extend.py "$b" 3 || test $? = 1
PYTHONPATH="$b/safecash/source" python3 -B tools/relief35/repair.py "$b" 2
PYTHONPATH="$b/safecash/source:tests" python3 -B tools/relief35/check_emergency.py
```

212 年 6 月的孤立據點另按 [procurement.json](procurement.json) 復測。逐月收據沒有剩餘俸糧缺口就不會啟動當地增購。兩種方案各自跑完所有存在缺口的樣本，再按既定準則選擇整組。原生路程快取另外以兩個重點劇本各跑兩個版本，比對每旬觀測與期末存檔。

```bash
PYTHONPATH="$b/island/source:tests" python3 -B -m unittest test_remake_relief35.IslandTest
PYTHONPATH="$b/island/source" python3 -B tools/relief35/island.py "$b" rear 3
PYTHONPATH="$b/islandcash/source" python3 -B tools/relief35/island.py "$b" rear-cash 3
for engine in island islandcash; do
  tag=live
  if [ "$engine" = islandcash ]; then tag=live-cash; fi
  PYTHONPATH="$b/$engine-fast/source" python3 -B tools/trade34/run.py one "$b/$tag" budget 210-11 20810
  PYTHONPATH="$b/$engine-fast/source" python3 -B tools/trade34/run.py one "$b/$tag" budget 207-09 18402
done
python3 -B tools/relief35/paired.py "$b"
python3 -B tools/relief35/pilots.py "$b"
python3 -B tools/relief35/report.py "$b"
python3 -B tools/relief35/diagnostics.py "$b"
python3 -B tools/relief35/table.py
```

以上四個製表命令會更新本機的結果檔。只看進度可用前兩個命令的 `--preview`。表內的 `initial` 是第一輪，`settled` 為俸糧修正，`emergency` 為末批商品試驗，`island` 和 `islandcash` 為孤城購糧試驗，`results` 由各項試驗門檻決定整版取捨。除非所有原有逐局門檻皆通過，郡縣財政維持預設關閉。

## 技術驗收與速度

第一輪與正式版同樣必須驗證。技術腳本以全新對照確認既有道路存檔摘要差異，沒有修改預期值。早期計時以 210 年 11 月、種子 20810 為準。額外中期窗口使用 209 年 6 月、種子 18402，從舊版連跑 99 旬後的同一存檔開始。每個窗口交錯跑三組，先暖機三旬，再取十二旬，報告每組平均的中位數。每旬比較觀戰回傳和完整精簡存檔的 SHA-256。

```bash
bash tools/relief35/check.sh "$b/suite"
bash tools/relief35/focus.sh
node tests/march_wasm_parity.cjs
PYTHONPATH="$b/base/source" python3 -B tools/relief35/late.py create "$b"
bash tools/relief35/timing.sh "$b"
```

大量戰役並行與跨版歷史資料的 CPU 比率會受主機負載、存續勢力數、行軍數量與戰況影響。完整經濟組的成本另列，不能拿實驗中的戰局變化充當同局提速。
