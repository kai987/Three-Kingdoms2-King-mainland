# Map 5.21 武將畫像複核

[篩查計畫](plan.md) · [完整名單 CSV](review.csv) · [女性](women.jpg) · [戰盔](helmet.jpg) · [夏侯淵五版](xiahou.jpg) · [相似組合](compare.jpg) · [窄螢幕](mobile.jpg)

本次僅整理返工清單。未改遊戲、立繪、取景或存檔。5.20 的 1,220 名武將與 4 套帝服逐幅檢查，回看 5.16 至 5.19 的版本。五版 6,120 份檔案全部對上 Git 和既存 SHA-256。878 幅曾換畫，346 幅原圖未換，上次 5.20 換了 327 幅。沒有產生新美術原檔，證據同開發分支保存。

|建議|全體畫幅|其中女性|範圍|
|---|---:|---:|---|
|重繪|29|9|從較早的造型取回盔甲、氣質、年齡或自然表情|
|精修|94|9|保留主體，調整面部或補細節。其中 29 幅須補眼口、髮絲或甲片層次|
|對照候選|78|0|只需並排複核，不預定重繪|
|保留|1,023|37|趙氏貞、祝融指定保留|

夏侯淵、魏延、孫韶、徐盛的 5.19 戰盔在 5.20 原圖中已消失。見 [5.20 繪製要求](../map-520/prompts.json) 與版本對照。這四幅需恢復原盔，無法只靠移動取景框補回。本輪未另列僅需改取景的畫幅。後續依臉型、眉眼、鼻唇和下頜區分，以原有年齡、自然膚色和裝束作為基準，避免新增老化、斑痕、加深膚色或誇張表情。細化同時檢查大幅與名冊頭像。

女性角色的容貌設計依劇本與人物身分取捨。[《三國志》周瑜傳](https://zh.wikisource.org/zh-hans/三國志/卷54)記二喬「皆國色也」，[《晉書》列女傳](https://zh.wikisource.org/zh-hant/晉書/卷096)記辛憲英的才識。清麗、靈動、端雅與英氣是美術表達，史料無法確定五官比例。保留原設定中長輩的自然歲感。

## 比對修正

舊方法把鏡像的橫座標翻回後直接按索引平均，未交換眼角和嘴角。5.20 有 1,221 幅取得兩次標記，舊算法的兩外眼角橫距全小於圖寬 6%。首次量測出現空白區域，停下檢查後發現此問題。撤回 5.20 原先的零組達標結論。原紀錄封存。新方法先交換鏡像標記，再融合兩次定位。僅有單次標記的三幅採有效方向。校正以外保持同一模型、取點、特徵正規化和 0.85 門檻，兩版分別重算。

|版本|不同人物畫幅配對|達 0.85|最高|女性間配對|達 0.85|女性最高|
|---|---:|---:|---:|---:|---:|---:|
|5.19|748,472|1,840|0.913472|1,485|1|0.853617|
|5.20|748,472|143|0.886353|1,485|0|0.810881|

排除四組同一人物常服和帝服，按未四捨五入的餘弦值篩選。分數受盔冠、鬍鬚和姿態影響，僅供插畫對照，無法衡量美感。5.20 的 143 對涉及 170 幅，已有 6 對的一方在美術返工清單中。其餘 137 對按可覆蓋的配對數選一方，降低主要角色的入選順位，再逆序移除冗餘人選。所得 78 幅可覆蓋餘下配對，未求全域最小解。這些候選仍需在小頭像大小下判斷。

[索引](index.jsonl)記錄原圖、五版雜湊、變更、鏡像與細節量測。眼口區縮放至 96 × 96 後以拉普拉斯標準差除以灰階標準差加一，最低 5%（≤ 0.3064015）或外眼角距小於 40 像素的 140 幅另放大複核。量測只決定檢查順序。[人工判斷](notes.txt)逐行記錄編號、建議、原因與調整方向。標籤可重疊。其餘未標註者按相似候選算法或預設保留處理。[統計](stats.json)與[分數](scores.json)可由兩份向量及人工標註復算。

## 獨立復核

在本提交的乾淨工作樹執行，工具沿用 [5.20](../map-520/README.md)。Python 3.13.16、NumPy 2.2.2、OpenCV contrib 4.13.0.92、Node 24.18.0 與 Playwright 1.64.1。先核對交付的 SHA-256。重算圖像特徵可能有平台浮點差異，瀏覽器截圖也會受字型影響。只驗算名單可直接執行 select_list.py。五版綁定與檔案核對在 verify.py 中。

```sh
. tools/map-502/env.sh
d=docs/verification/map-521
z=tools/map-521
mkdir -p build/m521
shasum -a 256 -c "$d/SHA256SUMS"
npm ci --prefix tools/browser-tests
tools/browser-tests/node_modules/.bin/playwright install chromium
python3 -m pip install numpy==2.2.2 opencv-contrib-python==4.13.0.92
PYTHONPATH="$z:$PYTHONPATH" python3 -B - <<'PY'
from verify import refs
from pathlib import Path
import subprocess
for version, ref in enumerate(refs[:-1], 517):
    old = Path(f'build/m{version}/old')
    old.mkdir(parents=True,exist_ok=True)
    with subprocess.Popen(['git','archive',ref,'game/assets/officers','game/assets/court/rulers'],stdout=subprocess.PIPE) as src:
        subprocess.run(['tar','-xf','-','-C',str(old)],stdin=src.stdout,check=True)
        assert src.wait() == 0
PY
curl -fL https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx -o build/m520/sface.onnx
python3 -B "$z/rescore.py"
python3 -B "$z/select_list.py"
python3 -B "$z/verify.py"
node "$z/contact.cjs"
node "$z/contact.cjs" pairs
node "$z/serve.cjs"
```

模型 SHA-256 為 `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79`，腳本載入前會校驗。瀏覽器在本機 8996 連接埠查看原始素材與遊戲取景。另開終端執行 `node tools/map-521/qa.cjs` 驗證所有名冊圖片、返工分頁、指定保留、相似人物跳轉及窄螢幕，會重寫五張截圖。結果見 [Git 與清單驗證](verification.json)和[瀏覽器驗證](browser.json)。
