# 赤壁開場畫　周瑜督戰

對照分支 `codex/chibi-zhou-yu` 的 `912f7d39464e3213e99491632cc22553ecc3ac4f`。重新繪製開場第三幅 `red-fleet`。周瑜立於旗艦甲板，束髮披甲，右手持令、左手按劍，身後為「周」字將旗。先前試作的卷飾武冠及琴案構圖未採用。208 年 10 月劇本的火船圖和長坂附圖不變。

[《三國志》卷五十四〈周瑜傳〉](https://zh.wikisource.org/wiki/三國志/卷54)記「瑜長壯有姿貌」，故以略低視角描繪他挺拔的身形與從容的神態。[卷四十七〈吳主傳〉](https://zh.wikisource.org/wiki/三國志/卷47)記赤壁之戰「瑜、普為左右督」。題注沿用「周瑜督戰」。髮式、衣甲、令杖、將旗及站位皆為美術設計。

橫向輪播從開場起就採用歷史圖的左欄位置，讓出令杖前端，也避免切入歷史圖時移動開始按鈕。直式畫面只調整第三幅的取景。淡入時序、繁中及日文題注、遊戲規則、存檔與 AI 均未變更。

## 驗收與重現

基線三份檔案的 SHA-256 見 [previous.sha256](previous.sha256)。本機新原稿見 [source.sha256](source.sha256)，保留於工作區，不隨遊戲發佈。以 cwebp 1.6.0 執行 `sh docs/verification/chibi/render.sh 原稿.png`，精修及備援各為 1672 × 941，放大版為 3840 × 2160。簽出本版即可使用已轉好的 WebP 進行下列測試。

在專案根目錄執行下列命令。Chromium 模擬桌面 1280 × 800、觸控 390 × 844 與寬螢幕 1920 × 820，各測正常載入及攔截主圖後的備援。六次都須實際輪播到周瑜，尺寸、題注正確，雙眼、髮髻、旗字兩角、披扣、雙手、杖端、火船與戰鼓共十一個取樣點在畫面內且不被標題或按鈕遮擋。下一幅須恢復原題注，按開始可離開封面。

```sh
d=docs/verification/chibi
PYTHONPATH=source:tests python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries
node tests/test_remake_loading_cover.cjs
python3 -B game/build_web.py --output build/web
diff -rq game/assets/loading build/web/assets/loading
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config "$d/playwright.config.mjs" --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'pixel loading cover animates'
shasum -a 256 -c "$d/SHA256SUMS"
```

最終結果見 [results.txt](results.txt)。取樣測試檢查顯示與裁切，人物辨識度仍須看畫面判斷。
