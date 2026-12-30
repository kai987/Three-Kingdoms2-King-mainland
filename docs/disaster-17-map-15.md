# Disaster 1.7 與 Map 1.5

新戰役的「實驗規則」選 **Disaster 1.7**（規則 8，預設關閉）。沿用 [1.6 的地震與救援](disaster-16-map-14.md)，不改寫舊檔。選「路網・災情 → 圖層・災情」可單獨切換七種災害。點地圖標記或清單城名查閱程度、當月累計減產、當旬停行和每日機動力。橙旗可以定位延誤的隊伍。開啟歷史可查本年最近六旬內的紀錄，含當旬。

## 史料和科學依據

- [《三國志·武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記載曹操與呂布對峙時蝗災伴隨饑荒、軍糧耗盡。[《三國志·三嗣主傳》](https://zh.wikisource.org/wiki/三國志/卷48)有吳地大雪嚴寒的紀錄，[《晉書·五行志》](https://zh.wikisource.org/wiki/晉書/卷029)亦載霜雹。史料提供受災形式，無法還原每城逐旬機率。
- 沙塵參考[河西走廊東部觀測](https://smylzqx.alljournals.cn/smylz/article/abstract/20230426001)及[華北春季沙塵研究](https://journals.ametsoc.org/view/journals/bams/105/11/BAMS-D-23-0121.1.xml)。颱風旺季參考[菲律賓氣象局](https://www.pagasa.dost.gov.ph/climate/tropical-cyclone-information)，雹季和霜害參考[中國冰雹的時空差異](https://journals.ametsoc.org/view/journals/apme/57/4/jamc-d-17-0208.1.xml)及[春霜對作物的影響](https://pmc.ncbi.nlm.nih.gov/articles/PMC10708044/)。
- [中國科學院的水位與蝗災研究](https://www.cas.cn/cm/202408/t20240809_5028571.shtml)與[飛蝗聚群研究](https://www.ioz.cas.cn/gb2018/xwdt/kyjz/202008/t20200816_5654796.html)支持考慮退水環境和密度。[劍橋大學的反覆接觸研究](https://www.cam.ac.uk/research/news/a-brain-chemical-changes-locusts-from-harmless-grasshoppers-to-swarming-pests)對象為沙漠蝗。本作用密度指數表示持續擁擠與聚集，無單次接觸必成群或逢旱必蝗的判定。

## 地區與時間

以下名單、概率、等級和損失均為玩法設定。按城池位置及氣候區判定，易主不改變地理區域。空城也可出現天災。區域表見 [regional_hazards.py](../source/remake/regional_hazards.py)，冬季分區見 [climate_regions.py](../source/remake/climate_regions.py)。

| 種類 | 區域與季節 | 減產百分點 | 停行日 | 每日少得機動力 |
|---|---|---|---|---|
| 沙塵暴 | 河西走廊及涼州、關中、華北及北緣三條走廊，2–6、10–11 月，春季為主 | 0/1/2 | 1/2/3 | 1/2/3 |
| 颱風 | 5–11 月，7–9 月最頻繁。呂宋、夷洲、交州、嶺南、江東至東部沿海，盛夏可北達遼東及朝鮮半島 | 4/8/12 | 陸河 1/2/3，海 2/4/6 | 2/3/4 |
| 蝗災 | 4–10 月，黃淮海平原及關中河畔等指定城池 | 8/15/24 | 0 | 0 |
| 寒潮 | 11–3 月，北方多、嶺南少，熱帶島嶼除外 | 0 | 1/2/3 | 1/2/3 |
| 雹災 | 南方 3–6 月，北方 5–9 月，山地較易發生 | 3/6/9 | 1/1/1 | 1/2/3 |
| 雪災 | 依各區原有降雪期，至少中等降雪並通過當地積雪風險判定 | 0 | 2/3/5 | 1/2/3 |
| 霜災 | 北方及高地 3–5、9–10 月，其他低地 2–3、11 月，排除嶺南及熱帶島嶼 | 3/6/10 | 0 | 0 |

三個數字依序為輕、中、重。沙塵每次選一走廊，近六旬有旱情的地表更易起沙。颱風一次走一條路徑，內陸邊緣減一級，輕度風暴不深入內陸。兩者是一旬的受影響範圍，沒有模擬逐小時軌跡。

蝗群密度為 0–12。適生增加 2，否則減 2。當旬及前兩旬有旱情加 2，前一至三旬有水災加 1，當旬淹水歸零。達 5 進入聚集警戒，下一旬起擁擠再加 1。未警戒時最多升至 7，至少警戒一旬後才能達到 8 成災。8–9、10–11、12 依次為輕、中、重災。災後下一旬與非蝗季歸零。旱澇依原月結算回執，空城沿用既有旱澇規則。

## 結算和復用

1. 開局及每次換旬由 `road_disasters.settle` 在 `settled_turn` 保護下執行一次。先完成上一旬行程，跨月時按舊帳入糧，再建立新旬災情。新月份重設農損，年初清除上一年歷史。玩家、電腦與觀戰共用，讀圖、切換圖層和路線估算不消耗抽籤或糧食。
2. 種子、旬號、災種及地域決定獨立抽籤。沿用原冬季降雪抽樣及氣候選項。每旬按氣候區共算一次，再檢查各城。讀檔重算當年已過的旬，核對保留的水旱回執及災情帳。舊回執若已從有限事件簿移除，該段以存檔水旱紀錄為輸入。
3. 各城同旬同一項影響取最大值，農損跨旬累加，當月封頂 30%。只減少下次月入產糧，與冬季減產取較重者，官倉存糧不扣。城市基礎產量快取不含這筆調整。
4. 軍隊與運輸隊逐日檢查所處路段兩端，旬初落在停行日內則等待，照常按原糧秣規則結算。海段只計颱風。開啟動態冬季行軍時，寒潮及雪災不另加停行日。路線估算只計當前已知首段延誤，沿途後續災害仍可能改變抵達日。位置、方向、路段、改道及換旬即重查，不保存長效路線結果。
5. 戰術戰鬥按目標城及開戰日數給雙方同等影響，持續日數按表中陸路停行日。第一日初始化，之後雙方均結束行動時才發下一日點數。逐日取當天仍有效的最大扣減，先扣再套用點數上限。蝗災和霜災透過糧食影響軍需。

## 重現與門檻

基線為開發分支 `codex/disaster-1-6-map-1-4` 的 `1f3fe8978639bab482267f521c183e4e1e24f5b0`。核對時遠端 main 是 `75a71c3d6824f242947984ba375175c7d595620a`。本輪分支為 `codex/disaster-1-7-map-1-5`。只改災害規則選項作行軍及戰場配對。要求 1.6 的 25 行輸出逐位元組一致、每城每旬每項最多一次、七類都有樣本、所有蝗災前有警戒、29 個開局皆能讀回，桌機和觸控地圖操作不改變存檔。

```sh
work=$(mktemp -d)
python3 -B tools/check_disaster_16.py > "$work/field.jsonl"
python3 -B tools/check_disaster_17.py --examples "$work" > "$work/complete.jsonl"
wc -l "$work"/*.jsonl
shasum -a 256 "$work"/*.jsonl "$work"/*.json game/data/campaigns/{190-01,index}.json tools/check_disaster_17.py source/remake/regional_hazards.py
```

從遊戲「讀取進度」選擇新產生的 `dust.json`（長安沙塵與雪災）、`watch.json`（梁地聚集警戒）、`locust.json`（扶風蝗災）、`typhoon.json`（交趾重颱風）。範例檔只新建，不覆寫。兩組自 190 年 1 月起的 37 旬樣本分別使用董卓種子 1、士燮種子 2。每旬透過遊戲換旬入口，不跑整年電腦行動。另以正常指令進行劉焉種子 1 的兩輪電腦行動、抵達、進入戰鬥和讀檔測試。

- 配對結果共 8 行，無缺對。種子 1 漢中到梓潼，軍隊及運輸隊均由 10 日進度降至 7 日。種子 2 第 20 旬交趾到日南，海運進度由 10 日降至 4 日。各組經過 10 日，實耗依每日狀態計。種子 1 第 5 旬安定進攻京兆，首日雙方 24、42 點改為 22、40 點，第三日起恢復。
- 接續 74 行逐旬明細及 1 行合計。以城次計，沙塵暴 7、颱風 31、蝗災 30、寒潮 229、雹災 50、雪災 165、霜災 96。30 次蝗災都有前旬警戒。同城同旬可出現多種災害，數字不可解讀為風暴場數或歷史頻率。
- 最後 29 行列各劇本的種子 1 觀戰開局、輸入雜湊和災情。首輪按檔名取樣未涵蓋所有劇本，修正為按目錄清單核對 29 個相異輸入，保留潼關劇本，前 83 行比對一致。

### SHA-256

```text
5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610  game/data/campaigns/190-01.json
ffccb51d4bda7742230f9928a2e3c28f8c337dcd55ad1fa6ef985cb6503f516d  game/data/campaigns/index.json
0476fe6cd874343e70be7f97ca931e94b02e72d56091c51e80ba0b6bd14809f6  tools/check_disaster_17.py
23e515be4d8514869338cc601bd66a7f0ec37b11f5b1557979e81127615868ba  source/remake/regional_hazards.py
e6b62aacd46dedfac211d7fdc782c13e93a20f0057e332c3bd85881a1757d754  field.jsonl
d673f057a9c307d88496810e45d487c3cbc6ef3f8222a3f287c29c036791d627  complete.jsonl
8ee648c470f9246f615cd6e581d30668b6d6f07275f3b264a32abc25bd161671  dust.json
32473d951c04ada5949d137c13a4f613cbf4566461090e76c7efa0dd7df2af36  watch.json
087ce39e3674defbf05bf09b342bff2490c535769968318c29b354f508e03744  locust.json
24da4478e382ebc3d62414cbd4ce69a80b909b06b40784d1c58f61a5ea382cc7  typhoon.json
```

### 定向回歸

```sh
env PYTHONPATH=source:tests:tools nice -n 10 python3 -B -m unittest test_remake_regional_hazards test_remake_road_disasters \
  test_remake_seismic_damage test_remake_battle_grid test_remake_march_supply test_remake_winter_weather \
  test_remake_winter_agriculture test_remake_grain_economy test_remake_view_transport \
  test_remake_ci_scope.ScopePlanTests.test_map_disaster_projection_selects_route_recovery_and_save_checks
node --check game/app.js && node --check game/map-disasters.js || exit 1
for f in browser_scope map_disasters map_actions map_navigation map_render_cache events dialogue battle_view march_supply view_cache save_transfer order_confirm i18n_runtime; do node tests/test_remake_$f.cjs || exit 1; done
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Map 1\.[2345]'
```

本輪本機通過 123 項 Python 回歸、13 組 Node 檢查及 10 項 Chromium 測試（桌機與觸控各 5 項，單一工作程序）。瀏覽器從靜態網頁建立新戰役，載入四個示例，驗證圖層、警戒與成災、同城多災、定位及存檔不變，並回歸舊版斷路、搶修與移民。未做整年全勢力 AI 平衡評估，未跑全量 CI。
