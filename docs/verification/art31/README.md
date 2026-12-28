# 文吏近景與大典冕服

> 實裝清單、文吏示例與校閱頁隨[4 × 3 圖集重繪](../art34/README.md)更新。重跑本版舊驗收請使用原版本。

[逐組看圖](gallery.html) · [本土全組與域外選樣](civil.jpg) · [朝會與大典](dress.jpg) · [暫停的封面清單](covers.html)

校閱頁於本機工作樹直接開啟，讀取遊戲實際檔案，無須另起伺服器。按組別切換本土、域外、子女和帝王，可顯示新作成品的角度。圖像均為本作設計，衣飾和容貌帶有美術推定。域外文吏的名字是擬名。

> 文吏胸像、名冊、校閱頁及選樣已更新，見[新一輪的規則與結果](../art32/README.md)。下文為歷次驗收紀錄，復算舊版請在 67972ff84 執行當時的腳本。

## 版本與範圍

基準為 `e45b5de47c482b4583e1eb3b820ff3c8b31aebf5`。見[凍結條件和修訂](plan.md)。本輪採用專案現有人物與服飾圖作參照，由 OpenAI 圖像工具重繪、補全頂部。封面停在檢查階段。[209 張原圖及對應高解析版本](before.csv)保留對照雜湊，主觀的風格複核與燈具問題分開列出，沒有更換封面、輪播或事件圖。

| 類別 | 男 | 女 | 合計 |
| --- | ---: | ---: | ---: |
| 本土通用 | 7 | 13 | 20 |
| 域外每組 | 6 | 14 | 20 |
| 域外 61 組 | 366 | 854 | 1,220 |
| 文吏全庫 | 373 | 867 | 1,240 |

另有 10 張子女專用圖、19 張常朝圖和 6 張大典圖。原來 13 張大典圖仍按人物和年代使用。每個角色只取一張，不在取樣時翻轉。新文吏使用青年近景，未加入隨年齡重畫機制。開局與登場年齡、人物能力、性別及戰役亂數維持原規則。未開啟家族時本土按三成女性、域外原五格按兩格女性決定性別。家族模式沿用每批人口快照，前 36 旬女性少於一半時用七成，之後依現有人數調整。

新局使用文吏第三版及子女第四版。舊文吏檔沿用第一、二版名冊和權重，子女按原紀錄的版號還原。事件代碼表只在末尾追加。舊人物仍使用原鍵，正在使用的同鍵肖像會換成新畫。已退役的舊鍵保留原圖。未修改其他武將和其他混合來源子女原圖。

## 取景與量測

1. 讀取原稿行界與髮頂。域外以髮冠最高處上方約一小段背景作起點，按臉的水平位置、下巴與四周飾物調整。保留同人較寬構圖，近裁未通過時可回選。最終有 573 張使用第二次收緊的框。人物詳情和名冊不再對已取景的文吏套用武將五官裁框。
2. 用相同的 MediaPipe 雙向量測比較 1,245 張常服武將。橫向絕對值不超過 25°，俯仰大於 −10° 且不超過 16°。同組 SFace 相似度 0.85 起覆核。成品以檔案 SHA-256 去重。未將近似度當作年齡或身份證明。
3. [成品記錄](portraits.json)以 WebP 雜湊為鍵，值依次為路徑、候選鍵、水平、俯仰、原稿、格號、左、上、取景邊長、輸出邊長及有需要時的珠材。原稿格子可能小於成品，224 或 274 是文吏輸出尺寸。[未採用的框與候選](unused.csv)包含重複候選、角度超限及較寬框。共評估 2,270 個輸出，選用 1,275 個。[域外權重](selected.json)用萬分比，六向最大差為 0.656 個百分點以內，見[獨立讀回](results.txt)。
4. 朝會常服和大典稿分開。開局君主預覽按劇本日期取禮服。在位人物的詳情提供「大典冕服」，平時顯示常服。曹操於 217 年十月有特許，不改國號時間。劉協與孫權沿用 200、242 年換裝點。新增冕服沿用既有前後各十二旒的繪製程序，每串十二珠，背面依遮擋顯示。一般身份、冠制及色彩依[美術規則](../../art-development.md)。
5. 在網頁構建上使用實際畫像元件及樣式表。1,275 張逐張解碼，15 個文吏名冊和詳情等入口、三種長寬比共 51 個君主取景框、19 組換裝的五個尺寸均通過。這是元件驗收，不代替逐劇本操作遊戲。

## 複算

使用獨立工作樹及[先前量測環境](../turn25/README.md)的模型，另需遊戲構建環境和 Chromium。此次使用 Apple Silicon、Python 3.13.16、MediaPipe 0.10.35、OpenCV 4.13.0、NumPy 2.2.2、SciPy 1.15.2、sharp 0.35.6。解碼器及模型版本會影響邊界取捨。先核對[原稿](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/dc914e7658f7ed584713036ce2431cbcd7c03f9d)和[原稿雜湊](originals.sha256)。圖集、候選與試算留在驗收工作區，只有成品進入遊戲資產。

```sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art31/raw
git archive dc914e7658f7ed584713036ce2431cbcd7c03f9d | tar -x -C build/art31/raw
(cd build/art31/raw && shasum -a 256 -c ../../../docs/verification/art31/originals.sha256)
source tools/map-502/env.sh
node tools/art31/pack.cjs
python3 -B tools/art31/check.py
python3 -B tools/art31/audit.py
python3 -B tools/art31/publish.py
python3 -B tools/art31/proof.py
python3 -B tools/art31/gallery.py
node tools/art31/review.cjs
python3 -B game/build_web.py --output build/art31/site
node tools/art31/browser.cjs
node tests/test_remake_court_dress.cjs
```

舊畫廊與原始框另有回歸案例。常朝及新裁法以新登記表測試，歷代畫廊載入舊構圖時仍驗證原雜湊與座標。沿用文吏、家族、各地身份、名冊、事件、對話、日期與圖像靜態白名單測試。首輪發現兩處舊測試仍只比對十二張原圖或漏算另行生成的統率，已改查二十張並獨立核對統率。

## 回歸記錄

兩組 Python 測試分別通過 143 項與 55 項，兩組均包含生成武將模組。JavaScript 十一組均通過。逐一比對了 1,275 個成品的 SHA-256、網頁構建靜態檔、43 張封存原稿及 209 組封面。校閱頁的 64 組共載入 1,288 張，含沿用的 13 張大典舊稿。

```sh
export PYTHONPATH="source:tests:$PYTHONPATH"
python3 -B -m unittest test_remake_civil_staff test_remake_civil_staff_campaign test_remake_households test_remake_world_campaign test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits test_remake_portraits test_remake_generated_officers
python3 -B -m unittest test_remake_clerk_pool test_remake_family_ages test_remake_family_ai test_remake_family_changes test_remake_generated_officers
for suite in mian portraits civil_portraits portrait_eras officer_paintings imperial_portraits events dialogue loading_cover civil_staff court_dress
do
  node "tests/test_remake_${suite}.cjs" || exit 1
done
```
