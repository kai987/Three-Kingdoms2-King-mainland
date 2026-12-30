# Map 5.22 武將畫像與取景

以 [5.21 複核名冊](../map-521/README.md) 與 [驗收計畫](plan.md) 為準。遊戲共用一張人物畫像，以 CSS 按畫像的實際臉部中心取景。常服與帝服各自有取景資料，戰場、名冊與人物詳情沿用相同圖源。本輪不動劇本、結算、存讀或地圖。

## 看圖與判定

- [實機](game.jpg)、[修改前後對照](gallery.jpg)、[戰盔復原](helmet.jpg)、[女性](women.jpg)、[手機寬度](mobile.jpg)、[候選](candidates.jpg)、[保留的相似組合](remaining.jpg)、[完整名冊](review.csv)。
- 固定 29 幅重繪、94 幅精修。78 位候選取前版頭像對照最高分的五人以內，並核對上次列出的組合。額外修改 57 位，21 位按[逐人理由](retain.json)保留。沿用趙氏貞、祝融原圖與原取景。55 位女性中重繪與精修各 9 幅。
- 戰盔沿用 5.19 夏侯淵、魏延、孫韶和徐盛的形制及配色。其他人物參考各自衣冠、鬚髮與場景，主要調整眉、眼、鼻、頜部比例。依照人物整體風格重畫，刺繡、甲片及構圖細節可能有細微變化。離線模型只用來輔助檢查，不能證明人物實際相貌。
- 以原始浮點值 ≥ 0.85 篩選，鏡向量測先交換眼、唇左右標記。兩個方向的 SFace 特徵各自正規化，平均後再正規化，以餘弦相似度比較。排除同一人的常服和帝服。共 748,472 對，143 對降至 32 對。32 對的兩人均沿用前版原圖，均涉及經人眼保留的候選。無新增達線組合。女性間達線為零。詳見 [stats.json](stats.json) 與 [pairs.json](pairs.json)。
- 比較 [首輪](first/stats.json) 與 [最終畫質](resolution.json)。首輪產出 206 幅備選稿，採用 180 幅。鮑三娘第一幅的微笑係數 0.6243 高於 0.62，改用較收斂的版本。曹仁與徐質、臧霸與湟中羌主早期試稿分別達 0.8648 及 0.8722，補畫後才入選。第二輪只補足同批 18 位大圖的細節。試選時卞喜受到其他圖變更影響，已鎖定首輪其餘 162 位選圖重算。孫權、孫皓各為 1,246 像素見方，其餘 16 幅為 619 像素見方。全批頭像取景最小跨度 192.15 像素。辛憲英、孫魯育分格去邊後由 410 變為 409 像素，未額外插值。姿勢、張嘴及微笑係數是複核提示，表情仍按實圖判斷。周倉與董卓各只有一個方向偵測成功，已[逐張核對](single-detection.jpg)，兩者均未換圖。
- [實機取景](browser.json) 由 Chromium 解碼並讀取真實的頭像框、變換矩陣、原圖尺寸和鏡向，核對 1,224 組。最大單軸偏移 0.537%，眼鼻口至少留有 8.34% 邊距。390 像素寬為瀏覽器模擬。驗證版本見 [build.json](build.json)，其中提交號指建置當時的父提交。五組 JavaScript 測試涵蓋畫像、文吏、帝服、全名冊及戰場，另有 59 項 Python 回歸測試。完整本機證據有 node.log、python.log、browser.log 和 proof.log。沒有把模型、對照頁或歸檔原圖打包進遊戲。

## 從原始檔複算

使用乾淨工作樹，沿用 [5.17 環境](../map-517/README.md)。本機使用 Python 3.13、NumPy 2.2.2、OpenCV 4.13.0、MediaPipe 0.10.35、Node 24.18.0、Sharp 0.35.6、libvips 8.18.8、Playwright 1.64.1。生成有隨機性，以保存的原稿為共同輸入。prompts.json 記錄各組繪製要求。sheets.json 的數字代表參照版本，字串指向第一輪的同名稿件。bloom 斷線後透過對話內參考圖重試，僅取女性九宮格。供圖的 SHA-256 另列在 SHA256-ref。不同平台編碼與模型運算可能有細微差異。

```sh
set -e
. tools/map-502/env.sh
d=docs/verification/map-522
b=build/m522
z=tools/map-522
shasum -a 256 -c "$d/SHA256SUMS"
mkdir -p "$b/old" "$b/raw" build/m519/old build/m520/old
git fetch origin codex/map-522-validation-archives
git archive c220ba06095496c02bef7e2366a73b4d966de07d | tar -xf - -C "$b/raw"
cmp "$b/raw/SHA256-raw" "$d/SHA256-raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
git archive 6993439b085ef395709139bc8863af6544a79ce0 game/assets/officers game/assets/court/rulers | tar -xf - -C "$b/old"
git archive 652e1abfb8627f8aa629dbd4734471aaf8650590 game/assets/officers game/assets/court/rulers | tar -xf - -C build/m520/old
git archive 0c4e6b44002594adc0628d26f3294e18b6944cfb game/assets/officers game/assets/court/rulers | tar -xf - -C build/m519/old
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o "$b/model.task"
curl -fL https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx -o "$b/sface.onnx"
python3 -B "$z/prepare.py"
node "$b/import.cjs"
node "$z/sheets.cjs"
(cd "$b/ref" && shasum -a 256 -c "../../../$d/SHA256-ref")
node "$z/candidates.cjs"
sh "$z/process.sh"
node "$z/previews.cjs"
python3 -B "$z/variants.py" --first
python3 -B "$z/variants.py"
python3 -B "$z/evaluate.py" --final
python3 -B "$b/install.py" --verify
python3 -B "$b/measure.py" after
python3 -B "$b/install.py" --verify
python3 -B "$z/audit.py" --full
python3 -B "$z/quality.py"
python3 -B "$z/check-release.py"
shasum -a 256 -c "$d/SHA256SUMS"
for name in portraits civil_portraits imperial_portraits officer_paintings battle_scene
do
  node "tests/test_remake_$name.cjs"
done
PYTHONPATH="tests:$PYTHONPATH" python3 -B -m unittest test_remake_web_build test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits
python3 -B game/build_web.py --output "$b/site" > "$b/build.log"
python3 -B "$z/check-build.py"
```

在兩個終端分別執行 `node tools/map-522/serve.cjs` 及 `TK2_STATIC_TEST_PORT=8999 node tests/browser_static_server.mjs build/m522/site`。再執行 `node tools/map-522/qa.cjs`。瀏覽器截圖、計時和工作樹版本號會隨執行環境變化。切換到新原稿時請在乾淨的建置目錄重跑。

以本次提交驗證已安裝內容使用 `--verify`。若從同一基線的舊遊戲資產重建，先用 `python3 -B build/m522/install.py` 寫入經雜湊保護的選定檔案。保留第一輪選圖、分組和測試記錄於 first 目錄，所有未採用稿件的索引與表情量測在 review.json。
