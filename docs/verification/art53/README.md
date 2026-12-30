# 帝冕十二旒實裝驗收

[正面像新舊對照](front.jpg) · [正面珠串](details.jpg) · [斜側像](profiles.jpg) · [斜側珠串](strands.jpg) · [封面全圖](covers.jpg) · [十二處遠景](courts.jpg) · [受禪](wei.jpg) · [甘露之變](ganlu.jpg)

本輪凍結開發分支 `codex/art-review-31` 的 `2d6ba1887731142f93cf7da170d3c036916a33bf`。沿用[整幅試繪](../art52/README.md)的十七人十九張冕服像及十二幅場景。孫權、劉協各有兩個年齡版本。31 組全數配對，常服、通天冠、其他場景與朝代門檻不變。圖像對照頁的左欄是替換前實裝，右欄是本輪實裝。近正面短邊寬度按原試繪取樣，斜側像另看長側邊的透視。

## 原稿與畫面

- 用 ImageGen 對同一畫面分區補繪原珠串遮住的部分，保留《諸葛恪圍新城》的光源、冠座金紋、髮絲與額前陰影。[七張補繪底稿與同名提示檔](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/78d407a303daa9d5590c63ed88bff782bed7620b/art53/input)保留原始尺寸。底稿用於還原遮擋，遊戲成圖另見[實裝清單](edition.json)。
- [原稿取樣](../../../tools/art53/fittings.cjs)分別記錄前後短邊、額前弧度、髮際輪廓和原畫珠串。沿用本人的原畫珠光、絲線及明暗變化，遠景從對應人物的大典像取材。[製版工具](../../../tools/art53/loom.cjs)沿每根絲線重新分配畫中材質，隨角度轉向，按前後景調整遠排明度。只在製版時運算。遊戲直接讀取完整 WebP。
- 初檢時改正絲線覆珠、劉備額前補繪接縫、曹叡後排起點，最後把幼年劉協後排兩端收入短邊並重查冠底遮擋。舊版雜湊、試繪雜湊及最終檔案分列於清單。未以新版覆寫歷史驗收數字。

## 驗收結果

1. [每根絲線的掛點、珠心與後排遮擋](rows.json)均為成圖像素。以區域左上角 `x,y` 為偏移量，首點為掛點，其餘十二點依次為珠心。前後各十二旒，合計 744 旒，遮擋前 8,928 珠。每幅先定四寸，後排取三寸。逐段量至末珠，誤差上限 0.002 像素。相鄰串不得交叉。《甘露之變》依拋起曲線量折線弧長，前甩、後揚，外側三串末段回升。
2. [像素複查](pixels.csv)以解碼後的標準圖對照無旒底稿。前排 4,464 處、後排未被髮髻、橫簪和冠身遮擋的 1,790 處，逐處取樣。近景檢查珠心周圍 7 × 7 像素，遠景取 3 × 3，至少一個色彩通道的最大差達 8 級。全部達標。這項檢查用於發現輸出漏畫，細部是否清楚仍須看原圖。後排遮擋量依輪廓估計，40 像素名冊和遠景不保證肉眼可以逐顆點數。
3. [角度複測](poses.json)十九張全部通過。左右轉頭不超過 25°，俯仰角大於 −10° 且不超過 16°，近正面不抬頭。[手機](portraits-390.jpg)及[桌面](portraits-1440.jpg)按遊戲元件檢查名冊、圖鑑、戰場、詳情及單挑，含分齡、鏡向和方形取景，共 [190 項](portraits.csv)。[輪播及事件](frames.csv)以遊戲樣式和事件路徑檢查 96 個輪播與 24 個事件視窗。[對照頁](checked.json)在兩種寬度各載入 86 張圖，31 組皆可放大及切換。
4. 正式替換 19 張 1080 × 1080 畫像、10 張 176 × 176 舊版縮圖、12 張 1672 × 941 標準場景、12 張 3840 × 2160 衍生放大圖和 1 張備援圖。網頁版載入清單涵蓋 44 個檔案，另有 10 張舊版縮圖不打包進網頁。4K 版由標準尺寸畫布輸出，原始解析度見清單。

## 從原稿複算

使用 Node 23.7.0、Sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0。瀏覽器複查沿用專案 Playwright 與 Chromium，角度複測沿用 art52 的 Python 環境及模型。於本版工作樹執行。歷史對照圖從 Git 讀取，需保留基線提交。一般複算不加 `--install` 或 `--record`。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art53
git archive 78d407a303daa9d5590c63ed88bff782bed7620b art52/input art53/input | tar -x -C build
(cd build && shasum -a 256 -c ../docs/verification/art52/inputs.sha256)
(cd build && shasum -a 256 -c ../docs/verification/art53/inputs.sha256)
node tools/art53/studies.cjs
node tools/art53/edition.cjs
node tools/art53/pixels.cjs --installed
node tests/test_remake_ruler_oils.cjs
node tests/test_remake_survey_art.cjs
node tests/test_remake_court_dress.cjs
node tests/test_remake_mian.cjs
shasum -a 256 -c docs/verification/art53/SHA256SUMS
```

獨立開啟本機對照頁與遊戲前，可用以下指令重建。瀏覽器截圖及姿態偵測會受平台字型、圖形驅動與模型版本影響，應在重新整理圖證前驗證交付雜湊。

```sh
ART52_OUT=build/art31/local/covers40/oil53 python3 -B tools/art52/audit.py
python3 -B tools/art53/preview.py
node tools/art52/frames.cjs --installed-53
node tools/art53/portraits.cjs
node tools/art52/check.cjs --installed-53
node tools/art52/proofs.cjs --installed-53
```

對照入口為 `build/art31/local/covers40/oil53/index.html`，同目錄的 `game/` 為本地遊戲，`images.zip` 含完整 54 個檔案及清單。
