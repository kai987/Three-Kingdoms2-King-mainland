# 武將常服與晚年畫像

[對照版 5aa5bf72](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/5aa5bf725cc50810618ae0a4e794625f2b5e49cb)已具備 161 名君主及部族首領的 195 張寫實油畫。本輪保留這批原檔，重繪其餘 1,084 人，常服 1,084 張、晚年 37 張。包括州胡尉等域外角色。沿用人物鍵、年代、鏡向、盔甲、服色與背景題材。只更新圖檔及實際方圖邊長、取景登記。劇本、存檔、封面、文吏、子女、君主常服及大典冕服不變。

## 封面與分齡對照

從遊戲 205 張歷史封面中，比對圖說、場景與人物位置。[50 幅封面](references.json)提供 50 名武將、53 張畫像的臉部參照。王濬、司馬懿、趙雲各有兩個年代。單張多人場景按人取景，魏延與楊儀、毌丘儉與文欽各用一幅封面中的不同位置。座標以縮至 280 像素寬時的像素數記錄，x、y 為中心，w 為方框邊長。繪製時從完整原檔取樣。

- [王允至司馬懿](face0.jpg) · [司馬懿至張梁](face18.jpg) · [陳宮至魯肅](face36.jpg)。每組由左至右為原畫、封面局部及採用稿。圖下列人物序號和稿件格號。
- [37 組分齡](ages.jpg)按常服、晚年並排。聯絡表使用原檔方向，網頁對照另按遊戲的方向顯示。
- [初選](../../../tools/art54/covers.json)用於安排圖集，經複核增減。[總表](summary.json)的 unconfirmedCandidates 列出初選後無合適特寫的 16 人。例如果汜與李傕同場，圖說未指明左右，顏良在白馬一幕的臉部不完整。這些人物沿用舊像五官。歷史情境、面相及遠景皆屬美術重構。
- 使用內建 ImageGen。每稿提供同位置的服裝及人物參照，再附《諸葛恪圍新城》和曹操、劉備、孫權新版常服作光影與筆觸範本。凡採用封面臉部的版本均有第三份對位參照。戰時表情轉為常態，調整眼神、下頜與鬚髮。趙雲兩版同稿，晚年加深眼紋和花白長鬚。許攸依夜投曹營的灰白鬚髮重繪，與原來無鬚的年輕臉差異最大，見[選稿註記](review.json)。

## 取景與退稿

[首輪](first.json)共 99 稿，[補繪](retakes.json)58 稿。歸檔包括 6 幅單畫、47 組二乘二、37 組三乘三和 67 組四乘四。每個人物從單幅原稿內直接取正方形，以 WebP 品質 96 編碼。原稿與輔助參照分開。製作參照頁使用的留白與縮放未用於成品。p062 首次請求沒有可核對的原稿檔，重試後以保存成功的圖檔計入。

- [逐格判定](sheets.json)記錄 1,531 格，1,191 格符合候選條件。取首輪 882 格、補稿 239 格，共 [1,121 張實裝檔](installed.json)。原生邊長 274 至 1,254 像素。[原始輸入](inputs.json)保留原稿、文字指令記錄及各張參照圖的 SHA-256。
- 在較大的分齡或封面圖集，依新格寬保留肩領。修正前的 [301 次取景](first-framing.json)另存。曾經超角度的原稿即使換框也不能採用。以原向與鏡向各量一次，兩次均有效。水平角 −24.79656° 至 24.947855°，俯仰角 −9.76361° 至 15.917215°。水平角絕對值低於 10° 的 333 張正面均未仰頭。左轉 310、左轉微仰 56、右轉 361、右轉微仰 61。
- 頂空目標 5% 至 10%。Vision 估計 817 張在此區間。其餘 304 張含盔纓、發冠分割誤差及實際偏緊或偏寬的取景。第一輪低於 3.5% 優先退回，任何一版均不採用低於 1.8% 的結果。對照[臨界樣本一](gap0.jpg)與[臨界樣本二](gap80.jpg)及全體縮圖。並未將全部估計值視為精確的帽頂位置。
- 同一版本新舊 SFace 相似度下限 0.55，許攸依封面例外，分數 0.441352。不同人物 846,318 組比較中有 2,776 組達 0.85，列入[複核清單](audit.json)。檢查高分樣本，補畫後[達 0.90 的 12 組](close.jpg)已逐組查看。相似度是篩選提示，未逐對判讀其餘 2,764 組。相近衣冠、鬚髮與眉形仍可能相似。[前次 42 對](../art39/report.json)只有孫𬘭與孫登仍達 0.85，沿用原血親判別。全庫 1,316 張圖檔雜湊各異。

## 復算

[原稿與指令歸檔 28a4dd29](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/28a4dd29bc25b8fc77e60963710eac4d44412f33/art54/raw)共 314 個檔案。從專案根目錄執行。使用 Node 23.7、Sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0。復裁不依賴生成服務或人臉模型。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art54
git archive 28a4dd29bc25b8fc77e60963710eac4d44412f33 art54/raw | tar -x -C build
(cd build && shasum -a 256 -c ../docs/verification/art54/inputs.sha256)
shasum -a 256 -c docs/verification/art54/SHA256SUMS
node tools/art39/proof.cjs
node tools/art54/replay.cjs
node tools/art54/report.cjs
```

另行量測使用 macOS Vision、Python 3.13、MediaPipe 0.10.35、OpenCV 4.13.0、NumPy 2.2.2。依[武將分期驗收](../art37/README.md)的模型及 SHA-256 準備 `build/m520/model.task` 與 `sface.onnx`。首次執行需有對照提交。由僅含原稿的本輪建置目錄開始，先重建首輪參照和人物特寫，再用補畫所取自的已繪格重建其餘參照。Vision 版本相異可能影響頂空估計，正式方框以歸檔逐格判定為準。

```sh
source tools/map-502/env.sh
swiftc -O tools/art37/head.swift -o build/art54/head
node tools/art54/plan.cjs
node tools/art54/faces.cjs
python3 -B tools/art54/evaluate.py
node tools/art54/references.cjs
node tools/art54/edition.cjs
python3 -B tools/art54/audit.py
node tools/art54/inspect.cjs --all
node tools/art54/gallery.cjs
bash tools/art37/logic.sh
bash tools/art54/test.sh
```

對照頁在 `build/art31/local/officers54/index.html`。以姓名、版本或序號查詢，選「封面人物」再點圖說可看完整封面。執行驗收可選擇將對照頁的 HTTP 位址作為 test.sh 的第一個參數。

「相似畫像」另開同目錄的 `pairs.html`，按相似度排序。可查姓名、編號，或以 0.85、0.88、0.90 三級篩選。含對照所需的舊版君主圖。單一人物常服與晚年不互相比較。

## 實際驗收

- 從歸檔取出 157 張 1,254 × 1,254 原稿和 157 份生成記錄，重新核對參照圖指紋。獨立復裁 1,531 格及修正前 301 格。1,121 張實裝檔逐位元組相符。
- 13 組前端測試通過，含 30 個劇本、42 個分期切換點、95 組朝服及冕服、209 種事件、對話和戰鬥。歷史資料檢查與 Web 構建通過。核對 1,316 張實裝畫像與本機 Web 包，雜湊全部相同。
- Chromium 讀取完整名冊，逐一驗證名冊、圖鑑、戰場、單挑及詳情，共 6,580 次。詳情[桌面](frames-1080.png)顯示 160 像素，[窄屏](frames-390.png)顯示 120 像素。新舊對照頁的本機檔案、HTTP 兩種方式各載入 1,121 張新像，另各驗證 2,776 組相似圖。載入檢查與人工選稿分開計算。

另通過 188 項邏輯回歸。見[實測紀錄](checks.log)。Web 構建於提交前執行，紀錄的提交號是基準版，檔案內容採用本次工作樹。
