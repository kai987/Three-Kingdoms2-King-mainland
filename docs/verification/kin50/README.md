# 婚配、開局親善與字型驗收

開發分支 `codex/kin44`，對照 `3b09d50f702b668b212630ae07b66fb1f9bffc5f`，核對的遠端 main 為 `7767233e94d9c2d060470f81cd4efcd43bdaadc5`。範圍和驗收門檻見 [plan.json](plan.json)。本次不合併、不發佈。

## 操作與數值

成婚後，雙方共用的一筆親善增加 10，最高 100。高親善不再被拉回初值。勢力內婚配、外交婚、招親及事件成婚共用一個入口。開局就已成婚的兩人只套用開局值。已有的納妾對正妻影響、子女出生、往來與久別規則保留。

婚配候選先列可選的史實配偶。58 組有遊戲婚期的關係按首次入府年月排序，側室扶正不重計。年月相同或沒有婚期時仍按子女預估五維、親善、年齡差、原順序比較。沒有史實婚期的配偶排在有日期者之後。其他候選仍按子女預估五維由高到低。歷史家譜按同一婚期排序，無日期時保留名分及原排序。實際家譜與婚姻清單只對開局婚姻引入已知日期，後來的婚姻以戰局為準。顯示順序不改夫妻索引。例如 208 年孫權名下步夫人（約 201 年）列在徐夫人（約 204 年）之前。

| 新局關係 | 親善 |
|---|---:|
| 父母子女 | 95 |
| 養育、收養 | 92 |
| 祖孫、既有結義三人組 | 90 |
| 兄弟姊妹，含同父或同母 | 88 |
| 有據可查的叔伯姑舅姨、甥姪、堂表親 | 82 |
| 史實配偶，含婚期未到且雙方均已在場者 | 80 |
| 初識 | 50 |

- 只匹配當前人物，按身分識別碼建立雙向關係。親屬身分按較近關係取值。同姓、同陣營、姻親的整個家族都不自動推為血親。未到婚期的親善不授予配偶名分。已解除婚姻不佔名額。
- 只在新局完成婚姻登記時套用年代背景。歷史劇本按年月覆蓋預設值，六個假想劇本不套用史實決裂。遊戲進行中不在跨年、讀檔或刷新頁面時重播。舊存檔保留舊表和分數，新發生的成婚有加分。
- 只有不可變的家譜索引可跨戰局重用，依增補女性資料是否啟用分開快取。每月以當前名冊接回登場人物，既有分數不重設。當月有新生兒才建立一份共享索引，先連父母再連祖孫、手足及旁系。換旬、同城、戰爭、招募和婚姻變動繼續讀取當局關係。未改命令與隨機抽取流程。

## 史料與劇本分界

所有親善值都是遊戲設計。史料只能支持關係及事件先後。史書無確月時，月份是遊戲的分界估值。完整日期及雙方編號見 [開局規則](../../../source/remake/opening_bonds.py) 和 [婚姻簿](../../../source/remake/marriage_register.py)。

| 劇情 | 例子與依據 |
|---|---|
| 呂布、丁原、董卓 | [卷七](https://zh.wikisource.org/zh-hant/三國志/卷07)記丁原受害、董卓與呂布誓為父子、投戟及後來遇害。190 年 1 月董呂 86，191 年 10 月 25。投戟的確月未詳。弒殺分界後若雙方仍在才記 0。|
| 袁氏爭衡 | 依[卷六](https://zh.wikisource.org/zh-hant/三國志/卷06)，袁譚與袁尚直接交兵，袁熙收留袁尚。202 年 6 月譚與尚 18，譚與熙 45，熙與尚 88。譚熙降分反映陣營疏離，沒有將二人設定為直接交兵。袁紹與袁術另依分立時段下降。|
| 曹操與丁夫人 | [卷一](https://zh.wikisource.org/zh-hant/三國志/卷01)記宛城喪子，[卷五裴注引《魏略》](https://zh.wikisource.org/zh-hant/三國志/卷05)記丁夫人與曹操訣別。沿用婚姻簿估界 197 年 6 月。196 年 6 月仍為夫妻 80，198 年 3 月已是前配偶 5。實際戰局如再婚，顯示新的名分。|
| 曹魏宗室 | 依[卷十九](https://zh.wikisource.org/zh-hant/三國志/卷19)的爭嗣與即位後處境，曹丕、曹植在 207、215、219、221 年的開局依次為 88、38、22、12。[卷五](https://zh.wikisource.org/zh-hant/三國志/卷05)及[卷九](https://zh.wikisource.org/zh-hant/三國志/卷09)分別用於甄氏、清河公主夫婦失和。|
| 孫吳二宮之爭 | 參照[卷五十九](https://zh.wikisource.org/zh-hant/三國志/卷59)、[卷五十](https://zh.wikisource.org/zh-hant/三國志/卷50)與[卷四十七](https://zh.wikisource.org/zh-hant/三國志/卷47)。249 年 1 月孫和與孫霸 10，孫魯班與孫魯育 20，孫權與孫和 45。廢立和後續構陷有各自的分界。|
| 荊州、遼東與蜀漢 | [卷三十五](https://zh.wikisource.org/zh-hant/三國志/卷35)、[卷八](https://zh.wikisource.org/zh-hant/三國志/卷08)、[卷四十](https://zh.wikisource.org/zh-hant/三國志/卷40)分別對應劉琦與劉琮、公孫淵奪叔位及劉封。219 年 7 月劉封與劉備仍保留養親 92，失援及歸罪的較晚分界不提前套用。|

## 驗收結果

- [原版](before.jsonl)與[新版](after.jsonl)各 30 個劇本、核心及全域，種子 2026、普通難度、史實壽命、觀戰。含 12 個假想開局。60 對全部匹配，28,974 個人物樣本、672 筆有效婚姻、開局隨機抽取次數均一致。新版每局存讀一致並各觀戰三旬，合計 180 旬。此輪不作長期平衡推論。
- [獨立彙總](summary.json)中關係樣本由 2,706 增至 8,226，按開局累計，跨劇本不去重。雙方有缺席時以 null 留存，不補造角色。例如 192 年 4 月後沒有董呂兩人同在的歷史開局，0 分是條件規則，沒有當成實機樣本。沒有未配對的開局。
- [瀏覽器記錄](ui.jsonl)包含日文典雅版 1440×900、繁中油畫版 390×844、切換語言、婚配表、搜尋、排序、外交婚及曹操的關係表。為測試未婚候選，208 年測例略去開局配婚。202 年測例使用標準開局。選中與未選中劇本字重均為 400，婚配人選字重 400，劇本選中改用朱紅底、金框與勾記。紙面關係文字採深棕，隱藏文字後逐像素量同一位置背景，兩組關係文字最低對比 6.94 比 1，說明小字最低 5.50 比 1。
- [235 項 Python 測試](python.txt)、[124 個 JavaScript 測試檔](javascript.txt)、[語系及劇本核對](locales.txt)。檢查可讀性、既有存檔、關係查詢次數及新生兒重用，測試均使用獨立戰局。

## 字型統計

[字元樣本](chars.json)取遊戲介面、文本、語系、劇本人物、家譜、地區姓名與隨機姓名池的聯集。共 4,145 種字符，含標點和程式中的常量，排除空白、控制符及非占位組合記號。繁中姓名 1,141 種字符，日文姓名 1,184 種。統計的是不同字符數，並非畫面出現次數，也不包括任意外部輸入。

| 遊戲內字檔 | 繁中姓名缺字（前 → 後） | 日文姓名缺字（前 → 後） | 樣本全集缺字（前 → 後） |
|---|---:|---:|---:|
| Court Brush JP | 138 → 92 | 136 → 90 | 1171 → 963 |
| Court Inscription | 881 → 881 | 946 → 946 | 3543 → 3543 |
| Court Inscription Text | 316 → 260 | 294 → 238 | 889 → 602 |
| Court Reading | 57 → 0 | 57 → 0 | 396 → 155 |
| Court Kai | 124 → 124 | 136 → 136 | 2774 → 2774 |
| Court Miu | 1094 → 1094 | 1135 → 1135 | 4062 → 4062 |
| Noto Serif JP | 7 → 7 | 4 → 4 | 511 → 511 |
| Shippori Mincho | 6 → 6 | 3 → 3 | 517 → 517 |
| Unifont | 0 → 0 | 0 → 0 | 0 → 0 |
| 繁中介面組合 | 56 → 0 | 56 → 0 | 287 → 0 |
| 日文介面組合 | 56 → 0 | 56 → 0 | 287 → 0 |

單一字檔有特定用途，例如篆印只收少量字，主標題和補字是互補字集。先前本地組合缺字時，裝置可能借用系統字體。修正後連同正楷正文、日文正文與副標、印章的本地備援均覆蓋本輪樣本。Chromium 實測「顧俊璇、沈承芳、龔明韻、沈明綾」12 字均由遊戲自帶字體繪出。詳見[逐字清單](gaps.json)、[各字檔與組合](fonts.csv)和[原字形與字寬核對](coverage.log)。三個擴充字檔均保留原有字形座標、輪廓端點及寬度。

## 獨立復算

Python 3.13.16、Node 24.18.0、專案 Rust 行軍核心與 Playwright Chromium。字型檢查用 FontTools 4.57.0、Brotli，重建還需專案製字工具的依賴（含 OpenCV 4.13.0、Shapely 2.1.2），對比檢查用 Pillow 11.1.0。從倉庫根目錄開始。先核對封存結果，再執行產生器。

```sh
export PYTHONPATH=source:tests:${PYTHONPATH:-} PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
B=build/kin50
D=docs/verification/kin50
base=3b09d50f702b668b212630ae07b66fb1f9bffc5f
mkdir -p "$B/original" build/realm47
shasum -a 256 -c "$D/SHA256SUMS"
python3 tools/kin50/compare.py "$D" | cmp - "$D/summary.json"
node tools/realm47/options.cjs
cmp build/realm47/options.json "$D/options.json"
git archive "$base" source/remake | tar -x -C "$B"
mkdir -p "$B/build"
test -e "$B/game" || ln -s ../../game "$B/game"
test -e "$B/build/march-core" || ln -s ../../march-core "$B/build/march-core"
PYTHONPATH="$B/source:$PYTHONPATH" python3 tools/kin50/openings.py >"$B/before.jsonl"
python3 tools/kin50/openings.py --check >"$B/after.jsonl"
python3 tools/kin50/compare.py >"$B/summary.json"
cmp "$B/summary.json" "$D/summary.json"
python3 tools/kin37/build.py
python3 tools/kin45/generate.py
git diff --exit-code -- game/lineage-data.js source/remake/marriage_lineage.py
for f in game/assets/*.woff*; do
  git show "$base:$f" >"$B/original/${f##*/}"
done
node tools/kin50/corpus.cjs >"$B/chars.json"
python3 tools/kin50/fonts.py >"$B/coverage.log"
cmp "$B/fonts.csv" "$D/fonts.csv"
sh tools/kin50/check.sh
```

如需重建三個字檔，可取[原有正楷和日文字源](../court-reading/README.md)，以[輸入雜湊](../court-reading/inputs.sha256)核對。執行 `python3 tools/kin50/expand.py build/ui44/delivery/TW-Kai.ttf build/ui31/fonts/YujiSyuku-Regular.ttf`，只產出至 `build/kin50/fonts`，不覆寫遊戲。重跑瀏覽器測例時，先開專用測試伺服器 `python3 -I -S -B game/serve.py --port 18947`，再從另一終端執行 `node tools/kin50/ui.cjs 18947`。測例會新開戰局，不能使用遊玩中的埠。
