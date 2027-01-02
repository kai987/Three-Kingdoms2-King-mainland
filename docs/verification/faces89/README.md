# 人物肩部取景與四位女性校訂

[前後對照](compare.png)每組左為前版，右為採用稿。[實裝與縮圖](framing.png)按登記的顯示方向比較 274 與 40 像素。[開工計畫](plan.md)採用對照提交 `8c0369e0399f1622c78cbf726448a8ed593a1a6f`。造型及容貌皆為美術推定。

## 取景與人物

共改 22 張，沿用全部人物鍵。21 張補繪或重畫，1 張取自既有原稿。頭頂完整，下緣至少見部分肩膀，最遠到胸部下緣。另見[開發規則](../../art-development.md)。

| 人物 | 取稿依據 | 成品邊長 |
| --- | --- | ---: |
| A082 羊徽瑜 | 改為青年形象，舒展上眼瞼、提亮眼神，保留花簪、藍衣和水榭 | 1020 |
| A051 祝融 | 以[第一稿左上格](../faces88/raw/hero1.png)為依據重畫，保留自然膚色、羽冠、珠辮、獸皮和瀑布，補齊肩部 | 940 |
| A032 朱皇后 | 放鬆眉間和嘴角，豐潤面頰，保留青玉冠和宮階 | 1070 |
| A030 鍾琰 | 雙眼看向同一遠處，保留笑意、金簪和書架 | 1080 |
| 吳皇后、滕皇后、徐夫人、清河公主、全皇后 | 依前版眉眼、衣冠和環境延伸肩領 | 508 或 524 |
| 崔氏 | 從 art54 的 p020 第三格原圖重取，避開胸下束帶 | 274 |
| 張允、雷緒、武安國、朱異、虞昺、趙統、呂虔、張紘、曹植、劉曄 | 延伸畫面至肩部或上胸，核對冠帽、披風、肩甲、衣紋與鬚髮 | 446 至 488 |
| kin-13、kin-15 | 單一地域家族舊鍵。補全肩部、衣領和珠串，保留原髮髻、頭帶及米色背景 | 494 |

[篩查表](survey.csv)有 3,234 個檔案，包含換裝、分齡及縮圖。當中 2,946 個出現在服裝、地域人物或邊地人物靜態路徑清單。檔案數不等於人物數。兩次檢測結果一致，沒有未檢出人臉。以「下巴至底邊距離」除以「眼線至下巴距離」排序，先以小圖通覽，對兩端候選放大檢查衣領、披風、肩甲及胸下束帶。下巴高度無法取代肩部判讀，舊版低解析度影像、髮鬚遮擋及小圖的細節仍可能漏判。只對本次更換的圖逐張做實機介面測試。

[採用稿量測](angles.json)使用 MediaPipe 原向、鏡向兩次檢出後還原角度取平均，以檔案方向記錄。左右 −22.36° 至 23.17°，俯仰 −7.95° 至 12.08°，正面無仰頭。頂空佔邊長 6.87% 至 7.48%。清河公主在 court89 右上及 reserve89 左上的俯仰分別為 −10.38824°、−10.798375°，全皇后在 reserve89 右上為 −10.20702°。三格均退回，重繪後採用 eyes89 上排，分別為 −3.50322°、−2.89418°。

## 相似度與實裝

每張新圖用 OpenCV SFace 與其餘 3,233 個檔案比對。十張女性新圖最高 0.778812。[七人 21 組](comparison.json)最高為徐夫人與清河公主 0.725810，前版此組 0.673829。相似度僅用於挑選複查對象。

[達 0.80 的 272 筆](neighbors80.png)按新圖分列，首格為比對主體。放大[達 0.85 的 25 筆](neighbors85.png)，張紘佔 21 筆，另有朱異 1 筆、雷緒 1 筆、呂虔 2 筆。保留張紘原有細長下頜、短尖鬚和直冠。朱異的挑眉、雷緒的寬臉與長鬚、呂虔的方顎及眉骨仍可辨認。雷緒與另一紅纓武將、張紘與若干近似冠服的文官在小圖下仍有相似感。此輪補肩沿用原人物身分，未更換這些配對中的其他人物。

[變更表](changes.json)記錄這次替換前後的雜湊及原生尺寸。前版已替換過的項目沿用最初 CDN 對照。新畫像由本機正式包供應，舊版雜湊和現行雜湊均須吻合。兩個子女鍵在 ClerkBusts 登記原生邊長，保留其餘舊鍵尺寸、家庭抽選規則及存檔格式。

[Chromium 桌面](chromium.json) 1600 × 944 和 [WebKit 手機視口](webkit.json) 430 × 932 各驗證 15 張有家譜資料的卡片、22 張圖各 5 處顯示，包含名冊、圖鑑、戰場、單挑及詳情。逐一檢查載入路徑、回應碼 200、方形尺寸與可見範圍。未更換的外部圖以本機同檔回應。未使用實體手機，未測公網 CDN。[回歸紀錄](tests.txt)包括 10 組 Node、69 項 Python 測試，子女替換的額外斷言另行復測。

## 復算方式

使用 [PNG 原稿](raw/)、[原生裁切表](crops.csv)和 libwebp 1.6.0。原稿依圖像模型生成，造型參照 record-183、曹操、劉備、孫權及相應原人物。[提示詞](prompts.json)供追溯。生成有隨機性，從原稿開始可驗證裁切和編碼。單人原稿為 1086 × 1448，四格原稿為 1254 × 1254。舊稿 p020 的雜湊另與 art54 比對。未經縮放。

使用 Node 24、Playwright、Python 3.13、OpenCV 4.13、MediaPipe 0.10.35、NumPy 2.2.2 及 turn25 的模型驗證。需有對照提交和 build/m520 下的 model.task、sface.onnx。先核對提交內容，再從倉庫根目錄復算。在原始提交的工作區可直接執行下列步驟。不同瀏覽器、字型和計算後端可能影響截圖或浮點結果。

```sh
shasum -a 256 -c docs/verification/faces89/SHA256SUMS
python3 tools/faces89/survey.py
cmp build/faces89/survey.csv docs/verification/faces89/survey.csv
sh tools/faces89/export.sh
python3 tools/faces89/install.py
python3 tools/faces89/audit.py
node tools/faces89/proof.cjs
node tools/faces89/compare.cjs
node tools/faces89/neighbors.cjs
node tools/faces89/sheets.cjs
sh tools/faces88/test.sh
python3 game/build_web.py --cdn --output build/faces89/web
mkdir -p build/faces89/hosting
ln -sfn ../web build/faces89/hosting/Three-Kingdoms2-King-mainland
python3 -m http.server 19289 --bind 127.0.0.1 --directory build/faces89/hosting
```

在另一終端執行兩種瀏覽器驗收。

```sh
node tools/faces89/ui.cjs chromium
node tools/faces89/ui.cjs webkit
```
