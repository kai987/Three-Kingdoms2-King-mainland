# 夷陵　陸遜火燒連營

對照為 `codex/chibi-zhou-yu` 的 `6b2505b76447ebad1657dc91b605cab9fde908e5`。保留 [221 年 7 月「夷陵前夕」](../../../game/assets/loading/history/221-07.webp)的兩檔封面，另加[陸遜火攻圖](../../../game/assets/loading/history/yiling.webp)。兩幅畫都可從這個劇本放大。開場四幅之後，史實輪播有 24 幅劇本封面、9 幅附圖。這次沒有改動戰局、事件條件或存檔。

## 畫面與年代

[《三國志·先主傳》](https://zh.wikisource.org/wiki/三國志/卷32)將猇亭之敗記於章武二年夏六月。附圖使用排序鍵 `222-06`，沿用史書月份，不換算公曆日。輪播在「夷陵前夕」與 225 年 7 月劇本之間顯示火攻圖。

[《三國志·陸遜傳》](https://zh.wikisource.org/wiki/三國志/卷58)記吳兵持茅草火攻，陸遜隨後指揮各軍進擊，攻破四十餘營。畫中用持茅的吳兵與沿山起火的營寨呈現這一戰。營寨數量與地形為示意，令旗、服裝、光線和主將站位皆為美術設計。

## 驗收與重現

[原封面校驗碼](previous.sha256)須與基線相同。[新原稿](source.sha256)保留於本機。以 cwebp 1.6.0 執行 `sh docs/verification/yiling/render.sh 原稿.png` 產生 1672 × 941 預覽與放大至 3840 × 2160 的 WebP。已簽入兩檔成品，測試可直接使用。

- 靜態檢查須核對本機伺服器與網頁建置清單、尺寸、內容不重複。Node 測試須核對雙語題注、排序、缺圖時繼續輪播及不重排劇本。
- Chromium 在桌面 1280 × 800、直式觸控 390 × 844 與超寬 1920 × 820 各讀取 33 幅圖。測試手動推進輪播計時器並結束淡入動畫，實際載入與解碼。每幅須只出現一次，陸遜的臉、髮髻、將旗、令旗、手、營門、帳篷、茅束和遠火九處取樣點都須可見。
- 選取 221 年 7 月，原封面須保留。附圖能開啟 3840 × 2160 大圖，關閉後仍選中同一劇本。另跑現有桌面與觸控劇本選單回歸。

在專案根目錄執行下列命令。[本輪結果](results.txt)與[檔案校驗碼](SHA256SUMS)一同保存。

```sh
d=docs/verification/yiling
PYTHONPATH=source:tests python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries
node tests/test_remake_loading_cover.cjs
python3 -B game/build_web.py --output build/web
diff -rq game/assets/loading build/web/assets/loading
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Liu Bei can make three visits'
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config "$d/playwright.config.mjs" --workers=1
shasum -a 256 -c "$d/previous.sha256"
shasum -a 256 -c "$d/SHA256SUMS"
```
