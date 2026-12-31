# 全勢力管理與各城結算

從己方城池的「勢力管理」或「軍議 → 勢力管理」進入。頂端顯示本勢力城數與共用命令書。點選列後，下方顯示辦理城池、金錢與兵糧。可輸入城名、人名、物產、數值等，多個條件用空格分隔。點欄名切換升降序，亦可用排序選單。手機左右捲動時首欄固定。

| 列表 | 直接比較 | 可辦事項 |
| --- | --- | --- |
| 人事管理 | 姓名、駐城、身份、年齡、忠誠、五維、體力、兵力、經驗、文吏缺額 | 任命太守、賞金與賞寶。帶入選定人物調任、登用或勸降。另有家族婚配和文吏名冊 |
| 財政糧食 | 各城常規收入、月俸、駐員欠俸、糧差、庫存、缺糧、在途、倉容、糧齡 | 更改輪換方針，從所選城辦理調撥、糧市、稅務與府庫事務 |
| 工程建設 | 工地、狀態、進度、金糧、工役、材料、耐久 | 按工程開工或修復，查閱工料與效益。無工程城池保留一列 |
| 城池開發 | 執行者、費用上限、用糧、增幅、人口、治理、耕地、城鎮、防災、城牆及損毀 | 可勾選多城辦理開墾、人口開發、城鎮升級、防災和災後重建。現行工業生產由工坊承辦，舊制保留可用的產業開發 |
| 軍事管理 | 現役、預備兵、士氣、訓練預估、鄰敵、部隊與裝備 | 徵兵、分配兵力、調任、訓練委任、軍團、關隘與武器屋 |
| 生產貿易 | 工坊、監造、在製、物產、礦場、庫存、本地批價、有效合約數 | 工坊升級、礦場開設或停復工、本地售貨。帶入所選城、貨品查價，沿用原訂單與供貨合約流程 |

## 辦理與失效條件

開窗讀一次軍議報告，按己方城池、駐員、工程、貨品、礦場及有效合約建立列表。軍議報告與原軍議共用，以戰局、目錄及修訂號識別。排序、搜尋及分頁只讀當次索引。語言變更重建顯示。讀檔、切換戰役、推進回合、同旬下令或重新取得狀態後，舊視圖不能送單。行動完成後使用新視圖並保留各頁查詢、排序及選取項目。選取城池、武將與工程以原始識別碼為準，文吏保留字串編號。

登用列表的一列代表一個辦理城與一名對象。同一人可能由數城登用。月俸缺口按目前駐城人員的最近一次結算統計，換防可改變歸類。各城的金糧、人員和物資仍由原命令逐筆檢查，命令書由全勢力共用。開啟調任、押運、編兵、採購等明細時可繼續選人、目的地或路線。複雜流程維持原本的確認和返回規則。

批量內政按畫面順序辦理。可比較報價的項目先看最大增幅，再看能力，同分取首位。固定效果的項目使用首位合資格者。手動指定人選可進入單城明細。「依令數勾選」只勾選當前搜尋結果中可負擔且有執行者的城池。改變篩選、開發類別或分頁會清除勾選。未勾選時辦理目前選中一城。每筆按新狀態覆核歸屬、報價、人選和命令書，再由玩家確認。取消、報價改變或失敗即停止，已完成的命令保留。不增加換旬階段、AI 行動、財政共享或存檔欄位。

## 驗收與復算

[驗收計畫](plan.json)固定基線、隨機種子、兩種範圍與門檻。[開局明細](openings.csv)包含 30 劇本各兩個模式，取每個劇本初始人數最多的勢力，共 3,334 城次、6,563 名駐員人次、19,863 個登用城與對象組合。60 組均通過範圍、識別碼唯一性、數值、排序、可選人員與城市覆蓋檢查。沒有未配對開局。全劇本檢查範圍限開局資料。

[實機紀錄](browser.jsonl)使用赤壁全域魏勢力，分別驗證日文宮廷桌面及繁中油畫手機。每組切換六區、查詢、排序、切換語言與返回，只讀一次軍議報告。從西河開窗，取消賞賜後零送單。實際完成九筆跨城命令、共扣七枚命令書，西河金糧、預備兵和官倉策略未變。另測城鎮升級兩城中取消第二筆，僅扣首城的一枚命令書。測試末端替換客戶端視圖後點擊舊列，未送單。首次試跑遇到開局事件遮擋及頁面記住「部隊與裝備」分頁，腳本已依實際流程關閉事件、指定兵力分頁後重跑兩組。兩組均無頁面例外。未逐項執行所有子視窗的每種命令組合。

依[專案測試環境](../../testing.md)準備依賴、原生行軍核心和 Chromium。從根目錄執行。瀏覽器會建立新局，只能指定隔離測試程序。

```sh
python3 -I -S -B game/serve.py --port 18947
```

另一終端機執行以下步驟。版本以本提交為準，檢查 [Python](python.txt)、[JavaScript](javascript.txt)、[語系及史料](locales.txt)與 [SHA-256](SHA256SUMS)。

```sh
set -eu
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
mkdir -p build/realm47
node tools/realm47/options.cjs
python3 tools/realm47/openings.py
node tools/realm47/verify.cjs >build/realm47/verified.csv
diff docs/verification/realm47/openings.csv build/realm47/verified.csv
node tools/realm47/ui.cjs 18947
python3 -m unittest test_remake_strategy test_remake_map_military test_remake_http_server test_remake_city_development test_remake_treasury_campaign test_remake_public_works test_remake_industry test_remake_command_books_services test_remake_command_books
for file in tests/test_remake_*.cjs; do echo "RUN $file"; node "$file"; done
python3 game/build_message_locales.py
python3 game/build_locales.py
for file in audit ruler_audit retainer_audit; do python3 "tools/scenario-history/$file.py" --check; done
shasum -a 256 -c docs/verification/realm47/SHA256SUMS
```
