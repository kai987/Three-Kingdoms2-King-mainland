# 金色按鈕的焦點

對照 a0460da2e97eca2db5f47f1f6ce3ce6ed1de7d7d，僅改 court.css 的金色按鈕。要求主選單和開始戰役按鈕保留選中底圖，普通顏色模式焦點外框寬度為 0，鍵盤仍能進入劇本。相同規則適用於下一旬。高對比模式維持原來的系統樣式。

在專案根目錄執行 python3 -B game/build_web.py，再於另一終端執行 TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web。Node 24 與專案 Chromium 執行以下對照。

```sh
mkdir -p build/plate-focus
node docs/verification/plate-focus/check.cjs --before
node docs/verification/plate-focus/check.cjs
node tests/test_remake_loading_cover.cjs
```

測量欄位為語言、按鈕、鍵盤焦點、外框寬度、外框顏色、濾鏡、底圖、外框樣式。首輪只設 none 時 Chromium 回報預設寬度 3px，現已明確指定 0。另跑舊版 court-controls 的兩項測試，均在 controls.spec.mjs 第 40 行停止。該測試預期分隔線為正方形，現行 finial.webp 為橫向素材。對照與候選的實測寬高見 divider 列，未改分隔線或舊版測試。
