# 遊戲驗證與回放

地圖修改請遵循[地圖開發與驗收規則](map-development.md)，包含河海連通、全圖港標尺寸、岸線位置及跨季實裝檢查。

外交交易地圖、單項出價、聯姻折價與全勢力調集見[綜合交涉驗收](verification/exchange/README.md)，含桌面與觸控操作、成交、拒絕和回滾測例。

驗證分為規則／資料檢查、介面夾具、真實WASM回放、真實瀏覽器操作與長期戰役回放。各層檢查不同邊界：Node腳本通過不等於網頁已能操作，CI通過也不等於線上快取已更新或郵件已送達。下列命令均在專案根目錄執行，使用測試戰役，不連入玩家的本機服務、雲端帳號或存檔槽位。

## 回合結算與計算複用規則

戰役中的借餉、押運、敗退安置、AI 婚姻與人際命令及兵變，見[民政試行驗收](verification/civic/README.md)和[結算入口及復算方法](verification/civic/method.md)。新局預設關閉，沿用原有測試門檻。

### 一次結算由一個入口負責

| 工作 | 負責的入口與頻率 |
| --- | --- |
| 戰略 AI | 玩家在結束行動後執行 AI，觀戰的 `_observe_turn` 呼叫相同的 `_ai`。每個已完成的戰略旬只推進一次，各勢力仍可在旬內使用多本命令書。 |
| 到達、交戰與戰果 | 已到期的隊伍交給到達階段處理。每場戰鬥各自結算一次，同一旬可以有多場戰鬥。 |
| 戰場援軍 | 雙方結束行動後，戰場日界一次提交到期援軍。戰果結算一次移出未入場的隊伍，返程由每個戰略旬推進，入城才退回預留的餘糧。 |
| 旬末、月末 | `_complete_turn` 推進十天。普通旬由此呼叫駐軍扣糧，跨月旬由 `_monthly_calendar` 呼叫。三個旬共扣糧三次，月收入結算一次。 |
| 水利施工、歲修、開墾 | 軍議換旬結算先以一份職業分配索引計算各城工役，依新建、修護、開墾順序分配。同旬以 `strategy_council.settled` 防重。預付修復只扣一次，實際完工後重設週期。 |
| 情報、預覽、存檔 | 讀取已提交的狀態。重複讀取不得推進日期、扣除資源、派發事件或消耗亂數。 |

新增會改變戰役狀態的規則，要先指定其觸發階段、對象及再次提交時的行為。沿用命令的版本核對與適用的完成紀錄，例如已處理的 AI 旬和已結算的戰鬥 ID。命令失敗時，候選狀態與其中間結果一起捨棄。只有必須跨存讀識別的已完成操作才需要持久紀錄。

### 同一批輸入只做一次共同工作

- 全城查太守或可用武將時，每次查詢先取得出征、參戰名單，再逐城使用。批量列出同一對武將可用的計略時，先判斷雙方狀態與已習得的計略範圍，再逐項判斷距離、地形和效果。
- 批量尋路共用當次搜尋的路網及通行條件。若規則明定原城優先，確定原城可達且有容量後即可停止。原城不可用時仍須按原有排序比較退路。
- 賞賜報價中，相鄰金額若得到相同的忠誠增量，直接求出該段的最大金額再進到下一段，保留原公式的整數取整與端點。
- 預設把中間結果留在單次查詢或決策內。同旬的出征、轉屬、外交變更、庫存與容量變動，以及戰場上的移動或受擾，都可能改變下一次查詢結果。只用旬數作為快取鍵會漏掉這些變動。跨查詢共用時，須列明實際依賴及失效時機，並測試其中一項改變後會讀到新值。新戰役和讀檔時重新建立依賴戰役狀態的索引，暫存索引不寫進存檔。
- 領有都市或現役兵力居首（含並列）、儲糧足二十旬的 AI 勢力，自困難第 80 旬、普通第 90 旬、簡單第 100 旬起可發動優勢攻勢。換旬結算確認相鄰、未結盟且關係在普通或以下的目標，各目標須提前三旬收到預警。共同守方的友好度至少提高至 100，結成可跨存讀的防禦同盟。備戰期優先調兵運糧，開戰後按守軍強弱選擇能合法反擊的城池。攻勢及在途進攻結束後解除共同防禦，原有條約仍按各自期限有效。一般出征與史實事件沿用各自時機。已出發的軍隊及運糧隊以原有紀錄復原。出征後重新檢查出發城的可用兵糧，離間後重新檢查受影響的守軍及前線。到貨預估扣除等待卸貨期間的本城口糧，實際出征仍以城中到帳的糧為準。

同一 AI 階段內，冬季援軍可共用同一路網、月份及天候時點的有向路段報價。城池歸屬或同盟改變時，每批仍須重新檢查通行權。過濾後的路網須使用自己的鄰接表。

[水利結算回歸](verification/irrigation/README.md)涵蓋軍議、天氣、災民及糧食計算。靜態分區僅快取原測繪值。活躍工地、待墾及到期養護不共用農業預測，其他城市把單產與可墾上限加成納入生產條件。工程完工、歲修、失修、重新開墾或析置後，下一次查詢須讀取新值。重播降雨、跨月農損及在途運力時，按受災或發車旬查歷次修護紀錄。

### 驗證計算量與結果

[全劇本經濟與效能驗收](verification/perf31/README.md)收錄同種子的五年觀戰、三十年固定城域、換旬視圖與存檔比對，以及桌面和觸控拖圖檢查。使用 `bash tools/perf31/check.sh` 單獨驗證計算次數、資料更新和失敗時不扣費。

對新增或修改的熱點，以可重現的次數設上界，例如「每批至多掃描一次出征名單」。同時驗證輸出、同旬狀態改變及重送命令的結果。效能改動用相同存檔、亂數種子、命令序列與後端回放，比對每旬的視圖、存檔及亂數狀態，再量測多次完整回合。計時應包括新增的複製或序列化成本。

以下命令執行換旬結算、名單掃描、賞賜報價、計略與運輸隊退路的檢查。這些模組已納入既有 CI 戰役測試。

```sh
PYTHONPATH=tests python3 -B -m unittest \
  test_remake_ten_day_calendar test_remake_treasures test_remake_battle_grid test_remake_logistics
```

### 工程竣工、水旱與運力

- 玩家、AI 與觀戰的工程由軍議換旬結算。先分配人力，完成最後一個人旬才寫入完工旬和實際收益。工程簿和事件回顧只讀。每次開工須重查歸屬、命令書、財糧、材料及同城在建案。武昌舊材另核沿路通行、封鎖、冰情與城權。
- 耕地單產增益進入城池產量快取鍵。在建期間，人口、職業與餘工都能變化，停用該城產量複用。每次區域天候結算只彙整一次全域工程，讀檔回放以當時旬序判斷。舊版完工案缺少啟用旬時保留既往天氣，在首次換旬後套用。按種子、旬、城、災種判定，保留原戰役亂數流。
- 運輸按每段查竣工旬，接駁與河段共用該段結果。不同運單只按各自出發旬驗算，平行陸路、天然河道和人工渠道分開。新建案、完工或易主後重新報價，不複用舊權限。
- 執行 [工程複算與瀏覽器檢查](verification/works2/README.md)，同時檢查同旬重入、存讀前後、舊約遷移與陸水運力。

## 規則、資料與輕量介面檢查

使用Python 3.10以上與Node.js；CI使用Python 3.13與Node.js 24。Rust原生與WASM差分另使用固定Rust 1.93.0及`wasm32-unknown-unknown`目標。

```sh
# 戰役來源與生成資料一致
python3 -B game/build_campaigns.py --check
python3 -B tools/scenario-history/audit.py --check
python3 -B tools/scenario-history/ruler_audit.py --check

# Python規則、名冊、事件、兵員守恆、存讀與API邊界
python3 -B -m unittest discover -s tests -p 'test_remake_*.py' -v

# JavaScript語法與受控介面／Worker／儲存夾具
for file in game/*.js; do node --check "$file"; done
for file in tests/test_remake_*.cjs; do node "$file"; done

# 固定Rust工具鏈、原生核心與WASM結果對照
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
node tests/march_wasm_parity.cjs
```

介面夾具可驗證人選排序、輸入上限、滿10人停選、路線合併、自動恢復、語言切換與延遲回應失效等程式行為，但不宣稱涵蓋真實瀏覽器的排版、焦點、觸控或資源載入。

君主歸屬核查以固定的`game/config/references/ruler-affiliation-review.json`為依據，逐一核對29個開局的67名君主人選、君主ID／旗標／本據所有者、全員配置集計與開放城池的資金、兵糧、兵員。`ruler_audit.py --check`同時檢查逐人報告未過期，已加入CI；`--write`只生成報告，不重寫固定決定表。負例測試確認誤改君主、城主、計數、兵員與年代資料會失敗。公孫康沒年、曹操與臧霸軍營的區域代理及假想例外均保留限定說明，不把結構一致當作所有駐地均有史料證明。

### 辦公室回放的存檔與視圖分層

[辦公室回放](../tests/test_remake_delegation_replay.py)以遊戲公開命令推進184、217、263年三個六旬案例。184年另以種子2027回放九旬的舊經濟戰役，手動補兵目標為800。劉備與原軍備官出征范陽，留守人員會自動接任並繼續編兵。另有[勸誘接任測試](../tests/test_remake_faction_domestic.py)核對轉屬後的兩方人事。每條命令後仍完整校驗兵員與資源、匯出JSON、實際載入新引擎並繼續；恢復次數須等於命令數加初始檢查，雙後端仍比較完整存檔及亂數。測試專用`HeadlessCampaign`只省略無人使用的命令／載入回傳視圖，不改生產規則或存讀服務。換旬、階段切換、每次兵士戰首次選陣／下令／交戰及退出邊界另外直接執行完整`Campaign.view`，核對1052人目錄、軍種metadata、命令書與完整遊戲狀態，並確認視圖不改存檔或亂數。這是減少重複介面計算，沒有減少微戰步驟或JSON恢復；真實介面回應仍由視圖、WASM及瀏覽器測試負責。

## 真實WASM與CPU回放

```sh
npm ci --prefix tools/web-runtime --ignore-scripts
python3 -B game/build_web.py --output build/web
node tests/browser_engine_smoke.mjs build/web
```

這項檢查在Node中實際載入發布包的Pyodide與Python戰役核心，並與CPU參照重放相同命令；比對狀態、存檔與亂數。它也檢查完整／精簡視圖的還原結果。這是發布包的執行驗證，不是DOM頁面或完整多年戰役的測試。素材及執行環境必須先按[發布流程](web-deployment.md)建置。

## 觀戰單旬計時

在本機啟動已建置的靜態網頁，使用真實觀戰存檔逐旬測量。下列指令在專案根目錄執行，存檔參數可重複指定。

```sh
node tools/browser-tests/profile-observer.mjs http://127.0.0.1:18917/Three-Kingdoms2-King-mainland/ 21 "/path/to/observer-save.json"
```

每份存檔輸出一行 JSON，含輸入 SHA-256、瀏覽器版本、逐旬毫秒數、中位數與 P95。測量從送出正式觀戰命令至畫面更新與當旬自動保存完成。計時僅在測試瀏覽器內啟用，另外從原檔逐旬重放，逐一核對存檔校驗值。兩次執行皆使用獨立瀏覽器環境。

`commandRequest` 包含 Worker 往返、戰略 AI、候選狀態複製、校驗和視圖產生。`routes` 是批量選路與單路徑查詢耗時，可能包含在 AI 內。`map` 包含在 `render` 內。這些計時有重疊，請分別比較。跨年自動存檔的分位數只計入實際執行次數。效能改動應使用相同存檔、機器及瀏覽器配對複驗。

加上 `--decisions` 可量測外交、出征、增援、糧食預算、運輸、內政、人事與結算。子決策時間自外層扣除，同一旬內重複執行的決策計入同一項。輸出另含未掛計時器的每旬總耗時、存檔及完整視圖校驗值。

```sh
node tools/browser-tests/profile-observer.mjs --decisions http://127.0.0.1:18917/Three-Kingdoms2-King-mainland/ 21 "/path/to/observer-save.json" > decisions.jsonl
```

比較版本時，兩版應載入 SHA-256 相同的輸入，逐旬核對 `save_checksums`、`view_checksums`，再比較 `control_ms` 與各項決策耗時。[官渡與黃巾觀戰實測](observer-strategic-ai-performance.md)

## 真實瀏覽器操作

[瀏覽器驗收](../tests/browser_ui.spec.mjs)使用固定Playwright `1.64.1`與其對應的Chromium，在實際頁面載入同一份`build/web/`、Worker、Pyodide與戰役核心。桌面為1280×800，觸控模擬為390×844；本機預設循序執行，CI則拆成兩個獨立工作，在相同發布包上並行驗收。觸控Chromium模擬不等同於已驗收實體手機或Safari。

```sh
# 先按前節建置build/web，再安裝鎖定的測試套件及瀏覽器
npm ci --prefix tools/browser-tests --ignore-scripts
node tools/browser-tests/install.mjs
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/playwright.config.mjs
```

[設定檔](../tools/browser-tests/playwright.config.mjs)自動啟動[隔離靜態測試服務](../tests/browser_static_server.mjs)，只監聽`127.0.0.1:18917`，保留正式站的`/Three-Kingdoms2-King-mainland/`子路徑，不提供遊戲API。每項測試使用獨立瀏覽器環境，不接管玩家原有分頁、瀏覽器本地保存或雲端登入。

戰術移動／缺圖回退的單一用例採300秒總預算。提交`fd0cccb`的觸屏CI原trace顯示9次成功的完整視圖讀取共139.19秒，240秒到達時仍在缺圖重載後等待，主體約243秒才完成；原失敗與時限後的附件照實保留。這只增加該用例的有限總預算，保留全部操作、斷言、亂數與30秒action／expect限制，不更改共用讀取helper或全域預算，也不把原失敗改為通過。

[安裝工具](../tools/browser-tests/install.mjs)使用鎖定套件的官方安裝命令。Linux先檢查完整Chromium的共享函式庫，缺少依賴才安裝系統套件；安裝後仍有缺漏會直接失敗，不跳過測試。macOS使用相同的固定瀏覽器安裝，不執行Linux的`ldd`或APT。驗收指定完整Chromium，與依賴檢查使用同一個執行檔。

檢查範圍包括開局圖文事件的確認與關閉、彈窗與即時繁中／日文切換、編兵輸入上限及最大值按鈕、確認後保留彈窗、手動存讀、自動恢復的確認／取消及匯出原始位元組比較、拒絕無效JSON、鍵盤選城、地圖100%–400%邊界、滑鼠與可信觸控拖移，以及版本清單首次失敗後的明確重試。戰役操作透過可見控制項執行，不注入城池、人物或存檔狀態；版面檢查包含窄螢幕無橫向溢出，並收集頁面與console錯誤。

都市規模篩選驗證主／巨／大／全／隱、跨劇本年代更新及繁中／日文切換。報告欄另外在1920×1080、1440×900、1280×800、1280×850、1024×768、1000×768、390×844及844×390切換尺寸，核對頂部不重疊、報告與按鈕唯一、地圖比例及底邊、窄屏回退、無橫向溢出，以及倍率和選城保留。

截圖與報告寫入`build/browser-results/`及`build/browser-report/`；失敗時保留trace與video。CI依執行次數分開保留診斷檔7天，任務重跑不與先前報告衝突，便於檢查實際畫面與失敗步驟。啟動失敗案例的預期404與非預期錯誤分開判定，不把故意中斷一次下載當作一般場景的載入錯誤。

分段補給另有[受控實際操作驗收](../tests/browser_resupply.spec.mjs)，透過[五城測試目錄](../tests/browser_resupply_fixture.py)啟動原本HTTP處理器及頁面，使用真實交易、日曆、AI、每日減員、運輸與存讀服務，沒有向瀏覽器注入狀態。桌面1280×900及觸控390×844各跑兩例：首段備糧→缺糧友城→運輸隊同城會合送糧→押運真實返原城，以及未救援時十日缺糧減員並開始撤退。另核對送糧數字上限、最大值、繁中／日文草稿、原城名冊、非即時交付及console錯誤；受控目錄不代表各歷史戰役都自然出現相同路徑。

```sh
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/resupply.config.mjs
```

[補給驗收設定](../tools/browser-tests/resupply.config.mjs)自行啟閉`127.0.0.1:18919`測試服務，不使用玩家的8878服務；截圖與失敗trace保存在`build/resupply-browser-results/`。這項檢查驗證真實CPU服務與UI；前述靜態驗收仍負責發布包的Worker及Pyodide邊界。

## 多劇本、多種子的跨年戰役

[長期回放工具](../tools/campaign-soak/run.py)使用普通`Campaign.command`交易、戰略／戰術AI、內政、運輸、事件、亂數與存讀服務。`HeadlessCampaign.view()`只省略回放未使用的介面目錄與路線回應，不直接修改城池、人物、資源、日期或天候收據。玩家策略固定為防守與內政管理，用於可重現地推進戰局，不代表最優玩家打法。

| 案例 | 劇本與玩家勢力 | 每種子的長度 | 自然年月路徑的檢查點 |
| --- | --- | --- | --- |
| `early` | 184年2月・黃巾及漢廷，兩場獨立新戰役 | 黃巾最多72旬；漢廷必須完整72旬、2年 | 黃巾的真實玩家繼承，以及漢廷的持續跨年驗證 |
| `middle` | 217年7月・魏 | 144旬，4年 | 曹操退出與玩家繼承、221年武昌建置 |
| `late` | 263年5月・吳 | 72旬，2年 | 孫休退出與玩家繼承 |

預設每個案例使用種子`3`與`2026`，逐一執行Python與Rust行軍後端。共6組案例／種子，每個後端實際建立8場獨立戰役。漢廷、中期與後期的持續驗證合計必須完整576旬，另加兩場黃巾繼承回放的實際旬數，最多每個後端720旬、雙後端1,440旬。這裡的「年」按本作每月3旬、每年36旬計算；不同新戰役的時間不拼接為一場持續戰役。

CI只將中期兩個種子的Python／Rust分開到不同執行器，各自完整執行144旬；早期兩場獨立戰役與晚期仍沿用原雙後端執行。單一片段不代表parity通過。同一commit、run及attempt的8份執行結果，必須經[匯合工具](../tools/campaign-soak/ci.py)逐字段精確比較，才由必要的`campaign-soak`工作通過發布門檻。缺片、重複、取消、錯誤來源或任何狀態／存檔／亂數／命令軌跡差異均拒絕；不縮短旬數、不換種子，也不提高20分鐘執行時限。

`early`每個種子固定執行`huangjin_succession`與`han_continuity`兩段，各自從相同184年劇本透過`new`建立。黃巾可因正常勝敗自然結束，但必須通過全部守恆與存檔校驗、雙後端完整軌跡一致，並實際發生玩家繼承；早亡仍記為`early_finish`，例如35旬不會被寫成72旬。漢廷必須獨立完成全部72旬並跨年，不能用黃巾已完成的旬數補足。漢廷首旬透過調動命令從河南及陳留集結後備軍至京兆及泰山。第三旬若梁地尚能通行，將在梁地整隊的部分武將調往泰山。漢廷回放在失去至少三分之一的開局據點後，每旬在內政完成後，嘗試向符合條件的最強敵對鄰國提出一次停戰。依照正式外交規則支付賠款，保留至少一本命令書及付款城的 500 金。採用經濟 V2 的漢廷戰役按募兵、人事、運輸的順序執行，並停用自動訓練，優先補足前線守軍。舊經濟規則沿用人事、運輸、募兵的順序。兩段都完成後才判定案例覆蓋，任一段的校驗、存讀或雙後端比較失敗都會阻斷；過程不更換玩家、不續接已結束戰役、不注入人員或資源。

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
python3 -B tools/campaign-soak/run.py \
  --case early middle late --seeds 3 2026 \
  --output build/soak/report.json --progress
```

每旬檢查城池資源非負、99人容量、兵員守恆、名冊與年代校驗、AI旬期沒有重複或跳過。每月及繼承後執行JSON存檔往返，並在雙後端間比較完整存檔狀態、亂數狀態／抽取次數與命令軌跡。工具記錄經濟總量、前線缺員、運輸等待、勢力與城池歸屬等觀察資料；觀察告警用於發現需繼續調查的戰局，不把告警閾值或一組成功回放當作已證明平衡。

報告使用`tk2-campaign-soak-v2`格式，寫入Git忽略的`build/soak/`。早期案例在`legs`分別保存兩場完整結果與觀察，`coverage`明列漢廷完成旬數和黃巾實際旬數、繼承次數，避免把獨立戰役混為一場。遇到校驗、存讀、雙後端或階段推進失敗時，以非零狀態結束並在`failures`記錄案例和種子。自訂`--turns`會改變預設長度，並將早期案例標為`smoke_only`；例如以下只有局部冒煙檢查，沒有跨年與雙後端驗證能力：

```sh
python3 -B tools/campaign-soak/run.py \
  --case early --seeds 3 --turns 3 --backends rust \
  --output build/soak/smoke.json
```

## 按影響範圍執行的CI

[範圍規劃器](../tools/ci/plan.py)在每次main推送或PR產生`tk2-test-plan-v1`計畫，摘要列明基準commit、修改檔案、選中的瀏覽器／Python組、劇本ID、必要工作及發布決定。未知路徑、缺少可信基準、改動範圍無法辨識或CI選擇器自身變更，都回退完整驗證。

| 改動 | 選擇的驗證 |
| --- | --- |
| 白名單內README、純說明Markdown | 空白、UTF-8與倉庫內聯相對連結；不建置或部署遊戲 |
| 獨立封面、圖標、音頻 | 全局輕量校驗、相關Node夾具、封面／音頻／開始入口／失敗重試／認證回跳／存讀恢復／初始引導的10個視口用例 |
| `art/soldier-combat-actions-v1/`的直接層提示詞TXT、參考／原畫PNG | `boot,battle,cloud`相關檢查、來源與成品雜湊／重建校驗；只改這些來源或搭配說明文檔時不發布遊戲 |
| 兵士動畫的12個固定公開檔案、`tools/soldier-combat-actions/build.cjs` | 同一戰鬥範圍，保留圖集／路徑／調色盤／尺寸、渲染、構建和相關桌面／觸屏驗收；main通過後正常發布 |
| 單挑外觀設定、已登記的第一／二版原畫與提示詞、打包工具及對應回歸 | `boot,battle,people,cloud`與全局輕量檢查，保留PNG／雜湊／完整邊界／原圖保護／雙語與實際裝備綁定；只改原畫或提示詞不發布 |
| `tools/campaign-balance/run.py`及其固定的短測試 | 全局契約與小型控制fixture測試、啟動相關檢查；不執行長時間平衡觀測或全戰役矩陣，專用工具變更不發布遊戲 |
| 中途保存的`run.py`、`replay_saved.py`、`parallel_saved.py`及固定短測試 | 全局、原生參照、217年存檔互換性及短helper檢查；僅改登記工具／說明時不發布、不自動執行完整戰役；未知工具仍回退全量 |
| 白底肖像清單、逐人重繪台帳及專用肖像素材 | 檢查人物與來源綁定、PNG／RGBA雜湊、色盤、尺寸與白邊，執行肖像專項Python及既有JS測試，並在桌面／觸控Chromium核對全29個真實開局和人物名鑑。僅更改台帳、研究稿或說明時不發布。 |
| 全局`app.js`、共用樣式或語言入口 | 全局輕量校驗、完整瀏覽器組；不因純UI改動執行規則矩陣及跨年AI |
| 單個`scenarios/*.json`的獨立開局資料 | 全29劇本身份／引用校驗、指定ID的生成位元組與真實開局、3旬正常命令、完整存檔／RNG雙後端對照、相關歷史及瀏覽器用例 |
| 共享武將／城池／道路／規則、遊戲構建器、CI基礎設施 | 完整驗證；劇本內覆寫公共規則也不視為局部開局變更 |

所有非純文檔改動都保留來源資料一致性、全部29劇本的基本身份／引用／容量／資源檢查、JS語法與現有Node夾具、固定SDK及素材校驗。單個劇本也可能更新全局來源指紋；這類生成物或存檔標識變化仍要檢查，不會以刪除SHA或RNG斷言來縮短測試。

兵士動畫來源只認直接位於`prompts/*.txt`、`references/*.png`、`studies/*.png`的安全檔名；公開資料只認現有10張PNG、`index.json`及`provenance.json`。未知副檔名、子目錄、相似版本目錄或與共享規則混改仍回退全量；更名同時核對舊、新路徑。已使用的提示詞、參考圖與原畫雜湊都記在來源證明內，修改後須用`node tools/soldier-combat-actions/build.cjs --write`同步成品與來源指紋，再以`--check`驗證。這個範圍使用Python的`global`組，保留全目錄輕量整合檢查，省去規則／跨年回放矩陣及無關的全劇本瀏覽器開局循環。分類器或CI策略自身修改仍完整驗證。

Python與瀏覽器分別使用[`test-groups.json`](../tools/ci/test-groups.json)和[`cases.json`](../tools/browser-tests/cases.json)登記依賴。Python模組新增而未登記、瀏覽器用例未登記、計畫含未知組／未知ID，或篩選後沒有任何用例，都會失敗。`python_groups`與瀏覽器`groups`分開，避免全局UI測試意外拉入全部後端規則。完整模式執行登記簿內全部用例各兩個視口；歷史專題按明列ID選入，其必要跨劇本比較保留，一般深度開局循環只使用指定ID。

行軍測試另拆成純向量／ABI矩陣與[真實存檔相容性](../tests/test_remake_march_save_compat.py)。局部劇本仍檢查8條原始存檔／RNG基線與雙向後端讀檔；大向量矩陣留在完整模式。只省略未被這些基線使用的昂貴UI視圖，生產規則、原金標、完整狀態與存檔摘要不變；實際視圖由WASM回放和瀏覽器檢查。

main推送以[上次實際成功部署](../tools/ci/published_base.py)的commit為基準，確認`github-pages`有效success狀態、同倉庫main、Pages工作流、成功的deploy工作及精確發布步驟；不使用`HEAD^`或僅看工作流綠燈。新推送因此包含尚未發布的累積改動，即使前一輪CI被取消也不會漏測。PR使用與目標分支的merge-base；新增／刪除／改ID讀取前後索引，不能只由檔名猜測。

`tools/ci/run_scoped_tests.py --plan PATH --list-only`只輸出選中的模組／劇本，不載入戰役或執行測試。去掉`--list-only`執行對應檢查，`--report PATH`保存結果。

局部CI依[`campaign-durations.json`](../tools/ci/campaign-durations.json)的模組實測時間分成兩片並行執行，另有一組執行全目錄檢查、重建受影響劇本及雙後端回放。最終閘門核對三份報告與計畫和提交一致，並確認每個選中的模組只執行一次。本機加上`--backend python --lane modules-1`、`--lane modules-2`或`--lane catalogs`即可查看或執行對應的一組。

以下建立本機完整計畫，不要求查詢遠端部署。

```sh
mkdir -p build/ci
python3 -B tools/ci/plan.py --head HEAD --force-full > build/ci/full-plan.json
python3 -B tools/ci/run_scoped_tests.py --plan build/ci/full-plan.json --list-only
TK2_TEST_PLAN=build/ci/full-plan.json node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/playwright.config.mjs --list
```

完整模式使用Python／Rust各6分片、6組跨年種子、Rust格式／lint／原生／WASM差分，以及全部現有素材與瀏覽器驗收。全量桌面／觸控各拆5分片，局部各3分片。啟動前驗證各裝置的用例並集無缺漏、無重複。瀏覽器依[全量計時](../tools/browser-tests/full-case-durations.json)或[局部計時](../tools/browser-tests/case-durations.json)中經審查的各用例實測時間，全量先把 facilities、command-books 與 order-confirmation-allocation 集中到每裝置同一個單程序分片，其他四片各用兩個程序，分開 AI 佈陣、攻城、三顧茅廬。其餘用例依預估耗時由長至短，按加入後的分片總耗時除以程序數選片。局部與本機各用一個程序。缺少歷史的新用例使用明列的120秒預估，仍保留在覆蓋中；極小範圍的空分片會明列零用例，不虛構執行。可在GitHub Actions的`Web campaign checks`手動選`force_full`；每天日本時間03:00另跑一次完整回歸，定期／手動驗證不取消main推送的發布CI，也不自動發布網站。

[`verify-shards.mjs`](../tools/browser-tests/verify-shards.mjs)以真正的固定版Playwright執行`--list`。本機省略分片編號時核對全裝置分片。CI 各工作先核對分配清單的聯集，再只探索自身分片，最終閘門另核對全部實際執行紀錄。CI使用[`run-shard.mjs`](../tools/browser-tests/run-shard.mjs)執行相同分片，不能再同時套用Playwright的`--shard`二次篩選。每片的`tk2-browser-case-timings-v1`報告記錄用例ID、裝置、每次重試狀態與時間，不包含遊戲存檔或私人輸入。最終閘門在所有必要工作成功後，檢查全量十份或局部六份報告都屬於目前commit、每個所選用例每裝置恰好一次，產生可讀摘要與`suggested-case-durations.json`。更新候選只保存在產物，不會自動改選擇器或時間基準；維護者審查後才更新倉庫基準。上述時間是用例累計，不等同安裝、下載與上傳在內的runner總時間。

[CI 1.2](verification/ci-12/plan.md) 在分片啟動前以既有驗證器核對路線與通道來源。網頁候選 ZIP 以儲存模式傳送，保留完整檔案、封存摘要與逐檔驗證。戰役模組按後端實測耗時中位數分配。校準工具預設每裝置五片，舊資料可指定 `--browser-shards 3` 或 `4`。跨版本套用 `fit --latest-inventory` 時按時間從舊至新提供完整紀錄，只納入最新清單中的模組，未出現的樣本不計作零。

全量瀏覽器工作在各自的暫存目錄預編譯 `source/remake`，以來源內容雜湊核對位元碼。每次產生測試存檔或驗證下載時仍啟動新行程。等待載入及命令完成時，在頁面內檢查按鈕和忙碌狀態，保留原有時限、確認對話及介面斷言。

全量戰役依當次 Python 和 Rust 分片決定檢出範圍。包含網頁建置、HTTP 伺服器、頭像清單或縮圖測試的分片保留完整檢出，其他片只省略大型圖資及驗收圖檔。網頁建置與補給介面各自保留完整 game 目錄，素材驗收仍檢出全庫。見[CI 1.1 量測計畫](verification/ci-11/plan.md)。

全量戰役矩陣最多同時啟動6片，跨年回放最多2片，為10個瀏覽器分片預留容量。補給介面測試在 WASM 核對工作結束後啟動，減少排隊。是否必須執行仍由範圍計畫決定，WASM 核對失敗或略過時亦然。見[先前排隊量測](verification/turn-speed-226/queue/plan.md)。CI 1.4 保持分片成員不變。全量戰役每片用 `--workers 2`，按該後端的模組預估耗時由長到短排隊，空閒行程領取下一份完整模組。初始化、所有測試及清理都在同一行程執行，報告記下實際分工。任一行程錯誤、計時紀錄遺漏或交疊皆會失敗。未指定時本機仍循序執行。回放比較耗時時每片取最慢行程，避免把兩個行程同時執行的部分加兩次。見[校準輸入和比較方式](verification/ci-full-226/)。

## CI發布門檻

命令書確認新增獨立桌面／觸控用例，逐步檢查城池、操作與實際本數，確認前保存完整狀態作對照；取消、Escape及語言切換均不扣書或物資。再以真實按鈕驗證徵兵接續配兵、最後1本後的多將配分及格式2存檔恢復。其餘既有流程會透過真正的確認按鈕同意新增提示，不直接呼叫遊戲交易或注入狀態。

戰場移動驗收觀察穩定舞台中的實際旗標中間像素，從名單焦點測試四方向及Enter，再比較移動前後機動力、亂數與完整存檔。普通交鋒須看到即時回擊，確認雙方兵力下降且只扣發起方2點；演出自然結束或略過後，不能再造成第二次傷害。另保留地圖圖片失敗時的同格點選與讀檔回歸。

[共用流程](../.github/workflows/web-checks.yml)只建置一次`candidate-web-SHA`，先驗真實WASM與CPU回放；桌面與觸屏的各分片在獨立runner下載同一份候選包，各自檢查commit、檔案清單和內容SHA，再執行所需用例。物流／補給有獨立的條件工作。

[最終閘門](../tools/ci/gate.py)依照計畫核對必要工作與覆蓋。首次、非發佈且未沿用其他驗收結果的全量執行，由 WASM 工作在回放前後核驗下載的實際檔案。所有必要工作成功後，閘門以[候選包驗證程式](../tools/ci/verified_web.py)核對回放後的檢查結果、原建置輸出及 GitHub 上指定封存的 ID、名稱、工作流、摘要與有效狀態，通過才保留 `verified-candidate-SHA-attempt-N`。必要工作失敗、取消、意外跳過、資料不符或查詢失敗均不得通過。外部 PR、局部驗證、重跑、沿用及發佈的網站驗收仍由閘門直接下載並核驗。

[Pages流程](../.github/workflows/pages.yml)只接受本倉庫main推送的成功精確commit與同次計畫，純說明文檔的`publish=false`不發布。手動Pages發布明確要求完整驗證；所有發布都前後核對目前main與完整檔案SHA，直接部署通過測試的原產物，不重新建置、不執行下載包內的程式碼。較新推送可取代舊推送驗證，較舊commit不發布。

武都與赤壁研究共用 `offline-evidence` 門檻。在 [研究登記表](../tools/ci/studies.py) 列出協議、封存來源及其固定提交、可變更的驗證程式、資料歸檔與復算入口。CI 只能為單一已登記研究分流，會核對兩份歸檔的 SHA-256、協議原文、證據單測及全部重算檔案。混入其他研究、共用瀏覽器腳本、遊戲規則或未知檔案，仍需全量回歸。修改登記表本身也走全量。

同倉庫分支在 PR 建立或更新前已通過手動全量驗證時，PR 可沿用已完成的首輪結果。分流會核對工作流、驗證步驟、來源樹及完整範圍，且目標分支上的工作流和 CI 程式須相同。PR 仍重新建置候選包，執行 WASM／CPU 差分並產出自己的驗證憑證。資料缺漏、失敗或範圍變動會執行正常檢查。

## 發布後的實際驗收

正式站使用獨立測試頁檢查啟動、劇本／勢力選擇、一次可見操作、存檔讀回與console／網路錯誤，並核對`runtime/build.json`的commit和實際資源。驗收過程保留玩家原本的分頁與戰役；若需雲端或郵件測試，另行取得對應操作授權，不以本機夾具結果宣稱已完成真實投遞。

[規則CI](../.github/workflows/remake.yml)與[Pages發布流程](../.github/workflows/pages.yml)記錄目前的自動檢查及發布門檻；每次發布應分別報告本機檢查、該commit的遠端CI、正式站檔案與實際操作結果。遊戲容量、旬期、素材數量的核對來源見[目前戰役規則](remake-campaign-rules.md)。

攻城另使用明示的[合法接敵存檔夾具](../tests/browser_siege_fixture.py)，由目前208年目錄、正式編兵命令與戰場初始化產生，僅安排攻方鄰接城格的位置，並先驗證原載入器可完整讀回；不宣稱是自然AI駐城結果。瀏覽器透過可見檔案選擇器匯入，再實際點旗標／攻擊，確認不提前結算兵損，四陣預覽不寫狀態，確認陣形與四組命令、實際逐巡移動與兵損、僅入口扣攻方2機動、原版背景、途中存讀、暫停改令與撤回保留狀態。編兵用例在徵兵接續、獨立付費、最後一本及讀檔流程連續實際配兵，檢查預備兵守恆、流程ID及亂數不變，並點選「下一位武將」。繼承用例另以明示的217年待繼位存檔，經可見介面實際選繼承人，檢查地圖、都市、資源台帳、雙語、現任肖像及開局預覽分別正確。

兵士戰驗收使用兩份明列來源 `browser_ui.spec.mjs` 與 `browser_soldier_ui.spec.mjs`，完整登記後才允許分組或分片。新增實際Worker驗收涵蓋1000兵10隊、逐隊命令與動畫、11人歸降即用、占空城、三類戰場設施、途中存讀與兩種語言。獨立受控fixture的格位、種子與傷勢明記；透過正式存檔載入，不注入頁面戰役狀態。

自然行軍／缺圖驗收允許強弱懸殊造成單邊兵損，仍須有真實傷害、唯一機動費、正確格位、鍵盤操作、存讀與略過不重打。雙方互傷由明列的受控兵士接敵案例驗證，包含兩軍宏觀兵數均下降、實際步／弓／騎事件及同一攻基亂數；不以300兵對AI實際補滿1000兵也必定互傷作為遊戲規則。


## 原旗標與軍種來源驗證

```sh
python3 -B tools/battle-markers-original/check.py
python3 -B tools/officer-placement/build_troop_types.py --check
python3 -B -m unittest discover -s tests -p 'test_remake_battle_markers.py' -v
python3 -B -m unittest discover -s tests -p 'test_remake_troop_types.py' -v
```

`test_remake_battle_markers.py`登記為global靜態素材檢查（battle／map），驗132原CPU瓦片樣本、原256像素、全4倍像素與反偽造／路徑邊界，無需ROM或模擬器。`test_remake_troop_types.py`登記為related的battle／map／people／save，驗221個ROM綁定、9個轉錄、不確定來源標籤、轉錄衝突、本作有效查表、29開局與完整存讀，不能以重寫基線profile通過測試。相關組才執行這個玩法模組；完整模式仍包含全部模組。原旗標的畫布像素驗收使用實際遊戲畫布，對照圖集裁片，不替換繪圖函式或注入頁面戰役狀態。
