# 全域戰役、接管與介面驗收

對照 21a132152af3bd690db017598b5ece39779f8f85。固定 190 年與 208 年史實劇本、種子 2026，普通難度。標準地圖不得增加據點。全域新局增加南亞五城和北方四處，共 42 處皆有駐軍、勢力、可達道路和非零陸地面積。舊全域存檔保持舊圖和舊歸屬。驗收要求域外 AI 對本土主動出征零次，域外同區、跨區均有可行攻勢，觀戰切換不得重算旬、亂數或刷新命令。桌面與觸控各驗證封面、選單、全域開關、接管、實際下令、交還。未覆蓋情形另記。

Browser plugin not available. 使用專案 Playwright，隔離測試服務及瀏覽器狀態。

## 新局與舊檔

- 沿用全域戰役開關。普通開局不增城，舊版全域存檔按原目錄指紋恢復 33 個可佔領據點和原有行軍。新全域開局為 42 處、37 個勢力，新增的 84 名角色是地方職位，不列入原歷史人物總數。各城有兩名守臣。扶南港歸扶南，驃三城共屬一勢力，鮮卑兩庭共主，呾叉始羅和秣菟羅歸貴霜。西域長史府以獨立的遊戲駐軍處理。
- 遊戲內「本土」指原劇本的據點集合，含原圖已有的邊塞等據點。限制判斷看出兵方的身分和目標的地圖分區，城池易主後仍然有效。域外 AI 可守城及攻打其他域外城池，盟約、通行與補給仍生效。玩家親自下令不受此 AI 選敵限制。普通劇本的 AI 沒有增加這項限制。
- 接管限已暫停、無待決戰鬥或繼承的城市階段。可接管有城的勢力，不能接管空城。由普通遊戲開局不能跳入觀戰。一次切換僅改座席與已接管名單，照常更新操作版本和記錄，不跑旬結算、AI、事件或補給。玩家下令走原有命令入口，交還時不撤回行軍或退還命令書。畫面回到暫停，按「繼續觀戰」才繼續自動推進。
- 原城圖示依最近鄰距離縮放，比例約 0.24 至 0.87。現用同一比例 0.76，城型決定尺寸。只移開過密的顯示位置，點擊區與城名跟隨圖示，偏移較大時有引線。道路和行政區採地理座標。每次重建地圖場景時建立一次鄰近城池索引，不寫入戰役狀態。原劇本配色不變，域外勢力依固定色盤延伸，同一開局預覽和實戰用色一致。
- 江城夕照為本次生成的封面插畫，保留「經典封面」和原有音樂。新選單提供勢力、君長和本據搜索。無符合結果時禁止以隱藏的勢力開局。

## 史料與模擬範圍

[《三國志》卷三十](https://zh.wikisource.org/zh-hant/三國志/卷30) 記載彈汗山、鮮卑東部、夫餘及挹婁。夫餘有城柵與農作，與鮮卑營地分列。彈汗山及東庭是勢力活動區的示意點，夫餘王城地望未定。南亞位置參考 [貴霜](https://www.metmuseum.org/essays/kushan-empire-ca-second-century-b-c-third-century-a-d)、[呾叉始羅](https://whc.unesco.org/en/list/139/)、[耽摩栗底](https://en.banglapedia.org/index.php/Tamralipti)、[馬杜賴](https://www.incredibleindia.gov.in/en/tamil-nadu/madurai) 和 [阿努拉德普勒](https://whc.unesco.org/en/list/200/)。耽摩栗底按獨立港區推演。各劇本共用這套域外開局，各年政權更替、邊界、兵力及交通線均為遊戲近似。戰役區域裁切到陸地，未改靜態史圖。

## 復核

[openings.jsonl](openings.jsonl) 每行記錄一個普通與全域劇本配對。地點與轄區輸入見 [frontiers.txt](../../../game/config/atlas/frontiers.txt)。[roads.jsonl](roads.jsonl) 與 [forks.json](forks.json) 沿用 [2.26 道路欄位](../map-226/README.md)。

```sh
# 在儲存庫根目錄執行。離線地圖工具使用 NumPy、SciPy、OpenCV。
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B game/build_world_chart.py --check
python3 -B game/build_land_chart.py --check
python3 -B docs/verification/world-227/check.py > /tmp/world-227-openings.jsonl
cmp /tmp/world-227-openings.jsonl docs/verification/world-227/openings.jsonl
CARGO_BUILD_JOBS=1 python3 -B game/build_march_core.py --check
PYTHONPATH=source:tests python3 -B -m unittest test_remake_world_campaign test_remake_browser_runtime test_remake_strategic_ai test_remake_diplomacy test_remake_ten_day_calendar test_remake_dated_events test_remake_map_presentation test_remake_faction_palette test_remake_message_locales
for f in tests/test_remake_loading_cover.cjs tests/test_remake_world_chart.cjs tests/test_remake_dialogue.cjs tests/test_remake_preview_factions.cjs tests/test_remake_map*.cjs; do node "$f" || exit 1; done
# 依專案安裝 Web 與 Chromium 測試依賴後
python3 -B game/build_web.py
tools/browser-tests/node_modules/.bin/playwright test --config=tools/browser-tests/playwright.config.mjs --workers=1 --grep 'pixel loading cover|World campaign toggles|observer speed changes|city road beds survive'
shasum -a 256 -c docs/verification/world-227/SHA256SUMS
```

- 29 組配對通過，無缺樣。每個全域劇本檢查開局歸屬、勢力資源與配色、可攻目標及緊湊存檔往返。190 年 1 月與 208 年 10 月另各觀戰 4 旬，每旬末收集域外進攻中仍在途的不重複起訖對，分別 11、15 對，主動攻入原圖 0 對。此處不計算旬內已到達的行軍。另以 190 年貴霜軍實際部隊驗證 AI 可選擇並送出呾叉始羅至烏秅的跨區行軍，未指定該軍必然自行選此路。封鎖測試包括候選篩選及實際出兵入口。
- 首次本機缺少原生行軍庫，11 個測例報錯。以 Rust 1.93.0 建置後相關測例通過。日文資源重建初次發現新增字串未寫入生成器，補正後重跑本地化組。瀏覽器首次遇開局事件遮擋，依一般玩家流程關閉事件，再暫停。兩裝置均以真實選單操作，檢查等級尺寸、傳令、編兵、交還後命令消耗與下一旬。
- 桌面 1300 × 820 及觸控 390 × 844 另以本機服務目視新封面、勢力搜尋和選單，兩者均載入《三國·大陸戰役》，未見白屏或主控台錯誤。未模擬每一勢力跨代統一，亦未連接線上帳號、遷移線上存檔或部署。

## 本機結果與補驗

- 完整定向複驗 143 個 Python 測例通過。首輪全量 CI 的來源檢查發現君主審核報告引用了過期的翻譯檔摘要。重新生成繁中詞表，新增「斯里」「松花」「松花江」三個詞組。重新產生的君主報告只變更繁中與日文的兩項 SHA-256，劇本歸屬、人物與決定表均未修改。開局、君主及家臣三份審核與 19 項本地化及全域測例再次通過。
- 單獨渲染城堡的舊道路測試原先從城堡繪製行擷取程式，遺漏定位前置步驟。改從定位開始擷取，保留原有幾何、圖層及描邊斷言。所有 78 個 `tests/test_remake_*.cjs` 腳本均通過。兩種投影都有檢查標記間距。瀏覽器兩種尺寸各四個流程通過，全域流程於最終按鈕修正後再次通過。
- 首輪 CI 兩個後端另指出繁中詞表不能按位元復建。更新後以 `MARCH_CORE_BACKEND=python` 和 `MARCH_CORE_BACKEND=rust` 分別執行 `test_remake_locales`，各 4 項通過。劇本數量被放在收合選單中而無法直接讀取，已移回主選單。重新打包後用上列瀏覽器命令改用 `--grep 'scenario totals and DLC labels|World campaign toggles'`，桌面與觸控共 4 項通過。
