# 災害規則 19 與沿岸航行

## 對照與適用範圍

本輪基準為 `d2eae394f93aeb382e615fb6a419e7c01540fc2b`，含全域據點 `ae68c661` 和震災路線修復 `c24833f9`。網頁新局套用 [固定參數](rules.json)。既有戰役保持原版本與記帳單位，以免讀檔重算造成遷徙、扣款或損失。只用合成戰役，沒有玩家存檔。新局可用一般地圖，新增區域模型僅在全域戰役啟用。

## 結算與驗收

- 避難按當下人口和萬分率向下取到一人。會稽 68,700 人乘 137 萬分點，18 版為 900，19 版為 941。首批安置 677 人，餘 264。每人一糧，每批每百人一金，尾數進位。金不足不扣糧，不耗令。190 年武威種子 63996 實際震災提案 268 人、268 糧、3 金。拒絕重複指令，待安置和已安置人口須守恆。
- 運河沿用每百人月一金，14 項工程逐旬按累計預算之差分給沿線各城，合計必須精確等於預算。完成一旬後由災害時鐘扣一次，開局不追收。空城或城庫不足時差額視為外部公費，無負債或延期。工程勞力和開通日期沿用原設定。城庫實付累計與工程總預算分列。
- 每份地圖目錄只測繪一次。86 條既定海路和 142 條可探索海路按不超過 25 公里的間距取樣，以 115 公里內最近的港城近似岸段管轄，端點含設定港口。這是地圖尺度的簡化，沒有逐段裁切領土邊界。每條航段每港取一次最近接點。只在實際越過接點時結算，反向航行反轉順序。換主、結盟、交戰、隔離、封港、餘糧和運力均取當下狀態。
- 交戰限出擊中的攻擊任務、當前戰鬥或已過備戰期的討伐。無主和非交戰岸段不襲擊。敵岸襲擾按各隊帶兵與護衛 2% 進位，保留每名帶兵武將最後一兵。商貨與運送的預備兵不列入這項損失。同日先扣口糧及飢損，再算襲擾、震災與軍疫。友港缺糧不供應，保留城內必要口糧和預約糧，途中補給最多三日基本口糧，成功後停一天並照常用糧。滿七天才嘗試補回初裝量，預估餘糧不足時可提早靠泊。航前天數不含臨時停靠。
- 玩家與觀戰同入口。測試要求新都出兵合浦在第 13 天於會稽補 30 糧，次日未移動，經高涼損 8 兵，399 餘 391。遼東往帶方的運輸隊在樂浪靠泊，貨糧不得因補充口糧增加。實測盟港可補、封港不可補，非交戰方不減兵。逐旬存讀不得重複收支，偽造損失或超額工程扣款應拒絕。
- 初測九州震源在讀檔回放遺漏，已使即時計算和回放共用全域判定。盟港單測初版缺少目的城，補齊測試輸入後通過。Python 154 項、Rust 後端新模組 9 項、Node 6 組均通過。[瀏覽器紀錄](browser.txt) 的第 2 至 4 旬與 Python 存檔校驗值逐一相同，三對齊全。只驗證本機離線靜態站，不含雲端帳戶與正式站。

## 地區與抽樣

42 個域外據點分十組雨季。新增九州、近畿、南海海槽、天山、喜馬拉雅、實皆、巽他、爪哇八組震源。參考[日本氣象廳地震資料](https://www.jma.go.jp/jma/en/Activities/earthquake.html)、[美國地質調查局喜馬拉雅地震分布](https://www.usgs.gov/publications/seismicity-earth-1900-2010-himalaya-and-vicinity)、[印度水旱風險](https://www.worldbank.org/en/news/feature/2023/08/17/india-managing-the-complex-problem-of-floods-and-droughts)及[東北季風研究](https://mausamjournal.imd.gov.in/index.php/MAUSAM/article/view/6452)。位置和季節用作地理依據，機率、半徑、費用和兵損是遊戲參數，無法推算三世紀實際頻率。

[抽樣](sample.py) 固定 208 年、種子 1 至 1,000，每種子各算有、無新增震源一次，統計指定三條日本震源主震，排除餘震與其他震源。全域須三者各有主震，對照不產生這三個識別碼。[結果](distribution.txt) 全部配對，九州 101、近畿 55、南海海槽 62。水旱另以四城各 12,000 個城月測試，只啟用降水、累積缺水和飽和效應，不混入風暴、融雪、移民或治水。各城雨季的每城月水災率應高於旱季，旱災率相反。分母按各季實際月份計，全部達標。

## 復算

從倉庫根目錄執行，沿用專案的 Rust 核心、前端依賴與 Chromium。

```sh
export PYTHONPATH=source:tests MARCH_CORE_BACKEND=python
dest=docs/verification/relief-coasts
shasum -a 256 -c "$dest/SHA256SUMS"
python3 -B "$dest/sample.py" | diff - "$dest/distribution.txt"
python3 -B -m unittest test_remake_coastal_passage test_remake_refugees test_remake_seismic_recovery test_remake_disaster_response test_remake_canals test_remake_world_campaign test_remake_linked_weather test_remake_regional_hazards test_remake_aftershocks test_remake_quake_losses test_remake_seismic_damage test_remake_segment_supply test_remake_segment_supply_security test_remake_march_supply
MARCH_CORE_BACKEND=rust python3 -B -m unittest test_remake_coastal_passage
for suite in capacity_ui map_disasters march_supply world_chart development_supply_ui resupply_ui; do node "tests/test_remake_${suite}.cjs" ||exit 1; done
python3 -B "$dest/fixture.py"
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8899 node tests/browser_static_server.mjs build/web
```

另開終端機執行下列指令。瀏覽器測試只允許上述本機來源。

```sh
NODE_PATH="$PWD/tools/browser-tests/node_modules" node docs/verification/relief-coasts/browser.cjs
```

### 日語檢查補正

首輪 CI 50686902558 的前置檢查發現新版安置缺糧提示缺少日文翻譯，未產生測試計畫，後續矩陣未執行。已更新詞典原始碼和產物，保留舊版百人提示，另驗證靠岸、遇襲、運河支出日誌的日期及數字。詞典與四項前置檢查共 16 項通過。

```sh
python3 -B game/build_message_locales.py
PYTHONPATH=source:tests:tools/economy-balance python3 -B -m unittest test_remake_message_locales test_remake_save_transfer.SaveTransferTests.test_compact_header_round_trip_and_corrupt_body_are_atomic test_remake_army_ration_budget.ArmyRationBudget.test_opt_in_validation_and_old_format test_v3072_attribution.DomesticTransferEvidenceTests.test_shared_history_budget_keeps_failed_output_and_rejects_a_second_retry
```

### 實際開局對照

第二輪 CI 50687316552 發現日文詞典的 SHA-256 變動，依 `python3 -B tools/scenario-history/ruler_audit.py --write` 重新產生審計，只有該雜湊改變。29 個劇本以 `--check` 複驗通過。兩個舊瀏覽器案例在桌面和觸控仍斷言百人倍數。依原本固定種子 2026、既有災害級別和防災折算獨立復算後，更新兩案例的算式、數值與疫損基數，保留人口守恆與事件次序檢查。

- 225 年七月吳郡二級颱風，92,300 人乘萬分之 133 下取整為 1,227 人，餘 91,073 人進入營疫計算，當旬病故 90 人。
- 190 年二月京兆一級洪水在遷都人口到達前結算，98,100 人乘萬分之 37 下取整為 362 人。

下列兩項桌面瀏覽器案例在本機串行通過。觸控版本由全量工作流覆蓋。

```sh
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --project=desktop-chromium --grep 'first batch of real Worker openings|Dong Zhuo relocation opens'
```
