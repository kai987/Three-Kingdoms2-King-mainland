# 三國封面油畫與人物細節驗收

[全部 110 幅定稿](index.md) · [方天畫戟](halberds.jpg) · [高平陵、周瑜與五丈原](gestures.jpg) · [馬超與姜維](lances.jpg) · [十二頂修訂冕冠](crowns.jpg) · [長坂兵器](weapons.jpg)

三組修正對照圖每排左為本輪首稿、右為遊戲定稿。方天畫戟另可對照基準版的[長安](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81/game/assets/loading/history/record-012.webp)和[下邳](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81/game/assets/loading/history/198-03.webp)。

## 範圍與判準

從開發分支 `codex/art-review-31` 的 `b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81` 開始，沿用[原有 209 組的檔名與雜湊](../art31/before.csv)。[畫風參照](../../../game/assets/loading/history/record-183.webp)固定為《諸葛恪圍新城》，標準圖 SHA-256 為 `e247e68bff72a7a72b77fede38ee9b6a626152752f6a1805a76d80f7183cbe33`。

- [範圍表](../../../tools/art40/scope.json)最初列出 96 幅整圖重繪和 6 幅以綸巾為主的修訂。前者含[先前批次](../map-544/art.tsv)的 54 幅、另三幅近似畫風、指定十五幅中尚未涵蓋的十幅，以及複核後增補的 29 幅。十五幅在索引中標星。追加校閱的 7 幅中，6 幅修訂靜態冕冠，《甘露之變》按舊畫補足擺動中的十二旒。後續檢查再補《董卓廢少帝》的十二旒。共修訂 110 組，另 99 組兩種尺寸均保留原雜湊。無缺對。
- 按[美術規則](../../art-development.md)比較輪廓、甲片與布料、自然膚色和遠景空氣感。容許按事件重新安排場景。圍鄴的曹操以巾幘束髮，王凌夜間用淺盤燈。判斷畫風以視覺對照為主。
- [前後量測](after.csv)以相同縮圖與取樣區計算。110 幅的平均明暗邊緣強度由 32.66 變成 19.90，參照圖為 19.48。平均 RGB 最大最小通道差由 38.41 變成 25.80，參照圖為 32.20。標準版與放大版同區灰階平均絕對誤差的最大值由 3.85 降到 2.74。這些數字協助找出異常，無法證明人體結構或畫風合格。

## 第二輪細節

首輪中 19 幅再修，另為沿用構圖的 6 幅補正綸巾。合計 25 幅，已計入最初的 102 幅。局部要求以整張圖作參考重新出圖，周圍筆觸也可能改變。

| 主題 | 幅數 | 驗收重點 |
|---|---:|---|
| 呂布 | 2 | 橫持、豎持皆有中鋒與兩片對稱月牙，兩道短樑留出鏤空。採用遊戲舊稿的方天畫戟形象。 |
| 諸葛亮 | 17 | 依輔政圖統一青黑高綸巾、後曲分脊、額帶圓飾與巾尾，保留年齡差別。臥病圖依情境免冠。 |
| 騎將 | 4 | 潼關、北征烏桓改為水平持槍，出隴西豎持，洮西改為伸手指揮。檢查刃、手、桿同軸及握韁手位置。 |
| 赤壁 | 1 | 周瑜伸臂指揮，去掉披風下扶欄的多餘肢體。船槳與水手雙手連貫。 |
| 高平陵 | 1 | 兩名士卒在同一側合力拉閂，握點分開，橫木從兩人身後連續通過。選單避開兩人的臉與手。 |

## 甘露之變

[冕板局部對照](ganlu-detail.jpg)上方為舊版，下方為修訂稿。260 年曹髦中戈後仰，前旒朝左下甩出，後旒下墜後向右回揚。保留原畫的臉、伸手姿勢、戈桿、車駕和城門。事件回放共用[標準圖](../../../game/assets/loading/history/ganlu.webp)。[窄屏](ganlu-390.jpg)與[桌面](ganlu-1440.jpg)均須保留持戈士卒、曹髦與兩排末珠。

從 `37b1b3126` 讀入兩份舊 WebP，核對[原始雜湊](../art31/before.csv)。[製圖腳本](../../../tools/art40/ganlu.cjs)取舊版放大圖左上 (2840, 50) 起的 1000 × 840 局部，另以寬 540 的《諸葛恪圍新城》作畫風參照。檢查參照雜湊後，使用封存的 1368 × 1149 冕板底稿，蒙版僅涵蓋冕板和珠串周邊。沿用舊畫珠面暖金色的反光與陰影。前後短邊各十二個掛點，每串十二珠，後排有三個掛點藏於髮髻後。[二十四條軌跡](ganlu.csv)以局部像素記錄三次貝茲曲線的起點、兩個控制點和末珠中心。

同一透明圖層分別套回舊[放大版](../../../game/assets/loading/history/4k/ganlu.webp)及標準版。後者縮至 435 × 366，左上 (1237, 22)。兩檔用無損 WebP 保留局部之外的原畫像素，容量分別為 5,777,290 與 1,678,008 位元組。首稿羽化延伸至臉部保護框左上，標準版有 31 像素受影響，放大版有 93 像素受影響。收窄蒙版後兩處皆為零。相對舊圖，標準版共變動 23,229 像素，放大版 121,228 像素。兩者均低於畫面的 1.6%。校閱頁以舊原畫對照十二旒版。

## 高平陵、長坂兵器與冕冠

以 [e7edbcbd](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/e7edbcbd575963f892439928db1039410f2ed74b) 為對照，前一版替換 14 組標準圖及放大版，另同步迎駕的載入備援。其中 13 組修訂及一份備援沿用，曹髦改採上述原構圖。

- [高平陵](gaopingling-390.jpg)恢復兩人拉閂。封存的 fix-249-01 保留單人稿，pair-249-01 為定稿。以主選單樣式和模擬按鈕另查 1280 × 720、844 × 390、390 × 844 和 3440 × 1440。
- [兵器對照](weapons.jpg)左為上次提交，右為本次定稿。[局部合成](../../../tools/art40/changban.cjs)保留兩幅構圖。上排取用舊版趙雲的盤龍、銀刃和帶螺紋的銀桿，配合重繪的槍纓，按握點與槍尖調整軸線。下排參考舊圖的丈八蛇矛，復原銅飾、紅纓與連續蛇形刃。兩張矛頭參照分別取自封存 record-134.png 和最初基準的 record-134.webp，左上座標 (1152,120)，裁 520 × 340 後以兩倍顯示。
- [冕冠局部](crowns.jpg)按橫排依序為漢靈帝、曹丕、曹叡、漢獻帝即位，奉迎漢獻帝、曹操受封魏公時的漢獻帝、袁術、劉備，最後是孫權、司馬炎、曹髦、劉辯。曹叡、司馬炎、曹髦採珊瑚，其餘採白玉。劉禪授業圖沿用朝冠。本表只計封面及共用場景。另見[冠座、原畫紋飾與帝服逐張對照](../art44/README.md)。
- [冠座及短邊座標](crowns.csv)採標準圖座標。以冠座為中心，沿人物朝向加減同一向量定位前後兩個短邊。兩個短邊中點的平均必須等於冠座中心。每邊十二旒，後排依髮際遮擋，遮住的仍保留排位。[合成設定](../../../tools/art40/regalia.cjs)從上次提交及封存底稿還原兩份參照圖集，核對生成記錄中的雜湊。冠座圖集各為 1536 × 1024，每格 512 × 512。設州牧舊構圖切去冠頂，採用留出完整冕板空間的新整圖。
- 曹丕受禪、甘露之變的回放改為共用對應封面。設州牧初測 390 × 844 彈窗時，左側只顯示到原圖橫座標 759，未達 680 的要求。三幅事件都改用獨立圖文區，再以同一門檻驗收。

## 白馬與長坂

[兩戰對照](heroes.jpg)上排白馬，下排長坂。由左向右為遊戲舊版、首輪油畫和最後定稿。兩幅均屬 96 幅整圖重繪。首稿保留在同名 PNG，重構底稿以 `hero-` 為前綴。長坂另有兵器圖層。

- 白馬首稿停在兩騎交鋒。定稿取關羽已斬顏良、舉首衝出軍陣的瞬間。麾蓋傾斜，士卒的視線和後仰動作朝向關羽。
- 長坂首稿的趙雲持韁，追兵在遠山。定稿讓他一臂護住襁褓，一手挺槍，白馬踏水。甘夫人隨行，近處追騎側身避讓。另保留張飛斷後與曹軍追擊兩個不同場面。

## 圖稿與輸出

使用 OpenAI 內建圖像工具繪製。[封存的原稿與生成參數](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/2fb710516a509b1a797a539e834f77a28b00e27e/art40/input)有 138 對 PNG 和 JSON，包括首稿 96、冠服修訂 5、珠串 1、細節修訂 25、戰場重構 2、雙人拉閂 1、長坂兵器局部 2、冠座與材質圖集 2、設州牧新構圖 1、曹髦冕板底稿 1、十頂冠身紋飾 1、少帝局部 1。[提示詞](prompts.json)保留參照順序。遊戲參照檔取自開發基準，修訂時引用的本輪 PNG 取自封存。重跑圖像生成會變化，逐位元復算從已封存的 PNG 開始。

[輸出清單](files.tsv)依序列出主題、原寬高、選定原稿或合成結果的 SHA-256、標準版、放大版與備援版雜湊。107 幅選定圖為 1672 × 941，司馬炎為 1671 × 941。《甘露之變》和《董卓廢少帝》記錄標準版畫幅及兩種尺寸共用的透明圖層雜湊。標準版統一輸出 1672 × 941，3840 × 2160 為放大版。共 220 個主檔、三個載入備援檔及一個朝廷赤壁圖，合計 224 檔。兩種赤壁場面分開處理，周瑜督戰用 red-fleet，黃蓋火攻用 208-10。事件舊鍵 red-cliffs 對應曹操南征荊州。

## 復核

在專案根目錄執行。用 Node 23.7.0、sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0，瀏覽器用 tools/browser-tests 的鎖定依賴與 Chromium。需要原始基準和封存分支的 Git 物件。用空白的驗證目錄解封，避免與另一次生成的工作檔混用。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art40/replay
git archive 2fb710516a509b1a797a539e834f77a28b00e27e art40/input | tar -x -C build/art40/replay
(cd build/art40/replay && shasum -a 256 -c ../../../docs/verification/art40/inputs.sha256)
export ART40_INPUT=build/art40/replay/art40/input
shasum -a 256 -c docs/verification/art40/SHA256SUMS
node --v8-pool-size=4 --no-concurrent-recompilation tools/art40/covers.cjs --source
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

只核對版本庫成品可執行 `node tools/art40/covers.cjs`。使用 `--source` 會重新編碼並逐檔比較，`--install` 則會寫入遊戲檔案。兩種模式均由舊版重建《甘露之變》和《董卓廢少帝》，檢查臉部保護框和變動範圍。校閱頁在 `build/art31/local/covers40/index.html`，附加 `#weapons` 看趙雲與張飛、`#crowns` 看十二幅冕冠修訂、`#ganlu` 看曹髦與舊畫對照、`#249-01` 看高平陵、`#heroes` 看白馬與長坂三版對照，`#reported` 看七幅截圖對照，`#fixes` 看所有細節修正，`#special` 看指定十五幅。網頁模式可把本地校閱頁網址作為 browser.cjs 的第一個參數。

## 實測結果

- 由封存解出 276 個輸入檔，全部符合 [SHA-256](inputs.sha256)。由封存與指定舊稿重建 110 幅，重驗全體 224 檔。Web 構建 6,127 檔，逐一比對這 224 檔均一致。
- Chromium 156.0.8078.4 在本機檔與本地 HTTP 測試校閱頁。351 張圖完成解碼，包含 110 組對照圖、現用圖、放大版和 21 幅油畫首稿。簡繁搜尋、分組、切換版本、翻頁與鍵盤通過。
- [輪播取景](slides.csv)按 1672 × 941 座標記錄，28 幅 × 兩種輸出 × 四種視窗，共 224 組。390 × 844 直屏完整保留白馬、長坂，2560 × 1080 和 3440 × 1440 超寬屏保留兩幅武器尖端、主角面部及手勢。
- [事件取景](frames.csv)測 16 個場景 × 四種視窗，共 64 組，另測 64 組長文字捲動。測試使用構建的樣式、事件鍵解析及代表性彈窗，沒有逐場跑完整戰役。曾發現超寬螢幕截去隆中巾頂、低橫屏文字遮圖與直屏長對話溢出。調整取景、圖文分欄及捲動後重跑通過。
- 史事表檢查與上列四組 JavaScript 回歸通過，另用 `PYTHONPATH="$PWD/tests:$PYTHONPATH" python3 -B -m unittest test_remake_events test_remake_dated_events test_remake_event_transitions` 通過 33 項。計算與圖片清單見 [SHA256SUMS](SHA256SUMS)。
