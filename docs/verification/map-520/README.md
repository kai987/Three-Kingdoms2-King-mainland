# Map 5.20 武將畫像與頭像複核

以 [5.19](../map-519/README.md) 為對照。[計畫](plan.md) 固定輸入、門檻和保留範圍。依人物 ID 綁定常服與帝服。相似度採沿用的 SFace 特徵，在臉部對齊後，對原方向和鏡向分別正規化，取平均再正規化後算餘弦。直接按原始浮點值判斷是否達 0.85。這個分數供插畫篩選，無法判定角色身分或保證每位玩家都能一眼分辨。年齡、身分、性格依遊戲設定及美術判斷，人物使用固定年齡造型。

## 結果

|比較範圍|有效組合|原先 ≥ 0.85|目前 ≥ 0.85|目前最高|
|---|---:|---:|---:|---:|
|1,220 名常服|743,590|1,472|0|0.849952|
|另含 4 套帝服，排除同人兩種服飾|748,472|1,475|0|0.849952|
|55 名女性互比|1,485|1|0|0.802292|

- 21 張原稿共 358 幅候選。錄取 327 幅，其餘 31 幅中，15 幅接近保留畫像，7 幅接近其他新畫，3 幅目視年齡感或神態太像，6 幅為備選。無未配對者。893 幅常服與 4 幅帝服的檔案及取景不變。
- 女性清單來自美術計畫 52 名及 5.19 增補 3 名。目視複核[原畫](first/women-originals.jpg)，共調整 25 名。黃月英與夏侯氏從 0.8618 降至 0.5944，祝融與呂玲綺從 0.8356 降至 0.5789，大喬與甄氏從 0.8105 降至 0.6228。女性達 0.80 的組合從 7 對降為 1 對，甄氏與樊氏由 0.4990 升至 0.8023。新畫一位側顏、一位正面，眉眼、臉型和衣飾可分辨。全體分數最接近門檻的馬岱與張寶都保留原畫。
- [第一次取景](first/women.jpg) 全體左右近似，女性平視向左 27 人、向右 5 人。維持畫像檔案、取景範圍及門檻，僅調整 29 幅新畫的鏡向顯示。現按兩個分組分別平衡，女性左上、正上、右上、向左、正面、向右依次 4、1、5、16、13、16，全常服依次 163、44、163、283、285、282。沒有達到俯視 10° 的頭像。
- 遊戲仍從畫像以 CSS 取景。實機名冊 1,224 個畫框最大單軸偏移約 0.512%，眼口距邊框餘量至少 14.35%。兀突骨、周倉、董卓三幅沿用舊圖，原方向與鏡向中僅一次有效偵測，見[單次偵測複核](single-detection.jpg)。姿勢和表情係數僅作輔助。
- [原先相似組合](pair.jpg)、[目前全名冊](nearest.jpg)、[目前女性](womenNear.jpg)、[女性分組](women.jpg)、[手機](mobile.jpg)、[全部重畫名冊](roster.jpg)、[實機](game.jpg)。預覽只在本機啟動。遊戲不載入比對模型、原稿或對照頁。

## 證據與範圍

[稽核結果](audit.json) 和 [瀏覽器核對](browser.json) 對照 1,224 張實際檔案。5 組 JavaScript 測試、59 項 Python 測試、17 頁換畫來源及頭像裁切檢查通過。[建置紀錄](build.json) 的 commit 為建置時的父提交，內容含本輪工作樹。測試紀錄見 node.log、python.log、browser.log 和 proof.log。沒有修改劇本、回合邏輯、資料模型或存檔。

- baseline.jsonl、targets.json、sheets.json、prompts.json 與 art.json 記錄來源、分組、重畫及目視退稿。角色以名冊序號和人物 ID 雙重核對。取捨規則在 tools/map-520/cover.py 與 solve.py。
- boundaries、measurements 和 review.jsonl 記錄原稿雜湊、裁切邊界、朝向、表情、退稿原因與最終選用。selection.jsonl 和 after.jsonl 依序記錄實機參數及對應量測。first 目錄保留初次取景及驗證。相似度模型輸出見 after.npy。
- pairs.json 各項為兩個名冊序號、舊分數與新分數。pairs 列出原先全部超線組合。nearest 和 womenNear 分別取現畫在其他人物或女性組內最相近的一幅，合併雙向重複。原稿在獨立驗收分支，校驗見 SHA256-raw。
- 初次增設兩組最近鄰時，瀏覽器測試後的資料核對讀到舊格式。重建 pairs.json 後重新執行核對。展示頁更新不會影響遊戲。

## 快速驗證

在本次提交的乾淨工作樹根目錄執行。工具依賴沿用 [5.17](../map-517/README.md)。本次採用 Python 3.13.16、NumPy 2.2.2、MediaPipe 0.10.35、OpenCV contrib 4.13.0.92、Node 24.18.0、Sharp 0.35.6、libwebp 1.6.0、Playwright 1.64.1。

```sh
. tools/map-502/env.sh
export TK2_PORTRAITS=520
d=docs/verification/map-520
b=build/m520
z=tools/map-520
common=tools/map-517
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$z/audit.py" | diff - "$d/audit.json"
```

## 從歸檔原稿複算

繪製含隨機性，以歸檔的原稿為共同輸入。沿用以上環境變數，在空的 build/m520 下執行。若本機替換過原稿或模型，先在新工作樹重算以免沿用舊量測。不同平台可能有浮點或編碼差異。

```sh
mkdir -p "$b"/{old,ref,raw,meta,tiles}
git fetch origin codex/map-520-validation-archives
git archive 9be07e7231e24cc0c1f816e44537e0394e739925 | tar -xf - -C "$b/raw"
cmp "$d/SHA256-raw" "$b/raw/SHA256-raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
git archive 652e1abfb8627f8aa629dbd4734471aaf8650590 game/assets/officers game/assets/court/rulers | tar -xf - -C "$b/old"
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o "$b/model.task"
curl -fL https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx -o "$b/sface.onnx"
echo "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  $b/model.task" | shasum -a 256 -c -
echo "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79  $b/sface.onnx" | shasum -a 256 -c -
python3 -B "$z/baseline.py"
cp docs/verification/map-519/after.jsonl "$b/before.jsonl"
node "$z/review.cjs"
node "$common/refs.cjs"
python3 -B tools/map-519/compare.py before
cmp "$b/before.npy" docs/verification/map-519/after.npy
python3 -B "$z/cover.py"
node "$common/import.cjs"
python3 -B "$common/measure.py"
python3 -B tools/map-519/expression.py tiles
python3 -B tools/map-519/compare.py tiles
python3 -B "$z/solve.py"
python3 -B "$common/install.py"
python3 -B "$z/audit.py" --index | diff - "$d/audit.json"
python3 -B "$common/install.py" --verify
cmp "$b/after.jsonl" "$d/after.jsonl"
python3 -B tools/map-519/compare.py after
cmp "$b/after.npy" "$d/after.npy"
```

## 測試和預覽

```sh
for name in portraits civil_portraits imperial_portraits officer_paintings battle_scene
do
  node "tests/test_remake_$name.cjs" || exit 1
done
PYTHONPATH="tests:$PYTHONPATH" python3 -B -m unittest test_remake_web_build test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits
python3 -B game/build_web.py --output "$b/site"
node "$common/serve.cjs" &
TK2_STATIC_TEST_PORT=8995 node tests/browser_static_server.mjs "$b/site" &
node "$common/qa.cjs"
node tools/map-518/proof.cjs
```
