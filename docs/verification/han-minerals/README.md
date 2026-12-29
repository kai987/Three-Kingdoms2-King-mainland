# 漢末礦帶、燃料與伴生礦驗收

對照為 `codex/south-seas-minerals` 的 `625a2537ce6be1ac8bf46dd580cc00370ffea600`，本輪分支 `codex/han-mineral-belts`。[玩法、史料與參數](../../production-trade/minerals.md#漢末礦帶火井與石炭) · [燃料地圖](fuel.jpg) · [錫礦一覽](tin.jpg) · [石炭冶鐵](iron.jpg)

## 輸入與判定

沿用 184 年二月至 279 年十一月 30 期，普通及全域各一次，觀戰種子 18402，[開局規則](../map-567/rules.json)另設農政 5、官牛運輸開啟、產業 8。[場址表](../../../tools/minerals/sites.csv)保留原始參考經緯度。舊場沿用永久代碼，桂陽補記寶山來源。新增 25 處見[預期主管城市](expected.json)，其中龜茲煤鐵兩處限全域。現代礦帶與古代工場僅可作產區推定，沒有據此設定逐年開工。

| 項目 | 門檻與實測 |
|---|---|
| [投影及主管城市](survey.txt) | 88 處 × 30 期共 2,640 筆，網格與兩種投影均須在對應陸區內，缺失 0。入口偏移上限 3 地圖單位。新增最大偏移為麗水 2.358。全數 [25 個入口](land.txt)須通過底層水面覆核 |
| [舊局](baseline.txt)與[新局](openings.txt) | 普通 47 至 70，全域 63 至 88。60 組對照均通過。舊檔補場與新局的壓縮結果逐一相同，重讀後相同。各場無預採、無開工，逐城人口等於一般住民、各職業及可用人力之和 |
| [礦冶測試](mining.txt) | 26 項通過。含已採舊檔、殘缺存檔、易主、倉滿、汛期、265 年前後與非吳控制、缺料、用工及運單。一次預覽共用一份在途表。同旬連續結算兩次只執行一次採收，六場實產均吻合預計批次 |
| [其他回歸](regression.txt) | 128 項通過，另驗[事件](events.txt)、[軍議](strategy.txt)及[42 組地圖檢查](maps.txt) |
| [瀏覽器](browser.txt) | 184 年全域共 59 城 88 場，金屬 47 城 66 場、鹽業 15 城 18 場、石炭 3 城 4 場。火井兼列燃料和井鹽，伴生礦可按副產物篩選。繁中、日文、窄屏、入口定位及缺煤鎖定均通過。未更動修訂號，未見頁面例外或溢位。[打包紀錄](build.txt)的提交值為對照版，另列實測內容雜湊 |

初查桂陽鉛與銀標記重合，合用原場及儲量。麗水、宜陽初選入口在細水網內，改取同區乾格，保留參考經緯度。沒有移動河道、道路或疆界。[未配對原表](../../../tools/minerals/unmatched.csv)中鹽瀆仍在水格，其餘四處無轄地，[150 筆檢查](unmatched.txt)均不列入產量。舊檔首輪補場按附加順序寫入，壓縮對照不符，改用與新局相同的城市順序後重跑。僅升級完整舊表，保留既有開採進度。測試以未列出的閒置職種為零，日文介面按實際資金文字核對。

## 208 年十月武安至魏郡

[試算程式](foundry.py)與[逐段紀錄](foundry.txt)使用赤壁劇本全域曹操勢力。兩城沒有初始原料與工坊。用正式產業命令和戰略結算，隔離其他內政、戰鬥和 AI 行動。每旬另調一次結算確認無重扣。每筆採最低運費報價，無護送、無輔具，最長等候 18 旬，超時或庫存不符即失敗。

| 步驟 | 兩城合計支出 | 當段人力 |
|---|---|---|
| 武安西山勘煤、武安鐵山復礦、魏郡建一級工坊 | 開辦 240 + 480 + 150 金，工糧 90 + 360 | 趙郡起用 900 人。第 6 旬停已完工煤場，餘 600 人至第 12 旬 |
| 復工後下一次月採收 | 兩場共 7 金、20 糧 | 240 名礦工，各採一批後停工 |
| 兩批分運 | 每批 8 日、2 金，共 4 金 | 趙郡 30 名民夫，到貨後釋出 |
| 石炭冶鐵 | 1 金，10 日 | 魏郡 100 名冶工，完工後釋出 |

首批共 882 金、470 糧，扣除開辦與工程後，這條路線每批變動支出為 12 金、20 糧。實際入庫一批鐵材，沒有剩餘原料。日期和費用只代表該次隔離試算。未驗證長期物價、勢力勝率或全局產能，經濟試行維持預設關閉。

每旬人力先分配，工坊完工後於廿一日按月採收，再推進工程及實運。玩家與觀戰共用階段及完成標記。產地索引僅依城池集合快取，成本表按場址組合、汛期與吳鹽政條件重用。預覽和報價每次讀取當前歸屬、庫存、工程、在途、剩餘批數、資糧、人力及通路，作業後立即重查。

## 復算

使用含基準的 Git 副本，從根目錄執行。下例將舊版源碼放在獨立的建置目錄，不切換現行分支。使用本專案的 GIS、Node、Playwright 和 Chromium 測試環境。

```sh
d=docs/verification/han-minerals
b=build/han-minerals
base=625a2537ce6be1ac8bf46dd580cc00370ffea600
mkdir -p "$b/reference"
git archive "$base" source | tar -x -C "$b/reference"
test -e "$b/reference/game" || ln -s "$PWD/game" "$b/reference/game"
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/build/m325/node_modules" PYTHONDONTWRITEBYTECODE=1
PYTHONPATH="$b/reference/source:$PYTHONPATH" python3 -B -c 'import runpy,sys,remake; assert "reference" in remake.__file__; runpy.run_path(sys.argv[1])' "$d/openings.py" --baseline
shasum -a 256 -c "$d/baseline.sha256"
python3 "$d/openings.py"
node tools/minerals/survey.cjs --show
node tools/minerals/survey.cjs --unmatched
python3 "$d/land.py"
python3 "$d/foundry.py"
python3 -m unittest -v test_remake_mining
python3 -m unittest test_remake_industry test_remake_production_trade test_remake_strategy test_remake_southern_mission test_remake_southern_route_pairs test_remake_web_build test_remake_view_transport test_remake_browser_runtime
node tests/test_remake_events.cjs
node tests/test_remake_strategy.cjs
bash tools/map-545/check.sh
python3 game/build_web.py --output "$b/site"
(
  python3 -m http.server 8967 --bind 127.0.0.1 --directory "$b/site" &
  server=$!
  trap 'kill "$server"' EXIT
  PUNJAB_URL=http://127.0.0.1:8967/ node tools/punjab/browser.cjs
)
shasum -a 256 -c "$d/SHA256SUMS"
```
