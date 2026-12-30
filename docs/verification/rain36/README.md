# 利漕渠、共用津口與颱風解旱

本輪以 codex/relief35-defense 的 0aef75173bf5a3faf4ccde4f29aa63151332c7f5 為對照。範圍與門檻見 [plan.json](plan.json) 和追加的 [canals.json](canals.json)。開發分支為 codex/rain36-ferries，實測原件放在 codex/rain36-ferries-validation-archives 同目錄的 archive 子目錄。從專案根目錄核驗 SHA256SUMS 和 archive.sha256。

## 地圖

- 圖中鄴至廣平這段在遊戲登記為利漕渠，213 年九月動工，十二月通水。[《三國志·武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記載引漳水入白溝。圖中的曲線是遊戲線位，不能據此推定遺址的精確走向。
- 10 條新鑿渠道使用 5.54 底圖渲染程式，按每世界單位 16 個像素、渠寬 1.85 單位產生各季河床。每次只加當期開通的增量，4 項疏浚沿用原水面。原始封存、永久水陸分類、GIS 河路、工期和航行規則不變。舊投影保留各自的圖。四季 40 份 WebP 隨實機與打包站點一起核對，原尺寸合成後 [28,008 個中心線採樣](water.csv)全部落在連通水面，無缺口。此檢查不涵蓋歷史線位的考古精度。
- 涪縣與陰平通往梓潼的路合用兩岸津口。跨 30 個日期的核心及全域等 120 組場景，檢查兩岸均在 1.5 單位內的鄰近渡口，9 條含變體的引道調整後無未處理近重複。原格網獨立檢查保留原有第 480 號路的 0.02068829 單位岸邊偏差，前後數值相同，無新增偏差。關路後水面連續。實機另驗兩套介面、冬夏、隱藏航道和勘察頁。
- 在驗收分支打開 archive/review.html 可同視角調節倍率。利漕渠對照取同一個 215 年八月開局。冬季另取 249 年一月核對季節，梓潼取 208 年十月。地圖入口為 /#map5=licao 和 /#map5=zitong。

## 颱風降雨

僅聯動天氣生效。玩家和觀戰共用產量結算入口。颱風到達本城當旬，依一、二、三級沖減先前尚存旱損的 25%、40%、55%，四捨五入至整個百分點。這是遊戲參數。每次經過只計一次，不回補官倉，不抵扣風害、洪水或其他災害。保留原存檔毛損和隨機序列，產量和視圖按本城至多六旬紀錄求淨值，沿用前月封頂後三分之一的遞延。每次讀取以當前月份、旬、災情與水利減損為準，不跨狀態快取。重讀、切換介面和存讀不會重複抵扣。

208 年十月開局、種子 10 的合浦，第三旬旱損 40%，次月遞延 13%。一級颱風緩解 3 個百分點，風害另加 6 個百分點，合計減產 16%。隨後洪水另加 22 個百分點，合計 38%。天氣等 78 項、經濟與打包等 61 項 Python 測試通過，地圖套件通過。整站打包 6,313 個檔案，bundle.log 的版本欄為打包時的基底提交，檔案內容含本輪工作樹。

## 開局錢糧

[明細](realms.csv)一行代表一個劇本、種子及至少十城的勢力。開局用現有規則重算 30 個全域劇本，種子 18402、20810。按城計軍民口糧與俸糧，現金僅除以月俸金。24 個月糧與 60 個月俸金是篩查線，未包含工程、軍費及其後收入，不能直接當作安全庫存上限。兩次開局各自重算相符。60 組與 relief35 既有五年紀錄核對，232 個大勢力樣本的首旬城數、錢糧全配對，無缺樣。第 36、180 旬和期間欠俸欄為既有觀戰結果，本輪未重跑五年，也未改開局數值。

- 含域外時，糧、現金覆蓋中位數分別為 34.14 和 106.89 個月，207 組同過兩線。排除域外後為 30.97 和 108.30 個月，172 組有 147 組同過兩線。該 147 組中，既有紀錄有 118 組一年後現金減少，五年內 10 組發生俸金缺口，3 組發生俸糧缺口。
- 279 年十一月晉（資料鍵 wei）116 城，約 16 萬金、629 至 632 萬糧。巴東、廣陵、合肥、汝南、弋陽各 26 萬糧，單城有效倉容 14 萬，合計超容 60 萬。晉襄城、吳毗陵初始錢糧皆為零。優先在各自勢力內按本地需求與運力分配，保留駐軍和前線儲糧。改值仍需另做成對長期測試。

## 重現

需專案 Python 依賴、Rust 行軍核心、Node、sharp、Chromium、tools/browser-tests 內的 Playwright 和勘察頁的 owners.js（tools/shore/openings.py）。下列路徑為本地驗收配置。重製水面另需 clang++ 與 [5.54 地形工作檔](../map-554/)，以 renderer.sha256 校對暫存原料後才執行 node tools/rain36/render.cjs。檢查已交付的水面不需要重製。測試時另開本機服務 python3 -I -S -B game/serve.py --port 8879。

~~~sh
export PYTHONPATH=source:tests:build/perf31/pydeps PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
export NODE_PATH="$PWD/build/m325/node_modules"
B=build/rain36 D=docs/verification/rain36
mkdir -p "$B/old"
shasum -a 256 -c "$D/physical.sha256"
bash tools/map-545/check.sh
PYTHONPATH="$PYTHONPATH:build/han-autonomy/gis" python3 tools/rain36/roads.py
python3 -B game/build_web.py --out "$B/site"
node tools/rain36/verify.cjs > "$B/water.csv"
diff "$D/water.csv" "$B/water.csv"
node tools/rain36/live.cjs
python3 -m unittest -v test_remake_linked_weather test_remake_disaster_response test_remake_disaster_costs test_remake_regional_hazards test_remake_historical_disasters test_remake_irrigation test_remake_world_climate test_remake_island_weather test_remake_army_ration_budget test_remake_rain36
python3 -m unittest -v test_remake_web_build.WebBuildBoundaries test_remake_relief35 test_remake_grain_relief test_remake_public_granary test_remake_grain_rotation
git archive a4fab7a7a0c744fb23f320449b8771d174b4c592 docs/verification/relief35/archive | tar -xf - -C "$B/old"
for s in 18402 20810; do python3 tools/rain36/opening.py "$B/opening$s.json" "$s"; done
python3 tools/rain36/review.py "$B" "$B/old/docs/verification/relief35/archive" "$B/realms.csv"
diff "$D/realms.csv" "$B/realms.csv"
~~~

### 停止與重驗

初次跨種子比對誤用同一份開局，184 年二月漢的 839010 與 838686 不符即停止，已分種子重建。初次天氣測試引用不存在的 military_budget 測試模組，修正為 army_ration_budget 後重跑。津口夾具曾關閉投影，改成開啟投影並分測兩種範圍。實機初查混用了航線和河床標記，重試中又遇到全螢幕按鈕切換，改核對實裝河床與圖層後重跑，見 live-final.log。失敗紀錄不計入通過數。
