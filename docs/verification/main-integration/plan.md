# 漢廷版合併驗收範圍

對照為開發提交 `6c52ed418b23364170fd2e60c0489a98479f0857`，合入 `origin/main` 的 `1c68b31b98d10c5cc512d8bb28a8a246f45d1b0d`，保留兩方的 CI 覆蓋與各項遊戲設定。僅調整讀檔時選擇劇本版本的計算，沿用既有格式與完整性檢查。

* 固定 184 年二月、種子 18402、漢廷，取原版、幽州版、漢廷版各一份核心及全域存檔。每次從同一可玩版全新會話載入。六份存讀結果、視圖與亂數狀態應與對照完全相同，舊檔最多重建一次歷史目錄，當前版零次。以實際呼叫次數驗收，另列未配對、中止。
* 確認 184、188 舊檔及其餘 28 個劇本不變，保留 GitHub 全部檢查。部署後核查正式站提交、資產、獨立瀏覽器實際操作和存讀。

## 復算

在整合版根目錄執行 `shasum -a 256 -c docs/verification/main-integration/SHA256SUMS`，再執行 `bash docs/verification/main-integration/check.sh`。需有上述對照提交的 Git 物件。腳本從存檔物件還原對照程式，共用未改動的劇本輸入，核對 `before.json`、`after.json` 與每一份重存結果。六份完全配對，沒有中止。原版兩份各從兩次建目錄減為一次，幽州版各一次，漢廷版各零次。

瀏覽器驗收另對照可玩劇本與不可變的舊版檔案。184 年漢廷 15 城、54 名在任將領，核對廣陽歸屬、劉備起兵、劉宏即位後的開局身分、觀戰首旬連續兩個章節及第四旬的鄒靖章節。種子 2026 在魏郡由 931 登用審配，初始體力 66、上限 80、登用後忠誠 74。初次試驗仍用舊開局的單一章節與忠誠 77，兩項不符，保留全部核對項目，依新君主與幽州劇本分開驗收。

## 合併候選的構建核對

[首輪遠端檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52025731074/job/160860412591) 在 `game/build_campaigns.py --check` 停於 `game/map-realms.js` 的來源摘要。以 `28f0af5d42aeedb773cec1df9fcb92247520fc0b` 為對照，安裝倉庫指定的 Playwright 套件及 Chrome 後執行 `bash docs/verification/main-integration/routes.sh`。兩個原編譯器輸出到臨時目錄，幾何檔逐位元組相同，渡河 653 組與通行控制 283 組全部配對、零改變。登記檔只變更上述顯示程式的來源摘要。未修改地理基準和行軍資料。

進一步按工作流復查，發現舊人物稽核未列帝系增補、君主報告仍用舊詞表摘要，立繪測試仍以增補前的人數驗收。補齊劉宏、劉辯的三個裁切樣式，逐一驗證三帝的畫像路徑與尺寸。以以下命令復查。

```sh
python3 -B game/build_campaigns.py --check
python3 -B tools/officer-placement/audit_campaign_stats.py --check
python3 -B tools/scenario-history/ruler_audit.py --check
python3 -B tools/scenario-history/retainer_audit.py --check
node tests/test_remake_officer_paintings.cjs
bash tools/map-545/check.sh
```

29 份主劇本的 4,111 次城市預覽、9,175 名在任人次與 2,644 名在野人次均通過核對。與對照相比，除重存摘要外只有 184、188 兩份的人物統計變更。君主歸屬報告僅中日詞表摘要更新。含補充劇本共 30 個開局的 1,243 名立繪人物各檢查五種用途。

[規則分組的對照](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52025731074/job/160860913783)另有八個開局以 217 年城名比對，無法識別廣陽郡的沿革。依年月獨立核對薊城的名稱，保留所有城點、地形、路網及其他名稱的完整比較。家臣存檔試驗原以未套用漢廷的目錄載入 188 年新檔，被版本校驗正確拒絕。重建相應可玩版本後，同時核對 184 年涿郡劉備與 188 年長沙孫堅的預覽、漢帝、歸屬、亂數及重存。執行 `PYTHONPATH=source:tests python3 -B -m unittest test_remake_retainer_openings test_remake_placement_completion test_remake_songjian_luxing test_remake_dlc_campaigns test_remake_ci_scoped_runner` 共 51 項均通過。

[屬性規則檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52025731074/job/160860913794)發現兩個漢廷開局缺少明示的初始化規則。將三帝原本使用的預設體力 80、通常忠誠 80、無外部忠誠來源寫入人物資料，在位君主仍取 100。以 `c994c48e5519eca414f498a334bf3c4f11eb5099` 的 `after.json` 隔離讀檔優化，再用 `current.json` 驗證本次補正。先核對新增三筆資料的身分與全欄位，還原舊版空值後比對視圖。六份的存檔、狀態與隨機數完全相符，僅兩份漢廷視圖的三筆人物資料有上述變化。

[桌面版](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52025731074/job/160861218738)與[觸控版](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52025731074/job/160861218671)原先一律預期薊城簡稱「燕」。以 `dated Xiaopei Qiao` 案例按 217、219、221 年依次核對「廣陽」「廣陽」「燕」，保留城市選單、地圖無障礙名稱、譙與沛的沿革及城級檢查。兩種裝置復驗通過。

[事件圖清單檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52025731074/job/160861218711)仍只預期 206 張。新增列名核對涿郡、鄒靖、廣陽與州牧四張圖。執行 `published event backdrops`，桌面與觸控各實際解碼 210 張（含 67 張歷史篇章），皆為 2172 × 724。
