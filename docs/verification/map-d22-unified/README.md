# D2-2 全幅概念稿

對照開發分支 3a1106148851443d032db1590bf0cd697cf60483，主線 5d157e46ffd27769c218a6608f5e563e40a1cbaa。核對前版 SHA256SUMS、checks.txt 和 208 年 10 月原始城郭顯示位置。前版是合成稿，本輪用它的 1248 × 1200 全景預覽作第一參照，江陵原稿作第二參照。見 inputs.sha256、plan.md 和 prompt.txt。

一次 ImageGen 全幅重繪，transparent_background=false。直接複製輸出 PNG 為 art/map-d22-unified/D2-2.png，已用 cmp 比對生成原件，無縮放、變形、拼接、再疊素材或補繪。畫面沿用既有城郭樣式，未直接嵌入遊戲圖示。生成屬隨機過程，歸檔原圖供複查，沒有可重現的隨機種子。

## 核對範圍

主河走向、北方半島與東側海灣可辨，細支流和岸線存在偏差。右側海面原礁石附近多出小帆影，北部內河入海附近原小船不清楚。個別碼頭和小橋的外形、數量與原線位未能逐一確認。不能把本圖作精確路網或水陸判定依據。

按圖面比例換算城郭預期中心，人工讀取完整城郭中心並量距。25 處可讀位置的估計偏差中位數 3 像素，最大約 9 像素。遼西、濟陰、琅邪在圖邊，未估算。checks.txt 中的小數為計算輸出，目測本身有數像素的不確定性。水色檢查僅統計原水域在新圖呈青藍色的像素，另計周邊八點仍為水面的內部樣本，受船、橋、浪花及反光影響，不能證明水路連通。未通過逐點套位，停在全幅概念稿階段，未更改正式地圖。

## 複查

按前版 docs/verification/map-d22/replay.sh 生成 build/d22/plan.json 和 banks.raw。前版全景預覽可用 docs/verification/map-d22-paint/replay.sh 取得。江陵原稿保留在原始工作區，原稿與生成參照的雜湊另列於 inputs.sha256，不需要它們也可複算本輪觀測值。

```sh
d=docs/verification/map-d22-unified
shasum -a 256 -c "$d/SHA256SUMS"
grep 'build/d22/' "$d/inputs.sha256" | shasum -a 256 -c
NODE_PATH="$PWD/build/d22/node_modules" node "$d/audit.cjs" | diff -u "$d/checks.txt" -
```
