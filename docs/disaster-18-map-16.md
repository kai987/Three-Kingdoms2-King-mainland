# Disaster 1.8 與 Map 1.6

在新戰役的「實驗規則」選 Disaster 1.8。規則 9 延用 [1.7](disaster-17-map-15.md)，另加入四場史載災害，共六次通報。預設關閉，既有存檔保留原規則。自戰役開始算起，不補扣開局以前的損失。任何勢力或觀戰者都能讀取同一份通報。

## 史實與本局處理

《後漢書》和《三國志》提供受災區域、災害次序與軍民情況。遊戲沿用每月三旬的日曆，不轉換為公曆精確日期。下表的旬、影響城市、比例、價格和持續時間均為本作設定。

| 遊戲觸發時間 | 事件及依據 | 本局影響 |
|---|---|---|
| 194 年四月上旬 | **興平元年三輔大旱**。[《後漢書·獻帝紀》](https://zh.wikisource.org/wiki/後漢書/卷9)載四月至七月旱情。建安元年為 196 年。 | 京兆、馮翊、扶風四五月減產至少 25%，當地每批買糧加 3 金。六月起由下一階段接替。 |
| 194 年六月上旬 | **旱蝗相繼**。[《三國志·武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記濮陽對峙時蝗害與糧盡。 | 擴至東郡、陳留、濟陰、山陽、東平，八城減產至少 55%，每批加 8 金。此為定年事件，無須等待隨機蝗群達標。 |
| 194 年七月上旬 | **關中與兗州大饑**。《獻帝紀》記每斛五十萬，《武帝紀》作五十餘萬，並記解散新募吏兵。 | 八城減產至少 75%，買糧每批加 14 金，人口減 1%。曹操勢力在當地遣散一成預備兵，其他勢力不扣兵。八月恢復平常報價。 |
| 208 年十二月上旬 | **赤壁軍疫**。[《周瑜傳》](https://zh.wikisource.org/wiki/三國志/卷54)記初戰前的疾病，[《武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記戰事不利、大疫及退兵。 | 南郡、江夏、柴桑、長沙、武昌、夷陵一帶受影響的曹軍減員 10%。當月在當地交戰，曹軍前三日機動力每日少得 3 點，不強制撤軍或指定勝負。 |
| 217 年十一月上旬 | **建安二十二年北方大疫**。曹植[《說疫氣》](https://zh.wikisource.org/wiki/欽定古今圖書集成/曆象彙編/庶徵典/第114卷)述百姓所受之苦。曹丕[《與吳質書》](https://zh.wikisource.org/wiki/與吳質書)追念徐幹、陳琳、應瑒、劉楨。選冬季一旬作集中結算。 | 魏郡、潁川、河南、陳留、東郡、譙郡、汝南人口減 2%。保留原有壽命與武將登場規則。 |
| 275 年十二月上旬 | **咸寧元年洛陽大疫**。[《晉書·武帝紀》](https://zh.wikisource.org/wiki/晉書/卷003)記十二月洛陽大疫和翌年正月停朝。 | 遊戲以河南郡代表洛陽，全郡人口減 5%。歷史上對城內死亡的敘述不直接套用於全郡。 |

## 運作與驗證邊界

- 由 `road_disasters.settle` 的 `settled_turn` 控制。開局或進入新旬，舊旬糧秣、跨月產糧、一般災情結束後，才結算符合年、月、上旬的歷史事件。每城只按結算時人口及兵額扣一次。人口損失向下取整至百人，遣散向下取整至人。兵額同步記入全局減員帳。事件回顧、地圖投影與存讀不重算損失。
- 每月入糧沿用上月帳期。一般天災、氣候和史載減產取較重值，官倉現有糧不另扣。糧價適用於受災城買入，賣價、交易上限、倉容和實物庫存限制不變。兩種市場沿用同一個加價入口，區域報價在新旬、庫存快照或城町變更後重取。
- 軍疫只在事件觸發時抽取一次實際隊伍。駐軍先排除離城和戰鬥人員，接著掃描一次曹軍行軍隊伍。按所在路段兩端判定，優先歸入前方城，等候抵達時按目的地判定，運輸隊不扣。減員逐將向上取整，原有兵員至少留一人。同日補給、地震與軍疫依序記帳。讀檔核對兵力、行程位置及日期。戰術點數在開戰與每日換日按交戰方、目標城、日期決定，和天候取較重值。
- 「史載災情」以卷冊標記現行事件，點城查看損失。到期後保存在「歷史災情」。事件視窗有史料連結，沿用現有旱田、市集、赤壁與醫館插圖。最多六筆獨立紀錄。事件簿達上限後，過期紀錄仍以存檔保留的事前數值重建地圖，無法反推當年全局。

## 復算

基線為 `codex/disaster-1-7-map-1-5` 的 `99f73458dc240c79a72ade3069e0d6aa7d8a10bc`。開發分支 `codex/disaster-1-8-map-1-6`，核對時遠端 main 為 `75a71c3d6824f242947984ba375175c7d595620a`。門檻為四場六階段按期觸發、每次一次、到期解除、規則 8 對照無新損失、交易報價等於實扣、行軍與戰鬥讀檔一致、地圖瀏覽前後存檔相等，1.7 驗收檔逐位元組一致。

```sh
work=$(mktemp -d)
python3 -B tools/check_disaster_18.py --examples "$work" > "$work/chronicle.jsonl"
python3 -B tools/check_disaster_17.py > "$work/regional.jsonl"
wc -l "$work"/*.jsonl
shasum -a 256 "$work"/*.jsonl "$work"/*.json tools/check_disaster_18.py source/remake/historical_disasters.py
```

輸入為原始劇本檔、種子 1、未開其他選項，區域市場組單獨開啟 301。使用實際換旬、抵達與月結算，略過完整 AI 行動。共 23 行，前 6 行是兩套市場及一場戰鬥的配對，無缺對。另 17 行為五個劇本的定期檢查，各含輸入 SHA-256。已驗收日期、開局跨過早期事件、當月及結束後讀回。每組完成最後指定旬即停。

- 191 年十月劇本觀戰第 91、94、97、100、103 旬。分別為三輔大旱、持續、蝗害、饑荒、解除。194 年六月曹操第 1、4、7 旬由蝗害開始。第 4 旬濟陰買一批糧，普通市場 13 → 27 金、區域市場 12 → 26 金，均實際扣款。預備兵 658 → 593，預估月入糧 1,496 → 371，含人口變化影響。
- 208 年十月曹操第 6、7、10 旬。無額外出征樣本曹軍減員 2,025。另以南郡向江夏行軍的 100 號武將配對，在到達佇列時由 1,135 兵降至 1,021，首日雙方機動力由 16、20 變為 13、20。原型漏算等候抵達的隊伍，修正時行軍兵力校驗攔下缺少憑據的變更。加入軍疫憑據後通過抵達、戰鬥、撤退、結算及存讀。
- 217 年七月曹操第 12、13、16 旬，北方七郡合計減少 10,100 人。263 年五月觀戰第 453、454、457 旬，275 年十二月河南郡減少 9,900 人。這些數字只代表這幾局。

在遊戲「讀取進度」選上列命令生成的六份 JSON。分別為三輔大旱、蝗害、大饑、赤壁軍疫、建安大疫、洛陽大疫。僅新建檔案，重跑請使用新目錄。示例用於查閱災情，可接續操作，不代表完整電腦對戰的平衡結果。

### SHA-256

```text
fa0a7f5a75927c89bd63e44828d7cdb5c66f218da0696e3a9dd245f4673abf6b  tools/check_disaster_18.py
f8d63ea27845c22371c5082da0d42c8b34f4788a64eb13a37d24b0eb42c51639  source/remake/historical_disasters.py
b58e7dddfbb05de52029fa9b5dbd2fd82b61ac87792bfe19f3336b58393e8d3c  chronicle.jsonl
d673f057a9c307d88496810e45d487c3cbc6ef3f8222a3f287c29c036791d627  regional.jsonl
c376a3ead32f9eda5623a411234deb8a985e54fcde0bd21025ba32aef4acaa24  sanfu.json
eefa09d77aa2cd171bb6c57e3c885820cdeeae950fab91bbcb7ef60ca7d003fc  swarm.json
c6912b73e4f9d60629ada2cf5f1087c12e2c9e4b232ea148383e730a92b4eca9  famine.json
323637e3ee5a4d47aae7d68d2c857a45d424d0fe3e7ebf08e0c9c48464da63cf  chibi.json
3bbc97ff5fb098bb8fd60e580b05bb422a5992697c0abfa4c635b52d330c9f18  jianan.json
0c6ad92e59be2263260bb0bb1671164f58eec7db1ca7fbc183829d90704150e0  luoyang.json
```

### 定向回歸

```sh
env PYTHONPATH=source:tests:tools nice -n 10 python3 -B -m unittest \
  test_remake_historical_disasters \
  test_remake_regional_hazards \
  test_remake_road_disasters \
  test_remake_seismic_damage \
  test_remake_battle_grid \
  test_remake_march_supply \
  test_remake_allied_travel \
  test_remake_grain_market \
  test_remake_regional_market \
  test_remake_facilities \
  test_remake_events \
  test_remake_view_transport \
  test_remake_web_build.EventSceneStaticBoundaries \
  test_remake_ci_scope.ScopePlanTests.test_map_disaster_projection_selects_route_recovery_and_save_checks
node --check game/app.js && node --check game/map-disasters.js || exit 1
for f in browser_scope map_disasters map_actions map_navigation map_render_cache events dialogue battle_view march_supply view_cache save_transfer order_confirm i18n_runtime; do node tests/test_remake_$f.cjs || exit 1; done
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Map 1\.[56]'
```

測試目的包含重入、跨月解除、兩種市場、真實出征與撤退、戰術日界、舊版相容性、偽造紀錄拒絕，以及事件回顧與圖層操作。戰術日界測試人工耗盡點數以驗證每日發放，最初缺少命令外層的太守同步而無法讀檔，補足測試流程後通過。

本機通過 167 項 Python 回歸、13 組 Node 檢查和 4 項靜態網頁 Chromium 測試（桌機及觸控各兩項）。1.7 的 112 行原始驗收檔逐位元組相同。瀏覽器實測 194、208 和 217 年劇本，275 年由 Python 長程樣本驗收。未跑全量遠端 CI。
