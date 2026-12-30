# Disaster 1.10 與 Map 1.8

新戰役選「實驗規則 → Disaster 1.10」，內部規則版本 11，預設關閉。沿用 [1.9 的分級和事件圖](disaster-19-map-17.md)。1.9 及更早的存檔維持原結算，沒有重寫既有存檔或更改開局預設值。

## 何時會絕收

同一城本月各次地域天災的減產百分點相加，再計一次當月有效的史載減產。兩者合計以 100% 為限。每城獨立記帳，減產不轉嫁鄰城。冬季農業仍取兩者中較低的產糧倍率，避免寒潮與冬季係數重複處罰。

- 同旬兩災會同時計入。例如長安中度沙塵暴 3% 和輕度雪災 1%，本旬減產 4%。
- 不同旬重複受災會累計。興平元年七月大饑為 75%，加上重雹 9%、輕蝗 8%、重雹 9%，累計 101%，實際減產 100%。該例是本作隨機天候與歷史事件疊加的結果，史料未給出此組百分比。
- 減至零的是本月新產糧。原有官倉存糧不清空，駐軍消耗和其他獨立庫存損害照常。金、預備兵不隨產糧歸零。市場依既有公式保留城町基本供應，產糧帶來的供應降為零。九月額外收穫沿用原本對當月產糧的計算。普通水旱既有的倉儲、設施和秋收資格規則不額外折成第二筆減產。
- 查看「路網・災情」的「本月絕收」圖層。絕收城優先列出，詳情列出史載、地域與合計減幅，並提示備糧仍可用。下月未再絕收即撤掉標記，舊事件仍可在歷史圖層查閱。

## 結算與讀檔

玩家及觀戰共用 `road_disasters.settle`。在開局和新旬的震災及在途結算後，由 `regional_hazards.advance` 逐城歸集當旬已抽出的七種天災。以 `settled_turn` 防止重入。不增加天候抽取或額外亂數。區域月帳只記地域損失，史載事件由 `historical_disasters.advance` 依原時點寫入獨立記錄。

查詢產糧時，`crop_percent` 按帳期讀取史載減產一次。換月時日期已前進一個月，沿用舊帳算出當期月收入，供官倉、內政和市場共用，然後新月先清空地域月帳再算新旬。地圖讀取同一減產函式的結果。沒有跨行動快取，換旬、換月、切換戰役及讀檔都讀取新狀態。讀檔按版本檢查上限，再重放本年命中紀錄，僅改累計值仍會遭拒。

## 固定對照與邊界

分支 `codex/disaster-1-10-map-1-8` 以 `codex/disaster-1-9-map-1-7` 的 `817f4b2b6a4cbccf9bb1ed42db0a743058b4f067` 為對照，開始時 main 為 `75a71c3d6824f242947984ba375175c7d595620a`。範圍只含產糧合併、提示、地圖和回歸。對照規則 10 及 11，使用同劇本、勢力及種子，不加 AI 命令。所有檢查點逐城比對本旬災種和等級、核對月收入及壓縮存檔往返。對照止於各樣本換月後，主樣本再驗一次實際入糧。

七月樣本先按 194 年六月劇本第 4 至 6 旬的雹災及蝗群條件篩選，依種子升序取前四例。實際執行含水旱判定，保留未達絕收的樣本。另用一組長安同旬雙災核對原有版本。這些樣本用來驗證邊界，不用來推估一般玩家遭遇絕收的機率。

### 同期結果

| 劇本 | 種子 | 位置 | 比對旬 | 第 6 旬 1.9 → 1.10 | 新版第 6 旬預計產糧 |
|---|---:|---|---|---|---:|
| 190 年一月 | 1 | 長安 | 5、6、7 | 3% → 4% | 6,602 |
| 194 年六月 | 31749 | 長安 | 4、5、6、7 | 75% → 100% | 0 |
| 194 年六月 | 151514 | 鄄城 | 4、5、6、7、10 | 75% → 100% | 0 |
| 194 年六月 | 162405 | 扶風 | 4、5、6、7 | 75% → 93% | 90 |
| 194 年六月 | 171272 | 扶風 | 4、5、6、7 | 75% → 100% | 0 |

20 對全部匹配，未配對 0。鄄城（`jiyin`）七月三旬依序減產 84%、92%、100%，預計入糧 237、118、0。七月下旬兩版官倉均為 29,754。八月上旬舊版存量 28,956、新版 28,585，相差 371，與舊版預期新糧吻合。新版八月預計產糧恢復為 1,486，市場供應由八月入帳 1,000 回到九月入帳 1,594。存量仍受軍糧消耗等其他收支影響。

選「讀取進度」，依次載入 `harvest-5.json`、`harvest-6.json`、`harvest-7.json` 即可比對七月中旬、七月下旬及八月上旬。三份存檔皆由實際劇本推進至該旬產生，沒有手改糧食、災種或減幅。

## 復算

在專案根目錄以既有測試環境執行。每行記錄兩版同一位置的地域累計、史載值、總減幅、原產糧、調整後產糧、庫存及市場供應。七月樣本可依下列固定種子直接重播，不需要篩選其他種子。

```sh
work=$(mktemp -d)
python3 -B tools/check_disaster_110.py --examples "$work" > "$work/compound.jsonl"
python3 -B tools/check_disaster_19.py > "$work/harvest.jsonl"
shasum -a 256 "$work"/*.jsonl "$work"/*.json tools/check_disaster_110.py game/data/campaigns/{190-01,194-06}.json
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
  test_remake_public_granary
node --check game/app.js && node --check game/map-disasters.js || exit 1
for f in browser_scope map_disasters map_actions map_navigation map_render_cache events dialogue battle_view march_supply view_cache save_transfer order_confirm i18n_runtime; do node tests/test_remake_$f.cjs || exit 1; done
nice -n 10 python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Map 1\.[678]' --reporter=list
```

### SHA-256

```text
5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610  game/data/campaigns/190-01.json
fe3a6a48bbeaf4b8cc32045dadbd2e3e8b062a23f546afc79bc2d9b704d804b7  game/data/campaigns/194-06.json
ff5d8e828f8a86888158b2f06ee2c4ca6069b535ad73088f890d3753d2c077c1  tools/check_disaster_110.py
ef357996545e6434a404a438fffeba6dd4ce6ed80321d774712a74a3866b208d  compound.jsonl
49ef299abf4b2220bd8590c5141b401cb4b51dc2733b98220ff7f807bc1b8b21  harvest.jsonl
af712fdbe7748eb84a56e785636255634f283c2c8530491285a438f4b2f45d18  harvest-5.json
3693ebd55f3ba9d800ee69a1004ada89dbe2f465b52a346f2a284a7e667d33ce  harvest-6.json
375b3b7df2db7b29476aee887bae57fb1039a9a2dab63a7a641fe83fd3a84f01  harvest-7.json
```

### 定向回歸

- 123 項 Python 測試通過。核對玩家與觀戰每旬只算一次，分級官倉實際收取一次 0 糧，未來月份不沿用絕收，並測試偽造帳本、跨年和整數截斷。區域減幅達 99% 及單靠地域災害超過 100% 的邊界，另用人工命中測試，不用來判斷地理或發生率。1.9 的 37 行原始資料與舊版逐位元組相同。
- 13 組 Node 檢查及 6 項 Playwright 測試通過。未提供 Browser 外掛，使用靜態網頁及 Chromium 1280 × 800 和 390 × 844 觸控模擬。1.6 和 1.7 地圖四項通過，1.8 兩項定向復驗通過。實際測了新開戰役、讀檔、事件回顧、92% 到 100% 再到次月恢復、關閉及重新開啟圖層、地圖定位、操作前後存檔一致及頁面錯誤。
- 初次查圖同時選到六月蝗災和七月大饑，改為指定本月大饑。後續預期八月仍有當前災情列，實際已經解除，改驗證當前列消失及開啟歷史圖層才可回查。未更改遊戲的歷史圖層預設值。
- 未做長期 AI 經濟准入、線上存檔、實機手機或遠端全量驗證。
