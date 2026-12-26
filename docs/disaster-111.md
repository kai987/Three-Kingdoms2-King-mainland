# Disaster 1.11　災後決策與民政官提案

以開發分支 `codex/disaster-1-10-map-1-8` 的 `7f825b9fea15bea31f0a55869c402317253c11bc` 為對照。新戰役選「實驗規則 → Disaster 1.11」（規則值 12），沿用 [1.10 的複合減產](disaster-110-map-18.md)。未選或讀取舊版本皆不啟動。決策門檻為本作設計，尚未驗收長期經濟平衡。

現行網頁新局的防災、復耕與安置金額改依[城市規模、災級、估算受災範圍與執行者能力](verification/disaster-costs/README.md)計價。下列 1.11 的批量與費用供舊版對照。

## 玩家的決定

有可行提案時，命令面板的「民政官 · 救災提案」會顯示件數。全螢幕時先開「命令」。本勢力在任、在場且能履職的民政官統籌各城，執行人由受災城現有可用人員選出。離任、出征或無法履職時不代署提案。觀戰與其他勢力沒有代替玩家下令的權限。

每次採納一案，沿用原命令的二次確認、版本檢查和執行條件。每件 1 張命令書。暫緩、取消和預覽都不扣書，不更動存檔或亂數。確認後依最新狀態重新報價。原有內政委任、自然復原及派運仍各依自己的條件進行，暫緩提案不會改變既有委任。

| 狀況 | 可用行動與限制 |
| --- | --- |
| 減產、饑荒及災後缺糧 | 買糧。先扣除已承諾及保留的糧，目標為一個月軍民口糧，加上按減產率計算的額外備糧、當批安置糧及新增居民口糧。受市價、現貨、資金、批量和倉容約束。 |
| 災民待安置 | 開倉賑濟。每批最多 500 人，按百人為單位，扣糧後要能供應安置後全城一個月的口糧。水源受損時加急。 |
| 受傷、疫後人力不足 | 醫館治療現有傷員。單純天候減產不為輕傷例行花費。當無待安置災民、糧食足夠而人口低於基準時，可用町開發吸引居民。死亡與疫損紀錄仍保留。 |
| 房舍、城牆、火場餘燼及一般災損 | 震後重建修復房舍與城牆，有餘燼時加急。防災整備依原費用區間改善設施及防災值，不能直接消除風險倒數。 |
| 田地、產業低於開局基準 | 災情仍在且有足夠糧食時，可付費復耕或恢復產業。原開發命令同時改善統治度。 |
| 在途軍隊與運輸隊受阻 | 己方路段端點有能力時可派員搶修。同一斷點只提一案。待援、撤退、繞行仍在路網介面操作。 |

## 電腦與回合時序

每旬命令書刷新時，沿用既有的在途搶修。持續至少兩旬的當前斷路、足額命令書及端點至少 240 金可觸發，每勢力最多一處，實付 120 金及一張命令書。AI 城市佇列首次開啟時，先評估各電腦勢力的受災城，再建立常規戰略規劃。玩家戰役與觀戰共用同一入口。城市應急額度按各勢力剩餘命令書的三分之一向下取整，有書時最少 1、最多 3，單城每輪應急至多一案。既有運糧、外交求糧與一般內政另循原流程。

排序先救口糧不足，再看水源危險、重傷、安置、斷路、火勢與預備糧，最後考慮一般重建、治傷、整備和開發。相同優先度依待安置數、減產、傷勢或損壞程度與穩定城碼排序。沒有可用人手、經費或容量時跳過對應命令。電腦仍可在沒有民政官時以當地人員直接應急。

只有現行災損、待安置人口、牆損、次生風險、當月減產或當期史載事件會啟動城市評估。歷次死亡或已遷出人口不會重開災情。提案只存在於當次視圖，復用設施、開發和軍糧報價。電腦批量評估共用一次出征與參戰名冊、駐軍耗糧、本據及承諾糧查詢，執行前結束報價範圍。開城、易主、任免、傷病、出征、資源、承諾、糧價、倉容、災情與命令書變化均以新狀態重算。重入非空佇列直接續跑。成功的普通命令收據與原有回合進度即完成紀錄。

## 固定對照與驗收

目標為同一批輸入下，開局受災與亂數一致，預覽與取消 0 寫入，每次核准 1 張，重複送出舊版本 0 筆追加，普通與觀戰每個新 AI 佇列 1 次，舊規則 0 次。程式輸出 5 組配對和 1 筆玩家連續操作，無未配對樣本。沒有進行抽樣勝率或長期財政推論。

- 190 年 1 月，種子 63996。馬騰未下令時兩版均無自動賑濟。劉焉玩家和觀戰的馬騰軍，首旬主動安置數從 0 提升至 100。玩家自行連續批准兩案，資金 914 → 794，糧 26646 → 26546，待安置 100 → 0，城牆 95% → 100%。重複讀取與存讀均檢查。
- 194 年 6 月，種子 151514，魏，第 6 旬。鄄城絕收時原有 29754 糧，無須買糧。另將庫存設為 0 的邊界測試，真實市場只剩兩批，實付 54 金得 2000 糧。
- 217 年 7 月，種子 1，魏，第 13 旬。大疫後以原開發命令吸引居民，人口 128200 → 129300，資金 4390 → 4366，原有大疫紀錄不變。
- 190 年 1 月，種子 116863，第 16 旬。再以單元測試核對同一處斷路的行軍與運輸隊合計一案，實扣 120 金與 1 張命令書。

## 本輪結果

兩批 Python 回歸分別通過 202 項與 42 項。17 組前端測試通過。桌面 1280 × 800 與觸控 390 × 844 各通過新版提案、舊版絕收兩個瀏覽器案例，共 4 項，包含語言切換、暫緩、取消與同旬連續採納。1.10 的 20 筆減產對照輸出與原紀錄逐位元相符。新提案與原有 6 個未登記的災害及官倉測試模組已補入 CI 清單。六分片清單合計 204 個模組，各出現一次。未執行全量遠端 CI。

## 重現

在本專案既有的測試環境執行。驗收存檔以新檔建立，不會覆蓋已有檔案。

```sh
work=$(mktemp -d)
python3 -B tools/check_disaster_111.py --example "$work/relief.json" > "$work/response.jsonl"
python3 -B tools/check_disaster_110.py > "$work/compound.jsonl"
shasum -a 256 "$work"/*.json* tools/check_disaster_111.py source/remake/disaster_response.py \
  tests/test_remake_disaster_response.py game/data/campaigns/{190-01,194-06,217-07}.json
env PYTHONPATH=source:tests:tools nice -n 10 python3 -B -m unittest \
  test_remake_historical_disasters \
  test_remake_regional_hazards \
  test_remake_road_disasters \
  test_remake_seismic_damage \
  test_remake_events \
  test_remake_winter_agriculture \
  test_remake_grain_economy \
  test_remake_view_transport \
  test_remake_web_build.EventSceneStaticBoundaries \
  test_remake_ci_scope.ScopePlanTests.test_map_disaster_projection_selects_route_recovery_and_save_checks \
  test_remake_grain_market \
  test_remake_public_granary \
  test_remake_disaster_response \
  test_remake_faction_domestic \
  test_remake_command_books_services \
  test_remake_city_development \
  test_remake_treasures \
  test_remake_strategic_ai.StrategicAITests.test_city_and_soldier_leaders_each_launch_in_the_same_observer_turn \
  test_remake_strategic_ai.StrategicAITests.test_save_resume_keeps_spent_slots_and_finishes_a_legacy_queue
env PYTHONPATH=source:tests:tools nice -n 10 python3 -B -m unittest \
  test_remake_ci_scoped_runner.ScopedRunnerTests.test_registry_is_explicit_complete_and_unknown_modules_fail_closed \
  test_remake_ci_shards \
  test_remake_aftershocks \
  test_remake_seismic_recovery \
  test_remake_quake_losses
for n in 1 2 3 4 5 6
do
  python3 -B tools/ci/run_campaign_tests.py --shard "$n" --shards 6 --list-only
done
node --check game/app.js && node --check game/map-disasters.js || exit 1
for f in browser_scope map_disasters map_actions map_navigation map_render_cache events dialogue battle_view march_supply view_cache save_transfer order_confirm i18n_runtime command_books delegation_ui development_supply_ui treasury; do node tests/test_remake_$f.cjs || exit 1; done
nice -n 10 python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Disaster 1.11|Map 1.8' --reporter=list
```

### SHA-256

```text
2539cf1fbc748dbfc7e8c1f7ae30bcd97690aa73d9fffdd9a1726041a74a91ff  response.jsonl
49e2a146b565e9cb8605a632c83aa416bda10b0410965955a53fa8e722c7a1ab  relief.json
ef357996545e6434a404a438fffeba6dd4ce6ed80321d774712a74a3866b208d  compound.jsonl
7daa7c69ada5142f5b3be4c054be2c38b190bf7afd070b0371c6513e2427b89c  tools/check_disaster_111.py
723d7b307f2c1af7745f17cde6983ea87db8aabd7846723029b7b79ed2d0198c  source/remake/disaster_response.py
7f05d5aac6d3b64753f4d95ed3d8adbd7fef97bc817101085416f63d7cb8c9de  tests/test_remake_disaster_response.py
5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610  game/data/campaigns/190-01.json
fe3a6a48bbeaf4b8cc32045dadbd2e3e8b062a23f546afc79bc2d9b704d804b7  game/data/campaigns/194-06.json
f09ec6459b1f11ee1d979ba0abf63b1807d604f2a17e6b9ccf8d6891bffd01eb  game/data/campaigns/217-07.json
```

換旬效能、瀏覽器實測、逐旬存檔及亂數比對見[合併驗收紀錄](verification/disaster-111/README.md)。
