# Map 2.11 水路與國號旗

[基準與目標](plan.md) · [輸入與結果雜湊](SHA256SUMS) · [環渤海實機圖](north.jpg) · [臺灣周邊實機圖](islands.jpg)

## 遊戲設定與依據

[航路表](../../../game/config/maritime-211.json) 增加 9 條內河與 22 條海路。29 個劇本沿用原有城池開放條件。含探索路線共 546 條，較基準 515 條增加 31 條。海船從建業經長江口到遼河口後溯河抵襄平。遼東通樂浪、帶方，濟南從黃河出海，下邳從淮河出海，琅琊接沂水下游。建安經閩江出口，北通會稽、吳郡、建業與遼東，南通南海、合浦、交趾。不同航線共用環渤海沿岸節點及河段。

- 吳遼通使、東萊渡海參考[吳主傳](https://zh.wikisource.org/wiki/三國志/卷47)和[魏書卷八](https://zh.wikisource.org/wiki/三國志/卷08)。白溝、平虜渠及泉州渠參考[武帝紀](https://zh.wikisource.org/wiki/三國志/卷01)，按年簡化為 204 年初、206 年初開放。另參考[淮河故道](https://zx.huaian.gov.cn/col/14169_262675/art/17013600/17024315120470p93OQNX.html)及[閩江流域](https://www.fuzhou.gov.cn/zgfzzt/zjrc/qhyg/202509/t20250925_5083026.htm)。具體河槽、停靠點、可直航的城市組合與航速均為遊戲設計，沒有逐段史實保證。
- 三處未具名島影按[澎湖](https://www.penghu.gov.tw/ch/home.jsp?id=10161)、[小琉球](https://www.dbnsa.gov.tw/zh-tw/Attraction/articles?a=142)及巴丹群島處理，保留 17、3、19 格陸地作可辨識符號。群島有合併與放大，未按真實面積等比繪製。
- 軍旗依勢力與遊戲年月決定。高句麗、烏桓常用高、烏。參考[袁術傳](https://zh.wikisource.org/wiki/三國志/卷06)、[文帝紀](https://zh.wikisource.org/wiki/三國志/卷02)、[先主傳](https://zh.wikisource.org/wiki/三國志/卷33)及[吳主傳](https://zh.wikisource.org/wiki/三國志/卷47)，遊戲設定 197 年 2 月起用仲、220 年 10 月起用魏、221 年 4 月起用漢、229 年 4 月起用吳。日期前沿用姓氏。之後換君主仍保留國號，未增設登基事件。

## 計算與實測

- 編譯時依水面、港口與航點求可共用海段，再把 630 種路線及繞行版本各自的橋位寫入[通行表](../../../game/config/route-passages.json)。變動水面、道路、橋或港口後須重建。每個路段實際通過的獨立橋位各加 1 日，每次陸水與河海轉換各加 1 日，連續同類航段免加。同向與反向分算內河時間。出發時計入行程與口糧，原有整備、季風與災害保留。讀檔不再次計時。
- [航道採樣](lanes.json) 將渲染線按每單位至少四次細分。281 段海路無陸地命中，91 條含內河的路線無乾地命中。[修正前](lanes-before-legacy.json) 有 8 條舊線擦岸，微調 5 處共用曲線後橋位計數未變。[橋梁](bridges.json) 共 205 處圖形，無過長跨水段。圖形含共用與背景筆畫，行軍只認實際經過的橋位。[底圖](audit.json) 以 5,408 × 4,096 WebP 檢驗 346,112 個格心，水陸誤差 0 格。
- [前版相容](legacy.json) 用 Git 逐一取出 29 份 Map 2.10 劇本，雜湊皆匹配，未配對 0。使用舊劇本與相容程式產生 263 年 5 月遼東至東萊的在途命令，兩次讀檔仍為 56 日，新命令 59 日。只重放這一條跨版本行軍。
- [定向測試](tests.log) 通過 Python 21 組 187 項、Node 19 組與 Rust/WASM 26,141 個比對向量。31 條新增與 3 條對照路線各跑兩個方向及 1、4、7 月，核對 Python 與 Rust、轉換次數及糧秣日數。234 年 2 月吳軍建業往建安實際出發及讀檔均通過。
- [瀏覽器與建置](web.log) 通過靜態版 10 項與本機服務 1 項，單一 Chromium worker，含模擬觸控。兩張圖由遊戲 SVG 切換視窗範圍截取。234 年 2 月吳軍建業到襄平預覽 18 段，陸、河、海、河、陸共轉換 4 次。逆季風下 221 日包含海行 201 日、內河 13 日、接駁 1 日、整備 2 日與轉換 4 日。此輪沒有調整季風倍率，未跑全量 CI、全劇本長期平衡或實機手機測試。

## 復算

保留完整 Git 歷史，在本次提交根目錄安裝專案 Python、NumPy、SciPy、dwebp、Node、Playwright Chromium、Rust 1.93.0 與 wasm32-unknown-unknown 目標。執行 `sh docs/verification/map-211/verify.sh` 校驗 SHA-256、復算三份 JSON 並重放定向測試。建置紀錄的 commit 是當時 HEAD，工作區內容以雜湊清單為準。原始設定有變更時依序重建。

```sh
export NODE_PATH="$PWD/tools/browser-tests/node_modules"
node game/build_route_geometry.cjs
python3 -B game/build_terrain_art.py
python3 -B game/build_map_relief.py
python3 -B game/build_atlas_water.py
node game/render_regional_map.cjs
node game/render_seasons.cjs
python3 -B game/build_road_atlas.py
node game/build_map_bridges.cjs --passages
python3 -B game/build_campaigns.py
node game/build_map_bridges.cjs
python3 -B game/build_map_presentation.py
RUSTUP_TOOLCHAIN=1.93.0 CARGO_BUILD_JOBS=1 python3 -B game/build_march_core.py
python3 -B game/build_web.py
```
