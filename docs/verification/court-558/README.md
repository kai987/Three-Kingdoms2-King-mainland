# 新肖像與城務資訊驗收

[範圍及門檻](plan.md) · [對話](dialogue.jpg) · [命令書](1920-ja-normal.jpg) · [用盡](1920-ja-spent.jpg) · [運河](1920-ja-canal.jpg) · [手機](390-ja-canal.jpg)

- 舊圖以遠端分支 `codex/archive-portraits-map-558` 的 `e75e9d897154814cc4a31583b96f37151dce139a` 封存。歷史檔案仍由離線出處測試使用。原圖目錄的 Git tree 為 `caf969c1d2ae14edf43989316b51e0b5ac315f5f`，文吏目錄為 `ec2de1ee317a35e8bf9a0cccc2fe2d4fd733db41`。兩個遊戲入口皆不提供這些檔案。發佈包共 3888 個檔案，舊圖路徑為零。
- 以現有服飾及畫風製作兩張原創圖集。從 5×4 角色圖集分出 20 張 274×274 WebP，另以 480×480 九宮格圖示補足屬性。匿名執行武將及軍士共用甲士像。已知武將及地方文吏依身分與服裝鍵優先取圖。只快取固定取景資料，年份、登基、事件及讀檔即時選圖，舊文吏鍵只在畫面轉譯。
- 30 開局的 1220 人、4 套帝服、41 個年代切換與州胡另 2 人，檢查見 [check-final.log](check-final.log)。[瀏覽器紀錄](finalui.log) 使用 227 年蜀開局。港標取實際 SVG 變換後的直徑，六處均為 3.6，並以鍵盤進入涪陵。分別用正常及用盡的帳本副本重繪，沒有發出扣書指令。對話截圖由測試台詞呼叫實機元件。390 至 1920 像素共六組視窗及語言，均檢查 14 項工程。非頂欄排版的 over 和 date 只代表側欄與日期的垂直距離，不適用頂欄判定。
- 首輪回歸發現舊預覽測試等待已移除的像素索引，舊道路測試缺少 survey，舊委任測試混淆訓練及士氣。分別改用當期繪像、顯式非勘察圖環境及兩個不同指標驗證。補登州胡天氣測試。原開局查核只看抄錄魅力，現於匯入時照驗原值，實機另按 A、B 兩組決議檢查 13 名變更者。[稽核](audit.log) 為 29 個主目錄劇本，未計補充篇。
- 重跑 `NODE_PATH=$PWD/tools/browser-tests/node_modules node game/build_map_bridges.cjs --passages`，對照封存提交，653 項 crossings 及 283 項 control 完全相同，只有 map-realms.js 的來源指紋更新。無新路線或地理變動。
- 具備專案瀏覽器依賴時從根目錄執行 `bash tools/court-558/verify.sh`。基準輸入可用 `git show e75e9d89:路徑` 逐檔計算 SHA-256。從根目錄執行 `shasum -a 256 -c docs/verification/court-558/SHA256SUMS` 核對檔案。
