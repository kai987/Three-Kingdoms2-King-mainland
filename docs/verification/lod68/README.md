# V3.7.2　三級底圖與地圖縮放

對照 `59802eb868363557d6836d8efe74d445641bd5ed`。本輪只變更底圖派生層、載入、繪製、鏡頭操作和相關驗收，原有季節圖與水陸格網保持不變。涉及前幾輪的地理和經濟改動見[西晉題名](../realm67/README.md)、[渤海航道](../bohai66/README.md)、[糧運](../grain65/README.md)、[河北河寬](../river64/README.md)。

## 素材和畫布

[事前門檻](plan.json)　·　[來源樹](inputs.txt)　·　[四季切片清單](tiles.tsv)　·　[4K 讀數](panel.json)　·　[最大倍率及邊界](limits.json)

- 每季 196 張，共 784 張。每張的內部由 2496 × 2400 取 2 × 2 像素平均，獨立保留外沿一個像素。連同外沿，原圖 2498 × 2402，中景 1250 × 1202。中景 WebP 相對縮樣後未壓縮圖的最低 RGB PSNR 為 30.10 dB。用兩者的同一窗口核對，保留原有圖塊座標、河海口門及四季水陸關係。切換不改變命中區或視角。
- 原切片共 1,070,286,356 位元組，中景共 279,599,286 位元組。中景取代同窗近景時，整套統計壓縮位元組減少 73.88%，解碼像素減少 74.96%。發布包會增加一套中景檔案。單局按需請求，不會預先下載全部切片。
- 1200% 或每單位達 5 CSS 像素時載入 8 像素中景，中景的估計地表密度超過 9.6 時使用 16 像素近景。從 2000% 起，密度門檻改為超過 8，最高 3200% 直接用原圖。預算按視口加拖曳緩衝區計。實際取樣還會受裝置及畫布單邊上限約束。桌面僅地形提高至 900 萬像素和單邊至多 6144 像素，路網等維持 450 萬，窄視口維持 230 萬。保留獨立紋理上限及 SVG 回退。

同一全域開局與焦點，3840 × 2160，Chromium 156 模擬 100%、150%、200% 顯示縮放，單位為每地圖單位的橫向像素。[上版資料](../realm67/panel.json)。檔案大小為視窗切片合計，未計網路標頭、快取命中或實際顯存峰值。只比較全屏相同視窗。分欄模式部分視口高度不同，保留原始量測。

| 全屏倍率 | 原圖 → 本次載入 | 原地表畫布 | 新地表畫布 | 同窗檔案 MB |
| --- | ---: | ---: | ---: | ---: |
| 200% | 總覽 → 總覽 | — | — | 無切片 |
| 1200% | 16 → 8 | 4.71–4.87 | 6.66–6.88 | 18.80 → 4.95 |
| 1600% | 16 → 8 | 6.28–6.49 | 8.89–9.18 | 6.44 → 1.68 |
| 2400% | 16 → 16 | 9.42–9.74 | 13.33–13.77 | 6.44 → 6.44 |

另以 150% 顯示縮放在 4K 全屏測得 3200% 地表畫布每單位 18.067 像素，原圖每單位 16 像素。再放大不會產生新細節。最高倍率驗收另含桌面、觸控模擬、邊角及回退。

## 小視口取樣補測

初次分級在 2000% 一律載入原圖。依[補測門檻](density-plan.json)將[原規則](limits-fixed.json)和[依密度選圖](limits.json)的 27 個鏡頭逐項比較。只改動 2000% 到 3200% 之間的小視口選圖，保留 3200% 原圖。四組換檔的四張切片合計都從 7,658,080 降到 1,968,334 位元組，解碼像素減少 74.96%。其餘 23 組使用相同圖檔，沒有遺失樣本或鏡頭差異。檔案大小按可見圖塊計，已快取時不需重新下載。

| 版面 | 2000% 地表取樣 | 2400% 地表取樣 | 3200% 地表取樣 | 三檔來源像素 |
| --- | ---: | ---: | ---: | --- |
| 1440 × 920 桌面分欄 | 5.99 | 7.19 | 9.59 | 8、8、16 |
| 390 × 844 觸控模擬 | 5.45 | 6.54 | 8.73 | 8、8、16 |
| 3840 × 2160 全屏，150% | 11.29 | 13.55 | 18.07 | 16、16、16 |

下方計時和上方 4K 比較為首次分級的記錄。補測後的功能測試另重跑地圖、靜態建置、打包瀏覽器及最大倍率檢查，原始計時沒有按檔案大小折算。以補測門檻內的對照提交執行該版 limits.cjs 可重建 limits-fixed.json。

## 操作

[三輪交錯操作](map.json)包含每次 108 個拖曳輸入、一次縮放和鏡頭還原。[連續縮放](gestures.json)從 1400% 起，連續 16 幀滾輪或雙指移動，計至手勢後 500 毫秒，含異步更新。兩者均以三輪主執行緒累積工作時間中位數比較。兩套手勢的測量範圍不同，各自配對。觸控用瀏覽器模擬，沒有實體手機、續航、觸控延遲或獨顯的測量。

| 視口 | 拖曳、縮放及還原 ms | 拖曳幀距 P95 ms | 連續縮放 ms | 連續縮放 viewBox 寫入 |
| --- | ---: | ---: | ---: | ---: |
| 桌面 1440 × 920 | 302.72 → 291.07 | 16.8 → 16.8 | 461.36 → 200.95 | 16 → 2 |
| 觸控 390 × 844 DPR 2 | 382.09 → 374.90 | 16.8 → 16.8 | 533.64 → 225.62 | 16 → 1 |

兩端拖曳幀率中位數約 58.4，桌面略低於 60 的目標。對照與本輪終點、縮放錨點及城市數一致。沒有未配對的正式手勢。首次啟動對照服務時舊埠占用，換埠後獨立目錄缺少原生核心。補上相同版本的核心後從新服務重跑。初次 Node 測試碰到瀏覽器物件不存在，補上無視窗的回退後重跑。

[原版](restore-base.json)與[新版](restore.json)均通過定位重用、還原和釋放檢查。[場景](scenes.json)涵蓋桌面、行動 Chromium、停用 WebGL、行動 WebKit、失去繪圖環境、道路開關、城市點選、主題及季節。[地圖組](maps.log)46 個腳本、14 項 WebBuildBoundaries 和[打包版四項桌面及觸控操作](ui.log)通過。核對 14 個原始地理輸入，全部近景與中景檔案已對照實裝及打包內容。沒有改動封存水面，本輪沒有重新考證河口。

## 復算

由專案根目錄執行，需 libwebp 1.6.0、C++17、Python 3.13、Node 24、tools/browser-tests 的 Playwright 1.64.1 與配套瀏覽器。先備妥對照和新版的本機行軍核心。另開兩個獨立服務，分別用 18982 埠執行上述對照提交的 game/serve.py、18981 埠執行本版。切片的 verify 模式不寫圖，build 會在指定版本的工作目錄重新編碼。地圖測量使用獨立的新局。

```sh
D=docs/verification/lod68
B=build/lod68-repeat
mkdir -p "$B"
shasum -a 256 -c "$D/SHA256SUMS"
c++ -std=c++17 -O3 tools/lod68/tiles.cpp $(pkg-config --cflags --libs libwebp) -o "$B/tiles"
python3 tools/lod68/tiles.py verify "$B/tiles" > "$B/tiles.tsv"
cmp "$D/tiles.tsv" "$B/tiles.tsv"
python3 -I -S -B game/build_web.py --output "$B/web"
python3 tools/lod68/verify.py "$B/web"
bash tools/map-545/check.sh
PYTHONPATH=tests:source python3 -m unittest test_remake_web_build.WebBuildBoundaries
url=http://127.0.0.1:18981/
base=http://127.0.0.1:18982/
node tools/gl61/map.cjs "$B/map.json" "$url" "$base"
node tools/lod68/gestures.cjs "$B/gestures.json" "$base" "$url"
node tools/fast62/restore.cjs "$B/restore-base.json" "$base"
node tools/fast62/restore.cjs "$B/restore.json" "$url"
node tools/gl61/scenes.cjs local "$B/scenes.json"
node tools/realm67/panel.cjs "$url" "$B"
node tools/lod68/limits.cjs "$url" "$B/limits.json"
```

## 遠端檢查補正

首次檢查 53042800100 在來源驗證時指出西晉字級修改後的 map-realms.js 仍登記了舊雜湊。執行 `NODE_PATH=$PWD/tools/browser-tests/node_modules node game/build_map_bridges.cjs --passages --output build/lod68/bridges.json`。對照 3965a48f6 的 game/config/route-passages.json，653 條過水統計、283 條通行控制逐項相同。唯一差異為編譯器登記的 map-realms.js 來源雜湊。使用工作流的 PYTHONPATH 重跑來源、翻譯、存檔、糧餉及歷史取證檢查，11 項通過。

第二次檢查 53043090531 通過道路前檢後，發現先前的渤海及糧運回歸尚未登記於封閉測試清冊。補入兩項 related 模組並保留全部原項目。分別設定 MARCH_CORE_BACKEND 為 python、rust 及 PYTHONPATH 為 source:tests，執行 `python3 -B -m unittest test_remake_ci_shards test_remake_bohai test_remake_grain_caravans`，兩端各 26 項通過。

第三次檢查 53043274934 在劇本屬性稽核指出原開局存檔摘要過期。以 Python 後端執行 `python3 tools/officer-placement/audit_campaign_stats.py` 重算後加 `--check` 驗證。相對 ecf74ba2b 的 docs/officer-stat-scenarios-v1.json，逐劇本只有 opening_save_sha256 更新，去除該欄後兩份 JSON 完全相同。歷史、君主、部屬、原始裝備和能力值檢查均通過，重新產生地圖錨點、顯示與翻譯檔案沒有差異。

第四次檢查 53044245935 中，涪陵接駁預覽原先要求大地圖有單一完全相同的 SVG 路徑。共用河段去重後，預覽仍畫整段，地圖已分配給多條服務。測試改為核對精確座標組成的每條無向邊。預覽不可為空，每段在大地圖上都要恰好出現一次。保留兩個港口、邊框、語言切換和實際發運 2,500 糧的核對。[桌面與觸控](final/wharf.log)均通過。此補正沒有改動遊戲程式或圖檔。

## 最終九輪補測

以 3877b907f 同一套遊戲程式和前述對照重跑首組三輪後，觸控合計耗時波動，依[補測設定](final/repeat-plan.txt)再加兩組三輪。保留全部九輪，使用合併樣本各自的中位數。[原始檔案](final/)可用 `python3 docs/verification/lod68/final/repeat.py` 復算[統計](final/paired.json)。最終 30 個 [4K 視角](final/panel.json)與原測相同，[四組瀏覽器場景](final/scenes.json)無錯誤。

| 版面 | 拖曳、縮放及還原 ms | 拖曳幀距 P95 ms | 連續縮放 ms | 連續縮放 viewBox 寫入 |
| --- | ---: | ---: | ---: | ---: |
| 桌面 | 294.41 → 284.78 | 16.8 → 16.8 | 478.92 → 200.64 | 16 → 2 |
| 觸控模擬 | 384.49 → 388.65 | 16.8 → 16.8 | 539.31 → 213.92 | 16 → 1 |

桌面與觸控模擬連續縮放主執行緒耗時分別減少 58.1% 與 60.3%。混合操作桌面減少 3.3%，觸控模擬增加 1.1%。兩者拖曳幀率中位數約 58.4，桌面未達 60 幀目標。手勢資料涵蓋瀏覽器工作量，未測量實機能耗。
