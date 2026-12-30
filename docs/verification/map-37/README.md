# Map 3.7　長江與淮河的河寬

[事前基準](plan.md)採 5ccedb4088da700f834276c8e3adefcfd4cd024f。長江自通天河、金沙江延伸至江口，淮河沿用遊戲中的獨立入海口。依[分段參數](../../../game/river_widths.py)和投影前的累積里程漸變，兩岸依坡度和原有岸石紋理收放。邗溝固定寬度。河段等級只作美術參考。河口與湖面相接時不以固定寬度覆寫原有水域。

[地理生成器](../../../game/build_geography.py)共用原始控制點，離線繪製時保留 71 段河床及 44 段航道中心。原有移動格網、模擬和存檔不讀取新水面。沒有增加每回合查詢。調整水系資料、投影、河寬、湖岸或地形後應重建母圖。兩投影的底圖、近景與小圖都取自同一張 14976 × 14400 母圖。

## 量測方式

[輸入檢查](inputs.py)重新登記中心線並比對 4,670 個頂點。移除美術欄位後，全域格網 SHA-256 與對照相同。另核對[城址、橋梁、河網與水陸圖資](geometry.sha256)。[水面檢查](verify.cjs)沿原線每隔至多 0.25 世界單位取樣，計入各段端點。每段依里程等分為三段，沿法線量測可辨識兩岸的橫斷面，使用母圖像素中位數。略過緊貼折點的截面、跨保護水域或海面的截面，以及任一側離中心超過 85 像素的截面。合流和急彎可能量到相鄰水面，因此不要求每個截面逐點增寬。

| 河道 | 前段 | 中段 | 後段 |
| --- | ---: | ---: | ---: |
| 通天河 | 10.5 | 13 | 13 |
| 長江上中段（含峽谷） | 46 | 35 | 49.5 |
| 長江下段 | 48 | 51 | 55 |
| 淮河 | 11.5 | 29 | 30 |
| 漢水 | 12 | 23 | 38 |
| 潁水 | 12.5 | 17.5 | 22 |
| 泗水 | 11.5 | 16 | 22 |

[逐段記錄](widths.json)有 38,601 個陸域取樣，含 246 個保護水域點。水面漏點與圖外點均為零。另列 93 個海域點。可量測 16,398 個斷面。長江口末段 estuary 缺少可配對的雙岸，未推算寬度。

## 檢查經過

1. [第一輪](trials/first-widths.json)潁水下段與舊航線之間的岸線被平滑，合併寬度中位數 35 像素，高於淮河下段 30 像素。改為平滑河床後再保護航線。南廣至江陽重疊段同樣保留航線。第二輪曾在區域縮圖寫完前啟動檢查，因舊縮圖中止，等待完成後重跑。
2. [第二輪](trials/second-widths.json)潁水下段為 22 像素。區域概覽經壓縮後，在[原有 23 個檢查點](trials/second-visibility.txt)中有 6 個不符合水色標準，桌面及觸控的[兩項檢查](trials/second-browser.txt)失敗。提高涪水、嘉陵江、岷江、雅礱江與渦水相關通航段的可讀寬度，縮小時依局部半寬保留河心。兩次試驗分別可從定稿乾淨工作樹套用 trials/first.diff 或 trials/second.diff 後重建，檢查門檻與原測試不變。
3. 定稿的[區域概覽](visibility.txt)通過全部 23 個水面點。[52 張圖塊](tiles.json)有 13 張改變（全域 6 張、區域 7 張），其餘 39 張與對照相同。[84 條共邊](seams.json)均不透明，最大平均色差為每通道 3.57。詳見[建置及地圖檢查](checks.txt)、[桌面及觸控回歸](browser.txt)與[兩種投影下的縮放色彩](colour.jsonl)。
4. [實機擷取](capture.cjs)在開局選圖、戰役概覽與 9 處城池近景比對兩版。11 組視野、圖塊清單及城址、道路、橋梁、水路和船隻的幾何摘要逐項相同，兩份記錄共用一份[驗收資料](cameras.json)。[對照頁](gallery.txt)在 1440、1024 和 390 像素寬度下各核對 9 組圖片與滑桿。

## 復算

從儲存庫根目錄執行。採用 Node 23.7.0、Python 3.13 與 Chromium 156.0.8078.4。先安裝專案的地圖建置依賴、tools/web-runtime、tools/browser-tests 及對應的 Playwright Chromium。需要可讀取基準提交的 Git 歷史、地形來源網路連線，以及空閒的本機 8951 與 8947 連接埠。[重建腳本](replay.sh)會下載缺少的輸入，在 build/m37 下保存原始量測及前後截圖，結束時關閉兩個測試伺服器。

```sh
shasum -a 256 -c docs/verification/map-37/SHA256SUMS
bash docs/verification/map-37/replay.sh
cmp build/m37/old.json build/m37/new.json
cmp docs/verification/map-37/widths.json build/m37/widths.json
```

若要重建對照頁，先建立 build/road-study-5ccedb40/public 目錄，依次在兩個終端執行以下兩行。第三行核對本次本機原始輸出。截圖雜湊可能受瀏覽器與字型環境影響，幾何及河寬另作獨立比對。

```sh
python3 -m http.server 8956 --bind 127.0.0.1 --directory build/road-study-5ccedb40/public
node docs/verification/map-37/gallery.cjs
shasum -a 256 -c docs/verification/map-37/local.sha256
```

遊戲可用 `TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web` 在本機重新啟動。
