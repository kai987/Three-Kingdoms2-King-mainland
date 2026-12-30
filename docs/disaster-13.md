# Disaster 1.3　震後安置與重建

在 190 年 1 月選士燮，開啟「實驗規則 → Disaster 1.3」及「分級官倉」，輸入種子 `28106`。九真烈度 Ⅶ，兩條陸路中斷。點選九真，進入「城政 → 賑災重建」。選擇處置方式與執行武將，確認前可查看費用，取消不花費。舊局沿用開局的地震版本，新局預設關閉。

## 九真的選擇

九真原有 25,700 人，震後在城 25,600 人，另有 100 人待安置。倉糧從 39,750 減到 38,868，設施災損增加 3 點，官倉可用容量由 80,000 降到 75,200。下列結果為四次獨立開局的實測。每次下載或重讀都沿用原來的結算。

| 震發當旬的處置 | 即時支出 | 下旬這 100 人的去向 | 九真可用倉容 |
| --- | --- | --- | ---: |
| 士燮不下令 | 無 | 道路復通，遷往交趾 | 75,200 |
| 觀戰 | 無手動命令 | 同樣遷往交趾 | 75,200 |
| 只重建 | 120 金、1 張命令書 | 民居已修復，返鄉 | 80,000 |
| 先賑濟再重建 | 100 糧、120 金、2 張命令書 | 當旬已就地安置，留在九真 | 80,000 |

## 玩法規則

- 延續 [1.2 的震源與損失](disaster-12.md)。把原本扣除的人口列為待安置，按原城累計。每座城的累計受災人次等於待安置、已賑濟、已返鄉及歷次遷出之和。城內人口另記，遷入其他城市的居民會加入當地人口。後續正常人口增減仍照常發生。
- 烈度 Ⅶ 起，本次實際新增的設施災損也記為民居震損，共用同一筆損失。開啟分級官倉時，每點震損暫減可用容量 2%，最多減 30%。先算城池、設施、本拠與擴建的總容量，再套用減幅。震後超額的餘糧仍可使用，降回容量以下才可繼續入庫。施工只恢復容量，震時損失的糧不會退還。
- 就地安置每人用 1 糧，按百人計，每次最多 500 人，只能用未預留的實糧，並受在城人口上限約束。每次重建最多 3 點，每點 40 金。兩種命令各需一名可行動的武將及一張命令書。一般「防災與修復」也會優先修復震損，設施生產隨剩餘災損回升。
- 當旬不自動遷徙。從該城最近一次新增震損或流民的旬次起，每滿 3 旬自行修復 1 點。下旬起若民居已修復，待安置人口優先返鄉。若仍須安置，會嘗試經已知、通行且方向允許的直連陸路前往同勢力鄰城。中立城等待原地復原。已經遷出的居民留在遷入城。
- 接收城必須沒有震損和待安置人口。名額取設施等級對應的農業人口上限餘額、可用糧和 500 人三者最小值，向下整百。餘糧只做接收條件，後續照常耗糧。原城按代碼順序處理，每旬最多送出 500 人到一座鄰城，優先選剩餘名額最多者，同額按城市代碼排序。接收城合計每旬最多接收 500 人。無合適鄰城則繼續等待。
- 重複受震會讀取當時庫存和在城人口，保留待安置者及已完成的安置記錄。地震仍由種子、年份與各地震帶獨立產生，強震不會改變後續震率。本版未模擬主震引發的餘震序列、城牆耐久或跨勢力遠距離遷徙。損失、費用、人口批次和恢復時間皆為本作試算。

## 結算與存讀

`disaster_rules_version=4` 使用玩家與觀戰共用的 `road_disasters.settle`。開局或換旬時，先更新復通及中斷路段，再依順序處理各震源的城損與安置登記，最後執行一次 `seismic_recovery.advance`，無震旬也會執行。通過整筆戰役校驗後提交 `settled_turn`。畫面、讀檔、同旬再次查詢不會結算。震時收據保留當時的城名代碼、震損點數和待安置人數，與後續進度分開。讀檔核對每城收支及保留的事件，事件記錄完整時另比對歷次總數。

只在有遷出需求時掃描一次當旬已知道路，每個候選接收城只估一次名額，分配時立即扣除。遷入統計每次建立畫面時彙總一次。換旬、道路或歸屬變化、人口變動、修繕、庫存或調糧承諾變更後，行動與新畫面重新報價，不跨操作保存臨時結果。

## 驗收與復算

開發分支 `codex/disaster-1-3` 以 `codex/disaster-1-2` 的 `c349cf47aea6beaa0288ff711f4eaf2855dddfd8` 為基線。只改震損後的處理與呈現。對照組為規則 3，候選組為規則 4。以 1.2 已歸檔的雜湊核對原測試，並比較 190 年 1 至 12 月逐月開放城池、種子 1–4,096 的震場。每對種子的震源、旬次、震級、城池烈度、斷路及中斷期限須完全相同。受震前每城一律重設為人口十萬、庫存十萬、防災 40、災損 0、糧倉 0 級。待安置人數必須等於 1.2 的人口流失數。民居震損不得重複扣除。任一對不符、少一組、收支不平或重讀結果不同即停止，保留已輸出的行。

實測 4,096 對全部吻合，未配對 0，無提前停止。2,038 個無震年、2,830 次震源事件、303 城次受震、336 段次斷路。固定暴露下有 60 城次出現民居震損和待安置人口，合計 40,800 人次。這是各城獨立重設的測試量，不能當作一局遊戲的人口變化。

`disaster-13.jsonl` 的前 4,096 行為種子、兩版震場、每震源的 1.2 損失和 1.3 安置收據。末 4 行另用九真實際開局，依序為等待、觀戰、只重建、先賑濟再重建。各行保存種子、處置方式、兩版初始快照、每次下令後及下旬的快照，包含亂數計數、人口、糧金、倉容與安置進度。每個快照先精簡存檔再比對完整重讀結果，換旬經正式玩家或觀戰指令。四條路徑皆符合上表，兩次復算的 4,100 行逐位元組相同。原 1.2 對照輸出與既有 SHA-256 一致。

```sh
python3 -B tools/check_disaster_12.py > /tmp/disaster-12.jsonl
python3 -B tools/check_disaster_13.py > /tmp/disaster-13.jsonl
python3 -B tools/check_disaster_13.py > /tmp/repeat-13.jsonl
cmp /tmp/disaster-13.jsonl /tmp/repeat-13.jsonl
shasum -a 256 /tmp/disaster-{12,13}.jsonl
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_seismic_recovery test_remake_quake_losses test_remake_road_disasters test_remake_public_granary test_remake_facilities test_remake_ten_day_calendar test_remake_command_books test_remake_command_books_services test_remake_city_development
( for f in events facilities dialogue order_confirm command_books browser_scope map_actions delegation_ui capacity_ui civil_staff officer_controls resupply_ui treasury treasure_transport_ui; do node tests/test_remake_$f.cjs || exit 1; done )
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Disaster 1.3|Disaster 1.2|graded city granary' --reporter=list
```

| 檔案 | SHA-256 |
| --- | --- |
| disaster-12.jsonl | `557edbcd9d75f75648ff5e3014c048c2208172e9ac00f09efaa23a984c6fd684` |
| disaster-13.jsonl | `a48a43250cb2e93bae0118430938e12ca0f577c8077351deb5c94101a8f72289` |
| game/data/campaigns/190-01.json | `5b79c8dcca15cb542b823eeae2a4b4c2699068b6d41a5c261477ee0389bb5610` |
| tools/check_disaster_11.py | `05e4d65dd5fb4bdc7d2c4228277be5dc1adaff6f0cd2ba121c4061599dd07007` |
| tools/check_disaster_12.py | `b1af2e5e930336822bd18696eaf8969d3e80e514ad773c30076c143b95208de4` |
| tools/check_disaster_13.py | `10ca4f629b096841b8f0caccda8af3741b20200074af0569822e2265d15439d7` |
| source/remake/seismic_belts.py | `dee58ee5ae7021dd77bf4550f7d6098da890c0b49073a2d69ce67bbb1ad2c3fd` |
| source/remake/road_disasters.py | `953a881bbf7c096c35e5ccff3f6cefc87ff70dd249b2686fdfc641ee0d296307` |
| source/remake/quake_losses.py | `cce4bcab09042030820776bfeccc9bf4a93197c2710d385cf4667510059980bc` |
| source/remake/seismic_recovery.py | `0d01882554712325d17c002ec6bfc86957c9e54c5175691e3e9da05f2039e18b` |

本機 Python 141 項通過，含 14 項震後安置專項。涵蓋同旬與跨旬重複受震、既有災損、超額存糧保護、預留糧不足、部分賑濟、共用接收名額、無路等待九旬後返鄉、同旬多次行動、重複提交與存檔遭改寫。Node 14 組通過，含中日文震報、遷出目的地、命令書、報價與瀏覽器案例註冊。Chromium 單一 worker，桌面與觸控模擬各 3 項通過，實測分級官倉、1.2 震報及 1.3 取消、安置、重建、存讀與日文切換。尚未驗證完整瀏覽器套件、長期經濟平衡或線上存檔。
