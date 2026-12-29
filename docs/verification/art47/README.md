# 二袁、狄道、輔政與十二幅冕旒

[整幅對照](changes.jpg) · [袁術眉眼](eyes.jpg) · [劉禪通天冠](regent.jpg) · [冠位校正](fit.jpg) · [十二幅冕旒](courts.jpg) · [相鄰場景](series.jpg)

開發分支 `codex/art-review-31` 以 `5f8129bd652e9d2aaa1e04358acc4537785b1e2d` 為比較起點。範圍為 209 組中的 15 組，含 15 張標準圖、15 張放大圖和《奉迎漢獻帝》的同圖備援。另 194 組維持原雜湊。人物立繪、劇本和事件文字不變。[新舊檔案指紋](files.json)依序為標準圖和放大圖，銜接[前版清單](../art40/files.tsv)。

## 場景與取捨

整幅對照圖第一排左為[191 年 10 月的舊構圖](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81/game/assets/loading/history/191-10.webp)，右為畫風基準[《諸葛恪圍新城》](../../../game/assets/loading/history/record-183.webp)。其餘三排左為上版，右為定稿。相鄰場景圖每排中間為本輪主圖，兩旁為同劇本鄰圖或相鄰事件。

- **191 年《二袁的意圖》**回到月下隔案對坐。左方袁紹托腮，右方袁術斜倚，保留虎形籌、紅藍旗與江上營火。地點為劇本設景。重繪初稿在袁術鼻梁外側殘留深色突起，眼下有亮斑。從 (1272, 95) 取邊長 400 的頭部，先重繪目光，再從 1254 像素局部的 (350, 441) 取 362 像素放大作眉眼參照。最終只合入眉眼與鼻根，原尺寸壓縮前 4,134 像素變動。對照圖左為重繪初稿。
- **254 年《姜維進狄道》**改為隴西土城下勒馬受降。[《三國志·姜維傳》](https://zh.wikisource.org/zh-hant/三國志/卷44)記狄道長李簡舉城降。奉印、馬具和具體站位為敘事設計。視線由姜維移向李簡與印盤，盔甲和衣料減少輪廓亮線。驗收[桌面](jdidao-1440.jpg)及[手機](jdidao-390.jpg)的馬首、握韁及奉印雙手。
- **223 年《諸葛亮輔政》**保留諸葛亮高綸巾與指簡姿態，劉禪改用通天冠。[《三國志·後主傳》](https://zh.wikisource.org/zh-hant/三國志/卷33)記五月在成都即位，時年十七，授業畫面屬推定。[《後漢書·輿服下》](https://zh.wikisource.org/zh-hant/後漢書/卷120)分列通天冠與高山冠，前者頂稍後傾。[《晉書·輿服志》](https://zh.wikisource.org/zh-hant/晉書/卷025)載卷梁、展筒、金博山及黑介幘。依使用者提供的兩幅冠圖重畫卷梁樣稿，採黑紗高冠、前部橫筒、山形金飾、短簪及頷下系纓，配絳紗袍、黑緣白紗中衣。沒有史料能確認這場議政的實際冠服。案後看不到革帶、佩玉及鞋履，維持原取景。
- **[冠位校正](fit.jpg)**　初版兩層圓帽及直梁試稿均未採用。從原畫 (957, 0) 取邊長 715 的區域，將卷梁版冠服合回原圖，保留雙眼、鼻口及諸葛亮。左圖的冠帶在耳側偏高，再從 1254 像素冠服局部 (375, 158) 取 640 像素見方重繪。右圖沿額角髮際向下收至耳上，金博山隨眉心與鼻梁方向調整。第一輪只以水平線檢查額角，誤將 (1304, 320) 處斜向髮際算作越界，改以隨眉骨傾斜的界線核對。標準圖編碼前兩版冠位相差 43,487 像素，冠服定稿與原圖相差 199,418 像素。見[桌面](regent-1440.jpg)及[手機](regent-390.jpg)。

## 冕旒與可視區

[局部對照](courts.jpg)每兩圖一組，左舊右新。依次為孫權、漢靈帝、曹丕、曹叡、漢獻帝即位、奉迎漢獻帝、曹操受封魏公、袁術、劉備、司馬炎、劉辯、曹髦。維持原[冠座和兩端中點](../art40/crowns.csv)及遮髮關係。兩端各十二旒，長邊不加珠。

- [229 年武昌稱帝](wu-1440.jpg)兩端由各自掛點沿線量起皆 282 合成層像素，折算標準圖約 64.4 像素。上一版後排只有 211.5 合成層像素。冕板有傾斜，末珠隨之錯落。另查[手機畫面](wu-390.jpg)。
- [十一組掛點及落點](threads.csv)共 264 串，以各冠座局部二倍座標記錄。角度由鉛垂線向右為正，首尾距離允差 0.002 像素。除孫權外沿用原前四後三。兩端按人物動向輕擺，同排角度和受光略有變化，逐排核對末端不交叉。白玉與珊瑚依場景調整明度，遠排更暗。甘露之變另沿用[原有 24 條曲線](../art40/ganlu.csv)，只減輕珠光，保留遇刺瞬間的甩動。這些都是靜態畫面。
- [輪播裁切](slides.csv)涵蓋標準和放大兩版，31 組各 4 種尺寸，共 248 項。另檢查[事件畫面](frames.csv)18 組各 4 種尺寸共 72 項，以及長文捲動 72 項。狄道在超寬屏留左側暗區，避免裁掉印盤。Web 建置核對 224 個檔案。校閱頁首次大量並發請求出現連線重置，改為三路依次解碼，優先顯示連結指定場景。[最終測試](gallery.json)包含 390 及 1440 像素視窗、二袁及劉禪三版切換和 77 張圖解碼。

## 重建

[驗收分支原稿](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/febab1948c246ce8be7658d391044a87999491eb/art47)包含內建圖像工具生成的 10 份 PNG、相應記錄及 15 份參照。兩張使用者提供的冠圖未另行封存，留存據此繪成的通天冠樣稿供重建。另取同分支封存的前版底稿和冠座。見[提示詞和參照雜湊](prompts.json)、[輸入校驗](inputs.sha256)及[交付校驗](SHA256SUMS)。保留完整 Git 歷史以取得舊版底稿。Node 23.7.0、Sharp 0.35.6、libvips 8.18.8。原稿二袁和狄道為 1672 × 941，冠、眉眼局部各 1254 × 1254，珠串 1024 × 1536。司馬炎沿用 1671 × 941 底圖。統一標準輸出 1672 × 941，3840 × 2160 為放大版。眉眼和通天冠分別按兩種輸出尺寸從局部原稿合成。

在專案根目錄使用已安裝的專案依賴。下列檢查由封存輸入重新編碼，逐檔與遊戲比對。只在更新正式素材時使用 `node tools/art47/pack.cjs --install`。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art47
git archive febab1948c246ce8be7658d391044a87999491eb art47 art40/input | tar -x -C build
(cd build && shasum -a 256 -c ../docs/verification/art47/inputs.sha256)
node tools/art47/pack.cjs
node tests/test_remake_survey_art.cjs
node tests/test_remake_loading_cover.cjs
node tests/test_remake_events.cjs
node tools/art40/covers.cjs
python3 -B game/build_web.py --output build/art47/site
node tools/art40/browser.cjs --art47
node tools/art47/gallery.cjs
node tools/art47/check.cjs
```
