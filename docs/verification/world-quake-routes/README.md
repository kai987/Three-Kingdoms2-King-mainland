# 全域地震封路回歸

以 `21a132152af3bd690db017598b5ece39779f8f85` 的 190-01 劇本為對照。
固定全域觀戰、種子 2278、災害規則 18，僅變更路段索引和繪圖資料的來源。
對照在第 1 旬推進時於 `road_disasters._lines` 找不到
`dunhuang:xiyu:land`，未產生第 2 旬樣本。無法對照的後續結果不作效能比較。
復現不需要任何個人存檔。

## 驗收條件與結果

- 第 2 旬開旬結算掃描一次震前有效路網。重複結算、查看、匯出均不得增加掃描。
  實測一次，封閉 `lelang:gaya:land`，緊湊存檔重讀後仍封閉。
  第 3 旬恢復通行，標記消失，再次重讀成功。
- 基礎地圖的 653 個路線及分段鍵、535 個實體路段的編號、方向對應、曲線、權重須逐項相同。
  實測無差異。全域有 695 個路線及分段鍵、588 個實體路段，逐條核對 31 條陸路與 11 條海路
  的雙向查詢和繪圖座標。模擬封港只標出伽倻至對馬的海段。
- 本機 Chromium 載入靜態版，以上述種子第 1 旬存檔推進。第 2 旬
  `[data-road-condition^="quake-"] path.condition-bed` 的 SVG 路徑與
  `[data-regional-road="lelang-gaya"] .road-line` 相等，第 3 旬封路標記數為零。
- 只快取隨編譯資料固定的兩組路網。變更據點、座標、航線或路段資料後須重載程式。
  日期、開城、受災、搶修、通航與存讀切換後的可用路段仍取自當前狀態。
  玩家和觀戰沿用同一結算入口與存檔核驗，不更改災害機率、時鐘或存檔版本。

## 復算

在專案根目錄依 testing.md 準備原生行軍核心。Python 3.13.16 與 Node 24.18.0 本機實測，
兩種後端各通過 100 項，兩個地圖腳本均通過。單獨執行新增案例可只用 Python 後端。

```sh
shasum -a 256 -c docs/verification/world-quake-routes/SHA256SUMS
export PYTHONPATH=source:tests
MARCH_CORE_BACKEND=python python3 -B -m unittest test_remake_world_campaign.WorldRoadDisasters
for engine in python rust
do
  MARCH_CORE_BACKEND="$engine" python3 -B -m unittest \
    test_remake_world_campaign test_remake_road_disasters test_remake_aftershocks \
    test_remake_seismic_damage test_remake_seismic_recovery test_remake_quake_losses \
    test_remake_march_preview test_remake_map_military
done
node tests/test_remake_world_chart.cjs
node tests/test_remake_map_disasters.cjs
```
