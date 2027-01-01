# 依地圖實繪密度選圖

在 `codex/lod69` 與 V3.7.2 主線 `ddcc1543c321f3b4d241e28197220cb702022c65` 比較。[主計畫](plan.json)、[手機計畫](phone-plan.json)、[總覽切換補測](window-plan.json)、[互動補測](interaction-plan.json)及[原始樹物件](inputs.txt)記錄各階段條件。保留原 GIS、歷史分期、地表、城點、操作區、戰役、存檔和 3200% 上限。

## 畫面與來源

螢幕橫向像素取 SVG 的 getScreenCTM().a 乘裝置像素比。實繪密度取該矩陣係數乘地表畫布寬，再除以畫布顯示寬。SVG 直接顯示總覽時 drawn 記為 null。來源密度從實際使用的 WebP 尺寸扣除切片外沿計算。顯示的像素超過來源時由瀏覽器插值，並不會產生新的紋理細節。

[Apple 技術規格](https://www.apple.com/iphone-18-pro/specs/)列出兩款 460 ppi。以下採用 DPR 3 的 Chromium 矩形視口，Pro 為 402 × 874，Pro Max 為 440 × 956。橫屏對調寬高。這是瀏覽器模擬，未量測真機、安全區或瀏覽器工具列。全屏指遊戲全屏。單位為 3200% 時每地圖單位的橫向像素。[原量測](iphone-before.json)和[本次結果](iphone-final.json)涵蓋 100%、400%、800%、1200%、1600%、2000%、2400%、2800%、3200%。

| 機型與窗口 | 螢幕 | 舊地表畫布 | 新地表畫布 | 新圖檔 |
| --- | ---: | ---: | ---: | ---: |
| 18 Pro 普通直屏 | 13.50 | 11.10 | 13.50 | 12 |
| 18 Pro Max 普通直屏 | 14.82 | 11.10 | 14.82 | 16 |
| 18 Pro 直屏全屏 | 17.67 | 9.00 | 17.67 | 16 |
| 18 Pro Max 直屏全屏 | 19.34 | 17.69 | 17.69 | 16 |
| 18 Pro 橫屏全屏 | 12.53 | 7.14 | 12.53 | 12 |
| 18 Pro Max 橫屏全屏 | 14.26 | 7.29 | 14.26 | 16 |

地表將拖曳預留區、GPU 可用邊長、6144 像素及 900 萬像素限制一併計入，消除在 850 CSS 像素附近的預算跳變。其他圖層保留原預算。總覽每單位 0.5、1、2、3 像素，切片 4、6、8、12、16 像素。需求超過來源的 1.15 倍才升檔，回到相鄰低檔的 1.13 倍再降。視窗按最壞位置估算不超過 16 格時，從 2 直接轉 4，避免小畫面載入整張 6K 總覽。保留前一張小總覽供全屏往返使用，離開 3 像素檔即不再保留該大圖。原圖上限及 GPU 受限仍用總覽的情況見計畫例外。

## 容量與取樣

四季共新增 2352 張切片和 24 張總覽，合計 754,829,516 位元組。全部由原始 16 像素切片與 3 像素總覽各自一次面積取樣，保留每邊一像素外沿。以 libwebp 1.6.0、品質 84 編碼。逐張解碼對照同尺寸未壓縮取樣，最低 RGB PSNR 28.5571 dB。此指標只量測壓縮誤差。原 8 和 16 像素切片另依前次清單複核。靜態包 [site.json](site.json) 含 9,479 個檔案，共 3,254,130,288 位元組，commit 欄是打包時的 HEAD。已對照包內 3,952 個總覽與切片的雜湊，開局只按需讀取。

下表按 12 種版面、141 個鏡頭比較。所有位置、視域、顯示尺寸、城點數一致，兩邊皆用切片時覆蓋格號相同。近景為至少 1200%，87 組全部有切片。視窗合計按各測點當下顯示的切片或總覽求和，重複觀看會再次計入。去重合計在每個版面內將各停點的總覽與切片檔名只算一次。兩者都未量測 HTTP 重試、快取命中或顯存峰值。

| 指標 | 正式版 | 本次 | 降幅 |
| --- | ---: | ---: | ---: |
| 全部測點顯示來源像素 | 3,301,430,536 | 1,417,835,720 | 57.05% |
| 近景顯示來源像素 | 1,101,697,736 | 839,654,312 | 23.79% |
| 近景顯示檔案 MB | 355.10 | 247.72 | 30.24% |
| 各版面去重檔案合計 MB | 279.49 | 254.30 | 9.01% |

檔案數量隨檔次增多，去重後共 134 → 340 個。部分版面走完全部停點用量上升。4K 全屏 150% 顯示縮放為 24.41 → 36.48 MB，18 Pro Max 直屏全屏為 24.97 → 27.88 MB。相同 4K 視窗在 2400% 時從 7.66 降至 3.54 MB，3200% 保留 16 像素原圖。390 × 844 DPR 2 普通窗口在 3200% 從 7.66 降至 1.97 MB。

## 試驗紀錄

- 初測可能在新切片就緒前讀取上一個畫布。保留 [初測](trials/base.json) 與 [手機初測](trials/base-phones.json)，排除這 87 筆，改等新畫布再重跑。正式比較各階段均為 141 組，沒有補值。
- V3.7.2 的 [主場景](control.json)、[手機](phones-before.json)、[高密度視窗](iphone-before.json) 為對照。只加分檔的 A 階段為 [主場景](result.json)、[手機](phones-after.json)、[高密度視窗](iphone-after.json)。
- [B1](trials/) 統一地表預算，發現浮點乘法順序在整數邊緣改變預留區，另有新目錄未匹配平滑顯示樣式。[B2](trials/B2/) 恢復乘法順序及平滑顯示。觸控專題切換仍有 3 張總覽產生 4 次回應的問題，去重後各視窗合計 316.87 MB。
- 最終 C 加入小視窗規則及總覽重用。[主場景](candidate.json)、[手機](phones-final.json)、[高密度視窗](iphone-final.json) 與 [4K 補測](panel.json) 分開保存。後者另有 30 個測點，不計入 141 組。重現 B2 時在獨立副本套用 trials/B2.patch。由 B2 分別套用 trials/A.patch 或 trials/B1.patch 可復原前兩階段的顯示邏輯。

## 操作與回歸

[地圖檢查](maps.txt) 46 支、[打包邊界](web.txt) 14 項、[桌機及觸控介面](browser.txt) 8 項通過。[場景](scenes.json) 包含 Chromium 桌機、觸控、停用 WebGL 及 WebKit 觸控，驗證道路關閉、水道、圖層對位、點城、上下文失效與 SVG 回退。[鏡頭復原](restore.json) 兩種裝置復位都未重新派發繪圖工作。

[三輪交替手勢量測](map.json) 在各視口各執行三組配對。1900% 拖曳後放手，再滾輪或雙指縮放，四個視口的拖曳 P95 中位數均為 16.8 ms，與對照相同。拖曳和縮放各寫入一次 viewBox。表中 FPS 以 36 幀除以間隔總和，在模擬環境只能比較相對變化。桌機仍略低於每秒 60 幀，手機超過每秒 30 幀目標。沒有真機耗電、溫度及記憶體峰值的證據。

| 視口 | 舊版 FPS | 本次 FPS | 舊版主線程 ms | 本次主線程 ms |
| --- | ---: | ---: | ---: | ---: |
| 1440 × 920 DPR 1 | 56.85 | 56.85 | 320.26 | 319.22 |
| 390 × 844 DPR 2 | 56.85 | 56.84 | 409.75 | 409.66 |
| 402 × 874 DPR 3 全屏 | 55.39 | 56.84 | 587.61 | 582.46 |
| 440 × 956 DPR 3 全屏 | 55.39 | 55.39 | 585.23 | 578.41 |

## 復算

在倉庫根目錄使用 Python 3.13、Node 24、已裝妥的 tools/browser-tests 依賴與 Chromium、WebKit、libwebp 1.6.0。沿用專案的 Web 建置環境與本機行軍核心。既有 8 像素資產依 [lod68](../lod68/README.md) 產生。重建新增衍生圖時，將 levels.py 的 verify 改為 build。

```sh
export B=build/lod69 D=docs/verification/lod69
mkdir -p "$B"
shasum -a 256 -c "$D/SHA256SUMS"
c++ -std=c++17 -O3 tools/lod69/resample.cpp $(pkg-config --cflags --libs libwebp) -o "$B/sample"
python3 tools/lod69/levels.py verify "$B/sample" > "$B/checked.tsv"
cmp "$D/levels.tsv" "$B/checked.tsv"
bash tools/map-545/check.sh
PYTHONPATH=.:source:tests python3 -m unittest test_remake_web_build.WebBuildBoundaries
python3 -I -S -B game/build_web.py --output "$B/final"
python3 tools/lod68/verify.py "$B/final" --assets-only
python3 tools/lod69/verify.py "$B/final"
tools/browser-tests/node_modules/.bin/playwright test --config tools/lod69/playwright.config.mjs --workers=2 --grep 'city road beds survive|map mouse/touch pan|Map 2.0 switches|pixel loading cover'
```

在獨立目錄準備對照版本，分別執行本機伺服器。對照使用 18983，本次版本使用 18984。保持兩邊都在開局選單，並在各版本自己的根目錄量測各自的檔案。對照版沒有 probe.cjs，可從驗收版本以絕對路徑呼叫該腳本。歷史 A、B1、B2 各自重跑時以相同順序保存三個檔案，依前述階段命名。先完成場景及建置檢查再單獨運行最後一行。

```sh
python3 -I -S -B game/serve.py --port 18984
# 在另一個終端設定同樣的 B，再執行以下量測
url=http://127.0.0.1:18984/
node tools/lod69/probe.cjs "$url" "$B/candidate.json"
node tools/lod69/probe.cjs "$url" "$B/phones-final.json" phones
node tools/lod69/probe.cjs "$url" "$B/iphone-final.json" iphone
node tools/gl61/scenes.cjs local "$B/scenes.json"
node tools/fast62/restore.cjs "$B/restore.json" "$url"
node tools/realm67/panel.cjs "$url" "$B"
node tools/gl61/map.cjs "$B/map.json" "$url" http://127.0.0.1:18983/ --phones
```
