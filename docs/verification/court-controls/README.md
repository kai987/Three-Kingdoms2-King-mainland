# 選單金邊與分隔飾校稿

開發分支 `codex/chibi-zhou-yu` 的對照為 `05aac7041dd94d412fe271daa157ef7dd25dfa73`，查核時遠端 main 為 `5d157e46ffd27769c218a6608f5e563e40a1cbaa`。沿用三張 1672 × 941 還原稿及同一個赤壁入口，先看主選單，再選曹操、軍務及外交。測試只檢查介面與素材，沒有調整遊戲結算、資料或存檔。城市數據和可操作地圖照實顯示。

## 圖稿與實機差異

- 主選單的舊方飾使用外擴描邊，窄螢幕還會移到按鈕下方。還原稿的五條線各有一枚 14 × 14 px 實底方飾，內框縮入 5 px。依原稿將裝飾定位在按鈕左側起算約 52.8% 處。窄螢幕等比縮小。
- 外框、主選單、開始戰役、換旬改用各自的向量稿。換旬雲紋固定在兩端，避免側欄寬度拉長圖案。地圖主題共用一個頁籤底托，項目之間為直線。
- 城池命令使用大回紋。其他操作按鈕按快捷鍵稿延伸，普通為青漆，選中與確認為金箔。保留災害警示色、單位辨識、圖集和劇本插畫。鍵盤焦點、停用及系統強制色彩另處理。經典封面沿用原樣。
- 原始本機輸入雜湊見 sources.sha256。九張向量圖來自 04-vector 同名檔案。保留幾何，三張雲紋按鈕設定 preserveAspectRatio="none"。可伸縮的角框與頁籤將底色改為透明，交給 CSS 疊材質。一般快捷鍵及城池按鈕按稿調低角紋透明度。重測不需外部原稿。

## 驗收

新增 controls.spec.mjs 對照 1672 × 941 繁中桌面、390 × 844 日文觸控模擬。要求五枚方飾為正方形且實底，描邊內縮，中心距上緣不超過 1 px，桌面寬 14 px。選取的控制組不得缺圖或橫向溢出超過 1 px。另驗證三張雲紋按鈕、大小回紋、曹字旗與選中頁籤，不以畫面整體相似度代替。既有 court-alignment 另查七種視窗及換旬欄。

舊版 READ_BASE=1 只記錄原貌。第一輪僅檢查有無裝飾，人工校稿發現通用樣式蓋過專用角框，故追加具體圖檔斷言。地圖頁籤由六顆獨立按鈕改數共用底托，前後數量不作配對比較。第二次靜態試驗中，桌面、觸控皆發現疆域頁籤仍使用金色背景。修正選擇器後按下列步驟重測。results.txt 內建置 commit 為建置時 HEAD，候選程式碼以本次提交和 SHA256SUMS 為準。

```sh
export PYTHONPATH=source:tests
python3 -B game/build_web.py --output build/web
cli=tools/browser-tests/node_modules/@playwright/test/cli.js
for suite in court-controls court-alignment ui-2.0 court-menu-v2 court-menu; do
  node "$cli" test --config docs/verification/$suite/playwright.config.mjs --workers=1
done
node "$cli" test --config tools/browser-tests/playwright.config.mjs --workers=1 --project=desktop-chromium --reporter=list -g "Map 2.0 switches live topics"
node tests/test_remake_loading_cover.cjs
node tests/test_remake_preview_factions.cjs
node tests/test_remake_capacity_ui.cjs
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries.test_local_script_and_stylesheet_versions_hash_the_published_contents
```

既有字標缺圖案例僅跑桌面。未測實體手機、Safari、線上帳戶或每一個彈窗組合。
