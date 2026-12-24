# Map 5.24　人物分期與冕旒

[本機遊戲](http://127.0.0.1:9003/Three-Kingdoms2-King-mainland/?full=1#red-fleet) · [本機對照](http://127.0.0.1:9002/) · [孫權兩幅帝服](http://127.0.0.1:9002/#sun) · [逐人取捨](choices.tsv) · [查核依據](../map-523/README.md) · [門檻](plan.md)

## 實際採用

- [王濬等 8 人](restore.jpg)在晚年恢復 5.20 原檔，保留原取景與朝向。王濬從 266 年切換。263 年仍用壯年，279 年為白鬚水師像。
- [孟光、來敏、宗預、柳隱、士燮](redraw.jpg)各自另繪晚年。年分依劇本生年及任職階段選定。王思、向充等人的生年存疑，採用遊戲設定。不變更生卒、登場或在野條件。
- [其餘 27 人](late.jpg)均有分期。杜襲、李嚴、吳班、王伉、婁圭、龐羲復用原檔，其餘 21 人另繪。趙雲保留白纓盔與披風，後期僅稍顯成熟。孫權另含同齡帝服，故這一組有 28 列。
- [曹操、劉備、孫權、袁術、孫皓](crown.jpg)的冕旒分前後排。曹操為假想帝服。後排受頭部和冠體遮蔽，未要求各圖能看見所有後旒。首輪孫權去除側簾時誤留右側短旒，兩幅終稿都向下補齊前排十二串。保留失敗稿供對照。禮服樣式做了美術取捨，不能當作精確的服制復原圖。
- 40 人共 41 幅分期，另有 5 幅原路徑更新。14 幅復用與 32 幅重繪合計 46 幅。不增加獨立頭像或存檔欄位。1,224 幅基準畫像中的其餘 1,219 幅不變，包含趙氏貞和祝融。

## 採樣與驗證

[登錄資料](results.json)含路徑、起始年、來源、裁切和 SHA-256。時間採開局或當前年，不依賴真實日期。遊戲每次重繪從現有稱帝判定同步年份和君主，讀檔、換年、易主、禪讓選項和離開本局會刷新。劇本預覽另建君主集合，換劇本或世界模式重建。查詢單人只查表。孫權年長帝服載入失敗時依次試帝服、年長常服、壯年常服，保留既有像素稿後備。

[相似度與取景](metrics.json)沿用 5.21 雙向對齊及 5.22 原向量，分期與原圖交叉比較，排除同一人物身份。宗預與柳隱初稿雖低於 0.85，並看仍接近，另畫柳隱。司馬懿組稿仰俯角低於下限，改採單人重繪。指標是篩查工具，不能證明歷史容貌。[瀏覽器實測](browser.json)驗證 46 幅在 4:5 名冊中的中心與邊距，並在劇本介面依序驗證 249、234、208 年的孫權，另查手機寬度及 263、279 年王濬的選圖。[實機畫面](game.jpg) · [手機對照](mobile.jpg)

[孫權兩個年齡](sun.jpg)各自保留十二串前旒。讀取[靜態包](site.json)比對 1,265 個檔案 SHA-256，再依十二條垂線的末珠明暗轉折取樣。舊稿僅八處落在同一窄帶，新稿兩幅都達十二處，高度差分別為 1 和 2 像素。這是兩幅指定圖片的局部回歸檢查。劇本測試讀取全部 24 個史實與 6 個假想開局的實際日期、標誌及君主身份，共 841 次在仕或在野的出場，其中 143 次選用晚年稿。

## 複算

內建 ImageGen 按 [提示詞](prompts.json) 和 [分組](sets.json) 產出。模型生成有隨機性，以保存的 21 幅 PNG 為重算起點。參考圖檔雜湊見 SHA256-ref。使用 [5.22 環境](../map-522/README.md) 和相同模型。在本提交的乾淨工作樹執行以下指令。

```sh
set -e
. tools/map-502/env.sh
d=docs/verification/map-524
b=build/m524
z=tools/map-524
shasum -a 256 -c "$d/SHA256SUMS"
mkdir -p "$b/old" "$b/restored" "$b/raw"
git fetch origin codex/map-524-validation-archives
git archive 9eab5d87260ba730e7608e359ccd2f7dd3e18e02 | tar -xf - -C "$b/raw"
cmp "$b/raw/SHA256-raw" "$d/SHA256-raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
git archive 624e2369c03cc084da3d9a2a2582daea73a96d27 game/assets/officers game/assets/court/rulers game/portraits.css game/officer-paintings.js game/court-rulers.js | tar -xf - -C "$b/old"
git archive 6993439b085ef395709139bc8863af6544a79ce0 game/assets/officers game/assets/court/rulers | tar -xf - -C "$b/restored"
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o "$b/model.task"
curl -fL https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx -o "$b/sface.onnx"
sh "$z/process.sh"
node "$z/refs.cjs"
(cd "$b/ref" && shasum -a 256 -c "../../../$d/SHA256-ref")
python3 -B "$z/install.py" --verify
for name in portraits civil_portraits imperial_portraits officer_paintings portrait_eras battle_scene preview_factions
do
  node "tests/test_remake_$name.cjs"
done
PYTHONPATH="tests:$PYTHONPATH" python3 -B -m unittest test_remake_web_build test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits
python3 -B game/build_web.py --output "$b/site"
node "$z/check-site.cjs"
```

另開兩個終端執行 `node tools/map-524/serve.cjs` 與 `TK2_STATIC_TEST_PORT=9003 node tests/browser_static_server.mjs build/m524/site`，再以 `node tools/map-524/qa.cjs` 實測。使用空閒連接埠。此步會重拍瀏覽器截圖，光影、載入進度與字體可能隨機器不同。
