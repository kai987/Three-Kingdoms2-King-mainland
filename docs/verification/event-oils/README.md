# 事件橫幅驗收

V3.7.7 的[驗收、現行原稿與重放方式](../oils79/README.md)包含 31 幅重繪和新增的子女誕生。圖錄、manifest.json 和 provenance.tsv 已更新。以下保留上一輪的取樣和結果，重現舊版請先檢出 v3.7.6。

[本機圖錄](index.html)可在本機檢出後直接開啟，以事件名或檔名搜尋。[線上圖錄](gallery.md)可從程式庫瀏覽。[四種災害](disasters.jpg)從上到下依序為地震、海嘯、火災、洪水。[人物比對](people.jpg)每組依序是武將畫像、封面、事件圖。

## 對照與取捨

基於 `codex/coasts-and-caravans` 的 `c59b973af2e3fcbd71336ef672717dbcafeef453`。核對時遠端 main 為 `99a29041fdd73883d82abb06de1ca67969b1f343`。只改事件美術和呈現。保留封面、武將圖庫、劇本、戰役結算與存檔格式。

舊庫 252 幅成品都標為 2172 × 724，其中 67 個事件鍵播放時會改讀封面。檢索本機原稿與驗收資料夾，161 個符合比例與尺寸的 PNG 中找到 147 幅舊圖的對應原稿。縮至 42 × 14 RGB 比對，三通道平均絕對差小於 12 才列入候選，再看全幅構圖。105 幅無合格配對，含[舊工程圖集](../works2/banners.json)的 40 幅小裁區。其餘 65 幅來源未能確認，不能據此判斷全都曾被放大。以下按最終處置分組，每幅只計一次。

| 處置 | 幅數 | 驗收 |
|---|---:|---|
| 原生單幅沿用 | 109 | 比對原稿與舊版，保留組最大平均差 5.622。統一重新編碼 |
| 同事件封面參照重繪 | 93 | 從 67 組擴至 93 組。核對參照檔並排檢視場景、時令、人物與光色 |
| 其餘事件重繪 | 10 | 由舊事件的題材與造型另繪全幅 |
| 工程重繪 | 40 | 原生單幅，依地形與工法區分。舊裁切工具隔離到建置目錄 |
| 新增災害 | 7 | 海嘯、火災、山崩、泥石流、堰塞湖、土壤液化、震後疫病 |

全部 259 幅原稿與成品均為 2172 × 724，取景區從 (0, 0) 到整幅，不裁切、不插值。原稿、成品各自不得重複。初稿中 `chronicle-famine`、`historical-arc-wu`、`historical-arc-jlongxi` 未達尺寸時退回重繪。圖錄和截圖只用來預覽。

使用專案既有原稿與本輪 ImageGen 繪製的 150 張單圖，未引入外部素材。繪製參照為[《諸葛恪圍新城》](../../../game/assets/loading/history/record-183.webp)及[同一事件封面](covers.json)。[繪製記錄](prompts.json)保留 148 張的提示與參照，海嘯、火災兩張保留原稿，未保留逐字提示。`standard.png` 為畫風參照，`refs/` 下的鍵對應配對封面或基準版同名事件圖的解碼畫面。另按[人物清單](people.json)抽查 12 組面相與衣冠。場景中的人物造型以該年封面為先，未對遠景每張臉逐人鑑定。

## 彈窗與災報

首次播放、回顧、歷史抉擇、工程提案與竣工均從事件目錄取圖。原寸可拖動，短橫屏圖文左右排列。包含多種震後損失的單份災報依海嘯、火災、疫病、泥石流、潰淹、堰塞湖、山崩、液化的順序選主圖，其餘震動用地震圖。所有文字明細保留。不同城同旬的旱災與洪水分開顯示，同災種仍合併。

[本機](browser.log)及[靜態版](pages.log)逐一解碼 259 張。各 13 個瀏覽器場景檢查 320 至 2560 像素寬、繁中與日文、兩種介面、全圖與原寸、返回與回顧。要求圖片有有效顯示面積、完整等比、說明不遮圖、操作列不越界、無請求或頁面錯誤。可看[手機火災](screens/fire-390.jpg)、[桌面海嘯](screens/tsunami-1440.jpg)、[小屏工程](screens/works-xuxia-320.jpg)、[遷都回放用圖](screens/historical-dong-zhuo-relocation-390.jpg)。

[首次回歸記錄](diagnostic.log)的遷都測試在圖像斷言前停於兩處既有數值差異。用[改圖前建置](build-baseline.json)與[本輪建置](build_web.json)對照，兩者均從同一基底提交建置，本輪包含未提交的美術變更，另記內容雜湊。[預覽對照](preview.log)確認 191 年河南預備兵為 300 加上董白未入仕的 2085 人，帶兵數相應扣除，總兵力 28876 不變。190 年遷都的實際入倉額在兩版同為 97416。更新測試的兩項舊預期，保留精確值與帳目核對。

## 復算

原稿置於單獨的驗收分支 `codex/event-banner-oils-validation-archives`，提交 `b7709b0a12f2fcc29ca555c0615bc097dc9a4ead`。分支根目錄只有這 259 個 PNG。[逐圖紀錄](provenance.tsv)列出舊圖 SHA-256、候選原稿匹配差與原稿 Git 物件。重繪列的差值若有記錄，只指向舊圖檢索結果。[清單](manifest.json)列出實際原稿、成品、封面參照和畫風基準的 SHA-256。重放從原稿重新編碼並比較每張成品，毋須再次生成圖片。

在專案根目錄執行。使用 Node 24、cwebp 1.6.0，追溯工具使用 sharp 0.35.6。瀏覽器用專案 tools/browser-tests 的 Playwright 與 Chromium。網頁建置使用專案已鎖定的 tools/web-runtime。

```sh
git fetch origin codex/event-banner-oils-validation-archives
mkdir -p build/event-oils/raw
git archive b7709b0a12f2fcc29ca555c0615bc097dc9a4ead | tar -xf - -C build/event-oils/raw
node tools/event-oils/encode.cjs --check
node tools/event-oils/encode.cjs --replay
node tools/event-oils/trace.cjs
python3 -B game/build_history_arc.py --check
PYTHONPATH=source:tests python3 -m unittest test_remake_web_build.EventSceneStaticBoundaries
for t in events dialogue survey_art loading_cover map_disasters economy_supply_events
do
  node "tests/test_remake_$t.cjs"
done
python3 -B game/build_web.py --output build/event-oils/web
tools/browser-tests/node_modules/.bin/playwright test --config docs/verification/event-oils/playwright.config.mjs -g 'published event backdrops|dialogue exchanges and dated|Dong Zhuo relocation' --workers 2
(cd docs/verification/event-oils && shasum -a 256 -c SHA256SUMS)
```

瀏覽器場景另執行兩次。先在另一終端執行 `python3 -I -S -B game/serve.py --port 18872`，再執行 `node tools/event-oils/browser.cjs`。靜態版以 `TK2_STATIC_TEST_PORT=18946 node tests/browser_static_server.mjs build/event-oils/web` 啟動，用 `node tools/event-oils/browser.cjs http://127.0.0.1:18946/Three-Kingdoms2-King-mainland/ build/event-oils/pages` 驗證。兩份建置的劇本預覽可用 `node tools/event-oils/preview-check.cjs build/event-oils/base-web build/event-oils/web` 比對。

[測試輸出](tests.log) · [原稿追溯](trace.log) · [瀏覽器整合測試](playwright.log)
