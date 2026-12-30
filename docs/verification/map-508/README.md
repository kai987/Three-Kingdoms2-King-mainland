# Map 5.08　九十組史事與劇本插畫

[原定範圍](plan.md) · [Map 5.03 史事核查](../../history-events.html) · [逐組核對](coverage.csv) · [實機順序與勢力](timeline.tsv)

[華容道封面](shots/cover-record-042.jpg) · [赤壁選單](shots/desktop-chibi.jpg) · [橫屏插畫列](shots/touch-chibi.jpg) · [孫劉聯姻大圖](shots/desktop-wedding.jpg) · [核對頁](shots/report-1440.jpg)

## 範圍及結果

以原表每行為一組。24 個歷史劇本共 90 組，28 組沿用同一劇本已有的開篇或分鏡，另繪 62 幅。舊畫全部保留，額外 12 幅歷史畫不重複計入 90 組，最後是 6 幅假想開篇，共 108 幅。日期是同篇排序索引，年月不明者不將排序月份印在畫上。每組選一個代表場景，例如 207 年開局取劉備攜民南行，208 年開局另有長坂護主。孟獲復縱標為傳說。畫面作遊戲演繹，沒有改動事件規則、紀年、戰役資料及存檔。

左側插畫列、圖鑑、預設輪播共用同一套排序，先歷史再假想，各依開局年月，同一開局不拆散。保留 #red-fleet 指定首幅與 #if 僅假想的入口。點選劇本用劇本主角，在封面按開始則用該幅對應的可選勢力。部分人物未獨立成軍時採用其所在勢力，例如 192 年誅董屬於 191 年的開局。劇本選單手選不受輪播影響。

每幅都具備 1672 × 941 預覽和 3840 × 2160 WebP。新圖使用內建圖像生成工具逐幅獨立繪製，原稿均為 1672 × 941，經等比取樣輸出 UHD，沒有原生 4K 細節的宣稱。舊圖 46 對逐位元不變。沿用原螢幕判定，取視窗寬及高度乘 16/9 的較大值再乘像素比，超過 1800 且未要求節省流量時，108 幅一律選用大圖。小螢幕或節流使用輕量版本，手動點開優先讀大圖。每次只預取下一幅。大圖失敗可回退預覽。

## 驗證證據

- [封面逐幀](frames.tsv)在 Chromium 1920 × 1080 以測試時鐘只推進輪播定時器，實際載入解碼 108 幅 UHD，最後回到第一幅。另在橫屏頁以前景真實時鐘量到 6001 與 6003 毫秒，見 [timed.log](timed.log)，首行時間相對於按鈕可用時刻。
- [桌面繁中](desktop.tsv)及[觸控模擬日文](touch.tsv)各點選 30 劇本並解碼 108 張預覽，檢查圖鑑及每篇短標題不重名。桌面逐張開啟 108 幅，觸控抽查 4 幅。初次 [桌面標題](desktop-first.tsv)與[封面](frames-first.tsv)比對時發現「征遼東」被轉成「徵遼東」，統一為「進軍遼東」。赤壁的兩張同名短標題分為「周瑜督戰」和「黃蓋火攻」。重測通過，無未配對項。
- [回歸](test.log)包含逐幅開始勢力、延遲、失敗、分頁、原選單、地圖、年代等。另見 [33 項網頁建置測試](web-test.log)、[勘察頁核查](preview.log)與[跨入口比對](audit.log)。

## 重算

從包含 b4c946cd 歷史的本提交工作樹根目錄執行 `tools/map-508/replay.sh`。使用 Python 3.13.16、Node 23.7.0。劇本及核查輸入見 inputs.sha256。scenes.txt 逐行對應原核查，直列舊圖鍵或新圖篇內時序、雙語標題及開局勢力。catalog.py 產生載入器內的 62 行和 coverage.csv。timeline.py 獨立列出預期順序及舊版勢力對照。verify.py 對照原圖、瀏覽器記錄與 SHA-256。

遊戲所需的兩種 WebP 全數隨分支提供。原始 PNG 留在本機 generated_images，未另行發佈。每幅的原始提示及檔名見 tools/map-508/paintings.json，第 4 組使用 firstStyle，其餘使用 style。若原稿齊備，以 Sharp 0.35.6、libwebp 1.6.0 在乾淨的 build/m508 目錄執行 `ENCODE_PNG=1 tools/map-508/replay.sh`，先核對 sources.sha256 再編碼，比對 encode.tsv 及 SHA256SUMS。重新隨機生成不保證相同。

實機複測使用 tools/browser-tests 的 Playwright 1.64.1 與 Chromium。將本機 8976 的 /Three-Kingdoms2-King-mainland/ 指向 build/m426/site，8977 根目錄指向 build/m503/public，執行 `LIVE=1 tools/map-508/replay.sh`。瀏覽器記錄寫入 build/m508。勘察頁 /map508/ 共用本機 loading 目錄，另附篩選新圖及原核查說明，未更動 5.03 驗收檔。
