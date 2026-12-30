# 史實封面年表與軍旗

對照版本為 `b22c384970fa4ea57e9de40309310826ce5f5914`。保留 24 幅劇本畫的位置並修正定軍山的弓手，將三幅通用風景重繪為歷史場景，另加三幅黃巾題材。24 幅劇本畫與 16 幅附圖共用年表。劇本列表、戰局、存檔及經典像素模式的素材不變。

## 畫面依據

- [《後漢書·皇甫嵩朱儁列傳》](https://zh.wikisource.org/wiki/後漢書/卷71)記張角傳道多年、長社乘風縱火、廣宗破張梁。[《孝靈帝紀》](https://zh.wikisource.org/wiki/後漢書/卷8)繫長社於五月、廣宗於十月。先放[張角傳道](../../../game/assets/loading/history/zhang-jiao.webp)，再放[舊有起義圖](../../../game/assets/loading/history/184-02.webp)、[長社](../../../game/assets/loading/history/changshe.webp)、[廣宗](../../../game/assets/loading/history/guangzong.webp)。起事前沒有指定傳道始年。
- [《三國志·武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)記建安元年迎帝、遷許，三年秋冬進兵下邳，十二年八月白狼山交兵，十三年七月南征。對應[奉迎漢獻帝](../../../game/assets/loading/refined/spring-town.webp)、[白狼山](../../../game/assets/loading/refined/winter-beacon.webp)、[南征荊州](../../../game/assets/loading/refined/river-dusk.webp)。檔名沿用舊路徑。長社「黃天」取意自起義口號，廣宗「漢」與荊州「曹」表示軍隊歸屬。三面主旗均屬美術推想，遠景小旗留白。
- 漢中劇本的老將出擊按[《黃忠傳》](https://zh.wikisource.org/wiki/三國志/卷36)取建安二十四年定軍山之戰。[《鄧艾傳》](https://zh.wikisource.org/wiki/三國志/卷28)記景元四年冬十月自陰平進軍。[《晉書·武帝紀》](https://zh.wikisource.org/wiki/晉書/卷003)記咸寧五年十一月大舉伐吳，故末幅題為晉軍伐吳。
- 年表採史籍紀年。排序用月份及字母僅用來安排先後，例如三顧接隆中對、周瑜督戰接黃蓋火攻。未特指定年的概述圖沿用劇本題名和開局時間。主圖與附圖可在劇本選單開啟，放大視窗沿用各自的圖題，保持劇本選項原名。

## 圖檔

`previous.sha256` 記錄基準版本的三組九檔與定軍山原版兩檔。六張原始場景、三張加字稿及定軍山兩次修正版留在本機 generated_images，未納入 Git。四張加字前的雜湊見 `before-flags.sha256`，最終七張 PNG 見 `source.sha256`。在持有這些檔案的環境可從倉庫根目錄執行 `sh docs/verification/cover-chronology/render.sh`。預覽為 1672 × 941，3840 × 2160 檔由同一圖源放大編碼。已提交的 WebP 可直接用於建置與測試。

## 重現

沿用倉庫瀏覽器測試環境，從根目錄執行以下命令。

```sh
export PYTHONPATH=source:tests
d=docs/verification/cover-chronology
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries
node tests/test_remake_loading_cover.cjs
python3 -B game/build_web.py --output build/web
diff -rq game/assets/loading build/web/assets/loading
runner=tools/browser-tests/node_modules/@playwright/test/cli.js
node "$runner" test --config "$d/playwright.config.mjs" --workers=1
node "$d/summarize.mjs"
node "$runner" test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'pixel loading cover animates|Liu Bei can make three visits'
```

驗收要求為每組 40 張按預定次序各出現一次，第 41 張回到第一張。測試只手動推進輪播計時器並結束淡入動畫，仍由瀏覽器載入靜態站和解碼圖片。每組使用相同視窗和語言，逐張比較標題區、遊戲名、副標、題注、開始和音樂按鈕的矩形，允許位移 0 CSS 像素，題注溢出容差 1 像素。六幅新畫、定軍山及周瑜圖檢查指定構圖點，包含五面新旗的字形兩端與弓手雙手、箭頭和弓梢。這些座標檢查不判讀字形，文字另行目視核對。原始矩形與圖題在 build/cover-chronology/results 下的 frames.json。另以原速檢查開場淡入與進入劇本，逐一開啟 16 幅附圖。

[量測記錄](frames.txt)按相同視窗與語言合併完全相同的矩形，保留 40 組雙語圖題。輸入為桌面 1280 × 800、直向手機 390 × 844、寬螢幕 1920 × 820，均使用 Chromium。重跑時字型和裝置可能影響絕對值，判準是同組切換圖片前後的差。這輪動到的範圍限於標題與劇本畫廊，沒有跑全量戰役或實機 Safari 測試。

## 定軍山修正

[漢中劇本主圖](../../../game/assets/loading/history/217-07.webp)的黃忠左手露出拇指與掌側，右手在面頰旁扣弦，保留山谷與松樹。前景青旗標記黃忠的姓氏，對面山上的紅旗標記曹軍。兩面旗是辨識敵我的美術設計。持弓是畫面設計，史書未指明此役使用的兵器。原檔名保留劇本代號 217-07，進入該劇本選單放大後核對雙語題注與 219 年定軍山輪播完全一致，並確認圖片為 3840 × 2160。桌機及觸控的原速開場與 16 幅附圖測試在更換定軍山主圖前完成。換圖後重新執行資源、輪播、建置和六組瀏覽器年表驗證。
