# 短邊寬度與冕冠整幅試繪

[六張近正面像新舊對照](front.jpg) · [十三張斜側像](profiles.jpg) · [十二幅封面](covers.jpg) · [冕冠局部](courts.jpg) · [手機](review-390.jpg) · [桌面](review-1440.jpg)

本輪以開發分支 `codex/art-review-31` 的 `000c1ad285cafcbcc3a1f463e4de874e31abe2ae` 為對照。納入十七人十九張大典像和十二幅有冕冠的封面。兩種年齡的孫權、劉協分別核對。三十一組都有對照圖。常服、通天冠、其他封面及遊戲規則不變。新稿供獨立試玩，保留原版遊戲檔案。

## 正面冕板

[《後漢書·輿服下》](https://zh.wikisource.org/zh-hant/後漢書/卷120)記載「廣七寸，長尺二寸，前圓後方」。七寸在額前，十二寸順鼻梁到後腦。轉頭時兩端有水平錯位，最左至最右的總寬會包含側邊。舊稿以整板跨度管理大小，近正面也沿用斜側面尺度，六張額前短邊均偏寬。

取舊稿轉頭絕對值小於 10° 的六幅，重繪後仍須保持近正面、不仰頭。量前緣兩角的水平間距，除以兩鬢連髮的寬度。舊稿讀取[首批](../art45/installed.json)及[續批](../art46/installed.json)前兩角和頭寬。新稿在 1254 像素原圖上標記，[坐標](../../../tools/art52/focus.json)中的 rim 依次為前緣左、右及兩鬢左、右的橫坐標。頭髮外緣和油彩邊界都有判讀誤差。0.87 至 1.18 是本批近正面像的美術檢查範圍，史書沒有規定頭寬倍數。

| 對照圖順序（每組左舊右新） | 舊稿 | 整幅試繪 |
| --- | ---: | ---: |
| 劉辯 | 1.479 | 0.918 |
| 曹操 | 1.552 | 1.035 |
| 幼年劉協 | 1.281 | 0.881 |
| 孫亮 | 1.533 | 1.100 |
| 劉禪 | 1.429 | 1.129 |
| 曹奐 | 1.415 | 1.135 |

## 畫法與限制

以人物原圖或上一輪試稿維持臉形、視線、衣飾與場景，參照[《諸葛恪圍新城》](../../../game/assets/loading/history/record-183.webp)。讓 ImageGen 同時畫髮絲、冠座、冕板、珠影和皮膚，修訂也以整張圖輸出。成圖只裁框、縮放與轉檔。核對冠座是否貼髮、珠影是否隨前額轉折、後旒是否退入陰影。另看[受禪](wei.jpg)的仰視和[甘露之變](ganlu.jpg)的後仰與珠串動勢。

[近正面局部](details.jpg)按表格順序每排兩人，保留原圖方向。[斜側面局部](strands.jpg)按十三張斜側像的排列順序，保留原圖方向。袁術、曹丕等試稿曾出現前旒數量偏差，經整幅再繪，十九張大典像均能數到十二串前旒。結果寫在 [edition.json](edition.json) 的 strands，該欄是人工判讀，程式只檢查記錄。不得把被髮髻遮住的後旒移到長邊以湊數。舊版精確排點的十二旒、每串十二珠及前四後三仍是成圖目標。新稿有單串珠數不符、遠景旒數偏少，遮擋處不能從可見長度還原全長。原有 744 串的幾何驗收僅適用於原版。試繪保留以供檢查，暫不替換發行資產。

## 輸出與測試

- 大典像原稿均為 1254 × 1254。從左邊界內移 87 像素，置中裁成 1080 × 1080，按冕頂各自取縱坐標，目標上空 83 像素，容許 54 至 108 像素。另有十張 176 × 176 的舊版縮圖。以[原向及鏡向量測](poses.json)核對左右不超過 25°、俯仰大於 −10° 且不超過 16°、近正面不仰頭。相似度只輔助複核容貌。
- 封面原稿十幅 1672 × 941、兩幅 1672 × 940，轉為 1672 × 941 標準版。3840 × 2160 由同稿放大。另有一張同圖備援。共 54 個目標路徑，網頁版按既有白名單收錄 44 個，排除舊縮圖。對照頁按遊戲鏡向顯示，點擊可切換新舊稿，下載保留原向。
- [對照頁測試](checked.json)在 390 及 1440 像素寬度各載入 86 張圖、切換 31 組。另以試玩版實際樣式表、事件資產與測試頁面核對[可見區](frames.csv)，包括 12 幅輪播標準與放大圖各四種視窗、六個事件各四種視窗。矩形檢查限於標記的臉與冕冠範圍。正式版四項回歸測試另列於末尾，驗證保留的正式版資料。

## 從原稿複算

參照[封面環境](../art40/README.md)及[人物量測模型](../turn25/README.md)。本輪為 Node 23.7.0、Sharp 0.35.6、WebP 1.6.0、Python 3.13.16、MediaPipe 0.10.35、OpenCV 4.13.0、NumPy 2.2.2。量測時檢查 build/m520 內兩個模型的 SHA-256。請在本版工作樹執行。重建以封存的原稿為起點，重新生成圖片不能保證相同像素。

[驗收封存](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/d8e0eabb90b6dacdd9e8afa811199ea5bf2661d2/art52/input)收錄 65 幅原稿與同名 JSON，含提示、參照路徑、來源 SHA-256 及尺寸。[原稿雜湊](inputs.sha256)覆蓋入選和未入選的版本。首輪 31 幅，近正面另試 12 幅，斜側另試 22 幅。入選記錄在 [focus.json](../../../tools/art52/focus.json)，未指定 source 的項目採用首輪。重建程式逐一追溯入選稿至遊戲原圖，核對 54 項輸出與[清單](edition.json)的一致性。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art52/replay
git archive d8e0eabb90b6dacdd9e8afa811199ea5bf2661d2 art52/input | tar -x -C build/art52/replay
(cd build/art52/replay && shasum -a 256 -c ../../../docs/verification/art52/inputs.sha256)
export ART52_INPUT=build/art52/replay/art52/input
node tools/art52/paintings.cjs
python3 -B tools/art52/audit.py
node tools/art52/check.cjs
node tools/art52/proofs.cjs
python3 -B tools/art52/preview.py
node tools/art52/frames.cjs
node tests/test_remake_ruler_oils.cjs
node tests/test_remake_survey_art.cjs
node tests/test_remake_loading_cover.cjs
node tests/test_remake_events.cjs
shasum -a 256 -c docs/verification/art52/SHA256SUMS
```

以本機 HTTP 服務開啟 `build/art31/local/covers40/oil52/` 可瀏覽對照，`game/` 為獨立試玩版，`images.zip` 包含試繪圖與清單。封存腳本只供建立新驗收版本時使用。複算不必改寫 Git 分支或原圖。
