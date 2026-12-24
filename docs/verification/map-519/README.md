# Map 5.19　武將畫像核查與重繪

[原畫與新畫](gallery.jpg)　[女性人物](women.jpg)　[手機](mobile.jpg)　[180 張實機頭像](roster.jpg)　[帝服](royal.jpg)　[遊戲](game.jpg)　[核查範圍](plan.md)

開發分支 codex/map-517-portrait-poses。與 5.18 的 0c4e6b44002594adc0628d26f3294e18b6944cfb 比較。開工與交付前遠端 main 均為 bf7b824716324b2bb8c414ac52182a8100b448a6。遊戲只改動 180 張常服畫像、原圖尺寸與頭像取景資料。其餘 1,040 人及 4 套帝服逐檔校對雜湊與取景。頭像繼續從同一張畫裁切。遊戲執行時不載入分析模型。

## 核查結果

按人物 ID、遊戲名冊、事件和美術設定比對全部 1,224 幅縮圖。原有美術名單列出 52 人。額外核對蔡琰、高句麗于氏、邪馬臺國主，將這三個 ID 記在本版核查表。蔡琰在 5.18 已是女文士，保留該畫。共複核 55 名女性人物，重繪其中 18 人。未發現其他明確的性別錯配。無具名設定的通用職位保留其角色設定。模型只作插畫相似度、姿態和表情線索輔助，性別設定以名冊核對為準。

年齡依遊戲的出場年表選擇代表形象。特別複核年表退場時未滿 23 歲的 19 人。夏侯榮、劉琮等少年去掉成年人的濃鬚，張飛、許褚、夏侯惇等收斂張口和皺眉。周群和鍾繇另按小圖辨識度拆分鬚髮輪廓。沒有出生年資料的以服飾、職務及舊畫作參考。形象不隨劇本動態變老。

| 指標 | 5.18 | 5.19 |
| --- | ---: | ---: |
| 常服相似度最高值 | 0.948411 | 0.899809 |
| 至少 0.90 的配對 | 128 | 0 |
| 至少 0.88 的配對 | 494 | 190 |
| 超過張口或微笑覆核線 | 83 | 0 |
| 低頭格 | 0 | 0 |

常服 1,220 人共 743,590 對。孟達和陶璜由 0.948 降至 0.709，黃權和鄭泉由 0.945 降至 0.611。pairs.json 每列順序為兩個名冊索引、原值、新值。以兩眼外角、鼻、嘴角近似對齊臉部，將原向與鏡向的 SFace 單位向量平均後再次歸一，再算內積。0.90 是這批插畫的篩選線。髮冠、色調和畫風仍可能造成相似觀感。張口及笑容係數無法涵蓋所有表情，另以縮圖查看眉眼。沒有對史實相貌作推斷。

## 輸入與驗收

- baseline.jsonl 保留出場年表、三項能力、舊取景及核查分類。sheets.json 以格位綁定人選，prompts.json 記錄繪圖要求。僅採用同一人物的候選圖。boundaries、measurements 和 review.jsonl 記錄每格雜湊、量測與取捨。表情係數依序是張口、平均微笑及平均壓眉。最初兩組在追加表情要求前繪製，所有入選稿均套用同一表情檢查。
- 共 13 張原稿 196 格，180 人各選一格，沒有未配對者。首批有低頭、表情和相似度問題。w02 補繪女性人物，之後仍有阿貴與譚雄、嚴政與曲演過近，袁燿低頭。r01 解決三人缺額，r02 按縮圖補繪。保留 16 張落選稿及原因。先選可用稿較少的人，按相似度、姿態和表情排序，排除與已選者過近的圖。只翻轉新稿以平衡朝向，夏侯惇保留原眼罩方向。
- 原方向與鏡向各量測一次，取成功項的平均角度，以 ±10° 分格。常服平視左、中、右依次 280、306、280，仰視 158、37、159。兀突骨、周倉、董卓只有單側成功，另見[專項覆核](single-detection.jpg)。表情取第一個成功的方向。before.npy 和 after.npy 只含本遊戲插畫的比對資料。安裝時以 SHA-256 逐檔核對，沿用相同位元組的量測結果。
- 瀏覽器檢查 1,224 幅，兩頰中點最大單軸偏移 0.512%，眼口最小邊距 14.35%。對照九頁原圖和頭像來源。五組 Node 測試及 59 項 Python 測試通過。涵蓋 30 劇本、五種尺寸和帝服切換。build.json 記錄建置前 HEAD 和實際工作樹內容指紋，輸出路徑改記相對位置。

## 快速驗證

在本次提交的乾淨工作樹根目錄執行。工具依賴沿用 [5.17](../map-517/README.md)。本次採用 Python 3.13.16、NumPy 2.2.2、MediaPipe 0.10.35、OpenCV contrib 4.13.0.92、Node 24.18.0、Sharp 0.35.6、libwebp 1.6.0、Playwright 1.64.1。

```sh
. tools/map-502/env.sh
export TK2_PORTRAITS=519
d=docs/verification/map-519
b=build/m519
z=tools/map-519
common=tools/map-517
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$z/audit.py" | diff - "$d/audit.json"
```

## 從歸檔原稿複算

繪製含隨機性，以歸檔的原稿為共同輸入。沿用以上環境變數，在空的 build/m519 下執行。若本機替換過原稿或模型，先在新工作樹重算以免沿用舊量測。不同平台可能有浮點或編碼差異。

```sh
mkdir -p "$b"/{old,ref,raw,meta,tiles}
git fetch origin codex/map-519-validation-archives
git archive d148f6e84f450c9914e232d1b6f8f9b194f51f58 | tar -xf - -C "$b/raw"
cmp "$d/SHA256-raw" "$b/raw/SHA256-raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
git archive 0c4e6b44002594adc0628d26f3294e18b6944cfb game/assets/officers game/assets/court/rulers | tar -xf - -C "$b/old"
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o "$b/model.task"
curl -fL https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx -o "$b/sface.onnx"
echo "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  $b/model.task" | shasum -a 256 -c -
echo "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79  $b/sface.onnx" | shasum -a 256 -c -
python3 -B "$z/baseline.py"
cp docs/verification/map-518/after.jsonl "$b/before.jsonl"
node "$z/review.cjs"
node "$common/refs.cjs"
python3 -B "$z/compare.py" before
python3 -B "$z/expression.py" before
node "$common/import.cjs"
python3 -B "$common/measure.py"
python3 -B "$z/expression.py" tiles
python3 -B "$z/compare.py" tiles
python3 -B "$z/solve.py"
python3 -B "$common/install.py"
python3 -B "$z/audit.py" --index | diff - "$d/audit.json"
python3 -B "$common/install.py" --verify
cmp "$b/after.jsonl" "$d/after.jsonl"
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
TK2_STATIC_TEST_PORT=8993 node tests/browser_static_server.mjs "$b/site" &
node "$common/qa.cjs"
node tools/map-518/proof.cjs
```
