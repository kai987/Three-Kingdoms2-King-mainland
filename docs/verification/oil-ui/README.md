# 青金宮廷與歷史油畫

在選擇劇本或戰役地圖右上角按畫筆。按鈕標示當前畫風，點按一次切換，也可用鍵盤空格操作。「戰役規則」及「更多 → 介面與音樂」保留兩個具名選項。裝置保存手動選擇。預覽網址的 `#oil`、`#court` 僅在開啟時指定畫風。

| 對照 | 青金宮廷 | 歷史油畫 |
| --- | --- | --- |
| 184 年新局 | [全景](screens/1440-zh-Hant-court.jpg) | [全景](screens/1440-zh-Hant-oil.jpg) |
| 洛陽附近 | [近景](screens/1440-zh-Hant-near-court.jpg) | [近景](screens/1440-zh-Hant-near-oil.jpg) |
| 其他視窗 | [蘭伯特投影油畫](screens/1440-zh-Hant-lambert-oil.jpg) | [繁中手機](screens/390-zh-Hant-oil.jpg) · [日文手機](screens/320-ja-oil.jpg) |

## 四組畫面

1. [城池](screens/city.jpg)、關隘、港津、[礦鹽](screens/minerals.jpg)和[工坊](screens/workshop.jpg)。四階通用城池與三類港津共用舊錨點。地區專屬城港保留建築樣式，油畫模式調整色調。古道節點隨原有路網選擇顯示。工坊依特產與工藝篩選，圖示代表類別，是否投產仍看本城資料。
2. 山石、林冠、草甸、梯田、水光、雪峰採透明筆觸。等距圓柱範圍為左上角 (−312, −300)、2184 × 2100。蘭伯特圖按遊戲的逆投影與水系保護範圍另製 1352 × 1024。地貌按高度、局部起伏、既有底圖色相與水陸遮罩選取，並非逐田史料復原。冬季減弱暖色。關閉油畫後保留已載入的快取，首次以青金啟動不載入油畫圖集。
3. [軍情](screens/army.jpg)、運輸隊、軍船與商船。船隊仍按原有航段和冰情繪製，風景船隻不代表實際艦隊。運輸圖依當段陸、河、海切換。遠景縮減密集的軍事和工坊裝飾，保留統計條、礦種顏色及狀態。
4. [軍議](screens/council.jpg)、[命令](screens/confirm.jpg)、一般操作窗與[事件](screens/event-1440.jpg)。沿用原事件與定稿的綁定，標題、圖框、文字區和操作列隨主題切換。[手機事件](screens/event-320.jpg)與一般高度的桌面採圖文分區，工程估價與橫向短螢幕保留專用版面。未重畫整套事件原畫。

## 原稿和範圍

[計畫與門檻](plan.json)記錄對照提交、範圍及硬性門檻。開發分支為 `codex/oil-interface`。以專案《諸葛恪圍新城》和實裝通用城池為畫風與視角參照，使用內建圖像生成工具為本專案新繪四張[透明圖集](../../../art/oil-ui/)，未引入外部圖庫。建築、部隊、工坊各 1448 × 1086，地貌 1536 × 1024。[繪圖提示](../../../art/oil-ui/prompts.json)與原稿分開保存。圖像生成具有隨機性，重算從封存 PNG 及既有 GIS 資料開始。36 個單體按原像素裁出，另有 2 張地貌層，[尺寸與逐檔解碼](package.log)。原稿、稽核腳本、驗收截圖均不隨遊戲發佈。

## 驗收

- [切換](paired.json)涵蓋繁中及日文各三種寬度。逐項比對地圖視窗、區界、航線和城港變換，每一組含 270 條圖形記錄與 211 個城港引用。切換未發出戰役指令，未測得橫向溢出。桌面另測蘭伯特、近景、重載、直接預覽與偏好分離。
- [234 年 2 月全域蜀漢](campaign.json)核對 88 個礦鹽標記、228 個工坊標記、19 個造船點、3 個織錦點及 123 個有現役軍的標記。切換保留篩選條件和戰役版本。事件於 1440、390、320 三個寬度實測圖文重疊均為 0。陸、河、海轉運另以三段合成行程核對中點和狀態。這些數字只代表受測劇本。
- [地貌遮罩](relief.log)逐像素回讀兩層的透明度。兩個保護範圍均為 0 像素著色。[路網複核](roads.log)沿用既有 480 號線江夏共用津口的亞格容差，未新增例外。五條支流均通海。[實機地圖](maps.json)檢查道路開關、遼口、洛陽、東萊、廣域及手機等七個視窗。保留 [75% 共邊](../border-75/README.md)，沿用該版封存的 892 項輸入及 67 項派生檔案覆核。
- [前端回歸](node.log)含 120 支腳本，30 劇本的港標及城址資料由既有回歸檢查。地圖實機截圖採抽樣，未逐期逐城人工目視。另有 [軍議與六項打包檢查](council.log)、[Web 組建](build.json)、[存讀與觸控](static.log)及[事件資產](history.log)檢查。組建記錄的 commit 為測試工作樹當時的 HEAD，實際測試輸入以 SHA256SUMS 為準。
- 試跑時發現離線地圖測試沒有瀏覽器物件，船隻換圖改為可選呼叫。語系更新改由介面層觸發，以保留區域底圖的封存依賴。地貌初稿 14,080,394 bytes，最終廣域圖 2,566,354 bytes，另計小圖 745,276 bytes。

## 重算

工具版本為 Node 24.18.0、Python 3.13、Rasterio 1.5.2、NumPy 2.5.5、Shapely 2.1.2、libpng 1.6.58、libwebp 1.6.0。從根目錄執行，需已安裝專案瀏覽器測試依賴、GIS 套件與 C++17 編譯器。高程快取若不存在，先依[地形原料復算](../map-507/README.md#重算)核對 259 項原料並執行 terrain.py。稽核過程僅讀取現有底圖。

```sh
export PYTHONDONTWRITEBYTECODE=1
D=docs/verification/oil-ui
B=build/oil-ui
mkdir -p "$B"
shasum -a 256 -c "$D/inputs.sha256"
shasum -a 256 -c "$D/dem.sha256"
shasum -a 256 -c docs/verification/border-75/inputs.sha256
python3 tools/gis/physical.py before
sh tools/oil-ui/sprites.sh
sh tools/oil-ui/relief.sh
python3 tools/gis/physical.py after
python3 tools/punjab/check.py --roads
shasum -a 256 -c docs/verification/border-75/derived.sha256
python3 -B game/build_history_arc.py --check
python3 -I -S -B game/build_web.py --output "$B/web"
node tools/oil-ui/check.cjs "$B/web"
sed 's@../browser-tests/@../../tools/browser-tests/@g; s@build/m558/@build/oil-ui/@g' tools/map-558/playwright.config.mjs > "$B/playwright.config.mjs"
tools/browser-tests/node_modules/.bin/playwright test --config "$B/playwright.config.mjs" -g 'World campaign toggles districts' --workers=1
shasum -a 256 -c "$D/SHA256SUMS"
```

在獨立終端啟動 `python3 -I -S -B game/serve.py --port 18840`，再以同樣方式啟動 18841 測試用服務。戰役驗收會開新局。使用未進入戰役的全新服務執行每組測試。

```sh
node tools/oil-ui/verify.cjs http://127.0.0.1:18840/ build/oil-ui/accept-paired
node tools/oil-ui/campaign.cjs http://127.0.0.1:18841/ build/oil-ui/accept-campaign
# 重啟剛才的 18841 測試服務
bash tools/council-25/check.sh http://127.0.0.1:18841/ build/oil-ui/accept
```
