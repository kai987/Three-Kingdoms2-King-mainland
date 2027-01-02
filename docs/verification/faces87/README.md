# 女性畫像校訂

[史實人物前後對照](women.png) · [女兒 02 至 32 前後對照](daughters.png) · [274 與 40 像素縮圖](framing.png)

本輪以 [a6a705755](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/a6a705755190a8f33851c34fe10c88f10703182c) 為對照，範圍與門檻見[製作計畫](plan.md)。圖中每組左邊是舊稿，右邊是採用稿。人物造型屬美術想像。

## 人物與取景

保留何姬、吳皇后與仇昭儀。南陽王夫人保留湖畔、桃色絲衣與花簪，調整面頰、鼻形和眼距。皇甫規夫人保留簡牘與玉簪，以較長的臉、平直眉和沉靜神態區分。蔡氏用細長面形、木簪及黛藍衣，袁夫人保留綠袍、琥珀與園廊，加強方頜與鬢邊銀髮。

吳國太舊圖在檔案上緣已截去金冠。沿用原有老年造型，補出完整鳳飾、垂珠及上方背景。張昌蒲原鍵指向男性畫像，改為赭色交領、盤髻和珍珠耳飾的女性。王經之母保留銀髮髻、素衣與微笑，加強臉頰、衣紋和庭樹的油彩層次。可核對[吳國太](webkit-san14-candidate-0292.png)、[張昌蒲](chromium-san14-candidate-0636.png)與[王經之母](webkit-historical-lady-wang.png)的家譜卡。

舊版 619、410 像素是[不同原稿的實際方裁邊長](../art54/installed.json)，1024 像素見[單人直幅](../art84/README.md)。本輪 4 人由雙欄直幅各取 508 像素，3 人各取 1024 像素。16 張單地域女兒圖由 224 像素舊圖換為 274 像素新圖，按家系原順序取自四欄三列圖集。全部直接原尺寸裁取，頂空按最高髮絲或頭飾估計為 6.9% 至 8.4%。女兒按鍵等權計算，左 5、正面 4、右 7，無仰視分類。未改抽選邏輯或混合來源圖。

## 驗收

- [初稿](initial.csv)的[角度紀錄](initial.txt)檢出 08、10、20、24 超限，另查[備選與補稿](options.txt)。[首輪入選](first-crops.csv)時 10 與 24 的 SFace 分數為 0.83555，24 改採同一人的正面稿，降至 0.777938。參見[首次比較](first-angles.json)及[最終取景表](crops.csv)。
- [全庫](gallery.json)共 3,234 張，未檢出 0 張。逐張比對 23 張成品與其餘畫像，見[測量紀錄](angles.json)及[指定人物前後分數](comparison.json)。分數僅作篩查，不能當成相同人物的概率。兩組超過 0.80。04 與 06 為 0.808014，兩人同有笑意，酒窩、面頰、髮式與轉向不同。22 與 26 為 0.801429，眉形、鼻梁與唇線有別，正面藍頭紗與側向白披帛也可區分。沒有達到 0.85 的組合。
- [Chromium 1600 × 944](chromium.json)與 [WebKit 430 × 932](webkit.json)各檢查 7 張史實家譜卡、23 張新圖各 5 種尺寸、44 個舊鍵。卡片頭像邊長分別為 49.28 及 45.92 CSS 像素。手機使用瀏覽器視口模擬。新圖由本機的網頁構建提供，既有 CDN 圖以相同路徑從本地已驗檔案回應，沒有測公網速度。
- [修訂清單](../../../game/config/portrait-revisions.json)記錄每個檔案的前後雜湊。移除 44 張僅用於第一代存檔的文吏圖，其中女 31、男 13。只在顯示時把舊鍵對應至同地區、同性別的後繼槽位，舊檔的臉會改變。未刪玩家存檔、修改人物資料、取消讀檔相容或改寫既有 CDN。建置時用舊雜湊核對原發行集，再驗證新圖，移除項不進入下載清單。23 張新 WebP 共 1,327,138 位元組。[本機構建](web-build.json)的 commit 是建置時的基線，含本輪工作目錄修改。

## 復核

[生成提示與參考](prompts.json)中 oil 為載入圖 record-183，styles、refs、check、wu 為同目錄的對照圖，其餘為 [raw](raw) 同名原稿。ladies 的頂空不足，改用 scholars。east、west 僅作造型草圖。復裁只需採用稿和 cwebp。量測另用專案 turn25 的 MediaPipe 及 SFace，見[參考檔雜湊](references.sha256)。在專案根目錄執行，安裝步驟會按清單更新遊戲圖檔與登錄表。

```sh
export PYTHONPATH=source:tests:.
sh tools/faces87/export.sh
python3 tools/faces87/install.py
python3 tools/faces87/audit.py
python3 tools/faces87/baseline.py
node tools/faces87/compare.cjs
sh tools/faces87/test.sh
python3 game/build_web.py --cdn --output build/faces87/web
mkdir -p build/faces87/hosting
ln -sfn ../web build/faces87/hosting/Three-Kingdoms2-King-mainland
python3 -m http.server 19287 --bind 127.0.0.1 --directory build/faces87/hosting
```

保持伺服器運作，在另一終端執行兩個瀏覽器測試。[測試輸出](tests.txt)及[封存雜湊](SHA256SUMS)一併留存。

```sh
node tools/faces87/ui.cjs chromium
node tools/faces87/ui.cjs webkit
shasum -a 256 -c docs/verification/faces87/SHA256SUMS
```
