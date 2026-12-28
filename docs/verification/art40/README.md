# 三國封面油畫與人物細節驗收

[全部 102 幅定稿](index.md) · [方天畫戟](halberds.jpg) · [高平陵、周瑜與五丈原](gestures.jpg) · [馬超與姜維](lances.jpg) · [四頂冕冠](crowns.jpg)

三組修正對照圖每排左為本輪首稿、右為遊戲定稿。方天畫戟另可對照基準版的[長安](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81/game/assets/loading/history/record-012.webp)和[下邳](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81/game/assets/loading/history/198-03.webp)。

## 範圍與判準

從開發分支 `codex/art-review-31` 的 `b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81` 開始，沿用[原有 209 組的檔名與雜湊](../art31/before.csv)。[畫風參照](../../../game/assets/loading/history/record-183.webp)固定為《諸葛恪圍新城》，標準圖 SHA-256 為 `e247e68bff72a7a72b77fede38ee9b6a626152752f6a1805a76d80f7183cbe33`。

- [範圍表](../../../tools/art40/scope.json)列出 96 幅整圖重繪和 6 幅以綸巾為主的修訂。前者含[先前批次](../map-544/art.tsv)的 54 幅、另三幅近似畫風、指定十五幅中尚未涵蓋的十幅，以及複核後增補的 29 幅。十五幅在索引中標星。其餘 107 組兩種尺寸均保留原雜湊。無缺對。
- 按[美術規則](../../art-development.md)比較輪廓、甲片與布料、自然膚色和遠景空氣感。容許按事件重新安排場景。圍鄴的曹操以巾幘束髮，王凌夜間用淺盤燈。判斷畫風以視覺對照為主。
- [前後量測](after.csv)以相同縮圖與取樣區計算。102 幅的平均明暗邊緣強度由 33.75 變成 19.94，參照圖為 19.48。平均 RGB 最大最小通道差由 38.86 變成 25.23，參照圖為 32.20。標準版與放大版同區灰階平均絕對誤差的最大值由 3.85 降到 2.71。這些數字協助找出異常，無法證明人體結構或畫風合格。

## 第二輪細節

首輪中 19 幅再修，另為沿用構圖的 6 幅補正綸巾。合計 25 幅，已計入上面的 102 幅。局部要求以整張圖作參考重新出圖，周圍筆觸也可能改變。

| 主題 | 幅數 | 驗收重點 |
|---|---:|---|
| 呂布 | 2 | 橫持、豎持皆有中鋒與兩片對稱月牙，兩道短樑留出鏤空。採用遊戲舊稿的方天畫戟形象。 |
| 諸葛亮 | 17 | 依輔政圖統一青黑高綸巾、後曲分脊、額帶圓飾與巾尾，保留年齡差別。臥病圖依情境免冠。 |
| 騎將 | 4 | 潼關、北征烏桓改為水平持槍，出隴西豎持，洮西改為伸手指揮。檢查刃、手、桿同軸及握韁手位置。 |
| 赤壁 | 1 | 周瑜伸臂指揮，去掉披風下扶欄的多餘肢體。船槳與水手雙手連貫。 |
| 高平陵 | 1 | 留一名士卒操作門閂，讓橫木連續可見，避開身體與衣甲。 |

稱帝圖先繪冕板，再用獨立的透明珠串原稿，按板緣座標排在前後短邊，各十二旒。後排依髮際裁去遮擋處，無須讓遮住的珠子透過頭部。局部圖按左上、右上、左下、右下排列袁術、劉備、孫權、司馬炎。前三者用白玉，司馬炎用珊瑚。劉禪授業圖戴朝冠。[合成設定](../../../tools/art40/regalia.cjs)記錄兩排的起訖點、長度、遮擋及圖層順序。

## 白馬與長坂

[兩戰對照](heroes.jpg)上排白馬，下排長坂。由左向右為遊戲舊版、首輪油畫和最後定稿。兩幅均屬 96 幅整圖重繪。首稿保留在同名 PNG，定稿另以 `hero-` 為前綴。

- 白馬首稿停在兩騎交鋒。定稿取關羽已斬顏良、舉首衝出軍陣的瞬間。麾蓋傾斜，士卒的視線和後仰動作朝向關羽。
- 長坂首稿的趙雲持韁，追兵在遠山。定稿讓他一臂護住襁褓，一手挺槍，白馬踏水。甘夫人隨行，近處追騎側身避讓。另保留張飛斷後與曹軍追擊兩個不同場面。

## 圖稿與輸出

使用 OpenAI 內建圖像工具繪製。[封存的原稿與生成參數](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/16278f1f08d10bbdc0c183d2eb6f4875013be57b/art40/input)有 129 對 PNG 和 JSON，包括首稿 96、冠服修訂 5、珠串 1、細節修訂 25、戰場重構 2。[提示詞](prompts.json)保留參照順序。遊戲參照檔取自開發基準，修訂時引用的本輪 PNG 取自封存。重跑圖像生成會變化，逐位元復算從已封存的 PNG 開始。

[輸出清單](files.tsv)依序列出主題、原寬高、選定原稿或合成結果的 SHA-256、標準版、放大版與備援版雜湊。101 幅選定圖為 1672 × 941，司馬炎為 1671 × 941。標準版統一輸出 1672 × 941，3840 × 2160 為放大版。共 204 個主檔、兩個載入備援檔及一個朝廷赤壁圖，合計 207 檔。兩種赤壁場面分開處理，周瑜督戰用 red-fleet，黃蓋火攻用 208-10。事件舊鍵 red-cliffs 對應曹操南征荊州。

## 復核

在專案根目錄執行。用 Node 23.7.0、sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0，瀏覽器用 tools/browser-tests 的鎖定依賴與 Chromium。需要原始基準和封存分支的 Git 物件。用空白的驗證目錄解封，避免與另一次生成的工作檔混用。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art40/replay
git archive 16278f1f08d10bbdc0c183d2eb6f4875013be57b art40/input | tar -x -C build/art40/replay
(cd build/art40/replay && shasum -a 256 -c ../../../docs/verification/art40/inputs.sha256)
export ART40_INPUT=build/art40/replay/art40/input
shasum -a 256 -c docs/verification/art40/SHA256SUMS
node tools/art40/covers.cjs --source
node tools/art31/covers.cjs > build/art40/replay/after.csv
diff docs/verification/art40/after.csv build/art40/replay/after.csv
node tools/art40/review.cjs
node tools/art40/gallery.cjs
python3 -B game/build_history_arc.py --check
python3 -B game/build_web.py --output build/art40/site
node tools/art40/browser.cjs
for suite in survey_art loading_cover events dialogue
do
  node "tests/test_remake_${suite}.cjs"
done
```

只核對版本庫成品可執行 `node tools/art40/covers.cjs`。使用 `--source` 會重新編碼並逐檔比較，`--install` 則會寫入遊戲檔案。校閱頁在 `build/art31/local/covers40/index.html`，附加 `#heroes` 看白馬與長坂三版對照，`#reported` 看七幅截圖對照，`#fixes` 看所有細節修正，`#special` 看指定十五幅。網頁模式可把本地校閱頁網址作為 browser.cjs 的第一個參數。

## 實測結果

- 由封存解出 258 個輸入檔，全部符合 [SHA-256](inputs.sha256)。先完整重編碼 102 幅，白馬、長坂再修後從最後一次封存重編這兩幅的四個檔案，重驗全體 207 檔。Web 構建 6,127 檔，逐一比對這 207 檔均一致。
- Chromium 156.0.8078.4 在本機檔與本地 HTTP 測試校閱頁。327 張圖完成解碼，包含 102 組基準、定稿、放大版和 21 幅油畫首稿。簡繁搜尋、分組、切換版本、翻頁與鍵盤通過。
- [輪播取景](slides.csv)按 1672 × 941 座標記錄，19 幅 × 兩種輸出 × 四種視窗，共 152 組。390 × 844 直屏完整保留白馬、長坂，2560 × 1080 和 3440 × 1440 超寬屏保留兩幅武器尖端、主角面部及手勢。
- [事件取景](frames.csv)測 13 個場景 × 四種視窗，共 52 組，另測 52 組長文字捲動。測試使用構建的樣式、事件鍵解析及代表性彈窗，沒有逐場跑完整戰役。曾發現超寬螢幕截去隆中巾頂、低橫屏文字遮圖與直屏長對話溢出。調整取景、圖文分欄及捲動後重跑通過。
- 史事表檢查與上列四組 JavaScript 回歸通過，另用 `PYTHONPATH="$PWD/tests:$PYTHONPATH" python3 -B -m unittest test_remake_events test_remake_dated_events test_remake_event_transitions` 通過 33 項。計算與圖片清單見 [SHA256SUMS](SHA256SUMS)。
