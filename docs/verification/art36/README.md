# 混合來源子女專用胸像

[美術規則](../../art-development.md#地方文吏與子女畫像) · [範圍](plan.md) · [人物與地域](slots.json) · [首稿](first.json) · [補稿](retakes.json) · [繪圖指令](prompts/) · [原稿清單](sheets.csv) · [逐格驗收](trials.csv) · [成品對照](selected.json) · [結果](results.json)

![遊戲詳情元件中的十二張子女胸像](frames-1440.png)

[窄螢幕對照](frames-390.png) · [全庫 40 像素縮圖](roster.png) · [本機校閱頁預覽](preview.png) · [檔案校驗表](SHA256SUMS)

## 家族與人物

對照 [a87db6e3](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/a87db6e3cb658f3bbf298c2ed754777f49f8c2d4)。重繪 `game/assets/frontier/kin-33.webp` 至 `kin-360.webp`，男性和女性各 164 張。雙來源 234、三來源 52、四來源 42。單地域舊存檔的 32 張、文吏庫、史實武將與帝服不動。家族中原本引用專用肖像的記錄會看到同一鍵的新畫像。家庭來源計算、性別、主次、備選和同胞避重不變。

照[家族選圖程式](../../../source/remake/family_portraits.py)還原角色位置。每對單數為男、雙數為女。早期的雙來源主次備選可由兩方共用，後續圖分別涵蓋均衡、偏重和更接近一方的家系。同一風格圈可以對應多個地域，來源數依圖庫用途計。例如，若一個家系有三地來源且服飾相近，仍可用三地備選。舊版與後續版本的使用條件以家族程式為準。

採用 OpenAI 內建圖像工具。參照同版初仕文吏的肩領、髮頂和視角，設定約十八至二十歲的青年形象。利用顴頰、眉形、眼距、鼻形、下頜、髮束及衣料區別人物。漢地交領、草原編帶與毛領、半島與倭地織物、西域織錦、南亞披帛、南海及驃地花飾作為美術參照。個別形貌與服飾為創作。逐格提示詞記錄設計意圖。角色的來源占比只用於選圖。

## 直接取景

共 54 張 [4 × 3 圖集原稿](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/bbd28c1937b5fa9f6a1b0136201a7d3e1fbf1517/art36/raw)，從左至右、由上而下。k001 至 k028 為首稿，其餘為重畫及備選。共畫 640 格，採用首稿 187 格、補稿 141 格。未用格不計。逐格驗收含舊圖與成品 SHA-256、原稿位置、量測和淘汰原因。座標自 0 起，格號自 1 起。每格直接取 274 × 274，WebP 品質 95，無放大、縮小、補邊、鏡像或變形。參照圖集在框外延伸的邊緣僅供繪圖定位。

一般圖集每格步長 362 像素，橫向取格內 44 起。1,491 × 1,055 的圖集按實際分隔位置另定位。沿中間 190 欄找至少四點灰階低於 165 的首行，優先保留 20 像素頂空並限制於本格可取範圍。最後以 WebP 再量。原稿空間不足的 margin 格不出圖。gap 為頂空異常，chin 為下巴位置，angle 為角度，like 為與文吏過近，[另有目視退件](review.json)，alternate 為未採用備選。方向不以修改裁框方式校正。

## 實測結果

- 頂空 14 至 21 像素，下巴距上緣 167.15 至 219.20 像素。原向與鏡向各估一次，水平 -24.91 至 24.87 度，俯仰 -9.94 至 15.99 度。正面仰頭為零。估測值用來把關，實際觀感另看縮圖。
- 全庫 53,628 對，[舊版](baseline.json)到[新版](pairs.csv)的 SFace 餘弦分數達 0.85 由 42 對降至零。達 0.80 的組合由 346 對變為 227 對，最高由 0.906600 降至 0.849352。另對 1,240 張現役文吏做 406,720 次比較，最高 0.846391。分數用於挑出需要查看的組合，不能代表人眼混淆機率。
- 選稿時每人最多一格，各方向有數量限制。相同地域風格組合內達 0.82、全庫或跨文吏達 0.85 的候選不並用。以最少空缺為先，其次考慮取景、方向和個體差異。缺額繼續補畫。成品格號鎖定於 `selected.json`。

| 對照 | 左上 | 右上 | 左 | 正面 | 右 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 常服武將 | 68 | 75 | 272 | 549 | 281 |
| 男性子女 | 9 | 10 | 36 | 72 | 37 |
| 女性子女 | 9 | 10 | 36 | 72 | 37 |

正上併入平視正面。專用圖按性別分開、圖鍵等權，五檔與常服武將的最大差距為 0.194 個百分點。實際戰役出現頻率仍由家庭來源、親屬已用肖像和存檔決定。`slots.json` 的 direction 是繪製時的參照方向，成品方向依 `selected.json` 指定的 `trials.csv` 格位讀取。

舊畫框使用 4∶5 比例，會切去方形胸像兩側的髮飾和肩線。專用圖改為按實際邊長登記並等比顯示，桌面詳情 160 × 160、窄螢幕詳情 120 × 120、名冊 40 × 40。上方截圖使用建置版的詳情元件，依序為 kin-33、34、39、42、173、184、225、246、257、262、303、304。圖上的「子女」是測試名稱。

## 復算與看圖

保留基準提交，使用 [art34 環境](../art34/README.md#復算及本機校閱)、[turn25 模型](../turn25/README.md)與 SciPy 1.15.2。重畫結果具有隨機性，精確復算從歸檔原稿開始。在乾淨工作樹執行，`publish.py` 預設只核對。只有明確帶上 `--install` 才安裝成品和更新清單。

```sh
shasum -a 256 -c docs/verification/art36/SHA256SUMS
git fetch origin codex/art-review-31-validation-archives
mkdir -p build
git archive bbd28c1937b5fa9f6a1b0136201a7d3e1fbf1517 art36 | tar -x -C build
source tools/map-502/env.sh
node tools/art36/reference.cjs
node tools/art36/crop.cjs
python3 -B tools/art36/measure36.py
python3 -B tools/art36/clerk_check.py
python3 -B tools/art36/choose.py
cmp build/art36/best.json docs/verification/art36/selected.json
python3 -B tools/art36/publish.py
python3 -B tools/art36/baseline.py
cmp build/art36/baseline.json docs/verification/art36/baseline.json
python3 -B tools/art36/gallery.py
python3 -B game/build_web.py --output build/art36/site
node tools/art36/check.cjs
node tools/art36/game.cjs
node tools/art32/sizes.cjs
```

開啟 `build/art31/local/kin36/index.html`。支援新舊對照、40、160、274 像素、地域、來源數、性別、方向及編號篩選。新圖與實裝檔案相同，舊圖取自基準提交。可在 `check.cjs` 後附上本機頁面網址再驗一次。

## 驗收紀錄

另開目錄從歸檔讀取 54 張圖集，重算 640 格和 1,240 張文吏的對照結果。328 個選用格、成品位元組、逐格量測表、舊圖與新圖的相似度統計均相符。獨立重跑 `plan.py` 亦得到相同的首稿安排和角色來源表。

Chromium 分別測試檔案和 HTTP 校閱頁，檢查 328 組新舊圖、六種地域篩選及桌面和窄螢幕的三種尺寸。建置版以正式圖像登記和樣式表檢查家族、事件、名冊、圖鑑、詳情、單挑和戰場共 2,296 個圖像元件，全部成功解碼。此處檢查元件及檔案，未逐劇本手動遊玩。

[回歸命令](../art34/README.md#回歸測試)中的 188 個 Python 測試和 11 組前端測試通過。初次執行時，武將圖測試仍將現役子女圖與 turn25 舊圖直接比較，於 kin-100 的雜湊中止。保留 turn25 的原始驗收，以本輪逐格表串接舊檔雜湊、採用格、姿勢、頂空和成品雜湊，另查 360 個鍵的實際尺寸和使用路徑。更正後已重跑全部 11 組前端測試。
