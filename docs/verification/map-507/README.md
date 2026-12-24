# Map 5.07　北方牧區、貴霜與開局勢力

[預先登記](plan.md) · [地名與時代依據](atlas/sources.html) · [漠北](shots/north.jpg) · [貴霜](shots/west.jpg) · [擴圖全覽](shots/all.jpg) · [座標](atlas/places.csv)

## 遊戲變更

以既有開篇畫的主角勢力為準。選單不再沿用上一局玩家或優先選蜀。按同一劇本可還原主角，切換全域保留手選。從指定分鏡進入仍保留該分鏡主角。日期決定君主，如 211 年馬超使用 ma_teng，279 年司馬炎沿用 wei。未改存檔、AI、人口、路線、遊戲圖幅或初始政治歸屬。

[舊版實測](before.tsv)每種圖幅各有 14 個歷史劇本不匹配，6 個假想劇本無誤。修後 [桌面繁中](after.tsv) 與 [觸控模擬日文](touch.tsv) 各跑 30 劇本 × 2 圖幅，120 次均通過。每次檢查劇本、圖幅、勢力單選框、預覽及主城焦點。另測保留手選與重選劇本。參考[赤壁](shots/after-mainland208-10.jpg)、[潼關](shots/after-mainland211-07-tongguan.jpg)及[原回歸](tests.log)。無未配對樣本。預設主角屬遊戲敘事選擇，並非歷史事件唯一的主角。

## 研究範圍

勘察圖以 208 年 10 月資料對照。地名、遺址、原遊戲位置和推定營地分列。38 點均在新圖陸域，21 點在舊圖外。經緯度反算誤差小於 0.000001 度，舊點平移誤差小於 0.0001 單位。8 片牧區中心均在面內且無面積重疊。30 劇本去重後 226 組城池位置僅彈汗山、鮮卑東庭兩處落入所屬預定區。這只驗證幾何，不證實控制權。事件年份選單只改解說，沒有製作實機圖塊或動態國界。詳見 [survey.log](survey.log)。

## 重算

從本次提交根目錄執行。實測 Python 3.13.16、numpy 2.2.2、OpenCV 4.13.0、Rasterio 1.4.3、Fiona 1.10.1、Shapely 2.1.2、Node 23.7.0、Playwright 1.64.1 及其 Chromium。使用專案原有的 tools/map-502/env.sh。若沒有瀏覽器依賴，按 tools/browser-tests/package-lock.json 安裝。外部檔案如有變化即停止比對，勿改用新檔冒充原樣本。

1. 執行 `docs/verification/map-507/replay.sh`。抓取 256 張數值地形和 3 組 Natural Earth 資料，比對 [259 筆雜湊](terrain.sha256)。重算底圖、面積、候選點和已保存的劇本結果，再執行回歸及 SHA-256 比對。地形顏色供勘察，未製作四季美術。
2. [地名輸入](../../../tools/map-507/gazetteer.json)保存 18 筆 Pleiades 原始代表點與來源網址。若要從 2026-12-21 版 [GIS 壓縮檔](https://atlantides.org/downloads/pleiades/gis/pleiades_gis_data.zip)重取，保存為 build/m507/pleiades.zip 後執行上述腳本，會先核對 [原檔雜湊](gazetteer-download.sha256)。上游會更新，預設直接使用已凍結欄位。授權和來源見 [製圖說明](atlas/sources.html)。
3. 遊戲以 `python3 -B game/build_web.py --output build/m426/site` 建站，將 8976 的 /Three-Kingdoms2-King-mainland/ 指向輸出。執行 `node tools/map-507/click.cjs` 及 `node tools/map-507/click.cjs --touch`。原版則另建工作樹於 plan 所記的基準提交，啟動其站台後從本工作樹執行 `PORT=替代埠號 node tools/map-507/click.cjs --before`。比對 build/m507 下的三個 TSV，執行 `python3 -B tools/map-507/results.py`。主角預期見 [cast.json](../../../tools/map-507/cast.json)，另由載入封面測試逐一核對開局君主。
4. 執行 `tools/map-507/preview.sh`，將 8977 根目錄指向 build/m503/public。開啟 /map507/，或執行 `node tools/map-507/check-atlas.cjs` 驗證兩種視窗。重跑截圖受環境影響，以原始結果、控制項狀態與地理數值為驗收準據。
