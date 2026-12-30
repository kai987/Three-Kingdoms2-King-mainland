# Map 4.0 城郭概念圖

**概念版** · [中軸版](../map-400-forts-axis/README.md) · [民居版](../map-400-forts-towns/README.md)

點選表頭的城名可開啟透明原圖。

| 比例 | [普通城](../../../art/map-400-forts/normal.png) | [大城](../../../art/map-400-forts/large.png) | [巨城](../../../art/map-400-forts/giant.png) |
| --- | :---: | :---: | :---: |
| 等寬 | <img src="../../../art/map-400-forts/normal.png" width="240" alt="普通城"> | <img src="../../../art/map-400-forts/large.png" width="240" alt="大城"> | <img src="../../../art/map-400-forts/giant.png" width="240" alt="巨城"> |
| 近景 | <img src="../../../art/map-400-forts/normal.png" width="145" alt="普通城"> | <img src="../../../art/map-400-forts/large.png" width="180" alt="大城"> | <img src="../../../art/map-400-forts/giant.png" width="210" alt="巨城"> |
| 圖標 | <img src="../../../art/map-400-forts/normal.png" width="29" alt="普通城"> | <img src="../../../art/map-400-forts/large.png" width="36" alt="大城"> | <img src="../../../art/map-400-forts/giant.png" width="42" alt="巨城"> |

## 原版驗收記錄

縮圖僅比較城郭相對尺寸，未模擬實機的避讓、個別城池比例或旗幟。普通城以單門樓與空庭為主，大城用雙闕夾門，巨城用三門道、重城與暖色大殿。最小圖示下，疏密與色塊比門道數量更易辨認。三張均朝左下，若接入應略過舊普通城的水平鏡像。D2-2 全幅原畫已有城郭，直接覆蓋會重複。這一輪保留正式遊戲與樣板。

使用 ImageGen 分三次生成，參考 game/assets/map-fort-{等級}.webp，順序與英文提示詞見 prompts.json。每個請求串接 style 和該幅 spec。藝術設計取意漢末，沒有逐城考古復原。各採用首張輸出，原檔直接複製並以 cmp 比對。生成過程無可固定種子。檢查透明與主體像素，邊緣以 alpha 大於 127 判定，三幅最外圈皆無主體像素。首次以本機 file 頁面讀圖時，瀏覽器因跨來源限制而中止。現由 Playwright 在記憶體中建立同源測試頁，只讀取本版的三幅 PNG。結果見 [checks.txt](checks.txt)。

## 複查本版

從專案根目錄執行以下命令。

```sh
shasum -a 256 -c docs/verification/map-400-forts/SHA256SUMS
node docs/verification/map-400-forts/audit.cjs | cmp - docs/verification/map-400-forts/checks.txt
```

## 三版複查

使用專案的 Playwright 與 Chromium。首次準備環境時，從專案根目錄執行以下命令。

```sh
npm ci --prefix tools/browser-tests
tools/browser-tests/node_modules/.bin/playwright install chromium
```

```sh
# 核對三版清單並逐位元組比對原始 checks.txt
bash docs/verification/map-400-forts/check.sh

# 若本機有原始 Git 歷史，可一併檢查初版四份參照檔
bash docs/verification/map-400-forts/check.sh --original

# 選用。各版的 audit.cjs 均可輸出三檔尺寸的預覽截圖
node docs/verification/map-400-forts-towns/audit.cjs /tmp/fort-towns.png
```

初版使用的地圖程式與三張 WebP 已隨遊戲更新。`--original` 從提交 `50faa8db0ff4804036ffca89557d517d3c622bd0` 讀取當時版本，逐一核對 [reference.sha256](reference.sha256)，不會覆寫工作目錄。

本次以 `3ed4206e` 為基線移除三個預覽頁。三版共用七幅原圖，九個圖位的尺寸、透明像素、主體與邊緣像素，以及原有的鏡像交並比均與封存記錄完全一致，無未配對項。三版各自保留原始計畫、提示詞及驗收數據。
