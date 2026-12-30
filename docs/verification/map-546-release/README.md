# Map 5.46 合併前核對

[預定範圍](plan.md) · [本機檢查](checks.txt) · [地圖編譯](passages.txt)

## 戰場

弓兵在一發射擊中只建立一次存活部隊位置表。下一次射擊重新讀取移動、撤退及傷亡。單隊和兵種命令只改己方，缺逐隊指令的舊戰局補齊敵方。以種子 2026 逐案對照原射線迴圈，[4,096 次射擊](rays.txt)的目標一致，單位走訪次數由 922,935 降為 53,101。這項計數只反映射線查找。5.43 的早期驗收和雜湊保留當時版本，後續戰鬥、能力和主介面變動另見本版。

## CI

完整登記 224 個 Python 測試模組。以五次成功的 GitHub Actions 瀏覽器計時摘要復算，檔名為執行編號，原始摘要的雜湊見 [receipts.json](receipts.json)。前三次取各裝置各案例的中位數，後兩次單獨評估。新加入的野戰及攻城影格測試沒有校準樣本，沿用 120 秒預設值。每次、每裝置都核對分組前後清單完全一致。兩次保留樣本中，最重分片的用例耗時加總均值從 1,941,899 毫秒降至 1,718,139.5 毫秒，下降 11.5%。[各組回算](replay.txt)列出執行編號、裝置、案例數、原分配和新分配的最大分片毫秒數及無資料的案例。並行、排隊、啟動和網路時間另計。

首輪預檢攔下三個未登記模組和地圖來源變動。使用現有編譯器重建過河清單，確認只有 map-realms.js 的來源雜湊變化。射線測試修正上下方向的預期順序，保留遊戲原順序。重跑時指定專案 Playwright 和 CI 的 Python 搜尋路徑，排除製圖工具同名模組干擾。11 項指令及准入檢查、兩種裝置的分片發現和 33 項發行包測試通過。新戰場地形在瀏覽器 Python 包中按檔案逐位元組核對。故障修復後仍由遠端完整矩陣驗收。

在有完整歷史及已安裝鎖定依賴的專案根目錄復算。

```sh
d=docs/verification/map-546-release
node "$d/replay.cjs"
PYTHONPATH=source python3 -B "$d/rays.py"
NODE_PATH=tools/browser-tests/node_modules node game/build_map_bridges.cjs --passages --output build/check-bridges.json
python3 -B game/build_campaigns.py --check
python3 -B game/build_terrain_art.py --check
python3 -B tools/scenario-history/ruler_audit.py --check
sh "$d/check.sh"
```
