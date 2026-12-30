# Map 5.18　武將平視重繪

以開發分支 codex/map-517-portrait-poses 的 f66bffa031d97bdbe77923691bc5c34ebdb9703f 為對照。開工及交付前遠端 main 均為 bf7b824716324b2bb8c414ac52182a8100b448a6。只變更畫像、尺寸和取景登記及離線工具。沒有改動人物屬性、劇本、回合、地圖或存檔。

[前後對照](gallery.jpg)　[重繪名冊](roster.jpg)　[手機](mobile.jpg)　[帝服](royal.jpg)　[遊戲](game.jpg)　[測量約定](plan.md)

| 按畫面方向統計常服 | 左 | 中 | 右 |
| --- | ---: | ---: | ---: |
| 仰視 | 146 → 146 | 49 → 49 | 146 → 146 |
| 平視 | 244 → 281 | 268 → 317 | 244 → 281 |
| 俯視 | 49 → 0 | 25 → 0 | 49 → 0 |

重繪 123 幅俯視和眼神朝下的龐統，按左、中、右各採用 37、49、38 幅平視畫。其餘 1,096 人及 4 套帝服保留圖檔、方向及取景。覆核既有縮圖後未再擴充名單。以人物原畫作參考，同一人物才可互選。保留諸葛亮的羽扇，修正蔡琰舊畫為女文士，曹沖採較年少的形象。重繪會改變五官和衣飾細節。兩幅新繪在顯示時水平翻轉。頭像沿用同一幅畫的取景參數。

從 11 張原稿的 188 個格位中選用 124 幅，無未配對人物。初批 a01 到 a06 仍有俯首，a07 多數抬頭過高，a08 到 a11 補齊平視名額。每格的身份、提示、邊界、雜湊、角度及選用結果分見 sheets.json、prompts.json、boundaries、measurements、choices.log 和 selection.jsonl。求解採用 5.17 的角色設定，謀士偏正面、武人偏側面。先按角色和角度排除不符者，再用最小成本指派平衡左右。臉部姿態用原向和鏡向測量，平均有效角度，按遊戲實際顯示方向以 ±10° 分格。模型量測的是頭部姿態，眼神由縮圖人工覆核。臨界值可能受模型與平台影響。

## 驗收

原始測量沿用 [5.17 的 after.jsonl](../map-517/after.jsonl)，欄位與工具版本見 [5.17 說明](../map-517/README.md)。本版 after.jsonl 由安裝後的 1,224 幅再次測量。兀突骨、譚雄、周倉、董卓僅有單側辨識成功，均為沿用的畫像，另見 [覆核圖](single-detection.jpg)。瀏覽器中眼口留在畫框內，最小邊距 14.35%，兩頰中點最大單軸偏移 0.512%，詳見 audit.json 及 browser.json。已核對七頁 124 人的前後圖路徑、頭像來源，以及 30 個劇本和 5 個頭像大小。59 項 Python 測試和 5 組 Node 測試通過。build.json 記錄本地測試建置時的基準 HEAD 和工作樹內容指紋。預覽服務曾隨工作階段中斷，已重啟並複查。

## 獨立覆核

在本版根目錄執行。共用工具以 TK2_PORTRAITS=518 選用本版資料。驗證 5.17 的歷史 SHA256SUMS 時，請在對照提交上執行。

```sh
export TK2_PORTRAITS=518
d=docs/verification/map-518
b=build/m518
z=tools/map-518
common=tools/map-517
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$common/audit.py" | diff - "$d/audit.json"
```

## 從原稿複算

使用乾淨的本版工作樹。生成有隨機性，複算從歸檔 PNG 開始。建置環境同 5.17，包括 Sharp、Playwright、MediaPipe、OpenCV、NumPy 和 SciPy。沿用前段環境變數。

```sh
. tools/map-502/env.sh
mkdir -p "$b"/{old,ref,raw,meta,tiles}
git fetch origin codex/map-518-validation-archives
git archive 10945a6b0e0b5f29d8b8ce9b69be041c56363a1c | tar -xf - -C "$b/raw"
cmp "$d/SHA256-raw" "$b/raw/SHA256-raw"
(cd "$b/raw" && shasum -a 256 -c SHA256-raw)
git archive f66bffa031d97bdbe77923691bc5c34ebdb9703f game/assets/officers game/assets/court/rulers | tar -xf - -C "$b/old"
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o "$b/model.task"
echo "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff  $b/model.task" | shasum -a 256 -c -
python3 "$z/plan.py"
cp docs/verification/map-517/after.jsonl "$b/before.jsonl"
node "$common/refs.cjs"
node "$common/import.cjs"
python3 "$common/measure.py"
python3 "$z/solve.py"
python3 "$common/install.py"
python3 "$common/measure.py" after
python3 "$common/install.py" --verify
```

如需隔離平台差異，可複製留存的 measurements 到 build/m518/measured 和 after.jsonl 到 build/m518/after.jsonl，跳過兩次 measure.py。測試與預覽命令如下。

```sh
for name in portraits civil_portraits imperial_portraits officer_paintings battle_scene
do
  node "tests/test_remake_$name.cjs" || exit 1
done
PYTHONPATH="tests:$PYTHONPATH" python3 -B -m unittest test_remake_web_build test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits
python3 -B game/build_web.py --output "$b/site"
node "$common/serve.cjs" &
TK2_STATIC_TEST_PORT=8991 node tests/browser_static_server.mjs "$b/site" &
node "$common/qa.cjs"
node "$z/proof.cjs"
```
