# Map 2.0 換旬驗收

## 對照和門檻

以相同本機、同一份輸入和鎖定版執行環境逐個啟動靜態站。三輪順序為舊版／新版、新版／舊版、舊版／新版。使用 Chromium 156.0.8078.4，1280 × 800，Python 3.13.16，Node 24.18.0。採用一個瀏覽器，每次只開一個頁面。已核對建置清單，差異僅在 `app.js`、`index.html`、`map-topics.js`、`style.css` 與引擎資訊的 `build_commit`。戰役引擎及資源相同。

| 版本 | 提交 | 靜態站 content_sha256 |
| --- | --- | --- |
| base | `29f5854cb8bde02ee65c634e8a9394a69314db9a` | `cc3449f69cac11635565c52d04cc6e7c460fda294c28922fbab553182aff3e5c` |
| topics 初版 | `29682642ec2eb733a7d7a89eca33b8677981a3c0` | `8762f538935037ca7cc1f1ec88545e7c5dd6e7237527bb8df48054df12f4d36f` |
| topics 修正後 | `42f3f99414944ca03b260055c9dd7ece6a4e16fe` | `1df487622f68856c0570c2a724352d91c69c4d7d8566612674f24dc2b634ac88` |

兩版都開啟 Disaster 1.11（規則版本 12）。每組先以 190-01 觀戰暖機一旬，重新載入後才計時。190-01（種子 63996）和 194-06（種子 151514）各觀戰三旬，再以 190-01 馬騰玩家完成一旬。觀戰採即時速度。每一階段每版 21 次計時、3 次暖機。

以既有 `disaster-turn.mjs` 的 `ms` 為主指標，從發出指令計至換旬完成，包含遊戲處理與畫面更新。每個劇本、身分、旬次取三輪中位數，再按觀戰及玩家分別計算各旬平均。上限為兩組各慢 3%，所有配對必須同輸入、同旬、同階段、同存檔校驗碼。`request` 和 `map` 是其中的請求及地圖繪製時間，`visible` 額外等兩次動畫幀回呼，這些欄位不能相加。

## 實測

| 階段 | 身分 | 同輪舊版（毫秒） | 候選（毫秒） | 換旬差異 | 地圖繪製（毫秒） |
| --- | --- | ---: | ---: | ---: | ---: |
| 初版 | 觀戰 | 798.18 | 823.28 | +3.14% | 26.37 → 27.15 |
| 初版 | 馬騰 | 1676.2 | 1717.9 | +2.49% | 57.9 → 54.3 |
| 修正後 | 觀戰 | 775.53 | 772.08 | −0.44% | 26.35 → 25.77 |
| 修正後 | 馬騰 | 1647.7 | 1631.5 | −0.98% | 59.3 → 51.7 |

初版觀戰未達標，保留在 `initial/`。其中請求階段增加了 22.8 毫秒，地圖本身約多 0.8 毫秒。重現時發現初版先依容器寬度排版，再按實際比例重排，數值專題還會追加一次。修正後先更新指標，再按攝影機量得的可用高度與寬度一次排好。兩階段各自進行三輪，不合併樣本。各有 21 對有效樣本、3 對暖機，未配對及校驗碼差異均為 0。最終兩組符合門檻。總耗時差距小，且請求時間會變動，無法把全部差異歸因於地圖。190-01 觀戰第二旬仍由 669.4 增至 694.8 毫秒。

另於 1366 × 855 下用 190-01 馬騰進度在疆域、人口、糧食各連續選城四次。每次換城的標籤布局次數從 2、3、3 次各降到 1 次。`layout.txt` 每組先列讀檔，再按城市記錄選城總毫秒與各次布局的字號、毫秒和標籤數。原始進度與 `inputs.py` 的 190-01 馬騰版本 12 JSON 解析後內容相同。`report.py` 會查核每次選城的布局次數。

此比較涵蓋進入戰役後的預設地圖。操作專題、切換語言及讀存檔另以功能測試驗收。玩家只有一種開局，數據無法代表後期戰局、所有裝置或每個專題停留期間的耗時。

## 操作回歸

初版通過 Python 111 項與 Node 69 個測試檔。修正標籤布局後，重測地圖快取、預覽選城和專題讀值，並以 Playwright 單一工作程序在桌機和觸控環境跑 6 個情境，12 項全部通過。未執行整套遠端 CI。

- 切換六個專題，對照存檔數值、視野與 SVG 節點，測試關閉、定位、路網圖例、全螢幕收合和中日文切換。
- 另測 217-07 蜀軍手動運寶，同旬核對出發城扣糧及目的地清單，重新讀檔後回到疆域。自動化單元測試另覆蓋返程與玩家、觀戰的可見範圍。
- 滑鼠與觸控縮放、城池災情、絕收恢復與民政官提案沿用既有案例。小螢幕另檢查 320 × 568、390 × 844、844 × 390，專題列未水平溢出，與底列間隔 8 像素。

## 復算

在專案根目錄使用下列命令。完整重跑需安裝專案鎖定的網頁、瀏覽器依賴、Chromium 及對應行軍核心，且本機須有對應的兩個提交。在 `report.py` 後加參數 `docs/verification/map-20/initial` 可重算初版，會因超過門檻而回傳 1。在 `repeat.sh` 後加 `initial` 可重跑初版。重跑會產生新的暫存目錄，保留此次原始紀錄。

```sh
dir=docs/verification/map-20
shasum -a 256 -c "$dir/SHA256SUMS"
python3 -B "$dir/report.py"
bash "$dir/repeat.sh"
```

操作測試可在建置後分開執行。

```sh
python3 -B game/build_message_locales.py
python3 -B game/build_locales.py
python3 -B tools/scenario-history/ruler_audit.py --check
python3 -B game/build_web.py
env PYTHONPATH=source:tests python3 -B -m unittest test_remake_map_presentation test_remake_http_server test_remake_web_build test_remake_ci_scope
for f in tests/test_remake_*.cjs; do node "$f" || exit 1; done
node tools/browser-tests/node_modules/@playwright/test/cli.js test \
  --config tools/browser-tests/playwright.config.mjs --workers=1 \
  --grep 'Map 2.0|map mouse/touch pan|Map 1.2 |Map 1.8 |Disaster 1.11 civil advice|manual treasure transport' \
  --reporter=list
```
