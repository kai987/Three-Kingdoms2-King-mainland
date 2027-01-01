# V3.7.7 事件油畫與同旬通報

[31 幅前後對照](gallery.md) · [逐圖清單](review.tsv) · [完整圖錄](../event-oils/gallery.md) · [名單與孕期](../family78/README.md) · [驗收計畫](plan.md)

## 防災整備

![防災整備](prevention-improved-1440-ja.jpg)

改畫工役在水閘旁立木樁、編枝條和砌石的過程。日光照到皮膚、濕木、粗布與石面，遠處的城牆與河道交代工程規模。取消舊畫面的告示牌、勾號和固定政權旗號。施工地與工役是通用的推演情境。

[直屏](prevention-improved-390-zh-Hant.jpg) · [窄屏](prevention-improved-320-ja.jpg) · [橫屏](prevention-improved-844-ja.jpg) · [孫劉聯姻](wedding-1440-ja.jpg) · [內政報告](domestic-report-390-ja.jpg)

## 同旬出生

![兩戶三名新生兒](child-birth-390-zh-Hant.jpg)

[桌面](child-birth-1440-ja.jpg) · [窄屏](child-birth-320-ja.jpg) · [橫屏](child-birth-844-ja.jpg)

截圖為測試家庭。每旬在家族結算登記子女後，以當時的父母與新生兒姓名記下一份本勢力通報。以子女居所或在世父母的現屬勢力判定。尚未入仕的配偶和孩子也能列名。多胞胎按出生次序列在同一戶。彈窗標題顯示總人數，名單在報喜對話之前。不另抽亂數。月初入仕和當旬出生可共用一次城池歸屬查詢，易主或下次結算重建。

同一輪收到的通知和仍在等待的通知，依回合、事件類別和專屬插圖合併，保留首見順序。同一事件已打開時可接收新項目。不同災種、不同工程及需要分別操作的抉擇保留各自畫面。玩家已讀完後另下的新命令仍回報結果。逐條回顧沿用既有記錄上限。觀戰不會自動收到其他家庭的出生通知。載入舊檔不補發已經過去的事件。

## 電腦版彈窗寬度

原本長文會壓低畫框，等比顯示時就在兩側露出底色。現在寬度依 3:1 畫幅與視口決定，遇到史料、出生名單、收成明細或工程預算會多留讀取文字的高度，長文可單獨捲動。1920 × 1080 下，防災整備的圖寬 1494 px，出生與婚禮圖寬 1320 px。另加左右各 3 px 邊框。原寸查看、手機直屏和矮橫屏沿用原設定。

[調整前](base-widths.jsonl)與[調整後](new-widths.jsonl)各有 160 筆，無缺對。使用兩套介面、中日文、防災、出生、婚禮、屯田工程與內政報告。每次開窗後連續切換八種視口，從 1024 × 540 到 3840 × 2160。單側空隙取（畫框寬 − 3 × 畫框高）÷ 2，負值記零。至少半個 CSS 像素的樣本由 122 降到 0，最大寬高換算誤差 0.015625 px。圖文無重疊，頁尾均可見。初測工程用錯事件欄位，未出現預期圖片，改用既有工程測試資料重跑。

## 原稿與驗收

- 以[諸葛恪圍新城](../../../game/assets/loading/history/record-183.webp)為準，檢視現有 259 幅。保留 228 幅，重繪 31 幅，另繪子女誕生。共 260 幅，含 93 組史事封面對照。防災整備等通用事件採匿名人物。孫劉聯姻參照劉備常服像及孫尚香武將像。當初婚禮試稿的人物過於年輕，另起一稿。政變未成的首次生成未取得圖片，改用閉門與未開簡冊的靜物構圖。
- [繪圖設定](prompts.json)列有共同提示、各圖內容與參照。所有原稿 2172 × 724，取景區均為整幅，無放大。沿用 cwebp 1.6.0、品質 94、方法 5、sharp_yuv。由[原稿歸檔](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/a9249c0d545fb81ea97878443631e54449e4e4c8)逐張復編，260 份輸出與[現用清單](../event-oils/manifest.json)一致。舊庫可回到 v3.7.6。
- [程式回歸](checks.txt)包含 40 項 Python 測試，以及事件、對話、美術和人物測試。兩戶同旬的測試在第一次構造時只更改婚期，與招親紀錄不一致，修正測試輸入後另發現入仕和出生各掃一次城池。改為共用索引後驗證只掃一次。相同旬重入不再產生子女與事件。另測他勢力、錯誤格式、存讀、語言切換、同類交錯到達與逐條回顧。
- [完整網頁測試](browser-suite.txt)用 Chromium 桌面與觸控模擬，涵蓋事件圖解碼、雙語史事、對話和讀檔。[自包含版](decode.txt)解碼全庫，另測 13 組災害、史事和工程。獨立插圖測試初次於第 7 組內政報告遇到彈窗關閉，等候字型後仍會關閉。停用測試頁中會再啟動一個事件控制器的 app.js，保留正式 GameEvents、樣式及圖片路由，31 幅的 70 組檢查通過。完整網頁測試照常啟動 app.js。
- 新增出生圖後以[兩套介面共 80 組](observations.jsonl)驗證 32 幅中日文彈窗、原寸及回顧。防災和出生分別覆蓋 320 × 568、390 × 844、844 × 390、1440 × 900 與 2560 × 1080。最後將出生名單移至對話前再跑全部組合。手機為 Chromium 視口及觸控模擬，未測實體裝置。
- [兩輪資源清單與建置摘要](builds.json)記錄待提交工作區建置當時的 HEAD 和實際內容雜湊。首次 7,592 張，新增出生後最終 7,593 張。只更換事件集合版本。最終從 [CDN 下載結果](remote.json.gz)逐項核對位元組、SHA-256、CORS、快取和格式，[零失敗、零重試](cdn.txt)。另驗證 1,137 個本機資源路徑。自包含和 CDN 版本均保留相同畫質。

## 重驗

專案根目錄使用 Node 24、Python 3.13、cwebp 1.6.0 及專案鎖定的瀏覽器依賴。建置指引見[圖像發布](../../../tools/cdn72/README.md)。原稿分支只存 PNG，勿合入遊戲。

~~~sh
git fetch origin codex/oils79-validation-archives
mkdir -p build/oils79/all
git archive a9249c0d545fb81ea97878443631e54449e4e4c8 | tar -xf - -C build/oils79/all
node tools/event-oils/encode.cjs --check
node tools/event-oils/encode.cjs --replay build/oils79/all
npm install --prefix build/oils79/tools --no-save sharp@0.35.6
NODE_PATH="$PWD/build/oils79/tools/node_modules" node tools/event-oils/trace.cjs build/oils79/all
python3 -B game/build_history_arc.py --check
PYTHONPATH=source:tests python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries test_remake_households test_remake_events test_remake_family_ai
for t in events dialogue survey_art loading_cover map_disasters economy_supply_events portraits portrait_eras imperial_portraits
do
  node tests/test_remake_$t.cjs
done
python3 -I -S -B game/build_web.py --output build/oils79/checkfit
python3 -I -S -B game/build_web.py --cdn --output build/oils79/fit
node tools/cdn72/check-routes.cjs build/oils79/fit
node --use-system-ca tools/cdn72/audit.cjs build/oils79/fit/runtime/art.json build/oils79/remote.json
tools/browser-tests/node_modules/.bin/playwright test --config docs/verification/oils79/playwright.config.mjs -g 'published event backdrops|dialogue exchanges and dated|Dong Zhuo relocation' --workers 2
(cd docs/verification/oils79 && shasum -a 256 -c SHA256SUMS)
~~~

以 TK2_STATIC_TEST_PORT=19183 node tests/browser_static_server.mjs build/oils79/fit 啟動，另開終端執行 node tools/oils79/browser.cjs。自包含版以 19185 埠服務 build/oils79/checkfit，執行 node tools/event-oils/browser.cjs http://127.0.0.1:19185/Three-Kingdoms2-King-mainland/ build/oils79/fixture。


桌面量測使用同一版測試腳本。以 55413ce75 的 CDN 建置作對照，另開 19186 埠。下列兩次輸出分別對應 base-widths.jsonl 和 new-widths.jsonl。

~~~sh
node tools/oils79/browser.cjs http://127.0.0.1:19186/Three-Kingdoms2-King-mainland/ --baseline
node tools/oils79/browser.cjs http://127.0.0.1:19183/Three-Kingdoms2-King-mainland/ --measure
~~~
