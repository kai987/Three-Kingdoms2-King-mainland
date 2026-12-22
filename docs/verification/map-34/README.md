# Map 3.4　遠山、中原農田與分水嶺

對照版本為 f6de92efeeb3c2aa5c265b071b800296cb74172a，分支 codex/chibi-zhou-yu。[事前基準](plan.md)與[三張本機概念稿的摘要](concepts.sha256)固定本次範圍。原稿與完整截圖留在本機。遊戲縮放及平移共用離線產生的地形圖。沒有新增回合計算、行軍規則或存檔欄位。

## 實機對照

- 總覽沿用劇本勢力邊界與城池。近景在實際山脊後加遠峰，依高差在谷地疊薄霧，視野上緣的冷色隨鏡頭移動，位於地名和道路之下。自由平移仍看不到概念稿中固定的天空輪廓，城名密度也較高。
- 許縣一帶依高程和起伏增加低地的麥色，保留田埂與林蔭。江陵一帶增加河灘碎石與岸坡明暗。城牆下補土台、牆影和灌叢，保留西南向城門與原有圖示。
- 陰山北側減少深綠植被，增加灰褐色山石和短草。東部林區及河谷保留綠色。分區參考[全國生態功能區劃](https://www.mee.gov.cn/gkml/hbb/bgg/201511/W020151126550511267548.pdf)，只作地貌美術區分。舊四季圖隨底圖更新校驗值，仍停用。

[取樣](colour.cjs)統計相同視框的完整畫面，含文字和旗幟。金色取 R > 145、R > 1.08G、G > 1.65B，綠色取 G > R+5、G > B+10。這些比例只反映画面的用色，不能換算成耕地或植被面積。

| 視框 | 3.3 | [初繪](first-colour.json) | [定稿](colour.json) |
| --- | ---: | ---: | ---: |
| 許縣金色 | 5.04% | 7.72% | 7.93% |
| 陰山北側綠色 | 25.72% | 1.94% | 4.20% |
| 東部林區綠色 | 18.28% | 17.56% | 18.03% |

初繪的乾山紋理重複、石面過亮，第二次調整山形大小和碎石明度。[七對主畫面](captures.json)和[八對水系畫面](rivers.json)均配對成功，城池點選區及水路圖形摘要一致，陸路筆數相同。52 塊圖的 [84 條接邊](seams.json)無透明縫，最大平均通道差 4.3647。

## 水系與通行

從地理建置函式記錄 265 筆區域水線及 167 筆在全域外圍有取樣點的具名水線。包含重複筆畫，湖面另由多邊形繪製。沿線每一圖上單位取樣，比對 [HydroBASINS](https://www.hydrosheds.org/products/hydrobasins) v1c 第六級流域的 MAIN_BAS。來源為 HydroSHEDS，Lehner 與 Grill（2013）。[舊版](before.jsonl)與[新版](after.jsonl)都沒有整筆無匹配的水線，局部無匹配點以 0 保留。另有 99 筆航道描線，[舊版](before-retrace.json)與[新版](after-retrace.json)在水線以外新增的 8 格位置完全相同。

以八鄰格篩查不同主要流域的相接筆畫，[原始候選](before-contacts.jsonl)有 99 對，[改後](after-contacts.jsonl)有 90 對。依名稱初分為 51 對既有航段、10 對黃淮古道、6 對歷史渠道、1 對靈渠、14 對河口及支汊、8 對外圍三角洲。候選含同一河段重描及不同出海口，不能用總數差推斷錯接條數。保留現代流域和歷史水道的差異。高程回升數值受線段方向、谷地解析度影響，僅供排查。未逐段證明古河床位置，也未模擬水流方向。

以 Natural Earth 中心線及概化源頭調整 22 條支流，另收窄恩梅開江。大渡河與黃河上游、南盤江與金沙江、瀘江與鬱江、祖厲河與渭河原有共用水格，現已分離。另拉開圖們江與鴨綠江等相貼水道。大渡河接岷江，南北盤江匯入紅水河，參見[南京大學岷江考察](https://es.nju.edu.cn/huxiumian/5e/1d/c32452a482845/page.htm)及[望謨港匯流記錄](https://www.tongren.gov.cn/2022/1011/287560.shtml)。

[格網復核](waters.json)依序列出蘭伯特與全域等距投影兩種格網。13 對分水嶺筆畫的最短格心距均大於 √2。包含堵水三段與長江、以及試算時北盤江和赤水河的預防性檢查。另有 19 對應相接筆畫共用水格。貢江接贛江在區域圖共用水格，全域圖為水格共邊。上庸至巴東保留七行陸地，航線表無直接水路。

[首算](geo1.txt)誤選同名 Quan 水段並造成跨區長線，8 城與 34 路發生位移，停止採用。改以距紅水河河口最近者選段，限制折點間距。[第二次](geo2.txt)鬱林城仍遇水，繞開城址，鎖定原城址及八條道路的轉折。[第三次](geo3.txt)檢查源頭貼合與分水嶺後再作修正，以[第四次](geo4.txt)建置交付。

[路網比較](survey.json)逐項核對 160 城、615 條註冊路徑、錨點和對應表，均與對照版一致。顯示層重算 26 段陸路內部折點與國內城至沃沮一段路和橋，端點及道路連接不變。區域圖移除 1,629 格舊水面、新增 1,759 格。368 座橋變為 363 座，329 座線形完全一致。超過 6 圖上單位外的差異為 10 對道路取樣偏移，最大 0.387，未增減跨越。全域另有 41 條路上的 89 座橋。分區接壤組合由 551 增至 553，2,855 組顏色檢查通過。

[首次瀏覽器檢查](first-browser.txt)有兩例仍要求舊河床呈藍色。保留原水色門檻，改查新河床，舊點加驗陸色。[定稿瀏覽器](browser.txt)10 例、[桌面與觸控](controls.txt)、[建置與地圖回歸](checks.txt)及[本機對照頁](gallery.txt)均通過。29 個劇本合計 4,111 處城址、569 條路線、193 個河運段及 328 個海運段。

## 復算

在具備專案建置依賴和 Git 歷史的環境中，由根目錄執行。本輪使用 Node 24.22.3、Chromium 156.0.8078.4、Python 3.13。地理輸入摘要見 [map-source](../../../game/map-source/)，[幾何摘要](geometry.sha256)與[檔案摘要](SHA256SUMS)用於輸出核對。以下指令假設快取、工作樹及本機埠未被佔用。原始流域資料另下載，遊戲執行不依賴這些套件或網路。

```sh
export PYTHONPATH=source:game:tests
mkdir -p build/m34
git worktree add --detach build/m34/base-tree f6de92ef
(cd build/m34/base-tree && python3 -B game/build_web.py)
python3 -B game/build_geography.py build/m34 --fetch --check
python3 -B game/build_extent.py build/m34 --fetch
python3 -B game/build_land_chart.py --extent build/m34/extent.json --check
node game/build_map_bridges.cjs --geographic --check
node game/render_extent.cjs build/m34
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs build/m34/base-tree/build/web &
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
bash docs/verification/map-34/check.sh

python3 -m pip install --target build/m34/lib --no-deps shapely==2.2.0 pyshp==3.2.0
for f in as au si; do
  curl -fLsS -o "build/m34/$f.zip" "https://data.hydrosheds.org/file/hydrobasins/standard/hybas_${f}_lev01-12_v1c.zip"
  (cd build/m34 && unzip -qo "$f.zip" "hybas_${f}_lev06*")
done
bash docs/verification/map-34/water.sh
```

[取景腳本](capture.cjs)把成對的 PNG 保存在 build/m34。畫面取色附當次擷取的 SHA-256，重跑時以相同視窗、視框和取色門檻比對，避免將不同平台字型光柵差異當成地理位置差異。初次試算檔僅保留當時的診斷紀錄。自動復算適用於對照版與定稿。
