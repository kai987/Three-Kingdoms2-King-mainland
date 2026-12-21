# 戰役區域圖接縫複核

對照為開發分支的 `f23fc7c71d0d55f6060f733f9fea05b0acd59c83`。兩組使用同一套城市、道路、地形與鏡頭。網頁對照只替換 `map-realms.js` 和 `world-chart.js`。測試環境為 Node 24.22.3 與專案 Playwright Chromium，單工作程序。

## 檢查範圍與結果

對 29 個本篇劇本及 279 年補充劇本分別檢查域內與全域。每個城址必須落在本區，陸地面積按網格獨立重算後必須一致，重複查詢必須重用同一網格。域內每區須有單一外框。全域容許離島，檢查全域海面占用數、反向環和單格尖刺均為零。所有 60 組資料均配對完成，見 [對照](before.csv) 與 [修正後](after.csv)。

| 模式 | 累計城址檢查 | 反向環 | 單格尖刺 | 修正後同向附加輪廓 |
| --- | ---: | ---: | ---: | ---: |
| 域內 | 4,270 | 1,121 → 0 | 3,383 → 0 | 0 |
| 全域 | 5,890 | 2,205 → 0 | 5,940 → 0 | 每圖 26 |

數字按劇本累加，同一處可能多次出現。反向環按 SVG 控制多邊形相對最大外框的方向統計，用於篩查孔洞。尖刺表示某格有至少三條邊接觸同一個其他區域。這兩項指標無法窮盡所有視覺問題。全域水格使用域內地形重投影與域外道路地形各自的水陸標記。域內 CSV 的 sea 欄不適用，另由邊界回歸檢查原始覆蓋範圍不變。

208 年十月另以四向搜尋找出封閉空格，在瀏覽器用實際 SVG 的 `isPointInFill` 查每個格心。修正後以兩組座標聯集檢驗，要求每點恰好命中一區。

| 模式 | 修正前漏色點 | 修正後檢查點 | 修正後漏色 | 重疊 |
| --- | ---: | ---: | ---: | ---: |
| 域內 | 88 / 88 | 88 | 0 | 0 |
| 全域 | 1,488 / 1,488 | 1,491 | 0 | 0 |

全域新增 3 個待檢格心，已一起驗證。河湖保留底圖紋理並接受區域著色，人口密度仍排除水面。封閉且不超過 8 格的細小空洞只在描線時補色，不填入土地統計或行軍資料。海岸與離島保留自然凹凸。鮮卑東庭、湟中羌的範圍是遊戲地圖示意。這次未重新考證古代轄界，也未逐像素驗證所有縮放比例。

| 同一鏡頭 | 修正前 | 修正後 |
| --- | --- | --- |
| 巴東附近 | ![巴東原圖](core-before.png) | ![巴東新圖](core-after.png) |
| 上谷、漁陽以北 | ![北方原圖](north-before.png) | ![北方新圖](north-after.png) |
| 西平、湟中羌 | ![西平原圖](qinghai-before.png) | ![西平新圖](qinghai-after.png) |
| 敦煌、西域長史府 | ![敦煌原圖](west-before.png) | ![敦煌新圖](west-after.png) |
| 秣陵、吳 | ![吳原圖](south-before.png) | ![吳新圖](south-after.png) |
| 秣菟羅河網 | ![河網原圖](india-before.png) | ![河網新圖](india-after.png) |

## 復算

在專案根目錄依下列順序執行。瀏覽器基準會產生候選組使用的格心檔，兩次執行的截圖留在 build/atlas-fix 下。六組 Node 回歸、圖資重建核對、兩組瀏覽器採樣及桌面與觸控的全域切換、路線和存讀回歸均通過。

```sh
set -e
export PYTHONPATH=source:tests
p=build/atlas-fix
d=docs/verification/district-seams
base=f23fc7c71d0d55f6060f733f9fea05b0acd59c83
mkdir -p "$p/base"
for file in map-realms.js world-chart.js; do
  git show "$base:game/$file" > "$p/base/$file"
done
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B game/build_world_chart.py --check
for name in map_realms map_boundaries map_geography map_extent map_people world_chart; do
  node "tests/test_remake_$name.cjs"
done
node "$d/audit.cjs" "$p/base" > "$p/before.csv"
node "$d/audit.cjs" > "$p/after.csv"
cmp "$p/before.csv" "$d/before.csv"
cmp "$p/after.csv" "$d/after.csv"
python3 -B game/build_web.py --output build/web
cli=tools/browser-tests/node_modules/@playwright/test/cli.js
for sample in before after; do
  SAMPLE=$sample node "$cli" test --config "$d/playwright.config.mjs" --workers=1
done
node "$cli" test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'World campaign toggles districts'
```
