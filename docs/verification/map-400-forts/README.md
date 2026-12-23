# Map 4.0 城郭概念圖

開啟 art/map-400-forts/index.html 比較三幅透明 PNG。上排同框，下兩排為城郭相對尺寸展示，未模擬實機的避讓、個別城池比例或旗幟。普通城以單門樓與空庭為主，大城用雙闕夾門，巨城用三門道、重城與暖色大殿。最小圖示下，疏密與色塊比門道數量更易辨認。三張均朝左下，若接入應略過舊普通城的水平鏡像。D2-2 全幅原畫已有城郭，直接覆蓋會重複。這一輪保留正式遊戲與樣板。

使用 ImageGen 分三次生成，參考 game/assets/map-fort-{等級}.webp，順序與英文提示詞見 prompts.json。每個請求串接 style 和該幅 spec。藝術設計取意漢末，沒有逐城考古復原。各採用首張輸出，原檔直接複製並以 cmp 比對。生成過程無可固定種子。檢查透明與主體像素，邊緣以 alpha 大於 127 判定，三幅最外圈皆無主體像素。首次以本機 file 頁面讀圖受瀏覽器跨來源保護而停止，改為 Playwright 攔截同源測試網址並僅提供這四個本地檔案。結果見 checks.txt。

從根目錄以現有瀏覽器測試環境執行

```sh
shasum -a 256 -c docs/verification/map-400-forts/SHA256SUMS
node docs/verification/map-400-forts/audit.cjs | cmp - docs/verification/map-400-forts/checks.txt
```
