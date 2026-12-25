# Map 5.43 · 野戰與城門爭奪

[對照和門檻](plan.md) · [基準核對](base.txt) · [中斷與範圍](interrupted.txt)

## 遊玩

[丹陽演武](http://127.0.0.1:8602/battle-preview.html#danyang) 可暫停查看駐射的射線。金色代表可射空格，紅框為該方向未被遮擋的敵軍，前方單位會截斷射線。演武用示例，實際目標依輪到弓隊時的位置決定，先近戰再依序檢查四個方向，每次只攻擊一隊。[漢中演武](http://127.0.0.1:8602/battle-preview.html#hanzhong) 顯示投石、耐久和雲梯通道。

[本機遊戲](http://127.0.0.1:8602/#battle=543) 預選地形戰役，舊的 536 和 542 入口仍可使用。沿用地形戰役的存檔版本 536。完成布陣後，可以點選己方小隊，改令後按「推進一巡」。側欄亦可按兵種或逐隊調整。快捷布置先改本地草稿，進入交戰時才依序提交原本的 siege_orders 與 siege_step。

|命令|適用對象|當巡效果|
|---|---|---|
|列槍|步兵|原地接戰，承受騎兵傷害乘 60%，承受遠射乘 120%|
|駐射|弓兵|原地射擊，射程加 1，遠射傷害乘 85%。高地與未破門的守城射程仍有效|
|追弓|騎兵|優先追擊弓兵，接戰優先打相鄰敵軍。沒有弓兵則依距離、體力和隊號選取目標|
|助攻／加固|未開門且未勸降的城戰，每方最多兩支非主將小隊|每隊當巡停止移動和攻擊。攻方增加 1 點破門傷害，守方抵銷 1 點，破門力最低 1。破門當巡仍在工事，下巡改前進|

## 時序與相容性

- 玩家、委任與觀戰共用 siege._step_turn。原四令、原自動方針、戰略結算和水戰未改，新增命令僅供地形戰役選用。沒有增加亂數抽取、兵糧或指令花費。既有命令存檔仍可讀取，含新指令的存檔請使用本版。
- 命令提交與存檔載入共用兵種、場景和隊數驗證。每巡開始建立當巡受擾名單，每座交戰中的城門最多推進一次，撤出、覆滅和受擾的隊伍不提供工事效果。已開門時不再扣耐久。小隊依序移動與攻擊，第二次追擊採用第一次行動後的敵軍。碰撞檢查只共用該次驗證的牆體。射界只在選中時依位置和存活狀態建立佔位索引。
- 野戰只保留當前一張營地背景。地形、顏色、地景素材或場景重置時失效。城門耐久條在靜態層外繪製，開門才改變城牆和通道。首輪靜止檢查有 17 次 drawImage 呼叫，見 integration-first.txt。調整後現代近景不再預取原版城牆底圖，原版表格到達時僅刷新需要資料的畫面。

## 復驗方式

在專案根目錄逐項執行。瀏覽器檢查沿用 tools/browser-tests 安裝的 Playwright Chromium。讀取實際戰局的兩組測試各自啟用臨時伺服器，完成後關閉。請保留測試用的隨機連接埠，以免更動遊玩中的存檔。

```sh
d=docs/verification/map-543
export PYTHONPATH=source:tests
mkdir -p build/m543
python3 -B -m unittest -v test_remake_company_orders
python3 -B docs/verification/map-531-536/checks.py
python3 -B docs/verification/map-531-536/assault.py
sh docs/verification/map-531-536/regress.sh
sh docs/verification/unified-districts/check.sh
node docs/verification/map-537-542/check.cjs 542
sh "$d/play.sh"
python3 -B "$d/contacts.py"
node "$d/commands.cjs"
```

- `play.sh` 沿用 5.42 的完整劇本操作與戰果斷言，換成 5.43 入口、獨立截圖目錄和較長的瀏覽器啟動與操作時限。從 208 年 10 月的魏軍開局，以種子 2026 選十將從九江出兵，打到丹陽並結算。
- `contacts.py` 僅為檢查指令而安排野戰和城戰接敵位置，使用現行劇本兵力、分配命令與戰役初始化。存檔須通過正式讀檔器並可逐項還原。`commands.cjs` 從畫面讀檔、布陣、選擇方略、逐巡推進，再透過存檔介面核對實際狀態。這兩個受控例子與完整劇本分開記錄。
- 城戰與野戰標籤按地形戰役和實際使用的畫面顯示。主將單挑保留單挑標題。透過介面和存檔一起檢查，避免將現代戰場誤標為原版擷取畫面。

在一個終端啟動 `python3 -I -S -B game/serve.py --port 8602`。另開終端逐項執行下列唯讀檢查。

```sh
d=docs/verification/map-543
node "$d/idle.cjs"
node "$d/controls.cjs"
node docs/verification/map-537-542/preview.cjs
node docs/verification/map-542-render/lazy.cjs
shasum -a 256 -c "$d/SHA256SUMS"
```

`idle.cjs` 沿用原本的 260 毫秒觀察時間與斷言。`controls.cjs` 以實際前端和測試記錄器檢查點選與草稿，不向遊戲提交命令。觸屏檢查使用 Chromium 的 390 × 844 模擬視窗，未使用實體手機。

[丹陽射界](danyang.png) · [漢中城門](hanzhong.png) · [模擬觸屏野戰](danyang-touch.png) · [模擬觸屏攻城](hanzhong-touch.png)

首輪故障、超時與部分驗證輸出留在本目錄。詳見 [中斷記錄](interrupted.txt)。

## 本機回歸紀錄

|範圍|核對結果|
|---|---|
|[小隊指令](final/orders.txt)、[戰役](final/campaign.txt)、[擴展回歸](final/expanded.txt)|4 + 8 + 254 + 129 項 Python 測試通過。擴展回歸含手動與自動布陣、戰術、設施、世界戰役和存檔轉移。|
|[城門方略](final/assault.txt)|雲梯、勸降、衝車、投石均能進入結算。|
|[前端](final/frontend.txt)|98 份腳本語法檢查和 106 組前端測試通過。|
|[地形與縮放](final/webgraphics.txt)|335 個戰場配置，589 格 × 3 個倍率共 1,767 個投影中心反查正確。WebGL 2 和 Canvas 2D 回退均有覆蓋。|
|[丹陽戰役](final/webplay.txt)|桌面與觸屏模擬均在戰日 2 結算。攻方 4,276 人損失 388 人，守方 6,726 人損失 18 人。變焦、拖曳、復位後地形仍只建立一次。|
|[指令實機](final/webcommands.txt) · [野戰截圖](final/field-orders.png) · [城戰截圖](final/siege-orders.png)|兩個受控存檔都能往返讀取。修改草稿不發命令，每次推進只提交一次命令和一次步進。投石配兩隊協力，城門耐久 12 → 7 → 2 → 0，兩隊轉為前進，第 5 巡確認續令。|
|[靜止與點選](final/webidle.txt) · [小隊操作](final/webcontrols.txt)|原整合檢查與受控實機在野戰、城戰各觀察 260 毫秒，主畫布 drawImage 次數均為 0。1、1.8、3 倍均點到 (16, 10)。演武和水戰重播未寫入遊戲。|
|[演武](final/webpreview.txt) · [按需取圖](final/weblazy.txt)|丹陽、漢中和赤壁通過兩種視窗檢查。戰術舊素材啟動時請求 0 張、首次使用載入 30 張，再用時新增 0 張。|

完整前端與丹陽劇本測試後，從實機截圖發現地形戰役仍標示「原版兵士野戰」與舊素材說明。修正後再次檢查全部 98 份腳本語法及 [9 組受影響的前端測試](final/affected.txt)，並重跑受控實機、演武與整合測試。新增實機測試曾因只讀標題的第一個 span 而逾時，畫面已在第 2 巡，詳見 [原始輸出](final/commands-timeout.txt)。修正測試，改讀完整巡次標題並核對伺服器存檔。

[主機採樣摘要](final/load.txt) 記錄各次執行的 CPU 空閒百分比、系統記憶體壓力等級與換出增量。各批次單獨執行，開始前等待兩次可用餘量充足的採樣，負載突然升高時暫停該批，回穩後繼續。採樣反映整台電腦的狀態，無法保證瞬時用量上限。
