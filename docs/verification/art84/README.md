# 六位史實女性的畫像

[六人對照](comparison.png) · [桌面家譜](chromium-cards.png) · [手機視口家譜](webkit-cards.png) · [曹叡家譜的生母節點](webkit-mother.png)

沿用 kin83 的人物鍵、登場年代、屬地與親屬關係。史實名錄與戰役使用同一張方圖。家譜外部人物如虞氏仍用姓氏牌。已登錄的女性畫像若讀取失敗，會回退到姓名的首字。

## 取景與查驗

使用內建圖像生成工具繪製。參照、年代和身分見[製作範圍](plan.md)和[逐人繪製提示](prompts.json)。前一組仇昭儀、劉夫人、蔡氏的方形試稿頂空不足，保留[初稿雜湊](first-pass.sha256)，以原稿擴繪上下景物。第二組直接採直幅。六幅採用的[原稿](raw/)均為 1024 × 1536，按原尺寸取 1024 × 1024 方圖，無放大、轉向或鏡像。遊戲只載入 [WebP 成品](../../../game/assets/officers/)，原稿不進網頁包。

|人物|識別特徵|估計頂空|水平角|俯仰角|
|---|---|---:|---:|---:|
|仇昭儀|葉形金簪、紫紅織錦、宮柱|8.4%|−9.74°|−5.39°|
|劉夫人|青玉髮飾、赭色衣領、秋庭|8.8%|11.41°|−1.07°|
|蔡氏（羊衜妻）|木簪、黛藍衣、簡牘|8.1%|1.04°|−7.51°|
|袁夫人|琥珀垂飾、深綠菱紋、園廊|7.6%|21.56°|3.65°|
|周氏|花形步搖、杏色衣、水榭|5.8%|14.71°|−4.76°|
|董貴人|紅石金飾、青灰絲袍、宮燈|6.4%|14.63°|−1.98°|

判定使用[原向及鏡向測量](angles.json)的未取整平均角。以 MediaPipe 0.10.35 及 OpenCV 4.13.0 的 SFace 量測[名冊、君主和域外人物的 1,634 幅圖](gallery.json)，包括分齡和換裝，不計隨機文吏與子女。每張新圖對其餘 1,633 幅，未檢出 0 張。最高相似度為周氏對清河公主 0.81357。兩人有相似的髮飾，周氏眼較圓、面頰飽滿，清河公主眉較長、頦較尖。另核對仇昭儀與蔡氏的下頜及眉眼，袁夫人的面頰紋理、劉夫人的笑容、董貴人的眉形與耳飾。

## 驗收

桌面 [Chromium 1600 × 944](chromium.json) 和 [WebKit 430 × 932、DPR 3](webkit.json) 各驗證六位本人、曹叡家譜的仇昭儀節點與每人五種尺寸。透過網頁包實際解碼六個檔案。手機為觸控模擬。對照用的既有 CDN 資源由本地同路徑素材供應，未測公網延遲。

[組建](build.txt)保留既有 CDN 雜湊。六幅新圖由網頁包按需提供，共 1,116,506 位元組。更換已發布的 CDN 圖仍會觸發清單檢查。初測相對網址未補上專案路徑，已修正，含前導斜線和不含前導斜線的網址均通過。組建記錄中的 commit 是工作樹改動時的基準。此版本未更換線上資源。

[畫像與組建回歸](regression.txt)及[家譜關係](links.txt)通過。按專案環境備好 Node 24、Python 3.13、Web runtime、Playwright、cwebp 1.6.0 與 turn25 的兩個模型。下列命令在專案根目錄執行，重繪量測無須再次生成圖片。

```sh
shasum -a 256 -c docs/verification/art84/SHA256SUMS
shasum -a 256 -c docs/verification/art84/references.sha256
sh tools/art84/export.sh
python3 -B tools/art84/audit.py
sh tools/art84/test.sh
node tests/test_remake_strategy.cjs
PYTHONPATH=source:tests:. python3 -B -m unittest test_remake_lineage
python3 -I -S -B game/build_web.py --cdn --output build/art84/site
node tools/cdn72/check-routes.cjs build/art84/site
TK2_STATIC_TEST_PORT=19285 node tests/browser_static_server.mjs build/art84/site &
server=$!
node tools/art84/ui.cjs chromium
node tools/art84/ui.cjs webkit
node tools/art84/compare.cjs
kill "$server"
```
