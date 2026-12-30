# Disaster 1.9 與 Map 1.7

從「新戰役 → 實驗規則」選 Disaster 1.9（版本 10）。初始仍關閉。1.7、1.8 戰役保留既有減產值與存檔格式。舊版地域天災能在災情圖上看到新圖，舊紀錄不追補災報。史載災情的六個階段皆改用專圖。

## 哪些天災減產

| 類別 | 輕 | 中 | 重 |
|---|---:|---:|---:|
| 沙塵暴 | 1% | 3% | 6% |
| 寒潮（十一月至一月） | 1% | 3% | 6% |
| 寒潮（二、三月） | 2% | 5% | 9% |
| 雹災 | 3% | 6% | 9% |
| 雪災 | 1% | 2% | 4% |
| 颱風 | 4% | 8% | 12% |
| 蝗災 | 8% | 15% | 24% |
| 霜災 | 3% | 6% | 10% |

舊版沙塵暴為 0%、1%、2%，寒潮與雪災沒有獨立的減產值。雹災、颱風、蝗災與霜災沿用原值，災害分布、抽取時點、停行和戰場影響不變。所有數值和月份都是本作的平衡設計。遊戲用二、三月近似部分越冬作物恢復生長的時期，未逐城模擬作物生育期。

[聯合國糧農組織](https://www.fao.org/newsroom/detail/sand-and-dust-storms-are-more-intense-and-frequent-threating-agriculture-and-communities/)說明風沙對作物與土壤的影響。[德州農工大學](https://sanangelo.tamu.edu/agronomy/agronomy-publications/freeze-injury-on-wheat/)與[威斯康辛大學](https://corn.agronomy.wisc.edu/WCM/W075.aspx)分別說明小麥受凍與穀物雹損如何隨生育期而異。[明尼蘇達大學](https://extension.umn.edu/agriculture/crop-production/small-grains/winter-wheat-seeding-dates)指出積雪也能保護冬麥。本作保留既有降雪判定，只在雪勢至少二級且當地達到成災條件時記雪災。一般降雪不直接減產。

## 何時算一次

- 開局和換旬時，玩家與觀戰都經過 `road_disasters.settle`。在途與震災之後，史載災情之前，`regional_hazards.advance` 處理當旬所有有效城池，含空城。`settled_turn` 防止重入。每城同旬只計最大減產率，各旬按百分點累加，地域天災每月上限 30%。同一城發生中度沙塵暴及輕度雪災時記 3%。
- 換月入糧沿用 `city_economy.monthly_income` 的日期及整數取整。舊月結清後重置累計。開啟冬季農業時採用較低產出倍率，遇史載饑荒採用較重減幅，史載減幅可超過 30%。這一筆只減少產糧，官倉現糧、其他收支、兵糧消耗及地震糧損各按原規則。
- 逐旬將本次命中按災種和等級一次分組。同旬同類全圖只留一則，列各級受災城數及減產率，標題列最多四個重災地例子。按發生時全部受影響勢力決定自動彈窗，觀戰和其他勢力可至「更多 → 事件回顧」查看。沿用最近 100 則事件的容量。舊年保留結構與率值校驗，當年載入依種子與雨旱紀錄重算核對仍在列表內的災報，遇截斷旬不強求已移出列表的項目。
- 地圖只讀目前快照，按城列各災名義減產和當月累計。累計與史載取重，另有冬季生產倍率時以月結為準。無跨動作查詢快取。新旬、新月份、讀檔或切換戰役會替換災情，城池易手也不重寫已發生的通報。查看、看全圖、返回和地圖定位均不觸發結算。
- [13 幅事件圖、生成提示詞與檔案校驗](disaster-19-map-17-art.md)涵蓋七類地域災害，以及三輔大旱、蝗群蔽野、關中與兗州大饑、赤壁軍疫、北方大疫和洛陽大疫。史料和遊戲數值見[1.8 的設計說明](disaster-18-map-16.md)。

## 對照與驗收

以 `codex/disaster-1-8-map-1-6` 的 `dba3031c75000772067cd60dad87836c42685fa7` 為對照。遠端 main 為 `75a71c3d6824f242947984ba375175c7d595620a`。本輪為 `codex/disaster-1-9-map-1-7`，使用 190 年一月董卓劇本、種子 1，在同版程式以規則 9、10 串行執行。驗收腳本直接推進戰役結算，不加入 AI 命令。固定 37 旬，以跨年後第一旬為終點，無中途換樣。每旬逐城命中必須一致，七種皆有樣本，每旬每種災害至多一則。六個檢查點分別在第 1、5、7、14、29、37 旬將壓縮存檔載回，內容須完全相等。

- 37 對全部匹配，未配對 0。327 筆「城、旬、災種」合為 62 則，含 2 則沙塵暴、10 則寒潮、14 則雹災、9 則雪災、1 則颱風、11 則蝗災及 15 則霜災。此為單種子驗收，未驗證長期經濟平衡。保留實驗選項。
- 京兆（地圖顯示長安）第一月下旬寒潮後，兩版官倉均為 68,841。新版以 6,878 × 97% 向下取整得到 6,671，換月才少入 207。二月中旬沙塵暴和雪災取 3%，舊版 6,809、新版 6,671，再少 138。三月上旬兩版庫存分別為 69,459、69,114，差 345，符合兩次入糧差額。
- 示例 `weather-5.json` 可查長安兩災，`weather-14.json` 可查扶風蝗災和巴郡雹災，`weather-29.json` 可查呂宋、夷洲颱風。用遊戲的「讀取進度」載入。兩次獨立執行產生的 37 行原始資料及三份示例檔逐位元組相同。

## 復算方式

在倉庫根目錄執行，使用專案既有 Python、Node 與已安裝 Chromium 的 Playwright 環境。JSONL 每行包含種子、劇本、日期、全圖災情、兩份月帳與京兆產糧和庫存。

```sh
work=$(mktemp -d)
python3 -B tools/check_disaster_19.py --examples "$work" > "$work/harvest.jsonl"
python3 -B tools/check_disaster_18.py > "$work/chronicle.jsonl"
shasum -a 256 "$work"/*.jsonl "$work"/*.json tools/check_disaster_19.py game/data/campaigns/190-01.json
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
  test_remake_ci_scope.ScopePlanTests.test_map_disaster_projection_selects_route_recovery_and_save_checks
node --check game/app.js && node --check game/map-disasters.js || exit 1
for f in browser_scope map_disasters map_actions map_navigation map_render_cache events dialogue battle_view march_supply view_cache save_transfer order_confirm i18n_runtime; do node tests/test_remake_$f.cjs || exit 1; done
nice -n 10 python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Map 1\.[567]|published event backdrops'
```

### SHA-256

```text
5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610  game/data/campaigns/190-01.json
59167f44706a3660521c053f478785f8852ad845b0f47351497d86efe17c2ce1  tools/check_disaster_19.py
49ef299abf4b2220bd8590c5141b401cb4b51dc2733b98220ff7f807bc1b8b21  harvest.jsonl
b58e7dddfbb05de52029fa9b5dbd2fd82b61ac87792bfe19f3336b58393e8d3c  chronicle.jsonl
a5d96dad7fedef28095ceb8e38265382230bfdc30c2aeea83f441323f4acf8c8  weather-5.json
363c164f4c9ef1d97370abfe2f4c06c2892cd443506fc45c2a0befadb04530d3  weather-14.json
6daae8e2cc47a331aa5a7dbfdb38840fd9fa145cb00bedfd23b697f09b20b1ca  weather-29.json
```

### 定向測試結果

- 102 項 Python 回歸均通過，含分級損失、同旬取重、月上限、冬季農業、194 年饑荒減產下限、玩家與觀戰、跨年存讀、滿 100 筆的事件簿及竄改拒絕。首輪比對把玩家專屬事件造成的流水號差異當成災情差異，改為各自驗證編號連續，再逐欄比較其餘內容。
- 13 組 Node 檢查均通過。事件表、對白、地圖、存檔及多語測試涵蓋 115 類事件和 126 幅主圖。主圖清單與實體檔逐一對應，尺寸均為 2172 × 724，雜湊無重複。
- 本機未提供 Browser 外掛，改用專案 Playwright 和靜態網頁的 Pyodide 執行環境。Chromium 1280 × 800 與觸控模擬 390 × 844 各 4 項通過，涵蓋 1.7 至 1.9 規則及完整圖庫解碼。首輪桌面測試發現地圖減產數字前缺空格，修正後重建並通過。實測開始新局、讀檔、七類事件回顧、看全圖、返回、路網定位、雙災同城、史載事件及操作前後存檔一致性。瀏覽器直接查閱史載饑荒、赤壁軍疫和建安大疫三圖，其餘三段驗證映射和解碼。
- 上版驗收 23 行逐位元組一致。未跑遠端全量 CI、實機 iOS、長期 AI 經濟或線上存檔測試。
