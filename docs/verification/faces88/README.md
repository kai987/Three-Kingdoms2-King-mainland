# 人物畫像與面部斑點複核

[十五人前後對照](compare.png) · [274 與 40 像素取景](framing.png) · [桌面紀錄](chromium.json) · [手機視口紀錄](webkit.json)

使用 [55379ca69](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/55379ca696b464e2327e2f8dcb7615ecec892d75) 的畫像與鍵值作為[對照](plan.md)。圖冊 1,134 張中更新 13 張，另修兩位域外君主及其舊版縮圖。人物鍵、所屬、家譜、分齡、抽選、遊戲規則和存檔未改。造型為美術想像。

## 取景及辨識

- A051 祝融保留羽冠、珠辮、獸皮及瀑布，改眉弓、鼻唇和下頜。首版神態仍硬，採用第二版。A082 羊徽瑜換用獨立設計的五官，保留花簪、藍衣及山水。
- A080 鮑三娘的首版取景過緊，第二幅單人方稿頂空不足。採用直幅稿，保留髮頂、紅帶、肩甲與披巾，下緣到上胸。以左右眼外角間距除以畫寬，從 0.113830 增至 0.164539，增加 44.55%。
- 吳皇后、滕皇后、朱皇后、鍾琰、張皇后、徐夫人、清河公主改以臉型、眉眼、口鼻和神情區分。張皇后首版和朱皇后均為濃眉、緊唇，另選較圓潤的新版。[21 對 SFace 餘弦相似度](comparison.json)全部下降，平均 0.7655 降至 0.5366，最高 0.8602 降至 0.6738。數值用於排序和複核，無法保證主觀觀感。
- 謝夫人前兩版俯仰角為 −10.19649°、−10.17094°，均退回重畫。採用稿為 −5.096865°。[15 張成品](angles.json)的頂空約佔 5.28% 至 7.31%，均通過轉頭與俯仰限制。每張均量測正向與鏡向並還原方向。
- 依[既有比對庫](../faces87/gallery.json)核對 3,234 個檔案，含換裝、分齡與縮圖，無未檢出項。新圖與其餘圖逐一比較，排除本人及同源君主縮圖。13 張女性畫像的跨庫最高分 0.781323。末盧與沃沮分別有 17、2 筆達到 0.80，均低於 0.85。逐一檢視，末盧額高、眼窩深、下頜收窄，沃沮頰寬、上唇較厚。兩人保留與原畫相符的輪廓。候選檔名與得分列於 angles.json 的 review 欄。

## 斑點複核

[原庫量測](skin-before.json)按眼線、鼻尖定位雙頰與鼻梁，找出暗於周邊的局部斑點。將面頰特寫分組目視檢查，回看有疑問的原圖。確認成簇的謝夫人、全皇后、南陽王夫人、沃沮和末盧五人已重繪。袁夫人臉側單痣保留，王經之母等人的年齡紋理保留。其他新繪人物也查驗面部。保留油畫光影與筆觸。

[複測](skin-after.json)記錄的是候選暗點位置與局部對比。皺紋、顏料和髮絲也會觸發，分數不能解讀為雀斑數量。小圖、陰影、面部遮擋和低對比的細點仍可能漏判。13 位女性另以家譜卡片與原生方圖核對。

## 交付與復算

[變更](changes.json)比對本輪前後檔案。遊戲內 portrait-revisions.json 保留最早已發佈版本的雜湊，南陽王夫人沿用原始 CDN 對照。域外君主原生 1080 方圖另產生 176 舊縮圖。正式包只載入完整方圖。桌面 Chromium 1600 × 944 與 WebKit 模擬手機 430 × 932 各查 13 張家譜卡、15 人各 5 個顯示位置，所有新圖以本機正式包回應 200。未修改的外部圖片由 Playwright 對應本機檔案。未使用實體手機，未測公網 CDN。[回歸記錄](tests.txt)含 10 組 Node 和 69 項 Python 測試。

[原稿](raw/)和[裁切表](crops.csv)是正式檔案的復算起點。圖像生成含隨機性，[提示詞](prompts.json)供造型追溯。參考 record-183、曹操、劉備、孫權及各人對照版。hero1 依次為祝融、鮑三娘、羊徽瑜、吳皇后。court1 為滕皇后、朱皇后、鍾琰、張皇后。fall1 為徐夫人、清河公主、謝夫人、全皇后。fix1 為謝夫人、南陽王夫人、張皇后、祝融。只取裁切表所列格子。單人直幅稿供鮑三娘、沃沮、末盧使用，單人方稿供謝夫人使用。

從倉庫根目錄執行。需要對照提交、libwebp 1.6.0、Node 24、Playwright、Python 3.13、OpenCV 4.13、MediaPipe 0.10.35、NumPy 2.2.2。沿用 turn25 量測工具與 build/m520 下的 model.task 和 sface.onnx，載入時驗證模型 SHA-256。復算時可不帶本機特徵快取。

```sh
sh tools/faces88/export.sh
python3 tools/faces88/install.py
python3 tools/faces88/scan_skin.py before
python3 tools/faces88/scan_skin.py after
python3 tools/faces88/audit.py
node tools/faces88/compare.cjs
sh tools/faces88/test.sh
python3 game/build_web.py --cdn --output build/faces88/web
mkdir -p build/faces88/hosting
ln -sfn ../web build/faces88/hosting/Three-Kingdoms2-King-mainland
python3 -m http.server 19288 --bind 127.0.0.1 --directory build/faces88/hosting
```

於另一終端執行。不同瀏覽器、字型或模型後端可能造成截圖或浮點值差異。雜湊清單驗證本次提交的成品與記錄。

```sh
node tools/faces88/ui.cjs chromium
node tools/faces88/ui.cjs webkit
shasum -a 256 -c docs/verification/faces88/SHA256SUMS
```
