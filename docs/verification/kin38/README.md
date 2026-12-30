# 雙家譜、親子分支與新局規則驗收

開發分支 `codex/kin38-rules` 依據 `codex/kin37-tree` 的 `36ae3982df34c2af8cda003c93b53bad6cd88e02`。原定範圍見 [plan.json](plan.json)，生父母與圖示追加檢查見 [parent-check.json](parent-check.json) 和 [branches.json](branches.json)。原始輸出在 `codex/kin38-rules-validation-archives` 同目錄下的 `archive/`。這一輪只驗證開局、跨月、讀檔及顯示，沒有進行長期經濟平衡驗收。

## 判讀

- 本局以在冊人物和家族簿中已出生的子女、已建立的婚配對象為限。保留已故親屬。兩人若有同一位未登場的父母，可保留手足關係，圖中不會補上未登場的父母。史實頁讀固定家錄，排除明列為文學來源的關係。兩頁都不推定婚姻。
- 戰局中新生子女從出生紀錄指向的婚配取得生父母。離婚、再婚、扶正不改血緣。從父親看按生母分支，從母親看按生父分支。收養、撫養及生母未載有各自標記。點分支姓名定位，點頭像換中心。
- 圖譜按視圖、戰局修訂號和所選家譜複用。新視圖或修訂後重新索引。只有本局確有尚無武將欄位的人物才查詢補充資料。過期回應捨棄，失敗可以重試。查閱不改變戰局，沒有新增結算階段。
- 新局與觀戰共用同一份相容規則。保留難度、全域戰役與壽命，另保留數字種子、顯示偏好和戰局內的委任命令。舊檔保留原規則與歷史記錄，不補造婚姻。此輪不變更婚育、繼承或存檔格式。

## 結果

| 檢查 | 實測 |
| --- | --- |
| 29 個劇本及 279 年 11 月補充劇本，各跑核心與全域 | 60 組全部開局、精簡存檔原樣重讀、觀戰三旬至第 4 旬並跨月，缺樣 0 |
| 逐開局掃描人物與關係 | 累計 28,974 個在冊人物，排除 42,100 個當局未登場條目，5,866 個焦點有親屬。各劇本重複計數 |
| 分支位置及連線 | 278 支共 512 個子女節點，分支區間重疊、缺線、已知另一方親屬指錯均為 0 |
| 208 年 10 月合成家庭 | 卞氏 3 名與崔氏 1 名新增子女，另有固定人物。保存後重讀一致。僅作操作示例 |
| 本機與靜態 WASM | Chromium 1410 × 900 油畫介面與 390 × 844 宮廷介面。兩頁切換、跳轉、雙語、人物情報與返回通過。同一版戰局各只讀取一次補充資料，操作前後存檔相同 |
| 回歸 | Python 159 項、11 組 Node、地圖檢查、官方瀏覽器開局與戰場用例 2 項均通過 |

桌面示例見歸檔的 `oil-tree.jpg`，手機定位見 `court-branch.jpg`。家族示例由腳本建立，沒有使用玩家存檔。開局清單、輸入雜湊及結果見 `inputs.jsonl`、`openings.json` 和 `rules.json`。建置於提交前完成，建置日誌的 commit 為基線，修改檔案雜湊見本目錄清單。

初次官方戰場測試從根路徑開站，資產子路徑斷言失敗，見 `initial-path.log`。改用官方子路徑設定後原斷言通過。圖示試作的行內樣式被本機內容安全政策攔下，見 `branch-ui.log`。改用 DOM 樣式屬性後重新驗證，保留原安全政策。最終結果以 `ui.log`、`wasm.log`、`start.log`、`wasm-start.log` 和 `playwright.log` 為準。

## 復算

本輪使用 Python 3.13.16、Node 24.18.0、專案的原生核心及 tools/browser-tests 的 Playwright Chromium 環境。於專案根目錄執行。開局採普通難度、史實壽命、種子 18402。瀏覽器另以高難度、無壽命驗證玩家選項。

```sh
export PYTHONPATH=source:tests:build/perf31/pydeps PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
mkdir -p build/kin38/static-shots
python3 tools/kin38/check.py
node tools/kin38/graph.cjs
python3 tools/kin38/family.py
python3 -m unittest -v test_remake_family_ages test_remake_family_ai test_remake_family_changes test_remake_officer_relations test_remake_officer_bonds test_remake_browser_runtime test_remake_http_server test_remake_web_build.WebBuildBoundaries test_remake_ci_shards test_remake_lineage
for spec in lineage capacity_ui library_status officer_choices officer_selection officer_controls i18n_batches i18n_runtime browser_client browser_boot browser_scope
do
  node "tests/test_remake_$spec.cjs" || exit 1
done
bash tools/map-545/check.sh
python3 -B game/build_web.py --output build/kin38/site
tools/browser-tests/node_modules/.bin/playwright test --config=tools/kin38/playwright.config.mjs --project=desktop-chromium -g 'new campaigns select the latest experiments|city-specific battlefield keeps both armies visible'
```

在兩個獨立終端分別啟動專用測試服務，勿連到玩家戰局。

```sh
python3 -I -S -B game/serve.py --port 18938
python3 -m http.server 18939 --bind 127.0.0.1 --directory build/kin38/site
```

```sh
node tools/kin38/ui.cjs
node tools/kin38/start.cjs
SHOTS=build/kin38/static-shots/ node tools/kin38/ui.cjs http://127.0.0.1:18939/
SHOTS=build/kin38/static-shots/ node tools/kin38/start.cjs http://127.0.0.1:18939/
shasum -a 256 -c docs/verification/kin38/SHA256SUMS
# 在驗收歸檔分支另核對原始證據
shasum -a 256 -c docs/verification/kin38/archive.sha256
```
