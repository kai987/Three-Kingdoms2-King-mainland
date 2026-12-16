# Disaster 1.5　震後災情

## 從哪裡玩

新局在「實驗規則」選 **Disaster 1.5**，建議另勾「分級官倉」。地震仍預設關閉。存檔的 `disaster_rules_version` 開局選項為 6，舊檔不升級。選 190 年 1 月後可用下列種子重現。

| 種子 | 時間與地點 | 可觀察的結果 |
| --- | --- | --- |
| `63996` | 馬騰，姑臧，第 1 旬 | 烈度 Ⅶ，民居受損 3，100 人待安置。城牆耐久 95，駐軍減 23、預備兵減 3，4 名武將合計體力減 8。城政的「賑災重建」花 120 金可同時修復民居與城牆。 |
| `94730` | 夷洲，第 1 旬 | 烈度 Ⅵ，震損扣糧 99，海嘯補扣 1,499，27,000 糧餘 25,402。兩條已知海路有紅叉，第 3 旬復航。 |
| `1086` | 呂宋，第 6 旬 | 沒有城市達烈度 Ⅵ。海嘯仍破壞港區，城牆耐久減 5，夷洲至呂宋的航路受阻。 |
| `24670` | 董卓，扶風、京兆 | 首旬扶風死亡 100 人，700 人待安置。京兆起火，500 人待安置。首旬在京兆就地安置 500 人，下一旬仍有延燒，避開未安置對照中的疫病。 |
| `25430` | 弘農，第 1 旬 | 河岸平原液化，加重農地、產業與城牆損失。 |
| `116863` | 南廣至江陽，第 16–19 旬 | 山崩堵江，次旬回水和泥石流合併結算。第 18 旬江陽遭潰決洪水，居民死亡 300 人，另有 700 人待安置。第 19 旬江陽出現疫病。 |
| `29965` | 西城，第 17–19 旬 | 上游回水，之後湖水消退，沒有潰決造成的下游損失。 |

除馬騰實際回合外，較長的災鏈樣本固定十日時鐘與月結，隔離電腦施政與戰局。以上數字均為本作規則試算。選擇不同防災、安置、用兵和生產方案會改變當地損失。地震速報保留震源和第一筆城損，每城每旬最多再有一則「震後災情」。兩張收據各列這次的增量。

## 依據與取捨

- [USGS 震災鏈研究](https://www.usgs.gov/publications/earthquake-induced-chains-geologic-hazards-patterns-mechanisms-and-impacts)記述坡面崩積物遇強降雨可再活動。[唐家山堰塞湖研究](https://www.usgs.gov/publications/landslide-dammed-lake-tangjiashan-sichuan-province-china-triggered-wenchuan-earthquake)提供堵江、蓄水、下游風險及平穩洩流的參考。本作取單一有流向河段中距離最近的下游城市，沒有高程及實際水深演算。
- [美國海嘯預警中心的成因說明](https://www.tsunami.gov/php/tsunami_science.php)提到海床突然變形與海水位移。遊戲只讓特定離岸帶的 M7.0 以上、深度不超過 40 公里的震源試算海水位移。海域以馬尼拉海溝、東呂宋海槽及臺灣東側、東北、渤海、瓊州海峽的部分座標近似。依港口距離及震級分三級，半徑由 140 至 490 公里。沒有模擬海底地形、沿岸折射或實際浪高。
- [WHO 災後常見誤解說明](https://www.who.int/news-room/questions-and-answers/item/emergencies-myths-and-realities-in-disaster-situations)指出災後疫情並非必然。本作僅設城市風險事件。城中水源受損、仍有待安置者和未修民居時，才結合安置規模、援路與缺糧狀況判定。死亡人數不作為疫情觸發條件。
- [1.0 史料與考古的適用範圍](disaster-10.md)保留年代與地點的限制。歷史震害和現代研究只用來選擇機制。震級門檻、地形遮罩、影響期與損失率均為遊戲平衡數值。沒有把史籍的震動描述換算成指定城池的確切死亡人數。

## 從換旬到修復

1. 開局及換旬的唯一入口是 `road_disasters.settle`。結清前旬行軍、消耗及適用的月結，再以 `settled_turn` 鎖定本旬。玩家與觀戰都先套用 [1.4](disaster-14.md) 的震場、陸路、糧損及民居收據。新判定依種子、旬、來源與用途分流 SHA-256，不消耗戰役亂數。
2. `seismic_cascades.collect` 合併同城的震源和已到期的風險。先處理上旬計時，再建立新警示。山崩後 3 旬可遇雨轉為泥石流。堵江阻航 2 旬，下一旬上游回水，再下一旬或潰決或消退。火場下旬可延燒。供水受損最多 3 旬，疫病須有至少 100 人待安置且民居未修，另須有路港受阻、存糧少於待安置人數或待安置者達 500 人。救濟、修復與防災都可改變結果。海嘯封港 2 旬。新的災情可重新造成損失。
3. `seismic_damage.advance` 只對有震況或警示的城池作業。同旬先彙總所有原因，再以最高強度計算新增實損。月初水災已扣的金、糧、田產與設施不再承受同一筆淹水損失，旱災亦保護已扣的田糧和預備兵。保留原有地震直接損失。後續淹水、泥石流與延燒只補扣超過同旬原震損的庫糧、民居與安置差額。以防災及分級糧倉計算減損。
4. 先移出速報已列的待安置者，再在剩餘居民中分開結算死亡及新增待安置者，按百人向下取整。死亡者不進入安置、遷移和返鄉帳。城內人口上限的尾數保留。原有駐軍及預備兵減員合計一次加入士兵損失帳。只對當時仍在城的所屬武將結算，排除外派、行軍和已進入戰場者。傷勢扣體力，原有正體力至少保留 1 點，沿用治療和月初恢復，保留武將原有生死與繼承規則。
5. 城牆滿耐久 100。每缺 4 點或不足 4 點，守方在下次開戰時的 `garrison_spirit` 減 1 點，最多 25 點。攻方與已開戰快照不變。重建每點花 40 金，一次最多 3 點，同時修民居 1 和城牆 5。每滿 3 旬亦自修 1 點。只修城牆時不會抹去其他設施災損。修復後再走 [1.3 的返鄉與遷徙](disaster-13.md)，沒有把已損失的資源或死亡人口補回。
6. 每個劇本的港口、流向與共用河段建一次索引，切換劇本重建。當旬外派人員與受阻端點只取一次。水路封鎖按實際路線代碼合併，與陸路共用行軍、AI、補給和瀏覽器的禁行名單。未探索航路無地圖標誌，已在途者到站再檢查。路況、發現航路、城市啟用和月份變化會改變可走路徑。每次安置、修復或錢糧變動後重新報價。
7. 讀檔核對人員、城損、收據、封航與計時。舊事件已離開 100 筆事件簿時，以現存收據驗算損失及死亡下限，略過缺失前史的最多 3 旬，不能復原更早的所有決策。普通行動只驗證形狀和上下限。查看、切換語言和讀檔都不提交損害。

## 驗收與重算

基線為 `codex/disaster-1-4` 的 `337341c192bf0b0914a2b89ec359251c53056246`。候選為 `codex/disaster-1-5`，只開啟新版本。固定 190 年逐月已開放城市、種子 1–4,096、每年 36 旬。兩版的每旬震源、震級、烈度、餘震關聯、陸路和期限均須相同。保留首個未配對樣本並停止。損失超現存量、同城同旬重扣、存讀不等、任一原因缺樣或玩家／觀戰未干預對照不符亦停止。這是功能驗收，尚未做全劇本長期經濟准入。

```sh
python3 -B tools/check_disaster_14.py > /tmp/disaster-14.jsonl
python3 -B tools/check_disaster_15.py > /tmp/disaster-15.jsonl
shasum -a 256 game/data/campaigns/190-01.json tools/check_disaster_15.py /tmp/disaster-{14,15}.jsonl
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_aftershocks test_remake_seismic_recovery test_remake_quake_losses test_remake_road_disasters test_remake_public_granary test_remake_facilities test_remake_ten_day_calendar test_remake_march_preview test_remake_events test_remake_view_transport test_remake_seismic_damage test_remake_city_development test_remake_march_supply test_remake_battle_supply test_remake_battle_siege test_remake_allied_travel
( for f in events dialogue facilities browser_scope order_confirm map_actions map_navigation economy_supply_events; do node tests/test_remake_$f.cjs || exit 1; done )
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Disaster 1\.[345]' --reporter=list --output=/tmp/disaster-15-browser
```

前 4,096 行各含種子、1.4 與 1.5 的非空旬，每旬記錄槽位、完整震源和路段。接著 8 行是固定換旬樣本，涵蓋上表及 `11478` 河岸潰淹、`724` 失火。最後 3 行為姑臧實際玩家不修、玩家先修、觀戰的完整回合指令對照。每行含開局與各旬收據、士兵總帳、災民、城牆、禁行路線與亂數抽取次數。

### 本輪結果

- 29 個劇本均有 20 個海運端點及 38 個可判定流向的出流城市。逐一核對可阻斷的海路與河道在地圖上有對應線段。堰塞湖仍須符合山區、崩塌及下游開放條件。
- 4,096 對全部吻合，未配對 0，無提前停止。2,830 次主震、988 次年內餘震、357 個城市受震紀錄、415 筆陸路中斷。8 組固定換旬重現全部 13 種原因。南廣同旬回水兼泥石流只有一張新增收據。安置和死亡分帳，傷兵及預備兵減員與士兵帳相符。
- 姑臧實際玩家及觀戰未干預的城牆耐久依序為 95、95、95、90，首旬重建後為 100、100、100、95。讀檔後的帳本及封航倒數沒有變動。1.4 原驗收輸出與改動前逐位元相同。
- Python 225 項通過，調整歷史收據的復算時機後，另跑震災、事件與換旬 37 項通過。Node 8 組通過。Chromium 單一 worker，桌面 1280 × 800 與觸控模擬 390 × 844 共 8 項通過。初次測試的日語斷言遺漏助詞，已修正並核對復航日期。夷洲原有 99 糧震損曾被測試漏計，現以全額 1,598 核對，另用呂宋檢查未達 Ⅵ 的海嘯。未跑全部瀏覽器案例、線上存檔或多年經濟平衡。

| 資料 | SHA-256 |
| --- | --- |
| 190 年 1 月劇本 | `5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610` |
| `tools/check_disaster_15.py` | `4ceb5aed7e6ec0e62f01224f7a5ee6ec95435bd0ed4339fc27409991a75a8ede` |
| 1.4 JSONL，4,099 行 | `3f4e71f8aae518f975626bd155ae69270638b848c1c725385357207d491bff57` |
| 1.5 JSONL，4,107 行 | `64dd7e96899e2deb103a0fe6a4c172ec3765294a5427d1da18f4fa33977be183` |
