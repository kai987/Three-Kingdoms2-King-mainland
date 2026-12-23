# 地圖與換旬效能複核

原始門檻、改用士燮的原因及未完成紀錄見 plan.md 與 incomplete.jsonl。results.txt 只比較基線與最終版。route-only.jsonl 記錄只改通行集合時的獨立一輪，未與最終版混合。正式樣本 36 對，零未配對。固定種子只能驗證這兩條操作序列。士燮的差距小，可能落在計時波動內。GIS 數值只測再次建立交通圖層的 JS 時間，不包含首次進入、解析 SVG、繪製或載入圖片。每次成功提交 end_turn、ai、arrivals 各省 180 ms 的前端延遲，未計入 Python 計時。

重算使用庫根目錄，Python 3.13.16，地圖初測 Node 23.7，原生行軍後端。在同機另建乾淨的 59b05d688120e811806a7f1a67376d4723f9f042 對照工作樹。將本目錄中的 turn.py 與 map.cjs 複製到相同相對位置。兩邊執行以下命令，將對照版輸出存為 before.jsonl 與 map-before.jsonl，最終版存為 after.jsonl 與 map-after.jsonl。為免覆寫原始證據，請另開空目錄收集四個檔案並放入 compare.py，執行 python3 -B compare.py。只復核已存樣本則直接執行下列最後兩行。

```sh
v=docs/verification/turn-speed
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONPATH=source python3 -B "$v/turn.py"
node "$v/map.cjs"
python3 -B "$v/compare.py"
shasum -a 256 -c "$v/SHA256SUMS"
```

每次尋路開始時重建同盟、通行條約、事件及聯軍候選並檢查時效，只在這次尋路共用，易主或外交變動後下個命令立即讀取現況。GIS 在劇本、投影、有效城市、航線順序與方向、開通、發現或港口符號改動時重建。鏡頭跨越圖塊、切換投影或載圖失敗移除節點後重新檢查可見圖塊。

回歸指令如下。瀏覽器以 tools/map-426/live.cjs 所列站點、桌面及觸控視窗執行。初次 JS 回歸中舊測試缺少語系、年代與地景上下文，已補齊。Node 23 的兩項士兵圖片重建校驗未通過，改用 CI 的 Node 24 重測，保留圖片與原斷言。同步重算君主審計所記載的繁中語系雜湊。

```sh
PYTHONPATH=source:game:tests python3 -B -m unittest test_remake_ten_day_calendar test_remake_maritime test_remake_view_transport test_remake_supply_route_batch test_remake_diplomacy test_remake_logistics test_remake_battle_grid test_remake_treasures test_remake_map_military test_remake_march_preview
node docs/verification/turn-speed/map.cjs --check
node tools/map-426/runtime.cjs
for file in tests/test_remake_*.cjs; do node "$file" || exit 1; done
python3 -B tools/scenario-history/ruler_audit.py --check
python3 -B game/build_web.py --output build/m426/site
node tools/map-426/live.cjs
```
