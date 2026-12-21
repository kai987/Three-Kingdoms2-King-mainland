# 史實封面與輪播次序

對照版本為 `b0a688f54d4cfd12b785e0b53b97869a8f2e0e8b`。在保留甘露之變與隆中對的基礎上，重繪白馬，新增兩幅諸葛亮主題畫。史實圖由 29 幅增至 31 幅，包含 24 幅開局圖、7 幅附圖。劇本、裝備、歷史抉擇、存檔與換旬規則均未更動。

## 取材與定年

- **白馬之戰**。[《三國志·武帝紀》](https://zh.wikisource.org/wiki/三國志/卷01)將解白馬之圍繫於建安五年四月，襲烏巢在十月。[《關羽傳》](https://zh.wikisource.org/wiki/三國志/卷36)記關羽策馬刺顏良、斬首而還。以倒下的麾蓋、黑馬鞍上的敗將及讓開的袁軍表現這一刻。馬色、姿勢、長矛與腰間佩刀屬美術推想。環首造型參考[漢代環首長刀](https://artsandculture.google.com/asset/loop-pommel-long-knife-of-han-dynasty/QAFnf3R8FUmIlA?hl=zh-cn)。
- **漢中演兵，推演八陣圖**。[《諸葛亮傳》](https://zh.wikisource.org/wiki/三國志/卷35)記建興五年上表後駐漢中，另記推演兵法、作八陣圖。以 227 年駐漢中為演兵背景，成圖年份未詳。中軍與周圍八陣是示意配置。車障參考後來[《晉書·馬隆傳》](https://zh.wikisource.org/wiki/晉書/卷057)所記偏箱車和鹿角車營。左手指沙盤，右手執羽扇。
- **巧思，連弩與木牛流馬**。[《諸葛亮傳》及裴松之注引《亮集》](https://zh.wikisource.org/wiki/三國志/卷35)記建興九年以木牛運糧、十二年以流馬運糧，並記改進連弩。這幅畫以 231 至 234 年運糧為背景，合繪器械和棧道，沒有為改弩指定年份。

遠處木牛以方形車腹、曲頭和上揚的轅表現負重。裴注所引製法以一年口糧描述載量，結隊一天約行二十里。近處流馬參考兩個方囊各容米二斛三斗的記載，畫作兩只分置左右的木箱，由士卒推挽。木輪配置取自[獨輪車復原說](https://chiculture.org.hk/sc/china-five-thousand-years/885)。原文沒有直接說明牛舌的制動用途。畫中沒有將其當成鎖車裝置，也未將古代容量換算成固定公斤數或調整遊戲運輸規則。

## 輪播與選單

開場四幅畫之後，史實畫按所繪場景排序。沒有獨立場景日期時沿用劇本年月。同月以敘事先後排序，例如[《張遼傳》](https://zh.wikisource.org/wiki/三國志/卷17)中出擊在前，孫權撤軍在後。排序鍵供比較使用，不代表考定日期。

| 選單劇本 | 畫面先後 |
| --- | --- |
| 200 年 1 月 | 白馬取首 → 夜襲烏巢 |
| 207 年 9 月 | 三顧茅廬 → 隆中對 |
| 215 年 8 月 | 張遼突陣 → 孫權躍津 |
| 219 年 7 月 | 水淹七軍 → 白衣渡江 |
| 227 年 2 月 | 出師表 → 漢中演兵 |
| 234 年 2 月 | 連弩與木牛流馬 → 秋風五丈原 |
| 249 年 1 月 | 高平陵 → 260 年甘露之變 |

## 驗收與重現

在專案根目錄執行。測試環境使用 Node 24、Python 3.13 和專案現有的 Playwright Chromium。瀏覽器測試以單一 worker 依序驗證桌面 1280 × 800、觸控 390 × 844。輪播測試只手動推進輪播計時器並結束淡入動畫，保留實際靜態站、載圖、解碼、標題與開始按鈕。驗收要求兩種尺寸的 31 幅圖順序全部相符，畫面無錯誤，白馬圖的矛尖、刀環、首級、黑馬上騎者的胸甲和兩隻靴子取樣點皆在畫面內且未被按鈕或標題遮擋。另以劇本選單逐一打開 7 幅附圖確認尺寸及關閉返回。

```sh
export PYTHONPATH=source:tests
node tests/test_remake_loading_cover.cjs
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries
python3 -B game/build_web.py --output build/web
diff -rq game/assets/loading/history build/web/assets/loading/history
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/cover-order/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --grep 'pixel loading cover animates|Liu Bei can make three visits' --workers=1
python3 -B docs/verification/cover-order/shaft.py
shasum -a 256 -c docs/verification/cover-order/SHA256SUMS
```

四份原稿留在本機，見[來源摘要](sources.sha256)。[轉檔腳本](render.sh)以 FFmpeg 9.1 在白馬圖沿用第一幅取首圖的關羽面容，臉部中央保持原像素，外緣過渡。三幅圖以 cwebp 1.6.0 輸出 1672 × 941 預覽與縮放至 3840 × 2160 的放大版。建置與測試直接使用版本中的 WebP。可選的[矛桿檢查](shaft.py)使用 Pillow 11.1，預設讀取白馬預覽圖，也可傳入原稿路徑。在握點兩側以 13 個截面取紅色木桿的中心，計算距擬合直線的最大垂直距離。此數值不含金屬矛頭與被手遮住的部分。

試看後先修正矛桿與手勢，再補黑馬上的敗將並調整取景。騎者從前伏改為雙腿分跨馬鞍、仰身後靠。還原關羽神態並縮小諸葛亮指向沙盤的左手後，最後單獨改繪棧道上的兩種運具。各次的建置摘要和測試結果見[紀錄](results.txt)。只驗證本次封面與相關流程，未執行全量 CI。
