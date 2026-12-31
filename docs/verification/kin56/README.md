# 宗室、官職與承襲的側室名額

本次以 [plan.json](plan.json) 固定對照提交、分支、種子和驗收條件。沿用 [kin55](../kin55/) 的帝位與個人封爵資料及 [kin54](../kin54/options.json) 的兩組選項。封爵只涵蓋已建檔的 36 人，部分月份為劇本分界。遊戲名額不作史制考證數據。

## 如何判定

- 先有正妻，正妻另計。天子 120 人只隨帝位。其他君主、諸王、民政官、軍備官和本勢力君主同輩宗室為 8 人。直接結義的兄弟姊妹同列，配偶與間接結義者不連帶取得名額。
- 從同輩向下，親生與過繼同等，經姊妹和女兒的支系也計入。子、孫、曾孫分別為 6、4、2 人。公侯 6 人，太守 4 人，五職專官 3 人。
- 在仕武將沿用經驗等級的八個下限 0、1000、2000、3500、5000、7500、10000、15000，分別給 1 至 8 人。各項取最大值，兼職不累加。降職保留既有婚姻，達上限後不得再納。未入仕者與無職的普通文吏沒有一般武將的名額。
- 生父或養父去世前記下當時名額與已有側室人數的較大值，承襲以 8 為限。兒子保留本人更高的資格或現有人數。以固定人物識別碼記在戰役家族資料，兒子日後入仕仍可讀取。舊存檔可缺此欄，不推定改版前死者的生前職務。
- 玩家、觀戰與 AI 使用同一名額判定。候選查詢共用一次官職和親屬索引，僅靜態親屬表可跨查詢重用。任免、經驗、君主、歸屬、過繼、結義、婚姻、出生與死亡改變後，下次查詢重算。換年、定期退出、政變、疫病等批次在移除男性武將前惰性建立一次索引，該批結束即棄用。AI 改變婚姻關係仍按實際君主與官職判斷身分。

## 驗收

- 30 個劇本各核心及全域，以 2026 普通難度、史實壽命開局。逐組核對緊湊存檔 SHA-256、隨機抽取次數及婚姻數量，60 組全相符，0 組未配對。每次查詢前後存檔相同。8 人檔從 2375 筆變為 5693 筆，跨劇本重複計人。只驗證開局及專項行為，未以此推論長期人口平衡。見 [原始對照](before.jsonl)、[新版](after.jsonl) 和 [比較](check.txt)。
- 三組 Rust 行軍後端測試依次通過 70、60、126 項。補入未入仕子女承襲測試後以 Python 後端重跑家族年齡及民政共 50 項，包含重複測項。涵蓋官職同旬變動、經驗邊界、結義、過繼、承襲、存讀、拒絕偽造 120 人承襲、一次查詢與一批死亡的計算次數。
- [上一輪檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52959528611) 的兩個民政分片及兩個遷都瀏覽器分片遇到舊名額函式引用。修正 AI 呼叫，並讓日期事件測試替身轉交死亡前回呼。兩種行軍後端的民政及[桌面與觸控遷都](relocation.txt)本地重測均已通過。
- 軍議瀏覽器測試單獨停用開局婚姻以便同時選取三人。208 年十月曹操、曹丕、荀彧顯示 8、6、8，[繁中](zh-Hant.png)及[日文](ja.png)皆通過。詳見 [紀錄](ui.txt)。

## 復算

在已備妥遊戲依賴和瀏覽器套件的專案根目錄執行。開局可直接使用 Python 行軍後端，兩組原始輸出已逐位元組復核。測試耗時依機器而異。

```sh
set -e
B=build/kin56
D=docs/verification/kin56
mkdir -p "$B"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=python
base=$(python3 -c 'import json; print(json.load(open("docs/verification/kin56/plan.json"))["baseline"])')
control=$(mktemp -d "$B/control.XXXXXX")
git archive "$base" source | tar -x -C "$control"
git diff --exit-code "$base" HEAD -- game/config game/data game/assets/map-presentation.json
ln -s "$PWD/game" "$control/game"
PYTHONPATH="$control/source" python3 tools/kin55/openings.py >"$B/before.jsonl"
export PYTHONPATH=source:tests
python3 tools/kin55/openings.py >"$B/after.jsonl"
cmp "$D/before.jsonl" "$B/before.jsonl"
cmp "$D/after.jsonl" "$B/after.jsonl"
python3 tools/kin55/compare.py "$B/before.jsonl" "$B/after.jsonl"
python3 -m unittest test_remake_family_ages test_remake_civic
export MARCH_CORE_BACKEND=rust
python3 -m unittest test_remake_civic test_remake_officers test_remake_generated_officers test_remake_succession_depositions test_remake_historical_succession
python3 -m unittest test_remake_epidemics test_remake_dated_events test_remake_han_court test_remake_history_arc
python3 -m unittest test_remake_officer_bonds test_remake_family_ai test_remake_family_changes test_remake_households test_remake_lineage test_remake_family_ages
node tests/test_remake_lineage.cjs
node tests/test_remake_strategy.cjs
python3 -I -S -B game/serve.py --port 18947 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
curl --retry 15 --retry-connrefused --retry-delay 1 -fsS http://127.0.0.1:18947/ >/dev/null
node tools/kin56/ui.cjs 18947
python3 game/build_web.py --output build/web
for device in desktop-chromium touch-chromium
do
  node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --project "$device" -g 'Dong Zhuo relocation'
done
shasum -a 256 -c "$D/SHA256SUMS"
```
