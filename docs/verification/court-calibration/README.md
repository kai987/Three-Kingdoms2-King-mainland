# 御題體 1.4

[前後對照](specimen.png) · [預先設定的門檻](plan.md) · [全部測量值](metrics.tsv) · [分檔及整體統計](results.txt)

校準覆蓋原有 3,862 個碼位，另以相同手法補上「幟」「暈」。主庫 603，補庫 3,261，無重疊。四個異體字共用既有輪廓，兩個空白保留字寬。共 3,858 個獨立有墨字形。對照舊版可配對的 3,586 個漢字碼位，筆厚跨度縮小 49.0%，字面跨度縮小 60.6%，視覺重心偏距 P95 降低 78.2%。度量用於字形比較，實際感受還受字級與螢幕渲染影響。

## 筆形與檢查

兩檔共用曲線調整程序。以輪廓周長估計繁簡，等比調整字面，綜合外框和墨面重心校正位置。平滑取樣只為估計輪廓的外法線，保留原向量控制點的類型、次序與筆鋒。筆畫間隙小時，兩側的外推方向會相互抵消。數字統一高度，西文保留升降部，標點與小假名保留基線。取消開局按鈕額外描邊。所有運算發生在製字階段。

輪廓逐一驗證點序、方向和端點。分離筆畫與內孔以 36 平方字型單位為取樣噪聲下限。若變形影響主要輪廓連通或超出原邊界，按固定級距降低偏移。[生成紀錄](generation.txt)中 12 個減量，5 個取消筆厚偏移，1 個只平移。保留少數字形的疏密差異。沒有逐字指定修正值。

[首次比對及中止記錄](pilot.log)保留缺字與瀏覽器試驗問題。首次 3,862 筆原始配對可由 metrics.tsv 去掉兩個新增碼位取得。[最終逐碼實測](verified.log)在桌面和觸控 Chromium 各檢查 3,864 個碼位，均取用指定字型。[遊戲實測](court-d.log)及[劇本、按鈕與規則](court-plates.log)涵蓋兩種語系、30 張劇本卡片及 32 則規則。舊版 court-d/check.py 的個別輪廓雜湊只適用原版，這次改驗所有舊版輸入和新輪廓的結構。正文與日文檔案未更動。

## 復算

在含對照提交的倉庫根目錄執行。使用 Python 3.13.16、fonttools 4.57.0、brotli 1.2.1、shapely 2.1.2、numpy 2.2.2、opencv-contrib-python 4.13.0.92、Node 23.7.0、Playwright 1.64.1 和 Chromium。tools/court-seal/source 保存校準前的主庫及補齊後的未校準補庫。check.py 從對照提交獨立驗證所有舊字輸入輪廓和字寬。兩次獨立重建與交付檔均逐位元組相同。

```sh
set -e
v=docs/verification/court-calibration
b=build/court-check
mkdir -p "$b"
shasum -a 256 -c "$v/SHA256SUMS"
node tools/court-seal/menu-chars.cjs > "$b/chars.txt"
cmp "$b/chars.txt" "$v/chars.txt"
for run in 1 2; do
  python3 -B tools/court-seal/calibrate.py "$b/$run" > "$b/generation.txt"
  cmp "$b/generation.txt" "$v/generation.txt"
  for f in court-inscription.woff court-inscription-text.woff2; do
    cmp "$b/$run/$f" "game/assets/$f"
  done
done
python3 -B "$v/check.py" "$b" > "$b/results.txt"
cmp "$b/metrics.tsv" "$v/metrics.tsv"
cmp "$b/results.txt" "$v/results.txt"
node "$v/specimen.cjs" "$b"
python3 -B game/build_web.py --output build/web
for suite in court-calibration court-d court-plates; do
  node tools/browser-tests/node_modules/@playwright/test/cli.js test -c "docs/verification/$suite/playwright.config.mjs"
done
```

## 字源與後續擴充

主庫來自 a5a98186740203c5c362d33ea47ea95f222f9488。補庫由 menu.supplement 以原碼位與語料聯集產生，使用[全字庫正楷體](https://data.gov.tw/dataset/5961) TW-Kai，(c)2026 Ministry of Digital Affairs，依[政府資料開放授權條款第 1 版](https://data.gov.tw/en/license)修改。原始檔雜湊見 [inputs.sha256](../court-reading/inputs.sha256)。新增文字時先以 menu-chars.cjs 重掃，沿用 [menu.py](../../../tools/court-seal/menu.py) 完整製字流程。可用以下方式只重製未校準補庫到暫存目錄，在更新字源前做比較。

```sh
PYTHONPATH=tools/court-seal python3 -B - <<'PY'
from pathlib import Path
from menu import supplement
chars = set(map(ord, Path('build/court-check/chars.txt').read_text()))
font = supplement(chars, 'build/ui44/delivery/TW-Kai.ttf')
font.recalcTimestamp = False
font.save('build/court-check/source.woff2')
PY
cmp build/court-check/source.woff2 tools/court-seal/source/court-inscription-text.woff2
```
