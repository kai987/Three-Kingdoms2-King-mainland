# 實際呼叫、證據及覆蓋

| 問題 | 真正入口與欄位 | 觀察覆蓋 | 證據 |
| --- | --- | --- | --- |
| A 誰發起、用哪套需求 | 來源堆疊為 StrategicAI.support_frontline、dispatch_ai_supply。目標糧金、實庫、在途與兩個負擔帳 | 第 52 條命令取得前線看板、發運看到的計畫與全部在途選入結果 | [A 所用計畫及承諾](../data/independent-decision-audit.json) |
| A 來源、候選、押運和排序 | 來源兩個門檻、_eligible、dispatch_blocker、escort_defence、_safe_options 和實際排序 | 保留當次來源遍歷、政策簿、歸屬、名冊、路徑、可用及受保護人員、完整排序列和去回報價。條件短路後的檢驗無結果 | [B1 事件流](../replays/B1-decision-events.jsonl.gz) |
| A 是否讀舊預算、是否真正扣帳 | faction_economy.plan、StrategicAI.economy_plan、logistics.dispatch | 依同命令的計畫參考與命令內序號連接 live 重核，對上原金／糧、獨立口糧、命令書、真實交貨和返隊 | [B1 事件流與狀態憑證](../replays/) · [A 對帳](../data/independent-decision-audit.json) |
| B 地點、補袋計算和政策 | march_supply.advance_unit、winter_travel.ration_weight、staging 旗標、實際現金倉和預留 | 取真正路段、提前看的終點、供給距離、權重、兵／員、分母、定點餘額、可用、實收。明列保護未啟用 | [B 對帳](../data/independent-decision-audit.json) |
| B 城市應付在哪一步 | city_economy.settle_turn_grain、兩個補給及扣帳序號 | 丹陽補袋時的城市名冊／人口／庫存和旬餐當時的居民／軍糧義務同窗物理對齊。先補袋再支付城餐 | [B 對帳](../data/independent-decision-audit.json) · [歷史城市原帳](../../../v3054/summary/docs/late-city-shortages.md) |
| C 與 190 前序補糧、預測、實餐 | army_relief.requirement、實際發運與日行動、winter_travel.forecast、medium、day | 從出生到關閉逐餐並保留後續旅程。路況、物理進度、支出、帳袋、饑耗、實收皆由真正呼叫取值 | [四條時間線](../data/military-four-track-timeline.csv) · [逐餐核對](../data/verified-daily-meals.csv) |
| C 與 190 是否真的可接濟 | 普通 Planner 初始需求、會合窗、候選與退回理由。B1／B2 的實際道路階段及候選過程 | B1 的道路規劃確實未進入。B2 追出生前、下一個真實窗口及目標檢查。原道路未出候選，不能推定不存在未執行時的選項 | [兩臂獨立結果](../data/independent-decision-audit.json) |
| C 何時形成和關閉觀察請求 | PublishedMeasurements 的有名空間的原開需、調整、領糧及終止 | 與 AI 及道路任務分開。原請求未解、實餐缺額及後續軍糧各按自身時點 | [四條時間線](../data/military-four-track-timeline.csv) |
| 歷史道路機會計數 | road_opportunity、road_planner、道路下單與交接 | 五場原 B2 全流水。條件總數保留，兩個重覆命中反例可由原序確認 | [道路資料修訂](../../corrections/v3054/) |
