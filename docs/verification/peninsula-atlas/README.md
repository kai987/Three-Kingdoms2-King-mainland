# 全域半島與正面人物驗收

基線為 c83711f2795570d5baac9efeb46209aa6c80275f。驗收只涉及全域戰役、人物與載入畫面。一般戰役不追加據點，歷史考證圖的兩種倭地假說維持原樣。推定的邊界、能力值、二十四秒輪播與人物服飾均為遊戲設計。

## 史料與推定

依[《三國志》卷三十](https://zh.wikisource.org/zh-hant/三國志/卷30)、[韓國國史編纂委員會三韓史料](https://contents.history.go.kr/mobile/hm/view.do?levelId=hm_003_0050)與[韓國民族文化大百科三韓條](https://encykorea.aks.ac.kr/Article/E0026922)，在狗邪韓國以外分列伯濟、月支（目支）、斯盧、東沃沮與東濊。漢江下游、天安、慶州、咸興與江陵都採候選區位，各時期政治關係有變，史料亦記沃沮受高句麗控制。可獨立操作的地方據點不代表各年均為獨立王國。遊戲中的統屬、虛構職官、音譯風格姓名及正面插畫均不作考古復原。能力取決於人物識別碼與職務，與面貌無關。

## 輸入、門檻與結果

- 逐一讀取二十九種開局，核對增加 47 城、42 個勢力、顏色、駐軍、資源與存讀。190 年與 208 年各另觀戰四旬。29/29 通過，原始輸出見 openings.jsonl。前期劇本未啟用帶方，故由樂浪連接伯濟。舊版全域存檔沿用舊路費、據點及初始能力。
- 208 年全域 189 個城心均在所屬區，每個 2 × 2 投影單元最多一個歸屬。共用界線反向閉合，人口圖按同一網格計算緯度修正面積。城市、投影和地形固定時只生成一次，易主只更新標色與標題。道路原始審查資料見 roads.jsonl 與 forks.json。依既有河湖遮罩對陸路與港口陸段取樣，31 條路線共 65 處通過河湖的橋段，各加一日。這是規則抽象，並非三國實有橋梁名錄。
- 三張新增原創場景與既有江景輪播。新人物採正面繪像，文吏依招募地抽取五對姓名和面貌，聘用後不隨遷調更換。220 位文吏、94 位全域武將、26 位烏桓與高句麗人物共 340 份相異 WebP。所有圖均經 Chromium 解碼為 224 × 224。五官、姿勢與衣飾採人工目視檢查。94 位全域武將的武力、智力、德行組合各異。
- Python 61 項、Node 七組、桌面 Chromium 兩項通過。輪播測試檢查漸變中點、循環、減少動態及經典封面切換。招募測試用固定缺員條件，檢驗候選、偽造肖像拒絕、扣款、錄用與重載。曾發現舊劇本缺少帶方、兩地姓名重複、馬圖拉河岸中心落空、舊震災測試只預期一條斷路等問題，修正後重驗。未做歷史確切疆界或人物真容認證。

## 重現

在根目錄使用專案的瀏覽器與 Web 依賴。修改幾何時先編譯 world chart，再編譯 land chart。橋梁在離線產製時按路徑及水域重新計算，執行期讀取常數。

```sh
export NODE_PATH="$PWD/tools/browser-tests/node_modules" PYTHONPATH=source:tests MARCH_CORE_BACKEND=python
python3 -B game/build_world_chart.py --check
python3 -B game/build_land_chart.py --check
python3 -B docs/verification/world-227/check.py >build/peninsula-openings.jsonl
diff -u docs/verification/peninsula-atlas/openings.jsonl build/peninsula-openings.jsonl
python3 -B -m unittest test_remake_world_campaign test_remake_coastal_passage test_remake_civil_staff test_remake_civil_portrait_static test_remake_portrait_static
for group in portraits civil_portraits events loading_cover map_realms map_extent world_chart; do node tests/test_remake_$group.cjs || exit 1; done
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --project=desktop-chromium --grep 'World campaign toggles|pixel loading cover'
python3 -B docs/verification/peninsula-atlas/faces.py
node docs/verification/peninsula-atlas/check-faces.cjs
shasum -a 256 -c docs/verification/peninsula-atlas/SHA256SUMS
```
