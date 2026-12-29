# 君主肖像與封面對照

以 `6ffe4503f12257cdf9292ffb95d1bcb2cbac4f34` 為底本，保留[曹操、劉備、孫權的十二張定稿](../art45/README.md)。名冊取 CourtRulers、CourtCostumes 和其他以 `-chief` 結尾的邊地首領，按人物鍵去重。這套靜態名冊共 161 人、195 張，含各年齡、常服、朝服和冕服。換君主後臨時繼位的一般武將、隨機子女或文吏仍沿用各自圖庫。

[用光與筆觸](light.jpg) · [人物與封面局部](covers.jpg) · [十九張冕服](crowns.jpg) · [名冊一](roster-1.jpg) · [名冊二](roster-2.jpg) · [名冊三](roster-3.jpg)

![《諸葛恪圍新城》及新舊君主定稿的光色、筆觸與材質比較](light.jpg)

## 比對結果

- 先對照《諸葛恪圍新城》的人臉亮部、鬚髮和衣褶，再核對首批三位君主。新稿保留膚色冷暖、暗部收邊、織物與金石的質地，讓背景遠景退後。肖像視距較近，眼部和冠飾比封面群像清楚，陰天、室內和黃昏場景保留各自的光色。
- [參照座標](../../../tools/art46/references.cjs)按 280 像素寬的封面校樣記錄。直接比對與同人換裝分列於本機頁。李傕與郭汜同場只採造型參考，西域長史為職務參考，邪馬臺以卑彌呼遣使造型為準。標題中出現而畫面未能確認者不借用旁人容貌。馬超改為白纓素鐵盔，司馬炎朝服和冕服改回青年短鬚，卑彌呼採用素簪、盤髮、勾玉及麻衣。
- 逐張檢查冠簪。袁術常服的橫簪兩端曾誤掛四列白珠，採用獨立補繪稿的兩段局部，保留金簪、花紋、面容、胸前佩飾及原背景。常服、日常朝服與大典分開。大典以前後短邊各十二旒為準，前後伸出距離相同，保留金紋冠座和後旒遮擋。續修時將這十五張及首批四張一併按[冕旒前四後三規則](../../art-development.md#大典平冕)重製。逐一沿髮際及橫簪修正遮擋，十九張共 456 串，依[冕板比例與油畫材質](../art47/README.md#冕板比例與油畫材質)重定板形和受光。先定前旒四寸和後旒三寸，再處理遮擋。新繪的十五張冕服中十張用白玉，曹叡、曹芳、曹髦、曹奐及司馬炎五張用珊瑚。冠制參考[《後漢書·輿服下》](https://zh.wikisource.org/zh-hant/後漢書/卷120)和[《晉書·輿服志》](https://zh.wikisource.org/zh-hant/晉書/卷025)。具體面貌、紋飾與色調是美術詮釋。
- [206 張候選與退回原因](trials.json)中採用 183 張，另有袁術局部補繪一張。原稿為 1254 × 1254，直接取 1080 × 1080。以[逐張取景表](plan.json)覆核輪廓及冠座，模型容易漏掉纓羽、細簪和冕板。新稿最高點距頂 59～100 像素。全幅顯示，不再沿用袁術舊的局部放大。120 張舊版 176 像素縮圖另存，網頁包不載入這些縮圖。
- [實裝表](installed.json)與[角度及人臉複核](audit.json)對應最終 WebP。183 張均有雙向量測結果，水平角 −23.77°～23.56°，俯仰角 −8.80°～13.74°。按顯示方向左轉 45、正面 73、右轉 65，微仰 16，正面仰頭 0。以未取整數值驗收。
- 使用[原有人臉量測工具與模型](../turn25/README.md)，就新稿與全部 1316 張立繪去重比較，另計同人分期 40 對。223,952 對異人組合有 [132 對達到 0.85 的人工複核線](pairs.jpg)，圖中每行由左至右兩張一組，依 audit.json 順序排列。眉眼相近的情況仍存在，以然弗與伯濟國主最高（0.90278），其次為蹋頓與臧霸。對照髮際、臉寬、眉眼、冠服和身份後保留，沒有共用同一張成品。此數值供比對，不證明人物身分。

## 複算

[驗收分支的固定版本](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/32e2cc4fe7cd77a555de8f211785866cf8121305/art46)保存原稿、提示、封面局部與前一版對照。從已封存的生成結果開始複算，模型另畫無法保證逐像素相同。環境沿用[上一輪](../art45/README.md)。需有完整 Git 歷史及兩個人臉模型。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art51/replay
git archive e21d3cd7ad86ead0649f721bb18b761d0cd5d749 art51/input | tar -x -C build/art51/replay
(cd build/art51/replay && shasum -a 256 -c ../../../docs/verification/art47/material.sha256)
export ART51_INPUT=build/art51/replay/art51/input
mkdir -p build/art46/replay
git archive 32e2cc4fe7cd77a555de8f211785866cf8121305 art46 art45/ref art40/input/ornament.png art40/input/support-1.png | tar -x -C build/art46/replay
(cd build/art46/replay && shasum -a 256 -c ../../../docs/verification/art46/inputs.sha256)
export ART40_INPUT=build/art46/replay/art40/input
export ART46_INPUT=build/art46/replay/art46/input
node tools/art46/scope.cjs
node tools/art46/references.cjs
diff -r build/art46/ref build/art46/replay/art46/ref
node tools/art46/registry.cjs
node tools/art46/assemble.cjs --check
python3 -B tools/art46/audit.py
node tests/test_remake_ruler_oils.cjs
node tests/test_remake_survey_art.cjs
bash tools/art39/test.sh
node tools/art46/gallery.cjs
node tools/art46/check.cjs
node tools/art46/proofs.cjs
shasum -a 256 -c docs/verification/art46/SHA256SUMS
```

預覽頁位於 `build/art31/local/covers40/oil46/index.html`。可向 check.cjs 傳入此頁的區網網址，另驗證手機版。遊戲測試包含 30 個劇本、分齡與換裝、一般及舊名冊、資源失敗回退，並在瀏覽器解碼 1316 張圖、檢查 6580 個顯示框。
