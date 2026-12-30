# 工程圖錄、劇本選單與水利驗收

[四十案圖錄](gallery.md) · [預算及效果表](../../historical-works.md) · [測試條件](plan.json) · [開局資料和預算複算](receipt.json) · [檔案指紋](SHA256SUMS)

## 範圍

以 `add8b20b36cab4ba3a841ac4fe1ca9506d09628f` 為對照，開發分支為 `codex/works-scenes-irrigation`。舊版有 18 案，16 案有定月公告。當時提案直接返回預算卡，略過場景圖。263 年 5 月的封面主圖可正常解碼，未能重現原截圖發生時的網路狀態。這次讓選單獨立載入 30 張小圖，取消漸隱、調暗及延遲載入，失敗僅重試一次原封面。

| 介面 | 劇本 | 提案 | 完工 | 開工估算 | 讀檔後 |
| --- | --- | --- | --- | --- | --- |
| 桌面 1440 × 960 | [繁中](desktop-chapters.png) | [都江堰](desktop-historical_works_dujiang.png) | [收益](desktop-work_completed.png) | [工程簿](desktop-quote.png) | [日文](desktop-ja.png) |
| 觸控 932 × 430 | [日文](touch-chapters.png) | [都江堰](touch-historical_works_dujiang.png) | [收益](touch-work_completed.png) | [工程簿](touch-quote.png) | [日文](touch-ja.png) |

## 檢查內容

- 種子 2026，核心和全域各跑 30 個開局。24 個史實劇本按期列案，6 個假想劇本不列。兩套地圖開放數一致。無缺城或未配對樣本。重複讀取的存檔校驗值不變。區分開局覆蓋與逐月試驗，未執行多年經濟平衡准入。
- 隔離戰爭與人口變化，從 184 年 2 月逐月推進到 304 年 12 月，28 項按月公告。12 項備選推演只在工程簿和施工後出現。14 條原運河單列。逐案核對一份合同、一筆開工扣費及一次竣工。工料重算取每批 17、21、12 金，不讀取執行期價表。
- 都江堰、成國渠以已達整備上限的耕地驗算。固定強降雨或持續乾旱，枚舉 100 個減免樣本。蜀郡水災、旱災分別剩 75、70 次，扶風分別剩 100、80 次。對照合肥兩種災害各保留 100 次，未多耗戰役亂數。這是條件測試，不代表地區每年發生的次數。
- 真實換旬測試在第 4 旬及 9 旬施工後存讀，核對天候回放與工程進度。另測舊約、舊月災、民力減少、易主、重複結算、限額、截斷江運、兩向出發旬與舊材抵用。江運測試用遊戲實際路徑，指定沿途可通行。
- 瀏覽器檢查真實靜態建置，選取 263 年劇本，再於 234 年蜀軍核價、開工、匯出及匯入。提案和竣工的截圖使用注入唯讀畫面副本的指定事件，不修改戰役工作程序。中日文全部提案及竣工用渲染器逐案驗證。瀏覽器逐張解碼 40 幅插畫，另檢查都江堰提案、竣工的全圖、返回、文字寬度、預算和實際收益。
- 首輪測得糧肉分帳遺漏新增參數、江段接駁仍限制載重，橫屏目視另發現對話過窄。修正後新增接駁與行寬檢查。各階段結果見[測試摘要](results.txt)。

## 圖像與復算

本輪以專案內《諸葛恪圍新城》作色調參照，使用圖像生成工具為本遊戲新繪 10 份 1086 × 1448 圖集。每份四幅獨立工事，人物為施工者、工官或守軍示意，不作具名肖像。參照、圖序及內容見 [prompts.json](prompts.json)。[原稿](art/)裁去交界後的有效尺寸為 1056 × 352、1062 × 354 或 1068 × 356，依遊戲橫幅規格放大輸出 2172 × 724。逐幅裁切位置與原稿、成品雜湊在 [banners.json](banners.json)。劇本縮圖取自庫內同名 1672 × 941 封面，原圖及 4K 版保持不變。

在倉庫根目錄使用 Python 3.13、Node 24、專案 Playwright 和 Chromium。重新輸出圖片另需 FFmpeg 9.1、libwebp 1.6。以下前兩行會重新編碼，可跳過以直接檢查已交付的圖檔。

```sh
node tools/historical-works/banners.mjs
sh tools/historical-works/chapters.sh
shasum -a 256 -c docs/verification/works2/SHA256SUMS
python3 -B tools/historical-works/verify.py
bash tools/historical-works/check.sh
python3 -B game/build_web.py --output build/works2/review
python3 -B - <<'PY'
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
os.chdir('build/works2/review')
ThreadingHTTPServer.request_queue_size = 128
ThreadingHTTPServer(('127.0.0.1',18367),SimpleHTTPRequestHandler).serve_forever()
PY
```

另一個終端機在倉庫根目錄執行 `node tools/historical-works/smoke.mjs http://127.0.0.1:18367/`。截圖保存在 `build/works2`。影像指紋檢驗交付檔案，跨版本瀏覽器截圖與測試耗時不要求相同。
