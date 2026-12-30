# 史實前線調兵驗收

[預先設定的範圍](plan.md) · [史料與各劇本配置](../../historical-fronts.md) · [調兵表](../../../source/remake/historical_fronts.py) · [檔案校驗](SHA256SUMS)

## 開局對照

基線為 `codex/map-2-2` 的 `09831f6fbd9c0e13486bde6fae099d4cd4338ae9`。兩版使用同一批劇本資料。Python 3.13.16，種子 2026，觀戰席，不啟用測試用經濟參數。以對照工作樹的程式取得 [29 筆原始指紋](reference.jsonl)，另以候選程式停用調兵表重算。每個目錄與逐人兵力、城市資源的 SHA-256 均相符，再開啟配置逐筆核對。

- [結果](coverage.jsonl)共 29 對，未配對 0。23 個史實開局中 19 個有調撥，4 個保留。6 個假想劇本也逐人相同。31 組劇本與勢力、52 個增兵城次、129 個供兵城次。每組現役增減總和均為零。共核對 4,053 城次與 9,165 個在任武將席次。
- 逐城比對開局歸屬、名冊、現役與軍事圖，另查 52 個增兵城的選城預覽。`changes` 只列有變化的城市，每列為勢力、舊現役、新現役。`supplies` 依序為期初庫存、現役糧、預備役糧、居民糧、俸糧與扣除後餘額。
- 開局靜態試算採現行 30 日結算口徑，無產糧入帳。所有增兵城均夠一個月，最少是 221-07 的夷陵，餘 12,441。208-10 江陵為 62,750 − 16,200 − 88 − 2,014 − 140 ＝ 44,308。未計量出征攜糧、運輸、交易、災害或後續招募。長期供需與勝率仍須另測。

## 災害與行軍

第一輪 70 項戰役、災害、運輸與行軍回歸中，67 項通過，3 項失敗。三筆舊預期都涉及改動過的現役，保留原配置取值作獨立對照。沒有調整災害、糧耗、戰鬥或 AI 公式。

| 測項 | 原配置 | 新配置 | 複算 |
| --- | ---: | ---: | --- |
| 赤壁出征將領 100 | 1,135 | 5,828 | 軍疫各扣 114、583，抵達餘 1,021、5,245 |
| 赤壁未出征軍疫損失 | 2,025 | 9,603 | 對每名暴露曹將單獨取一成向上取整，江陵 9,003、夷陵 600 |
| 194-06 鄄城第六旬餘糧 | 29,754 | 28,908 | 新增 2,819 人。六月多付 507，七月前兩旬多付 339 |
| 同城第七旬餘糧 | 28,585 | 27,570 | 饑荒後預備役減少，七月整月糧差 508，含六月共差 1,015 |

軍疫回歸第一次複測有 1 項仍失敗，出征案例已通過傷亡與抵達核對，進入戰鬥的行動點預期仍沿用舊兵力檔。依 `battle_grid.DAILY_POINTS`，舊部隊 1,021 人每日 16 點，現部隊 5,245 人每日 32 點。前三日曹軍各減 3 點為 13、29，第四日恢復基準。守方均為 20。

[靜態引擎測試](smoke.mjs)用正式 `python_bundle` 打包後，在 Node.js 的 Pyodide 314.0.7 中載入赤壁。經 `BrowserRuntime` 的 JSON 介面檢查八城預覽、曹軍新局、軍事圖、精簡存檔與讀檔。此項未啟動圖形瀏覽器，也未連接線上服務。

[本機測試紀錄](tests.txt)保留最初失敗與兩次複測，堆疊中的工作樹絕對路徑已改為相對路徑。`reg1` 18 項、`reg2` 中未變更的 63 項、`reg3` 5 項與 `reg5` 8 項合計去重 94 項，逐項最後結果全部通過。`reg4` 和 `reg5` 只重跑改過的歷史災害組。另通過赤壁盟軍攻長沙的存讀、佔領與結算樣本，以及 `smoke` 靜態引擎檢查。未執行全量 CI。

## 重現方法

從本版根目錄執行。`base` 指向乾淨的基線工作樹。亦可用 `git archive` 把基線解到另一個空目錄。靜態引擎測試使用 Node.js v24.18.0 與專案固定的 `tools/web-runtime` 依賴。

```sh
v=docs/verification/historical-fronts
test "$(git -C "$base" rev-parse HEAD)" = 09831f6fbd9c0e13486bde6fae099d4cd4338ae9
git -C "$base" diff --quiet HEAD -- source
env PYTHONPATH="$base/source" nice -n 15 python3 -B "$v/audit.py" --reference > /tmp/fronts-reference.jsonl
cmp /tmp/fronts-reference.jsonl "$v/reference.jsonl"
export PYTHONPATH=source:tests
nice -n 15 python3 -B "$v/audit.py" > /tmp/fronts-coverage.jsonl
cmp /tmp/fronts-coverage.jsonl "$v/coverage.jsonl"
nice -n 15 python3 -B -m unittest -v test_remake_faction_counts test_remake_map_military test_remake_scenario_economy.DatedScenarioEconomyTests.test_all_reference_garrisons_match_openings_up_to_officer_capacity test_remake_historical_scenarios.HistoricalScenarioTests.test_all_openings_keep_stable_abilities_and_consistent_bounded_garrisons test_remake_nanzhong_225_setup
nice -n 15 python3 -B -m unittest -v test_remake_historical_campaigns test_remake_historical_disasters test_remake_transport_capacity test_remake_march_preview
nice -n 15 python3 -B -m unittest -v test_remake_historical_fronts
nice -n 15 python3 -B -c "from browser_coalition_fixture import fixture; rows = fixture(); print('coalition fixture', sorted(rows))"
nice -n 15 node "$v/smoke.mjs"
shasum -a 256 -c "$v/SHA256SUMS"
```
