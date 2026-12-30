# Map 5.23　晚年畫像與冕冠查核

[本機對照](http://127.0.0.1:9000/) ・ [王濬與田豫](restore.jpg) ・ [王濬各次開局](mobile.jpg) ・ [帝服](crown.jpg) ・ [逐人建議](notes.tsv) ・ [查核計畫](plan.md)

本次只作查核。5.22 將王濬的白鬚列為不必要的老化，忽略了他率軍伐吳時的年紀。《[晉書卷四十二](https://zh.wikisource.org/zh-hant/晉書/卷042)》載他伐吳前自述已七十，太康六年卒，年八十。279 年《天下歸晉》開局減設定生年為 73。適合採用的是 5.20 的白鬚水師像，最早的 5.16 為黑鬚。史料能支持的是年資，並未記錄畫中的鬚長、色澤或容貌。

## 人物判定

| 建議 | 人物與史料 | 對照重點 |
|---|---|---|
| 晚年可用 5.20 原稿，8 人 | 王濬、[田豫](https://zh.wikisource.org/zh-hant/三國志/卷26)、[杜瓊](https://zh.wikisource.org/zh-hant/三國志/卷42)、[韓暨](https://zh.wikisource.org/zh-hant/三國志/卷24)、[董昭](https://zh.wikisource.org/zh-hant/三國志/卷14)、[是儀](https://zh.wikisource.org/zh-hant/三國志/卷62)、[趙儼](https://zh.wikisource.org/zh-hant/三國志/卷23)、[王思](https://zh.wikisource.org/zh-hant/三國志/卷15) | 保留冠服或戰盔。王思的記載指正始年間，238 年採用此稿是美術建議。 |
| 另繪晚年，5 人 | [孟光、來敏](https://zh.wikisource.org/zh-hant/三國志/卷42)、[宗預](https://zh.wikisource.org/zh-hant/三國志/卷45)、[柳隱](https://zh.wikisource.org/wiki/華陽國志/卷十一)、[士燮](https://zh.wikisource.org/zh-hant/三國志/卷49) | 兩版都偏年輕。保留身份、衣著、神態和五官特徵，不用膚色或斑點區分人物。 |
| 分期再核，27 人 | [辛憲英](https://zh.wikisource.org/zh-hant/晉書/卷096)、[孫權](https://zh.wikisource.org/zh-hant/三國志/卷47)、張翼等 | 有的跨越幾十年，有的生年存疑，不能一律改為白鬚。 |
| 可保留的例子，23 人 | 黃忠、程普、黃蓋、嚴顏、廖化、[呂岱](https://zh.wikisource.org/zh-hant/三國志/卷60)等 | 有的已有老將特徵。[劉寔](https://zh.wikisource.org/zh-hant/晉書/卷041)雖高壽，但最晚歷史開局尚未到其暮年。 |

[原始名冊](people.jsonl)的 n 是零起算圖序，年份欄依次為遊戲設定的出生、登場、死亡年。opens 是開局年、開局與出生的年份差和仕官或在野身分。這個差值沒有考慮生日或史籍虛歲。史料欄的數字指《三國志》卷次，晉指《晉書》，華指《華陽國志》，橫線表示本次僅依畫面或遊戲設定判斷。史傳中的壽數不能反推出所有劇本的年齡。

- [劇本清單](openings.json)有 30 個開局，排除 6 個假想劇本。1,220 人中，137 人無設定生年，145 人未出現在歷史開局，兩者有重疊。189 人至少一次開局的年份差達 60，93 人設定的生卒年份差達 70。含 5.22 改動的全部 180 人，按計畫取聯集比圖 352 人，另看君主冠服。建議表是人工判讀，未逐一考訂全部人物生卒。
- 5.21 沒換圖，故比對 5.16 至 5.20 及 5.22 六個版本。每版含 1,220 幅基礎畫像及 4 幅帝服，驗證 7,344 個檔案的 SHA-256。原稿與鏡向順序見 hashes 與 flips。復用八幅的[相似度試算](simulation.json)沿用 [5.21](../map-521/README.md) 和 [5.22](../map-522/README.md) 的特徵，以未四捨五入的餘弦相似度 ≥ 0.85 為候選。排除同人帝服後共 748,472 對，前後同為 32 對，未新增達線組合。這是靜態試算，不表示已切換遊戲圖檔。

## 冕冠

[《晉書·輿服志》](https://zh.wikisource.org/zh-hant/晉書/卷025)與[上海博物館](https://www.shanghaimuseum.net/mu/asset2/20171225164405403/m_p4.html)載後漢以來天子冕有前後旒。[中央研究院刊載的圖像研究第 101 頁](https://www.litphil.sinica.edu.tw/newsletter/93/95-106.pdf#page=7)討論《歷代帝王圖》所繪曹丕、劉備、孫權等前後有旒。這是後世圖像參考。[無錫博物院](https://www.wxmuseum.cn/Wap/News/Details/73912495-285d-400c-ac2b-97b72ac3219c)另辨耳側充耳。

正式冕服應讓前旒從額前橫緣成排垂下，後旒落在腦後，按視角被冠體及頭部遮擋。可微調珠串間距避開眼睛。11 幅中建議優先校正曹操假想帝服、劉備帝服、孫權帝服、袁術帝服和孫皓。其餘先核禮服場合、橫簪及裁切。

## 複算與查看

從這個提交的乾淨工作樹執行。沿用 5.22 的 Python 3.13、NumPy 2.2.2、Node 24、Sharp 0.35.6 和 Playwright 1.64.1。舊圖直接取自下列 Git 版本，逐圖以原始清單核對。掃描及試算失配立即停止。瀏覽器字型與平台差異可能影響截圖。

```sh
set -e
. tools/map-502/env.sh
d=docs/verification/map-523
z=tools/map-523
shasum -a 256 -c "$d/SHA256SUMS"
for pair in 517:bf7b824716324b2bb8c414ac52182a8100b448a6 518:f66bffa031d97bdbe77923691bc5c34ebdb9703f 519:0c4e6b44002594adc0628d26f3294e18b6944cfb 520:652e1abfb8627f8aa629dbd4734471aaf8650590 522:6993439b085ef395709139bc8863af6544a79ce0
do
  target="build/m${pair%:*}/old"
  mkdir -p "$target"
  git archive "${pair#*:}" game/assets/officers game/assets/court/rulers | tar -xf - -C "$target"
done
python3 "$z/scan.py"
node "$z/proofs.cjs"
python3 "$z/report.py"
node "$z/serve.cjs"
```

另開終端執行 `node tools/map-523/qa.cjs`，檢查兩種視窗、七個分頁、六個版本、搜尋、翻頁與圖片解碼。[結果](checks.json)記錄本次視窗與錯誤。服務僅監聽 127.0.0.1，未列入遊戲資源。
