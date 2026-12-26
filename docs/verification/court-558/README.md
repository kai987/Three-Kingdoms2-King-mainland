# 新肖像與城務資訊驗收

[範圍及門檻](plan.md) · [對話](dialogue.jpg) · [命令書](1920-ja-normal.jpg) · [用盡](1920-ja-spent.jpg) · [運河](1920-ja-canal.jpg) · [手機](390-ja-canal.jpg)

- 舊圖以遠端分支 `codex/archive-portraits-map-558` 的 `e75e9d897154814cc4a31583b96f37151dce139a` 封存。歷史檔案仍由離線出處測試使用。原圖目錄的 Git tree 為 `caf969c1d2ae14edf43989316b51e0b5ac315f5f`，文吏目錄為 `ec2de1ee317a35e8bf9a0cccc2fe2d4fd733db41`。兩個遊戲入口皆不提供這些檔案。發佈包共 3888 個檔案，舊圖路徑為零。
- 以現有服飾及畫風製作兩張原創圖集。從 5×4 角色圖集分出 20 張 274×274 WebP，另以 480×480 九宮格圖示補足屬性。匿名執行武將及軍士共用甲士像。已知武將及地方文吏依身分與服裝鍵優先取圖。只快取固定取景資料，年份、登基、事件及讀檔即時選圖，舊文吏鍵只在畫面轉譯。
- 30 開局的 1220 人、4 套帝服、41 個年代切換與州胡另 2 人，檢查見 [check-final.log](check-final.log)。[瀏覽器紀錄](finalui.log) 使用 227 年蜀開局。港標取實際 SVG 變換後的直徑，六處均為 3.6，並以鍵盤進入涪陵。分別用正常及用盡的帳本副本重繪，沒有發出扣書指令。對話截圖由測試台詞呼叫實機元件。390 至 1920 像素共六組視窗及語言，均檢查 14 項工程。非頂欄排版的 over 和 date 只代表側欄與日期的垂直距離，不適用頂欄判定。
- 首輪回歸發現舊預覽測試等待已移除的像素索引，舊道路測試缺少 survey，舊委任測試混淆訓練及士氣。分別改用當期繪像、顯式非勘察圖環境及兩個不同指標驗證。補登州胡天氣測試。原開局查核只看抄錄魅力，現於匯入時照驗原值，實機另按 A、B 兩組決議檢查 13 名變更者。[稽核](audit.log) 為 29 個主目錄劇本，未計補充篇。
- 重跑 `NODE_PATH=$PWD/tools/browser-tests/node_modules node game/build_map_bridges.cjs --passages`，對照封存提交，653 項 crossings 及 283 項 control 完全相同，只有 map-realms.js 的來源指紋更新。無新路線或地理變動。
- 具備專案瀏覽器依賴時從根目錄執行 `bash tools/court-558/verify.sh`。基準輸入可用 `git show e75e9d89:路徑` 逐檔計算 SHA-256。從根目錄執行 `shasum -a 256 -c docs/verification/court-558/SHA256SUMS` 核對檔案。

## 合併前的跨版本回歸

第一次 PR 檢查 [51932728622](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51932728622) 在多組規則、瀏覽器驗收失敗。另有一個長局工作仍在 checkout。重新提交後從頭驗證。保留原有檢查、超時與分組。

- 5.57 的州胡另驗歸屬與氣候。279 年原有 213 城和 14 個擴圖城市的條件保留。按 94 與 89 兩個已核准統率檢查關羽、夏侯惇的攻防預測。部署、高原、轉陣營和潰退分別核對指揮面板、真實守軍、太守與非主目標。郭汜在 192 年五月可能變節，分開驗證仍效忠時的長安事件與轉投他方時的拒絕。
- 115 城行軍舊檔以原有能力與太守格式復算，完整存檔與 RNG 仍須符合原摘要。寒區補給保留 5.46 狀態獨立復算，再測現行四組。運輸安全直接對照 [5.55 既存逐旬紀錄](../map-555/after.tsv)，四組 12 個狀態與亂數紀錄逐一相同，未配對 0。保留所有舊版來源與到貨、改道、金額斷言。
- 從根目錄執行 `MARCH_CORE_BACKEND=python PYTHONPATH=source:tests python3 -B -m unittest -v $(cat docs/verification/court-558/cases.txt)`，[本機 26 項結果](ci-paired.log)。安裝專案瀏覽器依賴並建置 build/web 後，使用 tools/browser-tests/playwright.config.mjs，單一 worker 依 [十個測試名稱](ci-browser.log) 驗證。裝備用例保留完整存檔比對，經瀏覽器傳送 JSON 字串並只傳本次所需的視圖資料。換季地圖的災情標記改由圖層開關控制。
- 另在兩組實機開局檢查發現讀取上一個劇本的城池，首輪兩組的兵力合計偏低。現須等待劇本載入指示結束，同時驗證目標劇本及全部城池 ID，才進行預覽及存檔驗證。兩組皆通過。
- 第二輪 [51935948897](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/51935948897) 的戰役規則 12 組及跨年長局通過。補給介面在取出版本時超時，未取得測試結果。三組瀏覽器出現長流程超時或觀戰時鐘錯過暫停點。觀戰先等劇本就緒再固定時間。設施和命令書沿用完整存檔字串，只傳送設施候選城市的視圖。四組含長流程的分組各自改用一個 worker，保留所有用例、錄影、追蹤及超時門檻。兩端分別執行 `node tools/browser-tests/verify-shards.mjs desktop-chromium` 及 `node tools/browser-tests/verify-shards.mjs touch-chromium`，各 86 項完整且無重複。四項本機重測通過。
