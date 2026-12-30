# 地方漢官自治、史傳女性與地圖邊界對照

在「戰役規則 → 自訂規則」分別開啟「地方漢官自治與流民安置」和「史傳女性人物」。本地網址加上 `#prefectures` 可預選二者及完整經營階段。一般入口預設關閉。舊存檔沿用原來的名冊與結算。新局選項互相獨立，可與歷史道路試行並用。

## 自治範圍和時序

184 年二月只納入有「地方漢官」標記、原屬地方且尚無實際勢力接管的郡。核心 90 郡、全域 89 郡。其他年份開啟後，適用新的流民容量算法。朝廷直轄、已有守軍勢力、獨立部族與無人據點維持原規則。

* 玩家和觀戰均在換月日曆入帳。地方以既有戶口、治理稅率、田地和工業或實際民間產出取得本地收入。各郡保留各自的錢糧。沒有漢廷調撥、徵兵令、獨立外交或主動出征。城防與原有守軍照常消耗。
* 本月入庫及糧市補貨之後、當旬進食之前，以年月戳防止重做。每郡最多一項主動內政。優先缺糧救濟、重建與安置，其次整頓吏治、防災，再輪換農牧、工坊與城建。一般用金 15、築城 30，用糧按 5 基礎單位折算。役夫 50 人，缺木料的土工用雙班。當月另按閒置勞力與實際庫存核算民間採集或加工，每批 60 人。啟用食品和工業規則後才有相應產業與工班。
* 整備、開墾、工業、城鎮、治理、城防、防災、重建、安置的工作比例依次為 40%、35%、30%、25%、40%、30%、40%、50%、70%。基準工作量為 5 點，城鎮及工坊升級以 1 級計。小數累積至後月。紀錄中的作業次數不等於完成升級次數。人口按實際糧儲、治安、疫病及設施受損情形增長。
* 優先保留本城居民兩個月口糧。糧食不足時，按現有雙向陸路向相鄰自治城購糧，每月限一批。糧食、金錢兩端實扣實收。木材短缺時可按市價購買相鄰自治城多餘的木料。易主當下停止地方結算，沿用既有的戰後損失、人口、庫存和開發進度。
* 每旬按現有災害階段處理離鄉與抵達。先算可動用存糧、兩個月口糧、下一季供需和住房損壞，再按治理度、疫病及地方安置效率調整每批容量。田牧與魚產依食物帳合計，扣除留種。戰事、隔離或斷路時重新查驗。到達後重算剩餘接納量。移居、在途、返鄉、傷亡各只記一次。取消試行中的 5 萬、9 萬、15 萬接納門檻。
* 一次遷移共用道路與來襲城市集合。月結共用當月可交易鄰接表、在途預留與勞力索引。遇道路、歸屬、庫存、承諾、人口、施工、疫病及出兵變更，下個階段重建，不跨操作保留查詢結果。

## 史傳女性

[人物與親屬表](../../../source/remake/historical_women.py)逐人列出依據、異名、地點與年份。固定編號 1248 至 1271。十三歲登場，十五歲可入仕。按既有父母和君主所在地規則安置，其餘採用設定地。親屬與史事說明不會強制改寫進行中的婚姻。問號為推估年份，在圖鑑中以星號標明。能力、容貌與部分登場地為遊戲設計。

* 漢末六人依[《後漢書》皇后紀下](https://zh.wikisource.org/wiki/後漢書/卷10下)、[列女傳](https://zh.wikisource.org/wiki/後漢書/卷84)及[《三國志》楊阜傳](https://zh.wikisource.org/wiki/三國志/卷25)。
* 魏晉七人依[《三國志》后妃傳](https://zh.wikisource.org/wiki/三國志/卷05)、[諸夏侯曹傳](https://zh.wikisource.org/wiki/三國志/卷09)、[三少帝紀](https://zh.wikisource.org/wiki/三國志/卷04)、[《晉書》后妃傳](https://zh.wikisource.org/wiki/晉書/卷031)及[列女傳](https://zh.wikisource.org/wiki/晉書/卷096)。王經之母勸止一事另見[《世說新語·賢媛》](https://zh.wikisource.org/wiki/世說新語/賢媛)。
* 蜀漢二人依[二主妃子傳](https://zh.wikisource.org/wiki/三國志/卷34)，孫吳九人依[妃嬪傳](https://zh.wikisource.org/wiki/三國志/卷50)。吳夫人、徐夫人、張皇后、明元郭皇后及何姬各自使用獨立人物鍵。另列的趙夫人未納入本批。

[二十四人圖錄](portraits.html)可核對各人簡介及出處。

[六張繪畫原稿](originals/)直接裁取 274 × 274，完整取景用於名冊、圖鑑、戰場、單挑與詳情。[最終窗口與雜湊](art.json)及[雙向測角](angles.json)按遊戲 WebP 成品記錄。首輪、第二輪、第三輪的 art 和 angles 檔分別標記 initial、second、third，退回原因為超出水平或俯仰範圍、正面仰頭及同批重繪取景比較。最後一張圖集採用前六格。沿用 turn25 測量，模型 SHA-256 為 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`。

## 比較與限制

[凍結條件](plan.json)下，以種子 2026、2027、2028 各跑兩張地圖九旬，分別保存[原版](base.jsonl)與[只開自治](trial.jsonl)逐旬紀錄。欄位依序為金、糧、人口、治理、整備、舊工業值、已開墾面積、防災。實際工坊等級另在產業系統。只計兩組全程均自治的同城樣本。[配對及排除名單](pairs.json)保留所有易主城。六組依次配對 67、76、65、72、66、74 個樣本。全 420 個試行樣本錢糧均變動，409 個治理度有變動。原版同批錢糧及治理度變動均為零。

[開局與回讀](register.jsonl)共 30 個劇本各兩張地圖。逐一與同劇本的基準名冊比對，原編號未變，固定女性分別為 78、79 人。[兩年連續觀戰](two-years.jsonl)只測 184 年全域、種子 2026，並開歷史道路與新增名冊。這些資料僅驗證功能和短期趨勢，尚未完成全劇本長期經濟准入。

[邊界對照](compare.html)以 184 年核心開局同一視角展示原折線、現行平滑位移的一半、四分之三及原有設定。取樣間隔 0.125，內陸及近岸高斯 σ 分別為 15、3.4 個樣本，位移限制參數 0.85、0.19 地圖單位。971 條平滑共邊的現行版本可逐字重建。四檔各兩層的 130 個點選區雜湊相同，見[幾何驗證](geometry.json)。預覽只在瀏覽器攔截測試資產，正式底圖、水系、區劃與柔化參數均保持原樣。

## 驗收紀錄

[檢查清單與結果](results.json)涵蓋 175 項後端測試、120 個前端測試檔、6 項構建測試，以及寬度 320、390、1024、1440 的瀏覽器測試。舊基準的 190 年漢廷測試混入後續治所和道路版本差異，已在原分支重現。現逐項比對漢廷套用前後的目錄雜湊，並檢查 190 年未套用漢廷資料。

184 年全域種子 2026 的蜀郡由二月推進至五月，金 4,350 → 4,659、糧 185,250 → 202,940、人口 143,400 → 143,935、治理 66 → 72。另從同年開局單獨模擬三級洪災，8,489 人離鄉，首批 278 人遷至犍為。中途封路則恢復待安置人數，兩種情況均核對人口守恆。三組種子兩張地圖全部配對，排除期間曾易主的 117 個城池樣本。

## 復算

使用 Python 3.13、Node 24、libwebp 1.6、現有 turn25 模型、Playwright 與 map-558 的 GIS 依賴。從專案根目錄執行，瀏覽器測試連線到另開的本機測試服務。

```sh
export PYTHONPATH=source:tests:tools/economy-balance PYTHONDONTWRITEBYTECODE=1
mkdir -p build/han-autonomy
node tools/han-portraits.cjs
python3 tools/han-angles.py
node tests/test_remake_officer_paintings.cjs
python3 tools/han-register.py
python3 tools/han-review.py check-base
python3 tools/han-review.py trial
python3 tools/han-check.py
python3 -m unittest -q test_remake_han_autonomy test_remake_han_court test_remake_refugees test_remake_seismic_recovery test_remake_households test_remake_food test_remake_city_revenue test_remake_grain_market test_remake_officer_bonds test_remake_historical_succession test_remake_city_development
bash tools/council-25/check.sh http://127.0.0.1:18834/ build/han-autonomy/control
python3 tools/han-curves.py
node tools/han-visual.cjs http://127.0.0.1:18834/
python3 tools/han-preview.py
python3 -m http.server 18836 --bind 127.0.0.1 --directory build/han-autonomy/preview
```
