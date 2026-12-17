# Map 2.2 軍事地圖驗收

[本輪範圍、輸入與門檻](plan.md)　[操作與計算方式](../../map-22.md)

基線為開發分支 `codex/map-2-1` 的 `13e1a6e5`，其遊戲、測試和工具與已建置的 `08f3c049` 相同。開發提交 `447e46ff` 使用相同地形與劇本。兩版靜態站檔案差異為 `app.js`、`index.html`、`map-military.js`、`map-topics.js`、`style.css`、`runtime/engine-manifest.json` 和 `runtime/python.zip`。完整提交與內容雜湊見 [versions.json](versions.json)。

## 規則與操作

- [coverage.py](coverage.py) 依劇本目錄以種子 2026 建立 29 局觀戰，從武將名冊重加駐軍，從可用道路兩端逐向核對敵我、同盟及可通行方向。輸出 [逐劇本結果](coverage.jsonl)。4,053 個據點樣本中有 1,386 個前線、934 個鄰城駐軍較強，0 筆不符。每局讀取前後存檔完全相同。程式共用遊戲的行軍與同盟規則，此項驗證的是投影正確性。
- 15 項 Python 軍事及行軍預覽、1 項 HTTP 服務測試、9 個地圖與 1 個瀏覽器範圍 Node 測試檔通過。同一次查詢只計算一次缺席者及一次通行路網。單行、同盟、平行路、斷路重開、出征後駐軍、撤退與調動判定、舊修訂、讀取次數、延遲回應、重新讀檔後快取隔離均有檢查。調動和撤退分類使用測試資料，沒有以 UI 走完所有行程。
- 初輪開啟錄影時，本機負載升高。已完成桌機觀戰、軍事與疆域三例，主動停止當時進行中的舊版專題案例，餘六例未執行。這組不計入下列成績。最後一版沿用專案瀏覽器與測試斷言，關閉追蹤和錄影，一次執行一例。
- 最終建置以 Chromium 桌機和模擬觸控各跑 3 例，共 6 例通過。涵蓋軍事專題、舊專題切換及聯軍攻城。繁中、日文、全螢幕、關閉清單後視野、切換預備兵、篩選和定位均已核對。玩家未看到盟軍行軍，只繪出本方已發出的進攻，攻下長沙後紅盾和進攻箭頭消失。[功能檢查輸出](functional.txt)
- 190-01 馬騰地震案例用種子 63996 及災害選項，有 37 個前線、21 個鄰城較強。與上述觀戰開局的輸入不同。208-10 先載入盟軍在途的進度，由玩家下令進攻長沙。布陣及攻城階段使用同場戰鬥既有測試進度，實際完成戰果結算，並非從劇本首日不間斷遊玩。

## 換旬計時

Chromium 156.0.8078.4，單一瀏覽器，視窗 1280 × 800。對照 A 為 Map 2.1，候選 B 為 Map 2.2。兩版均使用災害資料版本 12，沿用預設疆域圖。此測試針對新增專題是否拖慢一般換旬。沒有在軍事專題開啟狀態下計時。

使用相同的三組輸入，依 AB、BA、AB 各跑一輪。每版每輪先暖機一旬再載入指定進度。排除暖機 3 對，正式 21 對，缺失或未配對為零。全部輸入和逐旬存檔校驗碼相符。每一版先取同劇本、席位、旬次三輪的中位數，再平均同席位各旬。單位為毫秒。`ms` 為執行換旬命令至完成，`request` 和 `map` 分別記錄命令請求與地圖繪製，`visible` 多等兩次動畫幀回呼。分段計時不可直接相加還原全程。

| 模式 | 版本 | 換旬 | 命令請求 | 地圖繪製 | 等待顯示後 | 換旬差異 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 觀戰 | 2.1 | 3192.97 | 3040.43 | 94.48 | 3227.03 | — |
| 觀戰 | 2.2 | 2787.38 | 2644.18 | 76.52 | 2818.65 | −12.70% |
| 玩家 | 2.1 | 7279.20 | 6233.80 | 257.50 | 7346.50 | — |
| 玩家 | 2.2 | 5045.30 | 4140.70 | 192.10 | 5103.20 | −30.69% |

兩組均通過預設 3% 上限。**這批資料只能作為本機回歸檢查，無法證明穩定提速。** [系統負載紀錄](load.txt)顯示各輪開始及結束時的一分鐘平均負載分別為 65.73、29.67、58.30、36.82。主要時間差來自命令請求，個別旬次反而變慢。例如 194-06 觀戰第一旬由 3406.8 增至 4711.2 毫秒。第二輪對照版有一旬達 17021.1 毫秒，仍完整計入。玩家樣本僅一個開局的一旬。尚未覆蓋長局、其他瀏覽器或實體手機，未手動觸發遠端全量 CI。

## 本機復算

Node v24.18.0、Python 3.13.16。從專案根目錄執行，重跑需要專案鎖定的 Web、行軍核心與 Chromium 依賴，以及兩版提交。`repeat.sh` 將輸入及回放放在獨立暫存目錄，並與歸檔的劇本結果比對。

```sh
dir=docs/verification/map-22
shasum -a 256 -c "$dir/SHA256SUMS"
python3 -B "$dir/report.py"
bash "$dir/repeat.sh"
```

功能與瀏覽器檢查使用以下命令。

```sh
python3 -B game/build_message_locales.py
python3 -B game/build_locales.py
python3 -B tools/scenario-history/ruler_audit.py --check
python3 -B game/build_web.py
env PYTHONPATH=source:tests nice -n 19 python3 -B -m unittest -v test_remake_map_military test_remake_march_preview
env PYTHONPATH=source:tests nice -n 19 python3 -B -m unittest test_remake_http_server.HTTPBoundaryTests.test_read_only_march_preview_requires_unambiguous_current_query
for f in tests/test_remake_map*.cjs tests/test_remake_browser_scope.cjs; do nice -n 19 node "$f" || exit 1; done
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list --grep 'Map 2.2 |Map 2.0 |allied columns share'
```
