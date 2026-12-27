# 兩年餘糧試算的復算方式

[事先設定](plan.json)沿用[⑰再改](../reserves/reproduce.md)的觀戰參數及 180 旬流程。以提交 dc5eb626 的 90 局為對照。試算只在隔離的 source 內套用[差異](../../../tools/abundance/rotation.patch)。先照⑰再改的規則保護戰略承諾與工糧，再按居民用糧、駐軍用糧和正常糧俸合計需求算 12 及 24 個月的儲備。以例行折俸 15% 和兩年儲備以上 20% 的可付金額、缺金折俸金額三者取最大值。不得相加。無需更動任何存檔。

前八局按試算前的對照結果選定。high 是⑰再改相對原⑰庫糧增幅最大的三局，合計庫糧必須下降。low 是八局中⑰再改期末庫糧相對原⑰低於 −5% 的各局，計算新舊兩版各相對原⑰的百分比差，該差的中位數不得低於 −5 個百分點。其餘條件按⑰再改與試算的原始分子、分母合計，沿用上一輪的定義。預先約定任一條件失敗即停止擴大樣本。此處沒有重新選局或更換種子。

## 只核對資料

從專案根目錄執行。先確認⑰再改對照版的 SHA-256，再核對這一輪。重算不載入遊戲。

```sh
set -eu
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
d=docs/verification/abundance
p=tools/abundance
b=build/abundance
shasum -a 256 -c docs/verification/reserves/SHA256SUMS
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/screen.py" "$d/raw" "$b/rebuild"
diff -r "$d/report" "$b/rebuild"
```

## 隔離重跑

使用空白的 build/abundance，按[原先步驟](../reserves/reproduce.md)準備 Rust 行軍核心與測試相依套件。在專案根目錄用相同環境繼續執行。

```sh
mkdir -p "$b/base/build"
git archive dc5eb626f7117bc9ad05e47fb2ff328a0595a5b3 source | tar xf - -C "$b/base"
ln -s "$PWD/game" "$b/base/game"
ln -s "$PWD/build/march-core" "$b/base/build/march-core"
patch -d "$b/base" -p1 < "$p/rotation.patch"
export PYTHONPATH="$b/base/source:tests:${PYTHONPATH:-}" MARCH_CORE_BACKEND=rust
python3 "$p/check.py"
python3 "$p/observe.py" pilot
python3 "$p/screen.py" "$b/raw" "$b"
diff -r "$d/raw" "$b/raw"
cmp "$d/report/screen.json" "$b/screen.json"
```

[逐局表](report/pilot.csv)保留存檔摘要和配對數。[逐筆例外](report/exceptions.csv.gz)沿用[長測](../reserves/reproduce.md)的欄位，deep 代表⑰再改對兩年餘糧試算。報表可由 [raw](raw/) 重建，計時與並行完成順序不參與比較。

## 工程缺口定位

在同一隔離環境重播 20810 的 201 年五月開局，針對出現缺額的吳方，保留第 69 至 75 內部回合中所有未排足的班次。shift.short 合計必須等於該局全部勢力、所有日期的缺工總數。核對原始逐旬資料和存檔摘要。staffed 是職業人口分配結果，grain 是保留三個月糧俸後可用的城糧，required 是門檻，deposit 和 full 分別是專款餘額與剩餘全期雇金。

```sh
python3 "$p/workers.py"
diff -r "$d/workers" "$b/workers"
```
