# 開局婚姻與家譜名分

[對照與門檻](plan.json)以 `codex/kin41-spouse-labels` 為起點。開發分支為 `codex/kin42-marriages`，原始紀錄與截圖保存在 `codex/kin42-marriages-validation-archives` 的同目錄 `archive/`。本次適用遊戲正常入口的新局，包含玩家和觀戰。舊指令重播、舊存檔保留原規則，不補寫婚姻。

## 收錄範圍

* [婚配年表](../../../source/remake/marriage_register.py)列出雙方都有固定人物編號的 58 段關係。日期採劇本年月，含首月、不含終月。史料記載年份、次序或子女生年時，用推定月份判斷是否在開局生效，界面只標「開局已有」。生前沒有受冊者不以追尊改為正妻。先側後正者在史實卡片顯示最終身分，在婚姻紀錄交代轉正。本局只採開局時的名分。
* [史實家譜](../../../tools/kin37/relations.txt)另有 53 段涉及名冊之外的人物，合計 111 段，皆已區分正妻、側室或先側後正。這些外部親屬不占武將名額。9 段文學婚配不列入史實或開局。諸如呂布之女出發後被追回的婚約，亦不作既成婚姻。蔡琰曾沒於南匈奴，未將左賢王強配為某個遊戲人物。未僅憑有共同子女推定婚配。
* 以[魏書后妃傳](https://zh.wikisource.org/zh-hant/三國志/卷05)及[武文世王公傳](https://zh.wikisource.org/zh-hant/三國志/卷20)區分丁氏、卞氏、環氏等。環氏按側室列，入室時間據曹衝出生推定。依[二主妃子傳](https://zh.wikisource.org/zh-hant/三國志/卷34)區分甘氏、吳氏、張氏姊妹。依[妃嬪傳](https://zh.wikisource.org/zh-hant/三國志/卷50)區分孫權的先後妃嬪和兩位王夫人。另核對[後漢書皇后紀](https://zh.wikisource.org/zh-hant/後漢書/卷10下)、[晉書后妃傳](https://zh.wikisource.org/zh-hant/晉書/卷031)、[三國史記高句麗本紀](https://zh.wikisource.org/zh-hant/三國史記/卷16)。年表的 S、H、J、K 分別指《三國志》含裴注、《後漢書》、《晉書》和《三國史記》，逐條依據見年表及核對簿。
* 邊界並非全部確知。丁氏離絕、孫夫人還吳等按事序估算。二橋按《江表傳》稱婿暫作正妻，馮氏按受納和諸婦爭寵暫作側室。推定只供遊戲使用。在架空劇本沿用相同日期表並尊重實際名冊，例如 212 年 6 月未登場的曹操不會新增三段婚姻。

## 初始化、存讀與實際變化

新局在建立家族簿之後、匯入親善關係之前執行一次。只對開局雙方均在冊、存活、年表有效的關係建檔，以固定人物編號找當局槽位。一次建立存活名冊、城池駐地、在野及出身索引，只在該次初始化使用。保留在野及雙方勢力、駐地，不產生外交協議，不移動武將或消耗資源、命令及隨機數。已有側室但沒有在冊正妻時保留原名分，不自動扶正。

存檔用劇本原始年月驗證開局標記、雙方身分與名分。唯一低於新婚提案門檻的既有婚姻例外，是 221 年劉禪與張飛長女。此時遊戲年齡為 14 歲，[章武元年已納為太子妃](https://zh.wikisource.org/zh-hant/三國志/卷34)。主動婚配和生育年齡檢查不變。開局後不按日期重建，取消這版新局在 209 年末自動安排孫劉婚配及移籍的行為。離異、再婚、死亡、扶正、子女歸屬沿用實際紀錄。遊戲進行中加入名冊的人物不補套未來史實。

## 實測

| 項目 | 結果 |
| --- | --- |
| 30 劇本 × 核心、全域 | 60 個新局逐一核對。每張地圖各登記 336 段次，含正妻 253、側室 83，跨劇本去重共 52 對 |
| 未配對 | 各地圖 46 段次因一方或雙方未在冊而略過。詳見 `audit.jsonl` 的 missing 及 `marriages.html`。沒有當期在冊雙方應登記而缺失的樣本 |
| 初始化及進度 | 各一次，無未到期、無重複正妻、無重複配偶、無無效槽位。60 份存讀一致，各觀戰三旬後未重建 |
| 208 年 10 月 | 核心、全域皆 16 段，12 正妻、4 側室，涉及 28 人。實際執行和離、扶正、遣妾及存讀，原始史實名分保留 |
| 舊檔及顯示 | 舊家族存檔無遷移。Python 134 項通過。Node 遍歷 612 個中心人物、608 條關係，另通過開局及兩組語言測試 |
| 瀏覽器 | 原生與靜態 WASM 各測桌面油畫和手機宮廷介面。新局和舊合成家庭分開檢查，環氏有「側室」，切換家譜無戰局改動 |

初輪將陸遜婚期估在 207 年，複核[陸遜傳](https://zh.wikisource.org/zh-hant/三國志/卷58)與[賀齊傳](https://zh.wikisource.org/zh-hant/三國志/卷60)後改以 216 年平尤突後估算，並修正清河公主的婚期估計及兩條未明終期。初輪表格保存在 `preliminary/`，驗收使用重跑的結果。瀏覽器初次受霜災彈窗阻擋，補入遊戲內略過或下一步操作再測。合成舊檔僅用來測試相容性，並非新局配對的證據。

## 重現

使用[前版環境](../kin38/README.md)。以下在專案根目錄執行。靜態與原生服務各在獨立終端啟動。核對簿可直接於瀏覽器開啟。

```sh
export PYTHONPATH=source:tests:build/perf31/pydeps PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
mkdir -p build/kin42/{native,wasm,legacy,wasm-legacy}
python3 tools/kin37/build.py
python3 tools/kin42/check.py
python3 tools/kin42/report.py
python3 -m unittest -v test_remake_lineage test_remake_households test_remake_family_ages test_remake_family_changes test_remake_family_ai test_remake_officer_bonds test_remake_historical_campaigns
node tests/test_remake_lineage.cjs
node tests/test_remake_capacity_ui.cjs
node tests/test_remake_i18n_runtime.cjs
node tests/test_remake_i18n_batches.cjs
python3 tools/kin38/family.py
python3 -B game/build_web.py --output build/kin42/site
python3 -I -S -B game/serve.py --port 18938
python3 -m http.server 18939 --bind 127.0.0.1 --directory build/kin42/site
SHOTS=build/kin42/native/ node tools/kin42/ui.cjs
SHOTS=build/kin42/wasm/ node tools/kin42/ui.cjs http://127.0.0.1:18939/
SHOTS=build/kin42/legacy/ node tools/kin38/ui.cjs
SHOTS=build/kin42/wasm-legacy/ node tools/kin38/ui.cjs http://127.0.0.1:18939/
shasum -a 256 -c docs/verification/kin42/SHA256SUMS
# 在驗收歸檔分支
shasum -a 256 -c docs/verification/kin42/archive.sha256
```
