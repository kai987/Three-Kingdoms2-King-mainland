# 赤壁全域戰役南緯震源

基線 `c83711f2795570d5baac9efeb46209aa6c80275f`。規則 19 新增南半球震源後，事件驗證仍要求一般整數非負。第 62 旬開旬產生巽他海溝事件時，南緯 7.65° 的 `origin.lat` 為 -765，交易在 `events.validate` 失敗，讀檔本身可成功。舊規則 18 的同日曆只有汾渭地震。先前的[道路修正](../world-quake-routes/README.md)處理的是全域路段索引。

## 範圍與門檻

- 只允許地震事件的震中緯度為 -9000 至 9000 的整數，單位為百分之一度。保留 `road_disasters.validate_event` 依種子及日期重建震源的完整比對。震級、位置、損失、隨機數、結算順序與存檔格式不變。
- 玩家及觀戰共用 `road_disasters.settle`。前一旬完成後由新旬結算每個震源一次。以 `settled_turn` 防止重複扣款及發送事件。檢查視圖及重讀均不得增減存檔內容。另測篡改緯度、負深度、布林值、浮點數與重送指令的拒絕及原子性。
- 自動測試覆蓋八組擴展震源，各用一個確定會發生地震的開局，新增震源須同步補種子。巽他主震與餘震用 378，爪哇用 2651。雙震回歸只執行 210 年 6 月 11 日的災害階段，獨立腳本從頭觀戰，不改時鐘。
- 全程重播使用 208 年 10 月全域觀戰、種子 2026、災害規則 19。第 62 旬汾渭及巽他海溝各有一筆，緯度為 3931、-765。第 61 至 66 旬逐旬匯出、重讀和比較。原始記錄見 `turns.jsonl`。這是新開局，與個人戰局分開驗證。
- 另在本機以原存檔副本測試。基線網頁匯入成功，按觀戰單步後出現日文錯誤，仍是第 61 旬。修正後瀏覽器推進至第 66 旬，第 62 及 65 旬均可重新匯入，完整緊湊存檔與同輸入 Python 結果相同。Python 逐旬讀寫至第 73 旬。個人檔案及其衍生資料不入庫，不作公開重播輸入。

本機 Python 後端通過 113 項，Rust 後端複驗其中 25 項。兩組 Node 檢查通過。

## 複驗

在具有專案測試依賴的根目錄執行下列命令。

```sh
export PYTHONPATH=source:tests MARCH_CORE_BACKEND=python
dest=docs/verification/quake-latitude
python3 -B "$dest/replay.py" | diff -u "$dest/turns.jsonl" -
python3 -B -m unittest test_remake_coastal_passage test_remake_world_campaign test_remake_events test_remake_road_disasters test_remake_aftershocks test_remake_seismic_recovery test_remake_seismic_damage test_remake_quake_losses
MARCH_CORE_BACKEND=rust python3 -B -m unittest test_remake_coastal_passage test_remake_events
node tests/test_remake_map_disasters.cjs
node tests/test_remake_events.cjs
shasum -a 256 -c "$dest/SHA256SUMS"
```
