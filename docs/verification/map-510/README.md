# Map 5.10　漠北與貴霜擴圖、史事分鏡

[對照與門檻](plan.md) · [全圖](shots/desktop-all.jpg) · [貴霜](shots/desktop-kushan.jpg) · [漠北](shots/desktop-selenga.jpg) · [勘察圖](shots/west.jpg) · [史事索引](coverage.csv)

## 擴圖

沿用 5.07 的 38 點及 8 片牧區，北、西各延伸兩列。世界原點維持 72°E、50°N。實機 X = 26 × (經度 − 72)，Y = 30 × (50 − 緯度)。左上角為 (−312, −300)。舊城、航路、劇本與存檔座標沿用原值。商路、季節通道和渡點為地形推定。新增的七城、一據點、兩營、四處牧地僅作地理標記，未新設可選勢力、行軍邊或政治歸屬。

原 144 張核心圖塊雜湊維持，新增 52 張。每圖塊 2496 × 2400 另加四邊各一像素。196 張共 34944 × 33600。24 道新舊接縫平均 RGB 差 7.70，76 道擴區內部接縫為 8.49。首版使用 1:50m 河湖，檢出近代水庫後改採 1:10m，排除標記水庫及艾達爾湖。高程與植被為現代替代資料。底圖河流概化後有兩處標記落水，鐵爾梅茲、鄂爾渾分開記錄原點、岸上顯示點。地理庫採 Map 5.02 的 1.5 倍水寬底表，增設六個 rim_ 圖層。史料出處、年代限制見 5.07 各點 refs 及新版勘察頁。

## 史事

在 108 幅基礎上新增 100 幅，另按舊圖更正第 12 組兵器。第 60 組原有白衣渡江保持，麥城獨立。跨劇本重述同一場景使用索引，輪播只排一遍。用於排序的月內字母及部分月份只供場景先後，不作史實斷代。原遊戲事件觸發不變。208 幅大圖均為 3840 × 2160 輸出，並非全為原生 4K。48 幅新繪來源 1672 × 941，53 幅既有事件圖 2172 × 724，來源檔與雜湊見 art.tsv，提示及本地原圖名稱見 tools/map-510/prompts.json。原始生成稿留在本地 generated_images，重新生成不保證逐像素相同，兩級遊戲成圖均隨版交付。

首輪手機日文檢出 191 年劇本七張圖僅五種短題，調整切分及專名。首次預期順序將長坂與江陵互置，校正後重測。桌面與觸控模擬均驗證 30 劇本、208 預覽，桌面 208 張放大，行動版抽驗四張。逐張輪播檢查含返回第一張，實鐘另取兩段。斷線後補跑桌面與地圖。證據見同目錄 TSV、JSON、日誌。

## 重算

依序備妥 Map 4.26、5.00、5.02、5.06、5.07 勘察及地形建置的快取，對照 inputs.sha256，從倉庫根目錄執行。原始套件沿用 tools/map-502/env.sh 的路徑。地形採秋季實機版，保留四季素材來源。重新編碼圖稿須按 art.tsv 備妥原圖，將 prompts.json 各項的 source 和 prompt 分別寫入 build/m510 下相同鍵的 .source 和 .txt，record-152 使用 maicheng 名稱。

```sh
source tools/map-502/env.sh
bash tools/map-510/render.sh
python3 tools/map-510/survey.py
python3 tools/map-510/catalog.py
node tools/map-510/art.cjs
node tools/map-510/check.cjs
node tests/test_remake_loading_cover.cjs
python3 -B -m unittest tests.test_remake_web_build
python3 -B game/build_web.py --output build/m426/site
python3 tools/map-510/atlas.py
python3 tools/map-510/gallery.py
# 分開服務 build/m503/public 和 build/m426/site
python3 -m http.server 8977 --bind 127.0.0.1 --directory build/m503/public &
TK2_STATIC_TEST_PORT=8976 node tests/browser_static_server.mjs build/m426/site &
node tools/map-510/check-atlas.cjs
node tools/map-510/live.cjs
node tools/map-510/map-live.cjs
```
