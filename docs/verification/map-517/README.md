# Map 5.17　武將繪像與取景

本輪基於 main 的 bf7b824716324b2bb8c414ac52182a8100b448a6。開工與推送前均核對遠端。開發分支為 codex/map-517-portrait-poses。測量約定見 [plan.md](plan.md)，逐人結果見 [selection.jsonl](selection.jsonl)。[名冊對照](gallery.jpg)、[帝服](royal.jpg)、[手機放大](mobile.jpg)和[劇本畫面](game.jpg)均為瀏覽器實拍。

## 分布與美術取捨

以觀者左右為準，普通衣裝按身份去重。各格記原人數 → 現人數。四幅稱帝後畫像獨立統計。

| 俯仰 | 左 | 中 | 右 |
| --- | ---: | ---: | ---: |
| 仰 | 81 → 146 | 112 → 49 | 773 → 146 |
| 平 | 6 → 244 | 64 → 268 | 135 → 244 |
| 俯 | 0 → 49 | 23 → 25 | 26 → 49 |

對照 1,098 名武將及 122 名君主，共 1,220 名。32 張原稿圖集提供 944 個候選，664 人換用新畫，556 人沿用舊畫。當中 51 張新畫和 129 張舊畫按顯示需要水平翻轉。另有 4 套帝服保留，2 套向左顯示。翻轉只作用於繪畫，印章、姓名和交互座標保持原向。夏侯惇保留原向。沒有增加頭像圖片、變更存檔或遊戲人物屬性。

角色取向見 roles.json 和 plan.py。曹操與劉備正面，周瑜與孫策向兩側平視，諸葛亮俯首，關羽和張飛保留昂首的神態。缺少明確性格設定時參考職務、武力、智力、統率或德行。這些是遊戲美術判斷。solve.py 用實測姿態篩選每個人專屬的可用畫像，綜合偏好、表情可讀性、保留原畫和全局名額決定選稿。原畫身份與裝束由參考圖和格位約束，重繪可改變五官、衣紋等細節。少量翻轉也會改變配飾所在側。

## 測量與驗收

以 MediaPipe 的臉部變換矩陣前向向量估算偏航和仰俯。原向及鏡向分別偵測，還原至原方向後平均有效值，再按實際顯示方向分類。偏航正向為右，仰俯正向為上，各自以 ±10° 劃界。美術畫像的角度是估計值，臨界幾度的分類會對模型及平台敏感。以兩頰中點估算臉部中心，眼至下巴距離和眼口外緣決定縮放，並限制在原畫內。取景參數按服裝記錄，DOM 和戰場 Canvas 共用。軟體內無需載入偵測模型。

before.jsonl、after.jsonl 和 measurements/ 保留逐圖測量及原檔 SHA-256。每個 pose 依次為偏航、仰俯、翻滾角，再依序為兩頰中點、眼中心、鼻尖、下巴、兩眼外角、上唇、兩側嘴角、額頭的正規化座標。每幅至少一次有效，兀突骨、譚雄、周倉、董卓各只有一側有效，有[單側識別覆核圖](single-detection.jpg)。沒有放棄配對的身份。Mac 連線曾中斷，重試未留存的畫稿，h01 使用工具返回的 PNG 位元組。重新執行中斷的測量後再全量核對。保留最終完整批次。圖像生成不具逐位元可重現性，複算從歸檔原稿開始。

瀏覽器在實際遊戲載入 1,224 個名冊頭像，逐一解碼並量測 CSS 矩陣、物件位置與眼口邊距。最大單軸偏差 0.512%，眼口最小邊距 14.35%。30 個劇本與 5 個顯示位置共用各人原畫。詳見 audit.json、browser.json、node.log 及測試。build.json 記錄本機驗收建置時的基準 HEAD 及當時工作樹內容指紋。發布檔不包含原稿、分析模型或此對照站。

## 離線覆核與重建

從倉庫根目錄先核對交付資料。audit.py 只讀原始測量及實機檔案，毋須重跑配額分配或模型。

```sh
d=docs/verification/map-517
z=tools/map-517
b=build/m517
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$z/audit.py" | diff - "$d/audit.json"
```

使用獨立乾淨工作樹，沿用專案 Node 24.18.0、Sharp 0.35.6、Playwright、Python 3.13、MediaPipe 0.10.35、NumPy 2.2.2、SciPy 1.15.2、OpenCV 4.13.0.92。開發工作樹的環境路徑由 tools/map-502/env.sh 設定。確認 Node 可載入 sharp。原始 PNG 放在獨立驗收分支 codex/map-517-validation-archives。圖集格位見 sheets.json，提示詞見 prompts.json。refs.cjs 用原版畫像建立參考，p22 直接取自 Map 5.15 歸檔 3322a55e266daef0b6e9eb8dcf463d4d082df7f2 的 p22.png。

```sh
. tools/map-502/env.sh
mkdir -p "$b"/{raw,old,meta,tiles,ref}
git fetch origin codex/map-517-validation-archives
git archive e34d58a0ee3946a65ce1a20edb1078126003b1e4 | tar -xf - -C "$b/raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
git archive bf7b824716324b2bb8c414ac52182a8100b448a6 game/assets/officers game/assets/court/rulers | tar -xf - -C "$b/old"
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o "$b/model.task"
echo "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  $b/model.task" | shasum -a 256 -c -
python3 -B "$z/plan.py"
python3 -B "$z/extra.py"
node "$z/import.cjs"
python3 "$z/measure.py" before
python3 "$z/measure.py"
python3 "$z/solve.py"
python3 "$z/install.py"
python3 "$z/measure.py" after
python3 "$z/install.py" --verify
```

要隔離平台差異，亦可直接使用留存的 measurements/ 與 before.jsonl，分別複製到 build/m517/measured/ 和 build/m517/before.jsonl，省略前兩次測角。輸出會覆寫獨立工作樹內的候選畫像及取景登記。測試與本機預覽使用下列命令。

```sh
for name in portraits civil_portraits imperial_portraits officer_paintings battle_scene
do
  node "tests/test_remake_$name.cjs" || exit 1
done
PYTHONPATH="tests:$PYTHONPATH" python3 -B -m unittest test_remake_web_build test_remake_portrait_static test_remake_portraits test_remake_civil_portrait_static test_remake_retainer_portraits
python3 -B game/build_web.py --output "$b/site"
node "$z/serve.cjs" &
TK2_STATIC_TEST_PORT=8989 node tests/browser_static_server.mjs "$b/site" &
node "$z/qa.cjs"
```
