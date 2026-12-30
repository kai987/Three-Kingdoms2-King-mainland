# Map 5.15  武將繪像與各地城港

本次只動顯示層與靜態資源。基準及驗收範圍見 [plan.md](plan.md)。[coverage.json](coverage.json) 及 [decode.json](decode.json) 是計數原表。構建時使用未提交的工作樹，故 build.json 的 commit 指向對照版，內容另有 content_sha256。

## 人物

以 30 個劇本共用的 1,083 個固定 ID 為底，加上 68 處的兩名駐將與汝南劇情的蔡陽。原有 122 位君主及四幅帝服沿用。其餘 1,098 人按 [roster.json](roster.json) 對位。名將、女將及各地人物先按角色編組，其餘按武力與智力差排序來分配服飾。批次中有七個空餘畫格，未綁定人物。畫中長相、衣飾是遊戲演繹，沒有史實相貌保證。動態徵辟文吏仍按原有文吏池處理。

35 幅 1254 × 1254 原稿按實際色差界線獨立裁出 199 至 306 像素方圖。每人只發一張 WebP，換裝另計。大圖使用完整高度。小圖在同一張圖上取景，CSS 和戰鬥 Canvas 均保持原比例。首次和刷新採用同一函式，沿用換君、年月份、歷史分歧和讀檔的換裝更新入口。圖檔失敗時帝服可退回普通服，缺佚的常服仍可使用既有備援。原始圖庫、白底稿及舊縮圖留在源碼倉庫，網頁構建排除 2,290 個舊版資源。淨減量只計圖像資產，與整站載入流量分開。

## 地域建築

圖標按地點 ID 綁定，陣營易主時旗幟照常換色。20 款聚落和 7 款港埠在 GIS 與一般路網共用。208 年全域預覽與開局各顯示 68 處域外地點，另有國內城、夷洲，共 70 處。呂宋未築城時仍顯示原定標記，築城後可使用南洋聚落。18 個域外港城包含多處靠泊點，加上夷洲與呂宋，合計 26 個泊位。保留原有城池尺度、港埠朝向、座標、道路和航道。未改變任何武將屬性和回合結算。

建築取材包括[吉野里環壕聚落](https://www.yoshinogari.jp/en/information/zone/moat-encircled-village/)、[塔克西拉遺址](https://whc.unesco.org/en/list/139/)、[驃國古城](https://whc.unesco.org/en/list/1444/)與[奧埃奧考古區](https://whc.unesco.org/en/tentativelists/6572/)。這些遺址跨越不同時期，圖標借用建築特徵。聚落輪廓、城門、碼頭及比例為了俯視辨識而設計，沒有逐城逐年的考古定形依據。

## 驗收與複算

- 編號集合全部匹配，像素邊長至少 160，所有發佈繪像和圖標的 SHA-256 互異。原圖分格以 0 至 255 色階平均跳變驗證，最小觀測 32.1。25 是複算腳本的異常告警值。全員五種顯示共 6,120 幅均解碼，實際引用 1,224 個獨立 URL，頭像預覽無獨立縮圖請求。
- 首次同名查詢使用王建，名冊只命中一人。改用兩位韓忠。初次 208 年開局誤選較晚才獨立的縛喝，改用當時可選的貴霜。第一版犍陀羅屋頂風格過於中式，補繪四座南亞城市。初次 2 × 2 切分誤用三欄索引而中止，修正後重跑。兩幅早期城圖和兩幅沒有對應港埠的習作未進成品。最終兩種視窗均重跑，開局前後缺圖為零。
- [Python 測試](python-tests.log) 共 104 項。南亞重繪後另跑其中 48 項構建及全域回歸，見 [web-final.log](web-final.log)。[Node 測試](node-tests.log) 包含戰鬥頭像單次載圖與取樣矩形。城市映射、碼頭落點見 [桌面](desktop.json) 和 [觸屏](touch.json)。實測場景為 208 年赤壁、全域、種子 2026，分別以貴霜和色楞格開局。其他劇本核對名冊，未逐個手動開局。

使用專案既有 Node 24、Sharp 0.35.6、Python 3.13 及 Playwright 環境。39 幅原稿單獨存於 codex/map-515-validation-archives 分支的 3322a55e266daef0b6e9eb8dcf463d4d082df7f2。原稿與生成提示詞分開存放，複算直接使用留存 PNG。從倉庫根目錄執行下列命令。

```sh
source tools/map-502/env.sh
mkdir -p build/m515/raw
git fetch origin codex/map-515-validation-archives
git archive 3322a55e266daef0b6e9eb8dcf463d4d082df7f2 | tar -xf - -C build/m515/raw
(cd build/m515/raw && shasum -a 256 -c SHA256-raw)
python3 -B tools/map-515/plan.py
node tools/map-515/paintings.cjs
node tools/map-515/regions.cjs
shasum -a 256 -c docs/verification/map-515/SHA256-art
bash tools/map-515/checks.sh
python3 -B game/build_web.py --output build/m426/site
python3 -B tools/map-515/gallery.py
```

在兩個終端各開一個本機伺服器，已有相同服務時可直接沿用。

```sh
TK2_STATIC_TEST_PORT=8976 node tests/browser_static_server.mjs build/m426/site
python3 -B -m http.server 8977 --bind 127.0.0.1 --directory build/m503/public
```

```sh
node tools/map-515/live.cjs
node tools/map-515/decode.cjs
python3 -B tools/map-515/audit.py
```

SHA256SUMS 記錄本輪交付檔案。重跑後截圖、耗時、工作樹 commit 和日誌可變。核對原稿和導出美術請分別用 SHA256-raw、SHA256-art。
