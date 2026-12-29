# 武將相似畫像逐對複核

[逐對明細](pairs.csv)以 art54 原序編號，兩個圖號對應[名冊](../art37/base.json)的索引。輸入來自 [27127766e](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/27127766e05fbad13e9f64b56c950c134c5dbd9f) 的 [2,776 對](../art54/audit.json)，含 619 人、628 張圖，已排除同人不同版本。以正式 WebP 計算 SFace 餘弦相似度，達 0.85 列入複核。分數僅作篩查，容易受到眼神、眉形、鬚髮及畫法的影響。

## 逐對判讀

1. 凍結[範圍及標準](plan.md)。核對每一對排序前的分數，按兩眼間距取眼鼻口區域，比較正反向亮度紋理，依局部相關排序。所有 2,776 對都看過對齊局部，逐對決定是否放大。對齊只用於檢視。
2. [1,169 對](second.json)再看遊戲方向的完整胸像，[381 對](tight.json)再放大五官。以同時相似的多處特徵和遊戲中混淆的可能性取捨。衣冠相同而臉型與五官有辨識度的保留。記下 [183 對容易認錯的部位](strong.json)。各階段清單的索引均為複核序，從 1 開始，對照 [scan.json](scan.json) 的 pairs 陣列。逐對表同時列原序及複核序。
3. 用遊戲繼承規則收錄的親子、祖孫、兄弟姊妹、叔姪和表堂親檢查共同祖先與旁系。[資料庫結果](family.json)未直接命中。另依文獻保留兩對血親。姓氏、姻親和結義不單獨作為血統依據。現有資料不能排除其他未記錄的遠親。
4. 原序 2240 孫綝、孫登沿用[孫氏旁系考證](../art39/README.md)，見[《三國志》卷六十四](https://zh.wikisource.org/zh-hant/三國志/卷64)。遊戲顯示孫𬘭。原序 2096 泄歸泥為扶羅韓之子，與步度根為叔姪，見[《三國志》卷三十](https://zh.wikisource.org/zh-hant/三國志/卷30)。兩對四張原檔不變。步度根在其他配對中也保留。
5. 其餘 181 對按人物鍵合成 [57 組](groups.json)。每組保留一人的全部版本，優先考慮知名度、封面形象和辨識度，例如趙雲、呂布、周瑜、荀彧、徐晃、夏侯淵與諸葛恪。知名度是美術判斷。組內如郝昭與皇甫嵩透過皇甫嵩與趙雲相連，就保留趙雲，重繪另兩人。逐對表「可區分」的一方有時因別對而重繪，最後一欄列出實際被替換的姓名。

## 繪製與選擇

- 使用內建 ImageGen 重畫 162 人、166 張，包括王濬、是儀、孫資、來敏各兩個年齡。按舊版保留服飾、甲冑、髮冠、性格及場景，用《諸葛恪圍新城》與曹操、劉備、孫權的油畫統一筆觸、明暗及材質。更換臉型、眉眼間距、鼻唇及下頜。域外人物的面相與場景屬美術重構。
- [封面與新舊像](face0.jpg)對照陳宮、王濬、張梁、郝昭、皇甫嵩、諸葛瞻。王濬參照兩幅不同時期的封面。保留戰時面相，將仰頭及吶喊收斂為胸像神態。[分齡對照](ages.jpg)按原檔方向顯示。是儀晚年另以這次選定的年輕像為參照。張楊、呼延勒及狗邪韓國主仍為 1,080 方圖。其餘版本依原稿實際取景邊長登記。
- [首輪](first.json)、[重畫及備選](retakes.json)包含同一服裝的多個候選。重畫指引中的灰邊供重新繪製時保留頂空。正式圖從原稿直接裁取單一方框，無放大、貼臉或旋轉。按原有鏡向顯示，沒有更動人物鍵、服別、分齡年份、劇本或存檔。
- [逐格判定](sheets.json)列出每稿的裁框、SHA-256 與退回原因。angle 為角度超限，edge 為頂空不合，match 為與原本人像低於 0.55，lookalike 為仍與不同人物達 0.85，alternate 為已有合格候選。僅頂空未過的稿件有部分重新取景，[原框](first-framing.json)保留供復查。任何超角度格均不准靠換框過關。新框重新量測。
- [人工退回](review.json)包括偏老、鬚髮、披肩，以及低於 0.85 仍難以分辨的方悅與西域長史府尉、伍延與賀邵、毌丘秀與焦彝、雷緒與鮑隆。用全庫其他人物複核，按定稿順序逐一加入新圖，最後再對完成的版本獨立計算。原始分數與重繪後分數均取六位小數。

## 實際結果

- [統計](summary.json)列出各階段及未採用原因。1,316 張之中 1,150 張雜湊未變，166 張由 67 份原稿的 581 個候選格選出，另有 16 個先前取景框。從歸檔逐一重裁原框及候選格，166 張入選 WebP 與遊戲實裝檔逐位元組一致。在另一個建置目錄重測 1,316 張原圖與候選稿，重建參照、分格、選稿與輸出雜湊，與本次定稿一致。
- 按上版 1,121 個版本與全庫其他人物的 846,318 對重新計算。原 2,776 對中有 1,743 對涉及更換畫像。更換後仍達 0.85 的 1,033 對全為原圖，包括兩對血親和 1,031 對可區分者。兩張均屬上版未重繪的君主像不在這個樣本。另將本輪每一幅新像與全庫其他人物[獨立比對](audit.json)，去重後 204,591 對，最高 0.849989。181 對需要重繪者落在 0.463093～0.845948。不同人臉型及服飾仍會有相近之處。
- 另附保留圖中分數高於 0.885 的 [35 對](remaining.jpg)及逐對[辨識依據](distinct.json)，編號為原序。這是補充說明的取樣範圍。決定重繪與否仍依逐對觀察。例如原序 1840 荀彧與陳群分數 0.900614，二人衣冠接近，眼形、鼻翼和下頜有別。姻親不作為保留理由。
- [實裝清單](installed.json)的邊長 274～1,080，三位君主均為 1,080。全部 166 張原向和鏡向皆成功量測。遊戲方向水平角 −24.641°～24.992°，俯仰角 −9.767°～15.437°，31 張正面均未仰頭。最高飾物頂空估計 5.06%～9.86%。[分齡](ages.jpg)同人前後期以外貌連續性判讀，來敏年少和晚年跨度最大，分數 0.427818。0.55 的下限用於同年齡、同服別新舊稿的對照。
- [實機樣式桌面截圖](frames-1080.png)與[窄屏截圖](frames-390.png)分別呈現 160 和 120 像素詳情圖。Chromium 讀取 Web 建置的樣式、名冊及圖檔，在五種視圖檢查 6,580 次載入與方形邊界。另測 14 組 JavaScript 套件、兩種寬度的各欄尺寸及事件編年檔。本機檔案與 HTTP 各檢查對照頁 166 張、配對頁 2,776 對。截圖與自動檢查不代替逐對美術判讀。

| 圖版 | 按順序查閱 |
| --- | --- |
| 舊版與重畫 | [1–40](change0.jpg) · [41–80](change40.jpg) · [81–120](change80.jpg) · [121–160](change120.jpg) · [161–166](change160.jpg) |
| 重繪後的特別相似組 | [1–50](pair0.jpg) · [51–100](pair50.jpg) · [101–150](pair100.jpg) · [151–181](pair150.jpg) |
| 每張新圖與最接近的另一人 | [1–60](near0.jpg) · [61–120](near60.jpg) · [121–166](near120.jpg) |

## 復算

[67 份原稿與各稿指令](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/7a1d34397ad6dcf69fb1812ba7ae22b09ea83a13/art55/raw)共 134 個檔案。[參照路徑與雜湊](inputs.json)對應本輪對照提交、上版封面裁框及本輪是儀的年輕稿。以 Node 23.7.0、Sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0 復裁，不需生成服務。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art55
git archive 7a1d34397ad6dcf69fb1812ba7ae22b09ea83a13 art55/raw | tar -x -C build
(cd build && shasum -a 256 -c ../docs/verification/art55/inputs.sha256)
shasum -a 256 -c docs/verification/art55/SHA256SUMS
node tools/art39/proof.cjs
node tools/art55/report.cjs
node tools/art55/replay.cjs
```

如需獨立重測，從只含解開的 raw 目錄開始。需有對照提交 27127766e、macOS Vision、Swift、Python 3.13、MediaPipe 0.10.35、OpenCV 4.13.0 及 NumPy 2.2.2。參照[原模型說明及 SHA-256](../art37/README.md)備妥 build/m520 下的 model.task 和 sface.onnx。Vision 版本可能影響頂空估計，歸檔逐格座標可直接復裁。人工選擇以複核紀錄為準。

```sh
bash tools/art55/rebuild.sh
node tools/art55/compare.cjs
node tools/art55/compare.cjs docs/verification/art55/second.json
node tools/art55/compare.cjs tight
python3 -B tools/art55/near.py
node tools/art55/inspect.cjs --all
node tools/art55/montage.cjs
node tools/art55/gallery.cjs
bash tools/art55/test.sh
bash tools/art37/logic.sh
```

逐對表在 build/art31/local/officers55/pairs.html，可選結論、搜尋武將或原序，亦能下載 CSV。重繪對照在同目錄的 index.html，可篩選分齡、晚年與封面。若本機有開啟 HTTP 服務，將該目錄的 URL 作為 test.sh 的第一個參數以同時檢查兩種入口。

[40 像素名冊](roster.png)按正式登記的分齡和鏡向顯示全部新像。[實測紀錄](checks.log)另含 188 項邏輯回歸及 1,316 幅實裝圖與 Web 包的逐檔核對。Web 建置先於提交，紀錄顯示的是基準版提交號，內容採用當時的工作樹。
