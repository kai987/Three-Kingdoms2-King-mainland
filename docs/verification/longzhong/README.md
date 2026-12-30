# 隆中對與四幅戰役圖

以 `3fc26a1175baeb349ffd4bd48cd43b26d5daf331` 為基線。封面增量四幅，劇本維持 30 個，歷史抉擇由 56 增至 57 個，事件圖由 199 增至 200 張。

## 劇情與遊戲規則

沿用「徐庶薦諸葛亮」與三次拜訪。以 207 年 9 月的劉備為例，分三旬前往，第三次招募孔明。原有的 `historical_longzhong` 記錄仍表示第三次拜訪，新抉擇 `historical_arc_longzhong` 才結算方略。出山當月可在「歷史抉擇」打開或取消。採納時，若孫權仍為君主且未待繼承，對吳感情最多增加 10。暫緩結援則在出山城花費最多 50 金犒軍，士氣最多增加 4。沒有強制同盟、停戰、割地或出征。數值與改寫路線皆為本作設計。

觸發時間沿用拜訪窗口（207 年 9 月至 208 年 7 月）。必須有三次拜訪紀錄，出山城仍屬劉備，劉備在位，諸葛亮仍在麾下。只在三訪當月有效，既往月份不追補。已在三訪當月的相容存檔可延續。沿用歷史抉擇的舊檔保護。第三訪仍由劉備玩家下令，觀戰不會自動造出拜訪記錄。

每次查詢按最近一次拜訪紀錄直接取得城市，不掃描全圖，不修改存檔。結算前重查城主、君主、人物與既有選擇，變更即影響同旬的下一次命令。主動選擇與月末下旬結束共用同一結算入口。未選擇時若仍符合條件，沿史實路線處理。結算紀錄與抉擇事件一同保存，讀檔後禁止再次結算。

## 史料與構圖

- [《三國志》卷三十五〈諸葛亮傳〉](https://zh.wikisource.org/wiki/三國志/卷35) 記述三往乃見，談曹操、孫權、荊益形勢與兩路進軍。草廬中的地圖和光景是美術想像。
- [卷三十六〈關羽傳〉](https://zh.wikisource.org/wiki/三國志/卷36) 記述白馬解圍。取關羽望見麾蓋、策馬突陣一刻。
- [卷十七〈張遼傳〉](https://zh.wikisource.org/wiki/三國志/卷17) 分述合肥平旦出擊及其後追擊。逍遙津封面取八百人出擊一幕。
- [卷五十四〈呂蒙傳〉](https://zh.wikisource.org/wiki/三國志/卷54) 記白衣搖櫓、商賈裝束與晝夜兼行。封面取夜航一幕。

封面依次接在 200 年 1 月、207 年 9 月、215 年 8 月、219 年 7 月的原劇本圖後。選單可直接檢視兩幅畫。輪播只載入下一張預覽，放大時才請求 3840 × 2160 版本。四張原畫由內建圖像工具產生，4K 檔為放大輸出。事件圖另行構圖，尺寸 2172 × 724。原圖留在本機，`covers.sha256` 與 `covers.sh` 記錄素材及轉檔方式。執行遊戲和回歸測試直接使用版本庫內的 WebP。

## 驗收

測試以 Node 24、Python 3、專案鎖定的 Playwright 及 Chromium 執行。規則測試要求出山前無法下令、兩條路線金錢與外交結果相符、重讀及換旬不重複結算。桌面和觸控各驗證 4 幅新圖與 4 幅原圖可存取，4 張預覽和 4 張大圖尺寸正確，經中途存讀、三訪、返回再決定後僅一筆抉擇。兩種裝置另各驗證全部 200 張事件圖可解碼。全量 CI 未列入本次定向測試。

在專案根目錄沿用 [測試環境](../../testing.md)，執行以下命令。

```sh
export PYTHONPATH=source:tests
python3 -B -m unittest test_remake_history_arc test_remake_historical_campaigns test_remake_jin_opening test_remake_web_build.EventSceneStaticBoundaries test_remake_locales test_remake_message_locales
for name in loading_cover dialogue events economy_supply_events; do node tests/test_remake_$name.cjs; done
python3 -B game/build_web.py --output build/web
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --grep 'Liu Bei can make three visits|published event backdrops' --workers=1
shasum -a 256 -c docs/verification/longzhong/SHA256SUMS
```

[本機結果](results.txt)包含 82 項 Python 測試、4 組 Node 檢查、4 項瀏覽器測試。第一輪事件檢查的場景數仍寫 185，本次新增 1 張後修正為 186，連同災害變體共 200 張。第一輪桌面與觸控都走史實選項，最終一輪改由觸控走犒軍選項。兩輪無遺漏裝置。WebP 大圖是由 1672 × 941 的圖放大，沒有原生 4K 細節。未執行遠端部署。
