# V3.7.0　地圖分層與換旬驗收

對照版本為 V3.6.0，提交 `579d8fe0f693ee784839e0776edf2849b7e74253`。本輪的[範圍與門檻](plan.json)沿用[換旬輸入](../perf60/plan.json)和[中期快照](../perf60/turn99.json.gz)，只比較此次變動。地理、分期、素材的樹識別碼見 [inputs.txt](inputs.txt)。儲存結構與遊戲規則保持原樣。

## 逐層改動

1. 依鏡頭和預留拖曳空間裁去遠處城池裝飾、圖示及道路子路徑。保留城池點選區和鍵盤焦點。遇到不支援的路徑指令，整條保留。
2. 從現有 SVG 讀取地形、區界、道路、航線、港口與軍隊清單。以圖幅、圖資網址、透明度及裁切範圍識別可重用的底圖，保留一張已合成的底圖。區界掩膜、航道黃虛線、路面圖案、文字、動態箭頭和互動仍由 SVG 維持。未建立另一套地理座標。
3. WebGL2 在單一繪圖環境按原始位置合成紋理。複雜線段先用 Canvas 2D 光柵化。合成結果透過 ImageBitmap 回傳原有圖層。緩衝區仍覆蓋畫面時可平移，超出即更新鏡頭。圖層改變或易主時丟棄舊畫面。失去繪圖環境、圖片載入失敗或裝置缺少必要功能會恢復 SVG。保留勘察頁的向量顯示。
4. 獨立地圖 Worker 承擔大圖解碼、路徑分段、可見範圍判定、上色和合成。同時只交付一個畫面，過期回覆即釋放。主執行緒仍負責讀取 CSS、互動、命中測試和場景更新。壓縮圖檔快取上限 24 MiB，小、大視口紋理快取分別為 72、144 MiB。此限額不含瀏覽器視窗、暫存解碼與合成器。
5. 沿用戰役 Worker，將多城官倉預測、雙向路段試算及大規模集結的尋路批次交給 Rust／WASM。預測按個別庫容、現糧、預約、收支和到貨重算。道路物理成本按當月與原始路段重用，分別處理兩個方向。月分、冰情、積雪、通行集合及路網不同時重新尋路。集結只重用同一批候選的路樹，不共用兵力、出征資格、決策或亂數。同旬後續命令會重讀已改變的城市與人員。沒有另設觀戰結算分支。

## 本機換旬

Apple M1 Pro、macOS arm64、Python 3.13.16。210 年 11 月開局及 209 年 6 月第 99 旬快照，皆為全域、普通、史實壽命、觀戰。每組分別起新行程，交替對照與候選的先後。每輪暖機一旬，取連續八旬的平均，再取三輪中位數。全程含命令、視圖及存檔序列化。48 對共 96 筆測量，逐旬核對含亂數的存檔和視圖 SHA-256，全部相同。[原始資料](turns.json)

| 情境 | 命令與視圖 ms | 全程 ms | 全程降幅 | 行程峰值 MiB |
| --- | ---: | ---: | ---: | ---: |
| 210 年 11 月 | 629.78 → 625.65 | 713.97 → 709.86 | 0.58% | 503.84 → 511.19 |
| 209 年 6 月 | 1031.55 → 943.05 | 1145.26 → 1055.58 | 7.83% | 561.17 → 510.34 |

兩情境等權平均由 929.61 降到 882.72 毫秒，減少 5.04%。完整 CPU 時間與記憶體符合 [plan.json](plan.json) 的限制，未達另降 30% 的目標。峰值包含啟動、載入與校驗。此處只驗證兩個情境，不外推到全部劇本。

## 地圖互動與畫面驗證

[每幀資料](map.json)使用兩個獨立 Chromium 行程。每種尺寸交替操作兩版，各三次。依序檢查 1、5、12、19、24 倍鏡頭，回到 19 倍，在 36 個動畫更新週期內送出 108 次指標移動，接著以滾輪或雙指縮放。以各輪的動畫更新間隔第 95 百分位取中位數。這裡的幀率由瀏覽器回呼時間推算，不代表實體螢幕的顯示幀率。

| 尺寸 | 拖曳回呼次數／秒 | P95 間隔 ms | 每次拖曳 viewBox 寫入 | 整組主執行緒工作 ms |
| --- | ---: | ---: | ---: | ---: |
| 1440 × 920 | 58.38 → 58.39 | 16.7 → 16.8 | 2 → 1 | 287.44 → 325.73 |
| 390 × 844，觸控 | 58.39 → 58.38 | 16.7 → 16.7 | 2 → 1 | 355.81 → 413.63 |

兩端的鏡頭、圖標計數、最終位置與縮放一致，P95 通過。桌面略低於 60，觸控模擬超過 30。拖曳回呼頻率幾乎持平。包含放手、縮放及回復鏡頭的整組 CDP TaskDuration 分別增加 13.32% 及 16.25%。每次拖曳少寫一次視口，仍需處理原有互動樹和額外圖層，不能據此宣稱整體操作變快。

[情境檢查](scenes.json)以 210 年 11 月進行。逐張比對快取前後底圖的 PNG 摘要，檢查路網隱藏道路後沒有殘留，航線仍存在。濾鏡作用下的底圖交由 SVG 顯示。另核對城池點選、軍隊圖層、切回勢力、兩套畫風、WebGL 環境遺失及停用加速。此輪只調整顯示，同版 GIS 的回歸輸出見[地圖測試](map-tests.txt)。另有 [Python、Rust 和 WASM 測試摘要](tests.txt)。

## 靜態網頁換旬

在 Chromium 156.0.8078.4 以同一份 209 年 6 月中期存檔連續推進六旬。每版分開跑一輪帶計時鉤子的階段分析和一輪沒有鉤子的實際換旬。後者從呼叫觀戰命令計至命令傳回，排除額外存檔檢查。兩次重跑、兩個版本、兩種視口逐旬核對存檔及視圖，結果一致。不同輪次的數值不能直接加減。[桌面樣本](desktop)・[觸控模擬樣本](touch)

| 視口 | 戰略 AI 平均 ms | 尋路平均 ms | 無鉤子整旬平均 ms | 無鉤子整旬中位數 ms |
| --- | ---: | ---: | ---: | ---: |
| 桌面 | 1211.5 → 1135.8 | 111.6 → 51.1 | 2147.83 → 2067.62 | 2132.05 → 2014.60 |
| 觸控模擬 | 1209.3 → 1138.7 | 112.7 → 50.0 | 2133.82 → 2147.87 | 2102.25 → 2084.85 |

整旬平均桌面省 3.73%，觸控模擬增加 0.66%。兩種情境的 AI 及尋路階段均有改善，觸控的整旬平均並未變快。短回放只能觀察這幾旬的差異。沒有把圖形模擬當成手機實測。

## 驗證環境與重算方式

依專案說明備妥 Rust 1.93.0、Python、Node 及 tools/browser-tests 的鎖定依賴，安裝 Chromium 和 WebKit。以下從儲存庫根目錄執行。瀏覽器載入既有的 209 年 6 月存檔。桌面換旬測試使用 Playwright 預設視口，地圖測試則為 1440 × 920。觸控測試使用 390 × 844、DPR 2、瀏覽器行動模式。這些是同台電腦的模擬測試，未測手機 SoC、記憶體壓力、溫升或耗電。

```sh
D=docs/verification/gl61
B=$(mktemp -d)
BASE=$(python3 -c 'import json; print(json.load(open("docs/verification/gl61/plan.json"))["baseline"])')
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust PYTHONPATH=source:tests
shasum -a 256 -c "$D/SHA256SUMS"
git ls-tree HEAD art game/assets gis | diff - "$D/inputs.txt"
python3 tools/gl61/verify.py
python3 game/build_march_core.py --check
node tests/march_wasm_parity.cjs
bash tools/perf60/check.sh
python3 -m unittest test_remake_seasonal_pay test_remake_command_books test_remake_hazard_marches
mkdir "$B/base"
git archive "$BASE" source game crates tools/web-runtime | tar -x -C "$B/base"
ln -s "$PWD/gis" "$B/base/gis"
ln -s "$PWD/art" "$B/base/art"
(cd "$B/base" && python3 game/build_march_core.py --check)
python3 tools/perf60/turns.py "$B/base/source" "$B/native.json"
PYTHONPATH="$B/base/source:$PYTHONPATH" python3 tools/perf60/turns.py save 1 "$B/mid.json"
```

按[網頁建置說明](../../web-deployment.md)分別建立對照與候選靜態包，置於同一個本機 HTTP 伺服器 18963 的 control 與 new 目錄。用兩個獨立終端執行 `python3 -I -S -B game/serve.py --port 18964`（對照根目錄）與 `python3 -I -S -B game/serve.py --port 18962`（候選根目錄）。量測時逐次執行，避免其他負載。

```sh
node tools/gl61/map.cjs "$B/map.json" http://127.0.0.1:18962/ http://127.0.0.1:18964/
node tools/gl61/scenes.cjs local "$B/scenes.json"
for device in touch desktop
do
  mkdir -p "$B/$device"
  if test "$device" = touch; then export TK2_PROFILE_TOUCH=1; else unset TK2_PROFILE_TOUCH; fi
  for arm in control new
  do
    node tools/browser-tests/profile-observer.mjs --decisions "http://127.0.0.1:18963/$arm/" 6 "$B/mid.json" >"$B/$device/$arm.jsonl"
  done
  python3 tools/perf60/web.py "$B/$device"
done
```

## 試跑和中斷紀錄

[試跑目錄](trials)保存初期逐旬資料、地圖和瀏覽器試驗。pilot、pilot2 為中間版本。第一輪完整換旬與其他作業並行，另作串行重跑，採後者為正式樣本。瀏覽器首輪及 second 的六旬均匹配，平均耗時增加 6.96% 及 4.12%，其後改用同畫面底圖快取。各輪分開保存。

地圖初次連線時對照服務尚未就緒，未採樣。早期在同一瀏覽器交替頁籤，出現圖檔解碼和記憶體汰換的長幀，保留 maptest、3、4、6。第七輪桌面完成，手機啟動因共用已進入觀戰的本機服務而中止。第八輪使用分開的瀏覽器，但鬆手後有額外重繪。之後改為保留視口仍適用的完整畫面。情境測試第一次被城市對話框遮住，第二次共用戰局導致手機無法回到新局。改用每例獨立服務，先驗證點選再關閉對話框。中止與未配對資料沒有補值。

第九輪增加短距離平移時的畫面保留及跨旬底圖快取。其後以樣式注入測試被本機內容安全規則擋下，未放寬該規則，改用實際 CSS 測量。最終版僅於拖曳時向外延展裁切區。情境試驗第三輪誤以為路網濾鏡下仍由 GPU 輸出底圖，第四輪發現 WebKit 的解碼可能超過固定等待時間，改用圖層就緒條件。第五輪發現 Chromium 的停用旗標未必會停用 Worker 內的 WebGL2，改由測試端令 Worker 建立該環境時回傳空值，另做獨立環境遺失測試。試跑期間的觸控對照因變更樣式沒有候選配對，已另存並重新測量。

## 路網篩選回歸

[第一次遠端驗證](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53001690385)的桌面及觸控 Map 1.2 測試指出，路網開啟時整層快取遮蔽了應即時切換的個別路段。已改為開啟路網時保留道路、河運、海運與津港的向量圖層，關閉後恢復分層合成。其餘場景、圖資與換旬運算保持原樣。桌面與觸控的原始情境測試各通過一次。增加獨立驗證，關閉道路時檢查路線隱藏且內河及海運仍可見。保留前次結果於 trials/scenes6.json。

補充的 36 旬測量詳見發佈附件。分批測量的觸控組在重啟測試服務前後出現差異，另以兩個獨立瀏覽器逐旬交替先後順序重算。兩組資料分別列出，沒有從分批結果扣除較慢的樣本。
