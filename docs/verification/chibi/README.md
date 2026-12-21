# 赤壁開場畫　周瑜督戰

以 `5d157e46ffd27769c218a6608f5e563e40a1cbaa` 為對照。只更換開場第三幅 `red-fleet` 的人物，保留江面、船隊、火光和左側標題空間。208 年 10 月劇本原有的火船圖和長坂附圖不變。

[《三國志》卷五十四〈周瑜傳〉](https://zh.wikisource.org/wiki/三國志/卷54)記孫權遣周瑜、程普等與劉備合力迎戰曹操，黃蓋提出火攻並率先發火。畫面以周瑜為督戰主將，衣甲、姿態、時間與觀戰位置是美術構想。

開場圖沿用原有淡入時序。繁中與日文題注跟隨圖片動畫，使用者切換經典封面、減少動態效果或進入史實輪播時不沿用周瑜題注。直式畫面只調整第三幅的取景。

## 驗收與重現

分支為 `codex/chibi-zhou-yu`。基線三份檔案的 SHA-256 見 [previous.sha256](previous.sha256)。以其精修版為參考生成新畫，本機 PNG 見 [source.sha256](source.sha256)。以 cwebp 1.6.0 執行 `sh docs/verification/chibi/render.sh 原稿.png`，預覽及備援各為 1672 × 941，放大版為 3840 × 2160。

在專案根目錄執行下列命令。桌面 1280 × 800 及觸控 390 × 844 各測正常載入及攔截主圖後的備援。四次都須實際輪播到周瑜，尺寸、題注正確，眼睛、髮髻與火船取樣點在畫面內且不被標題或按鈕遮擋。下一幅須恢復原題注，按開始可離開封面。遊戲規則、存檔與 AI 未改動。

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

初測手動跳動動畫時間，截圖仍停在第一幅，改用原速輪播。實際展示時發現題注仍是黃巾之亂，且手機裁掉部分髮髻，已修正。首次自動檢查誤把相對座標直接當作像素，四組皆在畫面取樣斷言停止。改為先乘原圖寬高，再換算到顯示區域，未變動受測網站。最終結果見 [results.txt](results.txt)。
