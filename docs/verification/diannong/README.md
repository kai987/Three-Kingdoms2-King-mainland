# 毗陵典農校尉與襄城郡

本輪從 `cab12afb01840319d17a83439abe0fa2eb29ca3a` 分出 `codex/diannong-seats`。24 個史實開局採用新建置。6 個假想開局沿用原設定。原始劇本、舊圖與地理封存不變。舊存檔按原指紋讀回原版城池與路網，另開史實戰役才能使用新建置。

## 年代與治所

| 遊戲年月 | 地圖與地方行政 | 取捨與依據 |
| --- | --- | --- |
| 196 年十月 | 魏控制潁川時，襄城典農中郎將隨許下屯田登場，治襄城縣。沿用潁川屯田制度，沒有額外城池或第二份收益。 | [《三國志》武帝紀](https://zh.wikisource.org/wiki/三國志/卷01)記建安元年屯田。[《三國志》卷二十三裴注](https://zh.wikisource.org/wiki/三國志/卷23)可證襄城典農中郎將的官名。首次設官年月未確，遊戲沿用原有屯田政策的月份。 |
| 234 年正月 | 吳郡分出毗陵典農校尉，治毗陵縣，領毗陵、武進、雲陽。城池短名為毗陵，長官顯示典農校尉。 | 採[常州地方建置史](https://minjin.changzhou.gov.cn/index.php?a=show&c=phone&catid=36481&id=4839)的嘉禾三年說。[復旦歷史地名庫](https://tgaz.fudan.edu.cn/tgaz/placename/hvd_32365)亦有早至 198 年的推定。 |
| 264 年正月 | 潁川分出豫州襄城郡，治襄城，領襄城、定陵、昆陽、舞陽、父城、郟、繁昌。 | 採[《三國志》三少帝紀](https://zh.wikisource.org/wiki/三國志/卷04)咸熙元年罷屯田官作改制年界。[《晉書》地理志上](https://zh.wikisource.org/wiki/晉書/卷014)分列七縣，另記泰始二年（266）置郡。此異說亦見城池沿革。 |
| 281 年正月、311 年正月 | 先省校尉置毗陵郡，長官改稱太守。再避諱改名晉陵郡。兩次沿用同一城池、歸屬與帳目。 | [《晉書》地理志下](https://zh.wikisource.org/wiki/晉書/卷015)、[《宋書》州郡志一](https://zh.wikisource.org/wiki/宋書/卷35)。晉初一度治丹徒，後還毗陵。遊戲未另模擬這次暫遷，仍以毗陵為城點。 |

僅確定年份時，以正月作遊戲切換點。所領各縣用於沿革說明。234 年二月、238 年正月、249 年正月、263 年五月的史實開局可直接選毗陵。279 年十一月補充劇本可直接選兩城。從較早的史實開局跨年也能觸發。

## 結算與圖層

- 開局只啟用已生效的郡級據點。戰役中，玩家與觀戰共用月初的 `_monthly_calendar` 和 `_open_dated_cities`。新城寫入當前城市表即完成建置，重入不再分配。繼承吳郡或潁川當時的實際控制者，原城武將留任。
- 分城各取母城現有金、糧、預備兵的四分之一，向下取整。啟用官倉時，超出新城容量的糧食退回母城。人口按同一比例向下取整到百人，餘數留在母城。開局先完成動員再分庫。基礎收入從母城扣除分額。四分之一是遊戲分配參數，並無精確戶籍比例的史料依據。
- 治所參考今常州（東經 119.97°、北緯 31.77°）及河南襄城（東經 113.49°、北緯 33.85°）。城點落在既有陸地上。舊圖的襄城參考點落水，採就近乾岸。界線為遊戲推繪，從各期舊界切出共邊，保留沿河筆段與原有水面。政區與勢力填色共用同一份圖形。按原圖覆蓋區拆分陸地、耕地與災害網格，部分早期圖版毗陵所在原區為丹陽或吳興，行政分出與人口、庫存仍以吳郡為準。
- 吳郡至毗陵 81.0 公里。依劇本潁川城點採陽翟至襄城 40.5 公里或許昌至襄城 41.9 公里，後者過河只設津渡。新增兩條陸路，核心道路災害分段由 535 增至 537。舊道路、橋位與原始地理未改。
- 地圖按開局圖版、投影和已生效城池集合分別取界，易主時按當前陣營重新組合。耕地靜態拆分只按圖版與新城識別碼快取，查詢時重新看城池是否存在。行軍地形按道路、距離、高度、方向和月份複用。分城、改名、易主或切換存檔後重新讀取當前狀態，不複用先前城池的帳目或名稱。

## 對照與結果

對照為同一劇本檔的 `previous_seats=True`，保留上版其他設定。固定種子 2026，僅切換典農建置。以下門檻任一失敗即停止。無未配對或換種重跑的樣本。

| 範圍 | 驗收門檻 | 實測 |
| --- | --- | --- |
| [開局](openings.json) | 30 個劇本各含核心、全域兩種。總人口、金、糧、預備兵、武將帶兵各自差額為零，舊檔指紋可解析 | 60 組全通過。新增點具有效容量、災害格、正值行軍天數及道路分段。 |
| [分期 GIS](survey.json) | 30 期各試切兩處，原區與新區併集對稱差、重疊面積均小於 1e-8 圖面平方單位。新城在界內。按舊格拆分且無遺失。 | 60 處通過，8 種原區形狀。陽翟、許昌、吳郡三段路的乾／濕子段分別為 105／0、99／19、247／0，逐段與水面吻合。 |
| [全域觀戰](turns.json) | 按實際換旬，每段目標事件只一次，讀回後緊湊存檔完全相同 | 196-06 起 13 旬設官，227-02 起 250 旬分毗陵，263-05 起 25 旬分襄城，279-11 起 43 旬改毗陵郡。合計 331 旬。毗陵分出時吳郡已歸魏，新城亦歸魏。 |
| 玩家與觀戰 | 連續兩次請求分城僅移交一次，不能消耗亂數、重複分糧、重複開田或增兵 | 通過。另驗證 310 年十二月及 311 年正月長短名，未將 311 年計入自然換旬樣本。 |
| 地圖和操作 | 同一圖版在核心與全域均可切換新舊城表，分區、城點、往返線及易主一致，瀏覽器無資源或執行錯誤 | 地圖套件通過。桌面 1440×960、觸控模擬 932×430 在 234 年實測選城、沿革、所領各縣與存讀。 |

道路與河流另查舊網 569 條道路、五河通海、四季水層與實裝底圖。舊網第 480 條仍有原有岸線例外（1099.8732，588.7398），不在本輪新路。原有 653 段、287 橋保持原位。初測發現道路來源摘要過期，已重算來源。舊城表人口比對、島嶼舊檔和道路數量斷言已分版，改用分城合計或原版資料比對。修正後兩組 Python 測試分別通過 84、55 項。這輪驗證針對建置、換旬與開局守恆，未做跨種子長期經濟平衡推演。

## 復算

在本次提交的根目錄操作。使用 Python 3.13.16、NumPy 2.2.2、Shapely 2.1.2、Rasterio 1.4.3、Node 24.18.0。按 [507 地形](../map-507/replay.sh) 和 [553 氣候](../../../tools/map-553/replay.sh) 準備高程與 WorldClim 暫存。核對 `survey.json` 的輸入摘要，包含 554 水面及圖資。瀏覽器測試使用 `tools/browser-tests` 的 Playwright 與 Chromium。下列復算預設校對已有結果，不覆寫紀錄。

```sh
shasum -a 256 -c docs/verification/diannong/inputs.sha256
source tools/map-502/env.sh
export MARCH_CORE_BACKEND=python
python3 -B tools/diannong/derive.py
node tests/test_remake_map_diannong.cjs
bash tools/map-545/check.sh
python3 -B tools/punjab/check.py --roads
node tools/map-564/water.cjs
python3 -B tools/diannong/verify.py
python3 -B tools/diannong/verify.py --turns
export PYTHONPATH=source:tests:tools/economy-balance
python3 -B -m unittest test_remake_island_weather test_remake_faction_counts test_remake_diannong test_remake_road_disasters test_remake_terrain_fields test_remake_city_development
python3 -B -m unittest test_remake_route_render_source test_remake_message_locales test_remake_save_transfer test_remake_army_ration_budget test_v3072_attribution test_remake_march_save_compat test_remake_public_works
python3 -B game/build_web.py --output build/diannong/site
python3 -m http.server 18366 --bind 127.0.0.1 --directory build/diannong/site
```

另開終端在專案根目錄執行 `node tools/diannong/smoke.mjs`，結束後停止本機服務。原始劇本檔摘要、前後指紋及樣本總額見 `openings.json`。全域觀戰採 [567 規則](../map-567/rules.json) 加上 `turns.json` 中逐項列出的選項，保留每段命中年月及存檔校驗值。
