# Map 2.12 驗收

[玩法、地理資料與限制](../../map-212.md) · [凍結條件](plan.md) · [重跑腳本](verify.sh) · [檔案核對](SHA256SUMS)

## 實機畫面

[珠江口以東](pearl.jpg) · [河源與金城](yellow.jpg) · [淮泗航道](huai.jpg) · [勢力分界與金旋軍旗](realm.jpg) · [人口密度柱](columns.jpg) · [密度排行](density.jpg)

208 年 10 月以金旋開局，檢查勢力選擇及武陵旗字，切換日文再切回繁中。資源欄仍翻譯為資金，軍旗保留原字。測試透過地圖按鈕操作人口專題。截圖以 SVG 視窗框選各區，沒有改動地形、城主、人口或路線。

## 測量結果

- [圖面](audit.json) 與 [路網](geo.json) 使用同一個 1352 × 1024 投影。底圖為 5408 × 4096 WebP。原有 552 條路線保留，新增 12 條，422 條常規及 142 條探索路線全部配對。最終水陸分類的 346,112 個格心沒有差異。這項比對確認格網與壓縮後畫面一致，不能驗證古海岸的地理精度。
- [水路取樣](lanes.json) 針對每段已配準曲線，以每個世界單位至少四個取樣點檢查。328 段海路有 199 段改變投影，正反方向共用 62 段筆畫。109 條含內河段的路線和全部海路都沒有穿過乾地。計數按全目錄，單一劇本可見數量因年代、城址與探索進度而異。未配準對照是本次目錄的原始幾何，不能當成舊版實際畫面。
- [分區](areas.json) 在 29 份劇本中共計 4,053 個活躍城址樣本，全部取得正面積。同一組城址重讀回傳同一面積表，開閉城或更改座標觸發重算。加入 31 組區域分界控制線，河湖格不會被分界線覆寫。武陵常住 29,800 人，估算陸域 42,870 km²，顯示 0.695 人/km²。篩選勢力不改變柱高基準。
- [存檔](legacy.json) 對照 cf82a2fa 及 ad2e67f4 的 29 份劇本雜湊，另對照 7c1924cd 的 234 年劇本。以 234 年目錄逐月、雙向比對 30 條橋數改變的路線和 6 條測距改變的航路，864 筆舊行程報價全部復原。263 年遼東至東萊出發後匯入、重存、再讀，在途命令保持 59 日。舊 514 個斷路識別碼逐一比對原曲線及所屬路線，全部保留。新增 16 段碼頭接駁，合肥與譙共享的九江碼頭受同一次斷路影響。
- 234 年魏軍壽春至下邳水路 15 日，反向 21 日。使用 Python 和 Rust 實際下達壽春出發的調動命令，核對預覽、入列結果、匯入後的部隊命令。未逐一派出所有城際組合的軍隊。

[雙向查詢](directions.json) 在 234 年 2 月的魏軍開局，以 Python 與 Rust 各查 12 條新航路的雙向報價。22 個方向可直接選取。下邳至廣陵的接駁經過吳境，無盟約時兩個方向均受阻。控制測試只修改記憶體中的魏吳盟約，取得去程 14 日、回程 13 日，撤回盟約後同旬再次受阻。測試前後匯出存檔相同。

[定向回歸](tests.log) 通過 140 項 Python 測試、11 組 Node 測試與 26,933 組 Python 參考向量的 Rust/WASM 比對。外層 zsh 在跑完測試後寫入唯讀變數而報錯，已分別讀取本機及靜態頁面的 Playwright 結果，兩份均為通過且沒有失敗項。

## 初次失敗與複核

[初測記錄](attempts.log) 保留了小沛與下邳雙向的舊預期及斷路數差異。兩地陸路為 8 日加 2 處過橋，各 1 日，合計 10 日。更新斷路數時逐段核對舊識別碼，發現先按路線名排序會令合肥新線取得譙原本的碼頭編號。建表時先處理舊線，並加入雙線封鎖回歸。

[第一版格心抽樣](before-audit.json) 在史水源頭 (858, 456) 有一格壓縮後顏色接近陸地。修整河源寬度並加入沭水故瀆後，沿用原色差門檻複核。舊報價覆核由 34 條增至 36 條，第一次重跑時測試腳本仍以 816 筆為預期，得到 864 筆後以逐條目錄差異核對，再重跑驗證。一次瀏覽器啟動停滯，該次中止並保留記錄。最終 [實機測試](web.log) 使用單工桌面 Chromium，本機 API 1 項及靜態 Pyodide 網頁 4 項均通過。包括領域開關、行軍路徑、缺糧提示、密度篩選、取消及執行防疫命令。

## 重現方式

需要完整 Git 歷史、Python、Node、專案瀏覽器依賴、Rust 原生核心及 WebAssembly、WebP 工具。從提交根目錄依 [Map 2.11 建置說明](../map-211/README.md) 準備環境。可直接執行 `sh docs/verification/map-212/verify.sh` 核對提交內的成品並重算上述結果。若從原始圖層重建，依序執行以下命令。新增或重新測量的航段須重新產生相容資料。成品摘要保留建置時的父提交與各輸入雜湊。

```sh
export PYTHONPATH=source:game:tests
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
python3 -B game/build_map_relief.py
python3 -B game/build_atlas_water.py
node game/build_route_geometry.cjs
python3 -B game/build_terrain_art.py
node game/render_regional_map.cjs
node game/render_seasons.cjs
python3 -B game/build_road_atlas.py
node game/build_map_bridges.cjs --passages
python3 -B game/build_campaigns.py
node game/build_map_bridges.cjs
python3 -B game/build_map_presentation.py
python3 -B docs/verification/map-212/delta.py > source/remake/map_211_legacy.py
python3 -B game/build_web.py
```

[建置記錄](build.log) · [完整雜湊清單](SHA256SUMS)。未執行全量 CI、實體手機操作、長期平衡試驗或讀取玩家私人存檔。
