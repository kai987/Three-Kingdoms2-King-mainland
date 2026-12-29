# 冕板、冠座和紋飾

[封面前後對照](covers.jpg) · [帝服前後對照](portraits.jpg) · [維持原畫的十五張](retained.jpg) · [逐張 SHA-256](comparison.csv)

對照版本為 `3adc6678d4a2e117f28bdc349791584d1734e710`。檢視 209 幅封面，逐一核對 12 幅皇帝冕冠畫面及 19 張正式冕服肖像。封面包括配角，不限於題名有「帝」的事件。另查 216 年曹操進位魏王圖，保留當時王服，沿用遊戲的 217 年十月賜十二旒條件。授業、常朝及未穿冕服的人物沒有補上平冕。

## 封面

每組左為上一版，右為修訂版。[十頂冠座座標](contacts.csv)以 512 像素頭部局部為準。舊版先畫髮髻再疊冕板，部分冠身被蓋住，袁術、劉備、孫權和司馬炎最明顯。本次以原畫的下緣、額前裝飾和板底接點分別定位。參照 [b0fb8a1ee 的舊畫](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81/game/assets/loading)，按各圖原有紋樣重新繪製。較小或被珠子遮住的部分依可見輪廓補畫，細紋屬復原推定。

| 圖組 | 核對項目 |
|---|---|
| 漢靈帝設州牧、曹丕受禪、曹叡繼位 | 卷葉、回紋、龍飾分別包覆冠身，金飾上端接冕板 |
| 漢獻帝即位、奉迎、曹操受封魏公 | 幼年花飾、奉迎時的額飾、俯身時的寬金邊依原畫區分 |
| 袁術、劉備、孫權稱帝及司馬炎受禪 | 黑漆冠身托住冕板，保留豎飾、回紋、雙欄與盤龍 |
| 董卓廢少帝 | 保留劉辯低頭與朱色板面，依原畫恢復冠下金紋，補足前後各十二旒 |
| 甘露之變 | 保留前輪曹髦冕冠、金飾與受擊瞬間的珠串軌跡，兩種成品檔均未更動 |

[冠身圖集](../../../tools/art40/mounts.cjs)原稿 1024 × 1536，兩欄五列。先核對接觸點到髮際中心線，沿途每點不透明度須大於 248／255，端點各略過兩像素的反鋸齒區。實測高差 60～96 像素。再查[前後端](../art40/crowns.csv)對稱、前後各十二個掛點、後排遮擋與[實機取景](../art40/slides.csv)。這項自動檢查只能排查斷開，紋飾、光影和比例仍靠原畫並排複核。

[少帝局部](../../../tools/art40/shaodi.cjs)取原有放大版 (1548,340) 起 570 × 530，以《諸葛恪圍新城》為筆觸參照，局部底稿 1300 × 1209。標準版用 (674,148) 起 248 × 231。首次蒙版邊緣進入眼部保護範圍，收窄後重驗通過。標準版變動 6,956 像素，放大版 36,341 像素，均低於全圖 0.6%。兩檔採無損 WebP，保留其餘像素。十幅靜態冕冠沿用原合成尺寸、標準版與放大版編碼方式，另同步奉迎漢獻帝的備援圖。共改 23 個封面資產。

## 帝服

以 [6e28299c 的早期帝服](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/6e28299c99c322741d82c4edc806790c200cc09e/game/assets/court/rulers/imperial)和本輪開始時的方圖為參照。[五張修訂](portraits.json)依序為曹操、劉備、孫權、孫權晚年、袁術。恢復回紋、金簪、卷雲、龍紋和紅寶石，孫權兩個年齡共用位置和紋樣。圖集原稿 936 × 1681，只取冠頂區，合成用局部座標寬 1024。劉備首輪留頂不足 5%，調整後五張留頂 5.3%～8.7%。孫權兩張首輪左側殘留三顆舊珠，擴展天空遮罩後重查。兩張孫權原圖邊長 887，其餘三張 1254，輸出維持原尺寸。四張 176 像素[相容縮圖](thumbs.json)另外更新，不隨網頁打包。

[臉部檢查](faces.csv)在原圖寬 26%～74%、高 35%～73% 的區域比較解碼後 RGB，平均絕對差上限為 3.5／255。五張實測 0.9038～1.1808，包含 WebP 重新編碼差異。其餘十四張 SHA-256 一致。五種版位檢查涵蓋 1,316 張人物圖，共 6,580 次顯示。校閱頁另在 1240、390 像素寬度下逐一解碼 31 組細部和整圖，檢查 15 組早期紋樣、上版和本版切換。測試使用 Chromium 模擬視窗。另查本機兩張油畫試稿，保留試稿與遊戲正式圖的區隔。

## 複驗

封存分支 [2fb71051](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/2fb710516a509b1a797a539e834f77a28b00e27e) 含圖像工具原稿、提示詞、參照圖及雜湊。用專案根目錄和完整 Git 歷史，依[封面驗收環境](../art40/README.md)安裝依賴。以空白驗證目錄開始。封面圖集重新編碼後會逐檔比較。初次全量複驗完成後 Node 在退出時等待執行緒，以下另指定執行緒和編譯選項。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art44/replay
git archive 2fb710516a509b1a797a539e834f77a28b00e27e art40/input art44/input | tar -x -C build/art44/replay
(cd build/art44/replay && shasum -a 256 -c ../../../docs/verification/art40/inputs.sha256 ../../../docs/verification/art44/inputs.sha256)
export ART40_INPUT=build/art44/replay/art40/input
export ART44_INPUT=build/art44/replay/art44/input
node --v8-pool-size=4 --no-concurrent-recompilation tools/art40/covers.cjs --source
node tools/art44/portraits.cjs
node tools/art40/review.cjs
node tools/art40/gallery.cjs
node tools/art44/gallery.cjs
python3 -B game/build_web.py --output build/art40/site
node tools/art40/browser.cjs
node tools/art44/check.cjs
node tests/test_remake_survey_art.cjs
bash tools/art39/test.sh
shasum -a 256 -c docs/verification/art40/SHA256SUMS docs/verification/art44/SHA256SUMS
```

早期紋樣由封存的 oc.jpg、originalportraits.jpg 提供。要檢查手機版，可把本機校閱頁 `build/art31/local/covers40/joins/index.html` 的 HTTP 網址作為 `tools/art44/check.cjs` 第一個參數。手機與電腦須能透過同一區域網路連線。先生成封面校閱頁再啟動瀏覽器檢查，否則仍會讀到前一版的 109 幅清單。
