# 分級官倉 1.0

開局在「實驗規則」勾選「分級官倉」。現有存檔與未勾選的新局沿用原規則。試玩 190 年 1 月劉焉，選蜀郡，從「城政 → 糧倉」檢視與修建。這是本作的容量與經濟實驗，以下參數可在 `source/remake/public_granary.py` 調整。

|城池規模|設施一級|設施二級|設施三級|
|---|---:|---:|---:|
|普通城|Ⅰ 80,000|Ⅱ 100,000|Ⅲ 120,000|
|大城|Ⅳ 140,000|Ⅴ 170,000|Ⅵ 220,000|
|巨城|Ⅶ 240,000|Ⅷ 280,000|Ⅸ 320,000|

城池規模取當月檔案，設施等級取城町的當前整備值。建倉獨立計算，基礎容量乘以 `(100 + 25 × 糧倉等級 + 本拠加成) / 100`。本拠加成為 50，其餘為 0。九級本拠修建至滿級可存 720,000。每城可修建一次、升級兩次，依次花費金 400、800、1,200。每次需一名健康、可任職的在城武將及一份命令書。同旬仍有命令書與金錢時，可再下達下一級工令。自動方針允許開發時，庫存達九成、預算和金錢保留額足夠才會考慮擴建。

每勢力先取仍持有的劇本本拠，失守後取君主所在的己城，再依城池規模與代碼選定。中立城沒有加成。建築隨城保留。規模、本拠或城主變動使庫存超額時，保留實糧並暫停入庫。新設郡分糧時，放不下的份額留在母城。劇本開局以容納原糧的最少建築等級起步，191 年 10 月京兆預建二級以容納 430,000 糧。

## 收支與存讀

- 玩家、電腦及觀戰共用城市存糧。戰略糧倉的承諾與調度繼續使用同一份實糧。月初常收、內政加成與秋收按當下餘位逐筆入庫，未收部分只記入各城累計值。滿倉可賣糧或出糧。
- 買入、援糧與輸送報價計入容量。普通運糧發車時扣除已在途貨糧的預留空間，到達時重新檢查。空間不足沿用等待或改道流程。軍隊返還與戰後回收沿用各自的待機或損失規則。
- 儲存 `extension.public_granary` 中的版本、建築等級、累計未收和超額實存值。官倉等級、容量與餘位每次由現況推導。設施視圖與收入批次共用一次本拠查詢。佔領、君主移動、換月或施工後必須重新推導，預算快取納入容量。現有原生批次只接受一個全局上限，啟用本規則時不同容量由 Python 逐城預估。
- 不在讀檔或繪製視圖時發糧、扣費或採樣。舊檔不補入新欄位。

## 驗收與復算

對照為 `8d42ce3442e36e2ad6c1a018d7e7ae272cbac91a` 的初始庫存規則。固定觀戰、種子 1，按遊戲索引讀取每個正式劇本，逐城配對啟用前後。要求 29 個劇本、4,053 城全部配對，糧差、超額及未配對均為零。命令成功限扣一次，拒絕與取消零扣除，存讀前後相同。

```sh
python3 -B tools/check_public_granary.py > /tmp/public-granary.jsonl
shasum -a 256 /tmp/public-granary.jsonl
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_public_granary
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'graded city granary'
```

實測總糧 178,611,840，4,052 城零級、1 城二級，全部配對，差額和超額皆零。逐城 JSONL 的 SHA-256 為 `e9c8af3dfe04d74061f953600c72ef6da0ce6fb18c08d56fd376778850710735`。初次使用日期檔名篩選時遺漏潼關劇本，該批 3,913 城樣本作廢。此驗收未涵蓋長期糧價與勢力勝率平衡，預設關閉。

### 技術記錄

Python 回歸 184 項通過。收斂糧食預估的共用計算後，再跑 22 項定向檢查（含重疊案例）與完整開局配對，結果相同。初輪曾將不存在的測試模組列入命令，亦發現調糧預覽漏用運輸上限，已改用實際模組並恢復該上限。瀏覽器案例先修正跨行文字比對及工令完成後多等一次事件的誤判。桌面與觸控各通過開局選項、設施操作、取消與施工存讀三例。Node 的城政、對白和 62 項案例註冊檢查已通過。

```sh
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_facilities test_remake_logistics test_remake_diplomacy test_remake_strategic_granary test_remake_road_disasters test_remake_battle_supply test_remake_public_granary test_remake_logistics_v21.LogisticsV21Tests.test_1000_random_delivery_and_forecast_cases test_remake_transport_coordination.CoordinationTests.test_incremental_forecasts_match_100_dynamic_stock_states_and_reuse_only_unchanged_inputs test_remake_grain_market test_remake_transport_infrastructure test_remake_command_books
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_public_granary test_remake_strategic_granary.StrategicGranaryTests.test_boundary_quotes_require_physical_food_officer_route_and_books test_remake_logistics_v21.LogisticsV21Tests.test_1000_random_delivery_and_forecast_cases test_remake_transport_coordination.CoordinationTests.test_incremental_forecasts_match_100_dynamic_stock_states_and_reuse_only_unchanged_inputs test_remake_grain_relief test_remake_strategic_granary.StrategicGranaryTests.test_forecast_is_read_only_and_path_batch_is_reused test_remake_strategic_granary.StrategicGranaryTests.test_forecast_counts_actual_arrival_once_after_installment
```

| 復算輸入 | SHA-256 |
| --- | --- |
| game/data/campaigns/index.json | `ffccb51d4bda7742230f9928a2e3c28f8c337dcd55ad1fa6ef985cb6503f516d` |
| tools/check_public_granary.py | `d871cfa0714870e038db9bbf89bd0f7092620842f4f9667d71f10bea7e793fe0` |
| source/remake/public_granary.py | `530a07cda7d18261888c956f6ff0b928c0ea565c49cf7469e2803e5256a52277` |
