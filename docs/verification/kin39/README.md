# 家譜頭像與公主封號

開發分支 `codex/kin39-portraits`，歸檔分支 `codex/kin39-portraits-validation-archives`。基線、輸入雜湊與門檻見 [plan.json](plan.json)。以同一合成家庭分別從曹操及曹昌嘉的本局家譜、曹操與金鄉公主的史實家譜及切換日文後的家譜量測。只改家譜的排版和文字頭像。圖檔、戰局資料、資金用語及其他介面保留原樣。

人物頭像沿用名冊的靠起點對齊設定，導致家譜卡片中的子女肖像偏左。現於家譜內單獨置中。原有文字頭像只取一字，單字「金」被第二次在地化為「資金」。現在先轉換完整姓名，無肖像的兩字封號公主取封號，其他人照舊取首字，再以原文呈現。下方保留全名。

| 觀測 | 基線 | 本機修正後 | 靜態 WASM 修正後 |
| --- | ---: | ---: | ---: |
| 累計卡片樣本 | 216 | 216 | 216 |
| 水平中心偏差最大值，CSS 像素 | 13.676 以下 | 0.001 以下 | 0.001 以下 |
| 偏差超過 0.5 像素 | 16 | 0 | 0 |
| 文字頭像溢出 | 2 | 0 | 0 |
| 金鄉公主的文字頭像 | 資金 | 金鄉 | 金鄉 |

兩種視窗各五個畫面，按卡片出現次數計。完成組沒有缺樣。首輪行動版直接呼叫人物頁時未等到家譜入口，見 `initial.log`。改經城池名冊操作，重新取得完整基線與候選資料。測試在專用服務使用合成存檔。基線只由 Playwright 攔截兩個修改檔並讀取基線提交的原文。各組的 `metrics.json` 記錄中心距、顯示字樣與溢出判定，截圖及日誌見歸檔分支的 `archive/`。

使用上一版的[測試環境](../kin38/README.md)與 Chromium。在專案根目錄建立測試檔及靜態站，於獨立終端啟動兩個測試服務。

```sh
export PYTHONPATH=source:tests:build/perf31/pydeps PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
mkdir -p build/kin39/screens
python3 tools/kin38/family.py
shasum -a 256 build/kin38/family.json
python3 -B game/build_web.py --output build/kin39/site
# 分開執行
python3 -I -S -B game/serve.py --port 18938
python3 -m http.server 18939 --bind 127.0.0.1 --directory build/kin39/site
```

```sh
node tools/kin39/portraits.cjs before
node tools/kin39/portraits.cjs after
node tools/kin39/portraits.cjs wasm
SHOTS=build/kin39/screens/ node tools/kin38/ui.cjs
node tests/test_remake_lineage.cjs
node tests/test_remake_i18n_runtime.cjs
node tests/test_remake_i18n_batches.cjs
shasum -a 256 -c docs/verification/kin39/SHA256SUMS
# 在歸檔分支核對
shasum -a 256 -c docs/verification/kin39/archive.sha256
```
