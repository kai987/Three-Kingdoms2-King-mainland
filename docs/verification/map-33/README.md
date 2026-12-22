# Map 3.3　上庸與巴東之間的分水嶺

本輪以 500c99fb 為基線，沿用[驗收基準](plan.md)。上庸的港點在漢水，巴東的港點在長江。原本航路表中兩城就沒有直達水路。舊堵水控制點投影後從長江內部起筆，導致遠近兩張圖均出現錯誤水道及多餘的地圖橋。

## 水系核對

按[湖北省水利廳的堵河流域說明](https://slt.hubei.gov.cn/fbjd/jcss/202309/t20230914_4839021.shtml)和[十堰的兩源記載](https://www.10yan.com/2016/1107/374743.shtml)，在山脊北側分畫西、南兩源，匯流後北接漢水。折點為畫面概化，未作三國時期精確河床復原。保留原長江及漢水航道、上庸陸上接駁與巴東北岸城址。首次重算時新露出的陸格改變了巴東定位及五條路徑。還原原城址後，巴東往涪陵的過江位置仍被自動西移，故保留舊橋頭控制點並重算。

[格網與橋位](survey.json)逐一比較 160 個城址、615 條底層路徑、定位點與全域路線。只在堵水附近將 23 格舊河床還原成陸地，新增 19 格水面。原地理圖層 369 座橋中 367 座位置及形狀一致，移除兩座舊橋，新增一座支流橋。這是顯示層的變更。原有行軍、過橋日數、劇本交通表及存檔算法未改動。水岸附近的分區顯示面積與文字避讓隨格網更新。

[取色核查](ink.jsonl)分別從等距及蘭伯特的遠景、近景 WebP 取樣，依序為分水嶺、漢水、長江。最初只統計藍色偏高的像素，第一輪近景等距圖仍有 140 個命中，超過原定十分之一。逐行檢視發現深色林蔭也常呈藍綠色。保留原藍色計數 blue，另列綠色通道至少 60 的水面候選 surface。兩者皆為輔助觀察，以七行完整陸地及航線回歸為連通性依據。

## 三張概念稿與實機

- 總覽調整勢力文字、金線與填色。保留全部劇本勢力及城池，分區和名稱多於效果稿。
- 許縣周圍增加山腳緩坡、城牆接地陰影及灌叢。近景土路調整彎度、邊緣和筆色。橋頭、岔路和端點保留原位。
- 江陵一帶增加岸坡凹凸、淺水反光和林蔭倒影。降低陡峭林山畫片的高度，依截圖參照選用既有山林圖材補山腳。第一版試繪的鏡射紋理令個別山峰對稱及村舍倒置，改用方向固定、邊緣銜接的地貌素材。細支流增加水面連續性。城郭仍為原版圖示，沿用西南向城門。
- 地圖能連續拖移及改變投影，沒有固定構圖的遠山天際線。山形和道路密度仍與概念稿有所差異。舊四季蒙皮隨底圖建置更新雜湊，繼續停用。

[實機視框](captures.json)保留總覽、蒼梧、許縣、江陵、上庸與巴東共五對。核對城市點選區、陸路與水路，分開記錄橋數。另見[桌面觸控](controls.txt)、[瀏覽器回歸](browser.txt)、[建置與路網回歸](checks.txt)及 [84 條接邊](seams.json)。原概念圖和實機截圖留在本機。

## 復算

在具備專案建置依賴、完整 Git 歷史與 Chromium 156.0.8078.4 的環境，自根目錄執行。已有固定摘要的格網快取可略過下載。格網輸入與輸出見 [extent.json](../../../game/map-source/extent.json)，近景圖層依賴城址、橋位及高程，僅在離線建置取樣。縮放、平移、選城不做水系或地形重算。

```sh
export PYTHONPATH=source:game:tests
mkdir -p build/m33/grid
python3 -B game/build_geography.py build/m33/grid --fetch --check
python3 -B game/build_extent.py build/m33/grid --fetch
shasum -a 256 build/m33/grid/extent.json
python3 -B game/build_land_chart.py --extent build/m33/grid/extent.json --check
node game/build_map_bridges.cjs --geographic --check
node game/render_extent.cjs build/m33/grid
git worktree add --detach build/m33/base-tree 500c99fb
(cd build/m33/base-tree && python3 -B game/build_web.py)
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8951 node tests/browser_static_server.mjs build/m33/base-tree/build/web &
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
bash docs/verification/map-33/check.sh
```

## 色調和資產

[許縣與江陵取色](palette.jsonl)沿用 [3.2 取樣程式](../map-32/palette.cjs)。六列依序為兩幅概念稿、兩幅基線實機、兩幅新實機。江陵冷色組的平均最大最小通道差由 43 至 46，與概念稿的 46 相同。許縣亮部通道差為 83，概念稿為 112，金黃田地在實機的佔比與強度仍有差距。分組包含旗幟及地名，明暗部比例受構圖影響。這些數字僅供觀察。

52 張近景圖共 81,881,074 位元組，最大單張 2,697,170 位元組，兩張圖與前版一致。接邊檢查中最大平均通道絕對差為 4.4155。五對視框均配對成功，無缺樣。上庸與巴東近景採全域戰役 2100% 縮放，中心 (986,550)，分別比較城池點選區 196 處、陸路 300 條及水路 138 條。兩次試繪的地理資料一致。
