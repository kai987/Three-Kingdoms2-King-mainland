# Map 3.2　近景道路、兩岸與西南城門

[本輪計畫](plan.md)以 2d3ce764 為對照。復用 23a33f16 的四格城郭和四張 WebP，普通城在 SVG 內水平鏡射，其餘城門沿用原本朝左下的角度。現有季節蒙皮從地圖繪製中移除，保留日期、天氣、災害與陸地遮罩，待地圖定稿再另繪四季。

## 繪製方式

- 城池使用原有相鄰城池清單，在避讓前量取橫向、縱深間距。近景圖示與標籤使用同一比例，範圍為原近景圖示的 73% 至 109%。重建場景時隨生效城池、座標、等級、投影更新。只平移不重新計算。
- 近景按弧長重新取樣，以二次曲線連接緩彎。遇到共用節點分段，橋頭附近逐漸收回原路。只在首次進入近景時各掃描一次道路與橋樑。場景隨劇本、投影、路網改變而重建。退出近景或開啟路網即沿用原線。行軍、距離、存檔及回合結算未改動。
- 近景離線取樣水系，用三次樣條平滑河灣，按城址、橋位設定局部偏移。沿岸取用原有林地圖材，配合土石、淺灘、暗部與反光。全域和蘭伯特投影共用同一幅母圖。三幅遠景位圖及原有 13 項地理資料的 [SHA-256](geometry.sha256) 全部相同。
- 近景母圖仍按格網繪製。效果稿中為了構圖省略的城池和並行道路在實機仍然存在。全圖沿用同一組地形素材，無法逐座山峰對齊效果稿。

## 配對及修正

[實機幾何對照](captures.json)使用赤壁、魏、相同視框。總覽與蒼梧各 142 個城池目標、215 條陸路繪圖路徑、123 條水路、336 處橋。許縣與江陵各為 196、300、138、415。比較原始 SVG 資料，不包含近景裝飾曲線。四組配對，沒有遺漏。52 張近景圖共 82,560,536 位元組，最大單張 2,685,232 位元組。兩張沒有畫面差異。84 條[接邊](seams.json)均不透明，重疊處平均通道絕對差的最大值為 4.3022 級。

最初構建時查出外圍橋位已是廣域座標，停止重複投影並重新繪製。初版連續石岸過亮，改成斷續岩坡與灌叢。主幹道用 SVG 引用時，定義節點上的 CSS 曲線未完整反映到實機。改為獨立繪製近景主幹道。檢查桌面和觸控兩種投影下的實際筆畫、近景密度、縮小復原、勢力選取及戰局不變，見 [controls.txt](controls.txt)、[browser.txt](browser.txt)、[checks.txt](checks.txt)。

## 復算

沿用原有網頁建置環境和 Chromium 156.0.8078.4。從專案根目錄執行。已備妥格網快取可略過下載。若只需核對提交的素材，可從基線工作樹開始。

```sh
export PYTHONPATH=source:game:tests
mkdir -p build/m32
python3 -B game/build_extent.py build/m32 --fetch
shasum -a 256 build/m32/extent.json
node game/render_extent.cjs build/m32
git worktree add --detach build/m32/base-tree 2d3ce764
(cd build/m32/base-tree && python3 -B game/build_web.py)
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs build/m32/base-tree/build/web &
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
bash docs/verification/map-32/check.sh
```

## 色調參考

[取色結果](palette.jsonl)依序記錄原效果稿、3.1、3.2 的許縣和江陵。每列為分組、佔全圖百分比、平均紅綠藍值、最大與最小通道差的平均值。取亮度 20 至 205 的像素，藍比紅高逾 15 級的歸冷色，其餘按亮度分組。許縣冷色組通道差從 61 降至 47，效果稿為 45。江陵暗部的平均 RGB 從 (53,52,26) 變成 (44,57,34)，效果稿為 (44,57,43)。冷色組亦含旗幟等物件，兩處地貌及水域佔比不同，數值只供觀察。原概念稿與截圖留在本機，可用原檔復算。

```sh
node docs/verification/map-32/palette.cjs build/font-compare/show/landscape/{xu,yang}-map.png build/m31/{xu,yang}-map.png build/m32/{xu,yang}-map.png
```
