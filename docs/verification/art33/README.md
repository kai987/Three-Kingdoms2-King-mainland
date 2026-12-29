# 文吏高清原稿可行性對照

> 此頁保留舊版量測。現役 1,139 張小稿已[改用新圖集直接裁取](../art34/README.md)。復算本頁時先在獨立工作樹切至 `2f89e6e4a1320311965024b16ba1504d24559ffb`。

[取樣與門檻](plan.md) · [原始資料與七份候選稿](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/29256e1fc8c31ab67e4d42c017f16d3e35e9bd03/art33/raw) · [內建圖像工具繪圖指令](prompts.json) · [成品與原稿雜湊](files.sha256) · [實測](results.json) · [未重繪名冊](unpaired.csv)

本次評估圖像清晰度與原構圖能否兼得。對照版本為 `79140e85259e962477dffbe15628db79dfa5c478`。四人樣本供比較，現役文件、人物鍵、角度權重和存檔均未更換。保留 1,135 張未重繪的畫像清單，依取景邊長遞增排列。未將小樣結果推算為全庫的成功率。

## 畫面差異

逐張核對 1,240 張實裝文吏。1,139 張原稿裁框小於成品邊長 274，其中本土 4 張、域外 1,135 張，裁框介於 135 和 273 像素，中位數為 169。名冊寬度 40、窄屏詳情 120、桌面詳情 160，參見[實機樣式量測](../art32/sizes.txt)。按一倍像素密度計算，原稿小於 160 的有 227 張，小於 120 的有 0 張。二倍屏顯示 160 CSS 像素需要 320 個實體像素，274 成品本身也有像素限制。裁框邊長只反映採樣空間，不能決定一張圖是否清晰。

使用 OpenAI 內建圖像工具以原圖為參照逐人繪製。每份直出 PNG 為 1,254 × 1,254，保留整張方圖，再以同一組參數縮為 274 像素 WebP。沒有鏡像、旋轉、改裁框或扭動五官。新畫的髮絲、眼瞼、編織紋理與飾件可在放大時分辨。局部形狀、顏色和紋樣有細微變化，例如大宛帽緣的圖案和對馬耳飾，舊圖缺失的細節來自美術推定。校閱頁使用相同寬度、並排與滑動對照，原稿模式直接載入舊裁框和新 PNG。名冊與詳情為尺寸模擬。

| 取樣 | 舊裁框邊長 | 水平角，舊 → 新 | 俯仰角，舊 → 新 | 頂空像素，舊 → 新 |
| --- | ---: | ---: | ---: | ---: |
| 對馬 02 | 135 | 1.41° → 1.34° | −4.39° → −4.55° | 19 → 19 |
| 本土 12 | 261 | 20.18° → 20.57° | 1.39° → 1.77° | 12 → 12 |
| 大宛 02 | 138 | 13.68° → 13.30° | 1.11° → 1.16° | 19 → 18 |
| 梁燒羌 01 | 138 | −18.81° → −18.71° | 10.29° → 10.06° | 18 → 16 |

表中舊、新均為 274 成品。水平角最大差 0.38721°，俯仰角最大差 0.37375°。雙眼中心與下巴最大單軸位移 2.72 像素，頂空最大差 2 像素。對高解析 PNG 另做量測，與舊成品的水平角和俯仰角最大差分別為 0.643175° 和 0.912325°。尺寸變化也會影響模型估測。暗底本土 12 以髮髻頂部反光估計頂空，淺底沿用前版規則。

梁燒羌的前三份稿縮小後俯仰分別為 9.26°、8.59°、9.00°。雖與原圖差值均在 2° 內，卻改變了 10° 微仰分組。改用原圖集的未放大裁框重新繪製，選用第四份 d。其餘三位各一次，使用現役 WebP 作參照。所有嘗試均留檔，無檢測失敗。這次只驗證四種取景，保留原構圖需要逐張核對，不能以抽樣結果直接覆蓋現役全庫。

## 復算與離線預覽

在本輪工作樹使用[前版環境](../art32/README.md)及[量測模型](../turn25/README.md)。兩個原稿目錄需與本輪一致。原稿固定後可復算相同的預覽，重新生成的畫面可能不同。原圖檔在驗收歸檔分支，開發分支只存比對工具和量測紀錄。

```sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art32/raw build/art33
git archive 1dcd44423a96479db4f6a2196a1bd52be07c5086 | tar -x -C build/art32/raw
git archive 29256e1fc8c31ab67e4d42c017f16d3e35e9bd03 art33 | tar -x -C build
source tools/map-502/env.sh
node tools/art33/source.cjs local-liangshao-1 local-tsushima-2 clerk-12 local-dayuan-2
node tools/art33/preview.cjs
python3 -B tools/art33/audit.py
diff docs/verification/art33/results.json build/art33/results.json
diff docs/verification/art33/unpaired.csv build/art33/unpaired.csv
node tools/art33/review.cjs
(cd build/art33 && shasum -a 256 -c ../../docs/verification/art33/files.sha256)
node tools/art33/check.cjs
```

直接開啟 `build/art33/review/index.html`。靜態伺服器指向同一資料夾時，可將其網址作為 check.cjs 第一個參數。離線和 HTTP 各驗證 64 組尺寸與對照方式，涵蓋 1,440 及 390 像素視窗、滑桿和原稿連結。
