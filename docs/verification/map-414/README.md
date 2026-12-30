# Map 4.14 · 港城接駁勘察

執行 `docs/verification/map-414/replay.sh`，再用 `ATLAS_VERSION=414 PORT=8966 node tools/map-413/serve.cjs` 開啟 [漢中六城](http://127.0.0.1:8966/#han) 和 [燕趙齊魯](http://127.0.0.1:8966/#d22)。點港口或選路後按「定位」。藍綠線表示港路、金線表示城際路、紅線表示選定道路。岸邊至泊位的虛線只表示與水路銜接，遊戲水寬經過誇張，不能當作碼頭的工程長度。剖面及面板里程止於岸邊。GeoJSON 按 WGS84 輸出，port_road 與 pier 在岸邊共用端點，port 位於原泊位。過河沿用原 bridge 要素，港路 bridges 欄列出相應城際路鍵。

## 範圍與選線

- [凍結基準](plan.md) 用 208 年登記城址。漢中、葭萌、閬中（巴西）、西城用遊戲 map-harbour-data 的泊位，武都和梓潼沒有登記港口。D2-2 保留 4.12 的 15 處泊位，清河東西兩港分列。北海和遼西為海港。沿用 [4.13](../map-413/README.md) 高程、水岸及 56 條城際道路。為接上圖外的漁陽城，北側補充 114–120°E、40–41°N 的六幅 [Copernicus DEM GLO-90](https://registry.opendata.aws/copernicus-dem/) 與遊戲水面。新增區域未推定其他城際線。沒有改動戰役、水路、座標或遊戲渲染。
- 每區只計算一次坡度、相對高度、離岸距離、水深格距與路網索引。從泊位向四周尋找首次接岸格，僅採用連續通水的末段。在端點外加 70 格的視窗中，以八鄰域最小代價選線。坡陡、突起、過水或貼岸長行提高代價，既有路格代價乘 0.53，排除海面。出城共用段沿原折線，餘段受水岸約束平滑。按緯度換算里程，採用 120 點剖面。改動城址、泊位、地形、遮罩、城際線或代價時需重建。瀏覽器按區快取，互動不重新求路。
- 現代地表與遊戲岸線用於比較地形方案。港路、岸邊和橋位均待歷史考證。未據此更改遊戲通行條件。

## 核對與復算

[初版](first.txt) 在閬中末段誤切出 0.9 格短橋，限制末段連續通水後消除。用 `patch -o build/m414/trial.py tools/map-414/access.py < docs/verification/map-414/initial.patch` 可還原試算程式。試跑會覆寫本地輸出，須重跑終版。[逐港結果](results.txt) 的 km 含水面示意段，road 是到岸里程，shared 是其中共用里程，wet intervals 記錄途中過水段的格距。

[獨立核對](check.txt) 共 19 條，按逐條顯示值加總到岸約 717.7 公里，8 條共用出城段約 138.1 公里。沿陸路取 40455 點，未配對端點、未標記過水與海上陸路均為零。濟南及河間各沿用一處原橋。原城際幾何及橋渡不變。[瀏覽器測試](browser.txt) 覆蓋桌面與觸控模擬，另回歸 4.13，未實測手機。

macOS arm64、Python 3.13、Node 23、專案 Playwright。復算腳本驗證 [輸入及程式](SHA256SUMS)、[原始高程](tiles.json) 與 [輸出](outputs.sha256)，缺少上游資料時按版重建。共用檢視器已更新，4.13 原檔案雜湊請在凍結基準版本核對。地形、GeoJSON 與截圖留在 build/m414。

produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.
