# History 2.0　歷史抉擇

基準為 `2729ee805ed1b21a2fbfdc9d42fca6c0a3829250`，當時 main 為 `6868983ffacb585fd5061128a497ab6644ee991c`。本輪開發分支為 `codex/history-2`。沿用戰役地圖、劇本、存檔格式、史料視窗與既有戰事。新增 40 則中日雙語事件，每則各用一幅 2172 × 724 圖。事件種類由 142 增至 182。

## 玩家如何介入

- 史實劇本才會出現。從都市畫面「歷史抉擇」查看背景、地點、費用與效果，返回可先調兵。失去相關城池、人物易主或過世都可能讓事件消失。軍事事件受同盟和停戰限制。鮮卑與倭使等需有全域據點。
- 玩家可在事件期間改寫歷史，從第一座城支付至多金 50，當地士氣增加 4，最高 100。改寫人物死亡事件可將其自然壽命延後三年，仍可能戰死。停用壽命時沒有額外延壽。這些數值、影響範圍和觸發月份是遊戲設計。部族分立以分調預備兵和士氣呈現，戰事以存糧、士氣或外交等效果呈現，並未保證戰勝或直接奪城。
- 玩家未選的一般事件於下旬結束嘗試依史勢處理。本方人物死亡和全勢力投降都須主動選擇，投降另有確認。電腦只會在敵軍已控制接近路線、己方最多四城且無在途部隊等條件下投降。逾期不追補。既有存檔保留原進度。
- 玩家命令與換旬、觀戰共用同一處理函式。換旬在 AI 行動前檢查當月索引。每次依當前城主、武將、行軍、外交、前置事件與庫存判斷。只有靜態章節按月索引，行動間不快取狀態。結算與收據、事件紀錄同一交易完成。事件離開最近百筆後保留里程碑。讀檔核對時序、前置、分支與延壽。

## 史料及美術

[事件資料](../../../source/remake/history_stories.py)列出每項的時間窗、據點、人物和卷號，H、S、J 分別代表《後漢書》《三國志》《晉書》。例如[董卓傳](https://zh.wikisource.org/zh-hant/三國志/卷06)、[周瑜與呂蒙傳](https://zh.wikisource.org/zh-hant/三國志/卷54)、[諸葛亮傳](https://zh.wikisource.org/zh-hant/三國志/卷35)、[魏書東夷傳](https://zh.wikisource.org/zh-hant/三國志/卷30)。史載經過與本局結果分開顯示。呂布兵器按玩家提供的雙耳外開造型重繪，屬美術設定。

原稿保留於本機。十張四景原稿各寬 1086，按分隔線取景再輸出統一尺寸，誅董卓另用 2172 × 724 單幅稿。198 年 3 月呂布討伐戰預覽與 UHD 同取一張 1672 × 941 修訂稿，依既有封面流程用 Lanczos 取樣到 3838 × 2160，兩側各補一像素。遊戲只需已簽入的 WebP。本機有原始 PNG 時可用 `node docs/verification/history2/render.cjs` 與 `sh docs/verification/history2/cover.sh` 重編碼。先比對 sources.sha256、cover.sha256，舊版本驗收清單保留於當時提交。

## 複驗範圍

通過門檻為 40 個章節各兩個分支成功、同一章節不可重複結算、真實命令及存讀一致、所有圖片尺寸合規、本機與靜態網頁均可開啟抉擇、取消、改寫、回看結果且無頁面錯誤。

以種子 2026 執行 [12 個劇本的獨立條件測試](windows.py)。固定當月、前置紀錄、君主、陣營與逼近路線，檢查 40 × 2 組結果、不可再次選擇及亂數讀取次數，保存[原始結果](windows.txt)。另以[戰役命令測試](../../../tests/test_remake_history_arc.py)驗證真實讀檔、觀戰、跨年及後續事件。191 年十月開局曾在四月前失去呂布，該局不觸發誅董卓。另用 191 年劇本將起點固定至 192 年四月，驗證兩種選擇、壓縮存讀與六旬後的長安分支。沒有把 184 年到 280 年當成一整局跑通，也未執行全量 CI。

初次以內部換旬函式略過人事結算造成文吏過期，改由正常命令推進 15 旬，跨年讀檔通過。事件去重時的模組引用錯誤已修正。瀏覽器驗收改為等待開局事件彈出後再關閉，解決開局動畫與按鈕競爭。最終 [110 項回歸](regression.txt)、封面及事件 Node 測試通過。校直戟杆後重跑 3 項靜態美術檢查，並用 [本機](local.txt) 與 [Pyodide](pages.txt) 逐一解碼預覽、4K 與宮門圖，實測黃巾開局事件操作。42 張更新圖檔與靜態包逐位元組相同。

從根目錄執行下列指令。需可載入 Playwright、Chromium、專案鎖定的 Pyodide 與測試依賴。

```sh
export PYTHONPATH=source:tests
shasum -a 256 -c docs/verification/history2/SHA256SUMS
python3 -B game/build_history_arc.py --check
python3 -B docs/verification/history2/windows.py | diff - docs/verification/history2/windows.txt
python3 -B -m unittest test_remake_history_arc test_remake_historical_campaigns test_remake_dated_events test_remake_events test_remake_browser_runtime test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries
node tests/test_remake_loading_cover.cjs
node tests/test_remake_events.cjs
python3 -I -S -B game/build_web.py --output build/history2/web
node docs/verification/history2/browser.cjs
node docs/verification/history2/browser.cjs --pages
```
