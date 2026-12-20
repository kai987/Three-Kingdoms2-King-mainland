# Map 2.13 驗收

[設計依據與遊玩說明](../../map-213.md) · [事前條件](plan.md) · [複驗腳本](verify.sh) · [檔案雜湊](SHA256SUMS)

## 實機畫面

208 年赤壁劇本，金旋開局，繁中切日文再切回，關閉勢力著色。測試調整 SVG 視窗取景，沒有改動地形及城池歸屬。

[江蘇](jiangsu.jpg) · [淮泗](huai.jpg) · [黃河源區](yellow.jpg) · [河套](great-bend.jpg) · [渭汾](wei.jpg) · [巴蜀](sichuan.jpg) · [荊襄](jing.jpg) · [西江上游](south.jpg) · [珠江口](pearl.jpg)

## 核對方式與結果

- [河系](basins.json) 逐段檢查 59 個登錄通航河段和 5 個延伸段。每段末端可沿有向連接抵達黃河口、長江口、淮河口或珠江口。延伸段只用於水系繪製和既有航路接駁。123 筆水道記錄另循下游名稱檢查，含上游段、古渠、湖泊出流和長江口，不能把兩個數字相加當成不同河流的條數。格網包括 13 個湖澤圖層。檢查接觸與流向，未進行水文高程反演。
- 對照 2.12，江蘇窗口內九條東西向剖面最東側陸格向西移 18 至 58 個地圖單位。海格淨增 934。所有水陸邊界變更限於此窗口，其他地區僅調整內河。這裡的數字是遊戲投影，不能換算為古岸實測里程。
- [底圖](audit.json) 逐格核對 5408 × 4096 WebP 內四個中心像素的平均藍紅色差與地形分類。237,194 陸格、20,968 內水格與 87,950 海格，合計 346,112 格無錯置。[分區](areas.json) 逐劇本查 4,053 個啟用城址，均在陸地，面積大於零，同組座標重查共用面積表。
- [路網](geo.json) 564 條全部配對。[航道](lanes.json) 在已配準的投影上，每個世界單位至少取四個樣本。109 條含內河段的路線、328 段海路都未穿乾地。共用海路 61 筆。江蘇窗口 3,345 個陸路取樣，只有吳郡登船端點落於海格，距碼頭不超過 1.1 單位。未配準曲線是計時目錄內保留的坐標，不代表前版實機畫面。
- [方向](directions.json) 234 年魏軍開局，以 Python 和 Rust 逐一核對原有 12 條淮泗航道的雙向路徑，24 個方向皆可取得一致報價，撤回測試盟約後狀態未變。廣陵西移後，下邳至廣陵不再借道丹陽。188 年金城至朔方則須取得隴西和南安的通行權。測試覆蓋先訂一方盟約仍不可通行，再訂另一方後同旬通行。
- [舊檔](legacy.json) 對照 29 份劇本在 1088499a、cf82a2fa 與 ad2e67f4 的完整 SHA-256，另驗 7c1924cd 的 234 年劇本。保留 530 段斷路識別碼及其原始曲線。對 100 個過橋數改變的路線或子段各測 12 月雙向。2,388 組合法舊報價均能復原，另 12 組是全年度禁止蜀郡往陰平逆行，兩版均禁止。再驗 3,132 組 2.11 版合法報價。以 2.12 劇本下令後實際匯入、重存並重讀，安定往金城的在途命令保留 29 日，新出發 33 日。遼東往東萊海運前後都是 59 日。

## 失敗與修正

[初測輸出](attempts.log) 留下河口乾格、舊測點、過橋及借道差異。另以河系相交檢查分開大通河與疏勒河、丹水與洛水、清江與澧水等錯接。移除廣陵接道的折返，吳郡兩個海路入口合用一個港點。雲中到雁門分別跨大黑河和汾水。漢中到葭萌多跨漢水上游，往梓潼的行程增至 26 日。依新增橋位調整斷路等待、行糧和繞行測試，未改動每處過橋的費用。

初版舊檔腳本漏掉了 2.12 航線建立的排序規則，並對禁止的方向索取報價。複驗依照當時順序重建識別碼，逐月另列不可通行方向。靜態建置起初缺少 Pyodide，補齊相同鎖檔版本並由建置程式驗證雜湊。初次靜態瀏覽器通過四項，兩項仍引用舊涪江取樣點與舊補給行程。維持水色門檻，改測新河道及新橋費，兩項均復驗通過。

## 重現

需有完整 Git 歷史及[原生與瀏覽器依賴](../map-211/README.md)。從本提交根目錄執行 `sh docs/verification/map-213/verify.sh`。要重新生成美術和目錄，先依順序執行下列命令，再以腳本檢查。靜態建置記錄中的版本號取建置當時的父提交，成品身分另以雜湊核對。

```sh
export PYTHONPATH=source:game:tests NODE_PATH="$PWD/tools/browser-tests/node_modules"
python3 -B game/build_map_relief.py
python3 -B game/build_atlas_water.py
node game/build_route_geometry.cjs
python3 -B game/build_terrain_art.py
node game/render_regional_map.cjs
node game/render_seasons.cjs
python3 -B game/build_road_atlas.py
node game/build_map_bridges.cjs --passages
python3 -B game/build_campaigns.py
node game/build_map_bridges.cjs
python3 -B game/build_map_presentation.py
python3 -B docs/verification/map-213/delta.py > source/remake/map_212_legacy.py
python3 -B game/build_web.py
```

[建置](build.log) · [定向回歸](tests.log) · [瀏覽器](web.log)。兩批 Python 測試分別通過 140 項及 17 項。另有 11 組 Node 測試、26,933 組 Rust/WASM 與 Python 對照向量、本機 1 項和靜態網頁 6 項桌面瀏覽器測試通過。未跑全量 CI、長期平衡測試或實體手機。使用合成的舊版存檔，未讀取玩家私人存檔。
