# 驗收與復算

## 對照與計量

- [凍結條件](plan.json) · [中間檔](steps.json) · [劇本清單](scenarios.txt) · [規則](../map-567/rules.json) · [初查及中斷記錄](stops.txt)
- 開發分支 `codex/tax-service-balance`，前版 `4cda66c5`。兩組共用修正 `eef99962`。新規則、腳本與測試在 `3c4e3eaf`。測試前核對的遠端 main 為 `ce068a0f`。不從 main 臨時混入其他經濟改動。試算使用 Python 3.13.16、Node.js 23.7.0。
- 前版 208 年十月第 7 旬，合法的面積增量與災後價格因子同時出現，超過事件通用欄數上限。只放寬該事件頂層至其登記結構，仍按原明細驗證。首輪另有 21 局在跨月新設郡縣後缺工坊人力簿，修正後由開局重新跑完。⑰預試另發現食品與耕牛交易共用收入入口，並無工坊的貨物欄，已排除不相干訂單。開發中另收緊清戶文吏資格及河北免租條件，覆蓋 204 年的三個開局另行重跑。
- 以真實 `observe_turn` 交易結算，包括 AI、戰鬥、物資在途、損耗、發俸、稅務及狀態檢查。關閉逐令日誌和逐旬瀏覽器視圖生成，遊戲本身的過程不跳過。每局末尾作緊湊存檔、回讀、重匯一致性檢查。⑭和⑰各 30 局、每局 180 旬。另跑⑮及⑯各 30 局、各 12 旬，僅比較前綴。每局固定同一種子，不能推估跨種子勝率。
- [原始資料](raw)下的 2、3、4、5 依次為⑭至⑰。每局 gzip JSON 包含狀態、欄名、讀回存檔摘要和按旬陣列。第零筆為開局。每筆為年、月、日及以勢力鍵索引的數列。排除無主城。城數、庫金、庫糧與人口不含在途物資。其餘欄依次為缺糧城數、欠俸武將數、失籍人口、民廩、未清欠糧、到期未清欠糧、當旬役日、當旬實付工資、用工缺額、加徵政令城數、月初復籍人數。總和中的存量是逐旬觀測量累計，不代表新增數量。
- 同一劇本及日期逐筆比較世界與雙方都存在的勢力。存量百分比為試驗值與對照值之差，除以對照值（最小分母 1），取絕對值驗收。每一期庫金、庫糧、人口的全圖上限 5%，單一勢力上限 15%。缺少一方的勢力逐旬另計，容許 0 筆。缺配日期、重複旬次、負值、開局不同或未通過存檔檢查均不可准入。
- 冬季為十二月、一月、二月，缺糧率分母是當期所有有主城旬。欠俸按每百有主城旬的欠俸武將人旬計，一城可有多人。小勢力消失率為開局一兩城的勢力至期末沒有城池的比重。三者分劇本各允許惡化至多 2 個百分點或同口徑單位。沒有分母就記空值。單列任一指標超界即未通過，不以跨劇本平均沖銷。
- [逐筆例外](report/exceptions.csv.gz)中的 `base` 與 `trial` 為內部檔位，`index` 為開局後第幾旬，`*` 代表世界值。`oneSided` 記錄僅一方存在的勢力，未補零計入單勢力相對差。各局的 `first.any` 包括新增用工記錄，`first.beyondWages` 是世界金差首次無法只用已付工資解釋，或糧食、人口已有差異的旬次，無法由此單獨斷定原因。
- 事後追查⑭至⑮的短期超標局。196 年六月與 234 年二月各補跑⑯至 180 旬，核對開局及前 12 旬逐項相同，再另比較⑭與⑯、⑯與⑰。兩局由已觀測到的異常選出，僅供診斷，不調整原門檻，也不併入原樣本。
- [汶山試驗](stress.json)另使用玩家城池真實指令和 `_complete_turn`。三條件共 108 旬，隔離軍事 AI，用於檢查自然觀戰未必觸發的壓力門檻，不併入全域觀戰。

## 從原始資料重建報表

在此版儲存庫根目錄執行。重算只要 Python 標準庫。額外的瀏覽器檢查使用專案 Playwright 與 Chromium。

```sh
set -e
d=docs/verification/tax-long
p=tools/tax-long
b=build/tax-long
mkdir -p "$b"
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/compare.py" "$d/raw" "$b/report"
python3 "$p/followup.py" "$d/raw" "$b/report"
diff -r "$d/report" "$b/report"
python3 "$p/chart.py" "$d/raw" "$b/report" "$b/index.html"
cmp "$d/index.html" "$b/index.html"
node "$p/viewer.cjs" "$d"
```

## 從劇本重跑

下列命令覆寫本地 `build/tax-long` 的同名測試輸出。兩組只共用相同的遊戲資料和修復，舊引擎用獨立目錄。子程序並行數可依機器調整。歷史測試保留在該輪提交，驗證各版雜湊應切換至對應版本。

```sh
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/build/m325/node_modules"
mkdir -p "$b/base"
git archive eef99962fa3280d7e8c57fa4e6e2e4ced2e2311e source | tar -xf - -C "$b/base"
test -e "$b/base/game" || ln -s "$PWD/game" "$b/base/game"
PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/run.py" 2 5
python3 "$p/run.py" 5 5
python3 "$p/steps.py" 3
python3 "$p/stress.py" | diff - "$d/stress.json"
python3 "$p/isolate.py" 196-06
python3 "$p/isolate.py" 234-02
python3 "$p/compare.py" "$b" "$b/rebuilt"
python3 "$p/followup.py" "$b" "$b/rebuilt"
diff -r "$d/report" "$b/rebuilt"
```

## 技術回歸

[賦役與事件](tests/verified.txt) · [城池與回合](tests/core.txt) · [生產貿易](tests/production.txt) · [CI 規則](tests/ci.txt) · [劇本](tests/catalogs.txt) · [JavaScript](tests/js.txt) · [瀏覽器](tests/browser2.txt) · [網頁建置](tests/build.json) · [圖表](tests/viewer.txt)

Python 共 375 項。CI 規則測試會故意破壞一個臨時樣本，預期出現一次校驗警告，看末行判斷結果。六個分片共 243 個測試檔，清單不漏不重。分片清點未執行完整 CI。開發分支不觸發只對 main 開放的推送工作流。

```sh
python3 -B game/build_campaigns.py --check
python3 -m unittest -v test_remake_tax_service test_remake_tax_stages test_remake_events test_remake_dated_events test_remake_economy_supply_events
python3 -m unittest test_remake_city_revenue test_remake_city_development test_remake_domestic test_remake_faction_domestic test_remake_command_books test_remake_ten_day_calendar test_remake_strategy
python3 -m unittest test_remake_food test_remake_mining test_remake_industry test_remake_production_trade
python3 -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards
for i in 1 2 3 4 5 6; do
  python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only | diff "$d/tests/shard-$i.txt" -
done
for f in strategy development_supply_ui order_confirm command_books preview_factions; do
  node "tests/test_remake_$f.cjs"
done
GITHUB_SHA=4cda66c5c2e9d8eeb12fe605367667f164d94891 python3 game/build_web.py --output "$b/site"
python3 -m http.server 8957 --bind 127.0.0.1 --directory "$b/site" &
web=$!
trap 'kill "$web"' EXIT
TAX_URL=http://127.0.0.1:8957/ node "$p/browser.cjs"
```
