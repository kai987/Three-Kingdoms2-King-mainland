# 武將家譜

開發分支 `codex/kin37-tree`，驗收原件分支 `codex/kin37-tree-validation-archives`。基準為 `codex/rain36-ferries` 的 ad180fc0408236ca834a008a0794558485b10925。範圍及通過條件見 [plan.json](plan.json)。基準版的軍議只列己方婚戶，武將情報沒有家譜。

## 查看

在開局預覽、都市武將名單或武將庫中打開人物，點能力欄上方的「家譜」。拖曳或滑動瀏覽各代，工具列可直達先祖、兄弟姊妹、婚配、子孫或調整倍率。點親屬會改以該人為中心，同步更新人物摘要。點本人頭像或「武將情報」可詳讀，按「返回家譜」回到剛才的人。「上一步」沿瀏覽歷程返回。「返回人物」回原來的情報視窗。

圖中上下分代，手足在左，配偶在右。每次展開中心人物所有已錄上、下代，旁系與姻親透過點選換人繼續追溯。共祖保留多條連線，同一方向只佔一格。代數沒有固定上限。虛線為收養或撫養。婚配數按人計，側欄逐筆列出文獻與戰局紀錄，保留和離、休妻、遣妾、扶正及解除聯姻的紀錄。前段婚姻所生子女繼續指向原來的父母。

## 人物資料

以固定人物的 person_id 對照當局名冊。戰局的數字序號只用來查當局身份，臨時人物沿用本局 clerk 編號。編譯器對同名、缺端、循環、同人兼生養父母、超過兩名生父母及明顯年代倒置做檢查。補錄檔 [relations.txt](../../../tools/kin37/relations.txt) 裡的數字是固定人物編號。以 @ 開頭的是名冊外的親屬，僅有姓名和相關世系，無武將能力或新畫像。例如潁川陳紀與遊戲裡袁術部下陳紀分開處理。人物未收入該局名冊時，提供資料卡，不能藉此入仕。

- R「家錄」取自本作繼承、親屬、史實女性、家族資料及本作人物設定。BIO 取自既有人物傳記。L「文學」標示小說等設定，包含吳國太及相關親屬。現有武將的姓名、形象與生年沿用遊戲設定。
- H 參照《後漢書》[皇后紀下](https://zh.wikisource.org/wiki/後漢書/卷10下)與[列女傳](https://zh.wikisource.org/wiki/後漢書/卷84)等。W 參照《三國志》含裴注。魏見[諸夏侯曹傳](https://zh.wikisource.org/zh-hant/三國志/卷09)、[武文世王公傳](https://zh.wikisource.org/zh-hant/三國志/卷20)。蜀見[先主傳](https://zh.wikisource.org/zh-hant/三國志/卷32)、[諸葛亮傳](https://zh.wikisource.org/zh-hant/三國志/卷35)、[關張馬黃趙傳](https://zh.wikisource.org/zh-hant/三國志/卷36)及[姜維傳](https://zh.wikisource.org/zh-hant/三國志/卷44)。吳見[宗室傳](https://zh.wikisource.org/zh-hant/三國志/卷51)、[周瑜魯肅呂蒙傳](https://zh.wikisource.org/zh-hant/三國志/卷54)、[陸遜傳](https://zh.wikisource.org/zh-hant/三國志/卷58)。J 參照《晉書》[宣帝紀](https://zh.wikisource.org/zh-hant/晉書/卷001)、[后妃傳](https://zh.wikisource.org/zh-hant/晉書/卷031)及[列女傳](https://zh.wikisource.org/zh-hant/晉書/卷096)等。來源碼標示編錄依據，並未對所有異說逐條定論。
- 「本局」來自這一局的婚戶和出生紀錄。史載配偶不會自動變為本局在婚。未開啟家族試行也能查看靜態資料。手足由明載手足或共同生父母查得，不按同姓或結義推定。未收錄的親屬留白。補充資料只用於展示，未改變婚配、繼承、登場及戰局規則。

## 成本及時序

沒有換旬或結算工作。只在首次打開家譜時按畫面快照建立雙向索引。相同快照與版本共用同一個查詢，所有子代共用同一份父母資料。未入仕子女或招親對象沒有武將欄位時才以 GET /api/lineage 讀取。伺服器持鎖核對版本，僅回姓名、性別、年齡、存活、肖像與五維，未傳送預定壽命。新局、讀檔、婚姻異動、生育、入仕、死亡與換旬更新畫面或版本時失效。讀取失敗可重試。開局預覽另建索引，不採用上一局人物。

## 驗收結果

- 靜態資料有 480 位武將和 100 位名冊外人物，569 條關係。逐人遍歷 580 個中心，核對連線、可達性、重複格位、收養、異姓同戶、同名、離婚後再婚、開局隔離與版本失效。184 年全域開啟史實女性時有 1,266 位固定人物，其中 786 位尚無預置關係。這些人仍可開啟家譜，會顯示本局新增的關係。
- 29 個常規劇本與 279 年補充劇本，種子 18402，每劇本核心預設及全域加史實女性各一次。60 組共 70,354 筆名冊，當中 27,912 筆已有預置關係。28,757 筆戰局人物索引核對通過。名冊筆數包含不同劇本的同一人。各開局未配對編號見驗收分支 archive/openings.jsonl。
- Python 135 項相關回歸、14 項家譜與測試分組、32 項重新納入的舊測試通過。Node 家譜及九組既有介面測試通過。戰局平常輸出未查詢待入仕卡片。測試局 3 名子女含一對雙胞胎，單次查詢每人計算一次，和離及再婚後父母不變，查詢前後存檔相同。
- Chromium 在本機服務及獨立 Web 構建驗證 1410 × 900 油畫及 390 × 844 宮廷介面，繁中切日文。開局預覽、名冊外親屬、未入仕人物、親屬情報、返回、縮放皆通過。每次載入測試局後反覆開啟家譜只取一次待入仕資料，頁面錯誤為零。畫面使用人工建立的 208 年十月測試存檔。
- 前置試跑的實驗版服務拒絕一般存檔，改用普通服務並保留原錯誤紀錄。初次檔名篩選遺漏潼關劇本，改用完整劇本清單並斷言 30 個。測試分組初跑因既有糧食輪換、財政調劑、降雨三個模組未登記而中止，已補登並複測。驗收保留分階段結果，日誌中的本機專案路徑以相對路徑代替。構建紀錄的 commit 為本次改動前的 HEAD，實際檔案以 SHA256SUMS 及建置清單為準。

## 復算

需 Python 3.13、專案 Rust 行軍核心、Node 24、tools/web-runtime 的 Pyodide 與 tools/browser-tests 的 Playwright、Chromium。從專案根目錄執行，瀏覽器測試使用獨立空白服務，會載入測試存檔。

~~~sh
export PYTHONPATH=source:tests:build/perf31/pydeps PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
B=build/kin37
D=docs/verification/kin37
mkdir -p "$B"
python3 tools/kin37/build.py
shasum -a 256 -c "$D/SHA256SUMS"
python3 tools/kin37/check.py
python3 -m unittest -v test_remake_family_ages test_remake_family_changes test_remake_officer_relations test_remake_officer_bonds test_remake_browser_runtime test_remake_http_server test_remake_web_build.WebBuildBoundaries
python3 -m unittest -v test_remake_ci_shards test_remake_lineage
python3 -m unittest -v test_remake_grain_rotation test_remake_rain36 test_remake_relief35
for spec in lineage capacity_ui library_status officer_choices officer_selection officer_controls i18n_batches i18n_runtime browser_client browser_boot; do node "tests/test_remake_$spec.cjs" || exit 1; done
python3 -B game/build_web.py --output "$B/site"
python3 -I -S -B game/serve.py --port 18938 >"$B/local.log" 2>&1 &
local_pid=$!
python3 -m http.server 18939 --bind 127.0.0.1 --directory "$B/site" >"$B/site.log" 2>&1 &
web_pid=$!
for port in 18938 18939; do
  until curl -fsS -o /dev/null "http://127.0.0.1:$port/"; do sleep 1; done
  node tools/kin37/ui.cjs "http://127.0.0.1:$port/"
done
kill "$local_pid" "$web_pid"
# 驗收原件分支
shasum -a 256 -c "$D/archive.sha256"
cmp "$B/openings.jsonl" "$D/archive/openings.jsonl"
~~~
