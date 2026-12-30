# 人物名印與控制項

以開發分支 `84f3756e2965d7460f9a90205a78b7b3022a7272`、UI 3.6 設計稿及六枚核准的名印為基準。只改顯示層。初級、中級、上級仍對應原有的 easy、normal、hard。字型與按鈕由本地及靜態版共用。

## 字形與授權

Court Kai 1.2 取用數位發展部 CNS11643 [全字庫正楷體](https://data.gov.tw/dataset/5961) TW-Kai 11510.1，(c)2026 Ministry of Digital Affairs，依[政府資料開放授權條款第 1 版](https://data.gov.tw/license)使用。調整比例、粗細與筆端。六將的 13 字沿用已確認的逐字筆畫。其餘字共用光學加粗和收筆處理。原字庫缺的「𫖮𫘧𫷷𬘭」依遊戲既有對照表映射為「顗騄廞綝」。Court Inscription 1.2 保留原稿題字，以上述正楷補字，修正舊版把「月、上」錯置為「十、月」的問題。非人物的史傳、主君等印記仍用 Court Miu。

人名取自劇本、補充劇本、域外城池、當地文吏和隨機姓名的字池，並經過實際的繁中與日文轉換。新增人名或翻譯時重跑覆蓋檢查。沒有新增遊戲執行時的全表查詢。只對有圖的詳情、君主與單挑肖像加印，縮圖、占位符不蓋印，國號與人名分開顯示。

## 重製

在專案根目錄準備 Python 3.13、fontTools 4.57、Shapely 2.1、Node 24 和專案的瀏覽器測試依賴。設計交付包解壓到 build/ui44/delivery，含字型、原稿、圖層、材質取樣腳本、校驗目錄與舊版基底。遊戲直接使用已編入的 WOFF，不需要安裝 TTF。

```sh
d=build/ui44/delivery
node tools/court-seal/coverage.cjs > build/ui44/chars.txt
python3 tools/court-seal/kai.py "$d/TW-Kai.ttf" build/ui44/chars.txt "$d" "$d/校验/base/Court-Inscription-Regular.ttf"
python3 docs/verification/court-kai/check.py "$d"
node tests/test_remake_portraits.cjs
node tests/test_remake_civil_portraits.cjs
python3 -B game/build_web.py
cli=tools/browser-tests/node_modules/@playwright/test/cli.js
for test in court-kai court-mirror court-alignment
do
  node "$cli" test --config "docs/verification/$test/playwright.config.mjs" --workers=2
done
node "$cli" test --config tools/browser-tests/playwright.config.mjs --project=desktop-chromium --reporter=list --workers=1 -g 'succession updates live faction names'
shasum -a 256 -c docs/verification/court-kai/SHA256SUMS
```

驗收要求為姓名用字覆蓋 100%、兩種字型的 WOFF 與 TTF 輪廓和字寬一致、版面不裁字、切換語言及繼承後印章跟隨人物、存檔不受影響，135 張設計畫板回讀無文字遺失、斷開實例或缺圖。第一次日文觸控測試發現明朝體規則覆蓋名印，已排除名印及子元素。舊造字表的日曆字筆畫並未完全閉合，改以核對過的字形雜湊作為回歸依據。完整測試紀錄及未通過的初稿見設計交付包。未執行全量 CI。
