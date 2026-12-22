# 劇本選圖與封面複核

以 scope.md 記錄的開發分支為對照。使用 Node 24.22.3、Python 3.13.16、Chromium、FFmpeg 9.1 與 cwebp 1.6。只修改展示與開局選擇，戰役結算與存檔格式不變。

赤壁標準圖使用設計底圖，高解析版以原畫生成細節後輸出 3840 × 2160。白馬保留早期主畫、關羽臉部及士兵姿態，左側局部重新繪製傾倒的麾蓋與騎者，右側限於近景面部。原始設計及生成圖在本機素材目錄，檔案指紋見 plates.sha256，輸出可由 sh docs/verification/court-38/render.sh 重製。input.sha256 另列比對圖、局部參考及字型輸入。

依前版 court-kai 說明準備字型依賴與素材。從 30 張劇本卡和 40 個封面題注補入 121 個繁中漢字。重新產出字型及執行檢查的命令如下。

```sh
mkdir -p build/court38/fonts build/baima-revision
PYTHONPATH=build/ui33/deps python3 tools/court-seal/kai.py build/ui31/fonts/TW-Kai.ttf build/ui44/chars.txt build/court38/fonts build/ui36/delivery/Court-Inscription-Regular.ttf
PYTHONPATH=build/ui33/deps python3 docs/verification/court-kai/check.py build/court38/fonts
sh docs/verification/court-38/check.sh
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/cover-chronology/playwright.config.mjs --workers=3
# 另開終端執行 TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web
node docs/verification/court-38/preview.cjs
node docs/verification/baima-rider/preview.cjs
```

對照版與候選版各以桌面、直向觸控和寬螢幕跑繁中及日文。舊版 6 組均遇到題注框隨文字變寬或圖像地標受遮擋。首輪手機赤壁旗幟遭裁切，修正取景後沿用原時序和主選單位置。兩版逐幀量測在 frames.json，對照版未記圖像像素。對照版使用其原始測試及素材，將 Playwright 輸出的各組目錄放入 build/court38/control/results 後執行 node docs/verification/court-38/compare.cjs。輪播每組 40 幅與回到首幅均按次序和題注配對。地圖另以 1672 × 941 的滑鼠與觸控操作驗證，包含搜尋、拖曳、郡縣與全域切換，進入戰役後確認預覽選取已移除。

以 shasum -a 256 -c docs/verification/court-38/SHA256SUMS 校驗提交內的程式、驗收輸出及成品。此開發分支推送不觸發 main 的 CI 或部署。
