# 劇本縮圖、金箔按鈕及規則用字

對照為 codex/chibi-zhou-yu 的 ef9a6b8c46d6cf8cd0d84aa9c2fb7f483b1a40b7。沿用其封面、金箔底圖及[字型來源與授權](../court-d/README.md)。本次只改選單呈現與字庫取樣。沒有戰役結算或遊戲狀態變更。

## 驗收範圍

- Chromium 桌面 1672 × 941 及觸控 390 × 844，繁中與日文各量測整份劇本清單。縮圖左側裁去圖框寬度的 30% 至 39%，末端漸淡至文字欄。文字水平溢出不得超過 1 px。封面輪播及放大圖不裁切。
- 原稿 02-scenario.png 的 SHA-256 為 `61d861238a339024eaf282d97df3d3da0bc774c00716f1228acbc1dc604fe245`。在左閉右開的矩形 [1344,1551) × [857,912) 內，紅色通道低於 75 的文字外接框為 176 × 41 px。實機主按鈕以相同閾值排除邊框與卷雲後，寬高容差分別為 4 和 2 px。原有金箔嵌圖留在 SVG，重建時四角各道描邊共用相同圓心。
- 規則說明逐條檢查 Chromium 實際字型。繁中內文的中日韓字元及全形標點須全部使用 Court Reading，數字沿用御題體。字庫取樣包含子目錄中的劇本設定。全庫以御題體主檔及補字檔聯集查缺，另驗證原有樣字。霞鶩文楷原檔沒有「㬂」「衜」，若出現在其他文章，仍用遊戲內建補字顯示。

## 重跑

使用前版相同的 Node 24、Python 3.13、fontTools、Shapely、Brotli 與 Playwright 環境。在倉庫根目錄執行。只驗收已簽入的字型時可以略過三份外部字型的核對和 menu.py 重製步驟。

```sh
mkdir -p build/plates
shasum -a 256 -c docs/verification/court-d/inputs.sha256
node tools/court-seal/menu-chars.cjs > build/plates/chars.txt
python3 -B tools/court-seal/menu.py build/plates/chars.txt build/ui44/delivery/TW-Kai.ttf build/ui31/fonts/YujiSyuku-Regular.ttf build/ui31/fonts/LXGWWenKaiTC-Medium.ttf
python3 -B docs/verification/court-plates/frames.py
python3 -B docs/verification/court-d/check.py
python3 -B game/build_web.py
PYTHONPATH=source:tests python3 -B -m unittest test_remake_locales test_remake_message_locales test_remake_web_build
node tests/test_remake_preview_factions.cjs
node tests/test_remake_i18n_runtime.cjs
for spec in court-plates court-d court-alignment court-kai court-menu-v2; do
 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/$spec/playwright.config.mjs --workers=2 || exit 1
done
shasum -a 256 -c docs/verification/court-plates/SHA256SUMS
```

桌面與行動版實機截圖輸出於 build/plates/browser。另試跑歷史版 court-controls，兩種尺寸在首屏即停於第 40 行。該版要求正方形裝飾，目前使用 382 × 16 的 finial.webp 長分隔線。將本次所有網頁變更檔替換回基線後重跑，寬高結果相同。保留原測試，未將未執行的後續步驟列為通過。
