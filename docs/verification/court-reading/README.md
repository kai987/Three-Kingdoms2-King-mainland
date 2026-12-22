# 正楷閱讀字型

對照開發分支 codex/chibi-zhou-yu 的 158075f28b33eb740b11851861c8674387c8d813。共用正文角色 Court Reading 換為全字庫正楷體 TW-Kai 11510.1 子集，沿用原始筆畫及字寬，瀏覽器顯示比例 104%。使用於繁中戰報、規則及共用的說明段落。沿用原有御題體數字、日期及日文設定。

字型來源為[全字庫正楷體](https://data.gov.tw/dataset/5961)，(c)2026 Ministry of Digital Affairs。依[政府資料開放授權條款第 1 版](https://data.gov.tw/en/license)重製及改名，授權資訊嵌於字型內。重製前請核對原始檔雜湊。工具環境與 [D 版](../court-d/README.md)相同，重製已不需霞鶩文楷。

驗收要求取樣字元 U+3000 以上零缺字，保留來源輪廓與字寬，沿用四個異體字對照。小於 U+3000 的字元不納入正楷子集。桌面及手機版檢查戰報展開、日期、語系、規則清單每一列實際使用字型，並沿用上一版劇本卡片與按鈕門檻。兩組測試均須通過。未修改回合流程、遊戲資料或舊版裝飾。

```sh
mkdir -p build/reading
shasum -a 256 -c docs/verification/court-reading/inputs.sha256
node tools/court-seal/menu-chars.cjs > build/reading/chars.txt
python3 -B tools/court-seal/menu.py build/reading/chars.txt build/ui44/delivery/TW-Kai.ttf build/ui31/fonts/YujiSyuku-Regular.ttf
python3 -B docs/verification/court-reading/check.py build/ui44/delivery/TW-Kai.ttf
python3 -B game/build_web.py
for spec in court-plates court-d; do
 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/$spec/playwright.config.mjs --workers=2 || exit 1
done
shasum -a 256 -c docs/verification/court-reading/SHA256SUMS
```
