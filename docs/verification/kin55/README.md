# 側室名額與現職

[對照版本、輸入及門檻](plan.json)。名額依本次指定的遊戲規則設定，不作為三國各政權通行法令的考證結論。限有正妻者新增側室，正妻不計入。兼任取最高值，失去職位不會強制解除關係。側室身亡、遣離、扶正後不再占用原名額。外交納妾仍限君主並共用同一上限。

| 身分 | 人數 | 遊戲判定 |
| --- | ---: | --- |
| 天子 | 120 | 依君主身分、當前旗號、生效年月及稱帝事件判斷。曹操受賜冕服不視為即位 |
| 諸王、諸侯 | 8 | 其餘勢力君主或有相應王爵的人物 |
| 郡公、侯 | 6 | 分期爵位資料命中 |
| 一、二品 | 4 | 民政官、軍備官 |
| 三、四品 | 3 | 太守 |
| 五、六品 | 2 | 農政、商運、人事、募兵、練兵專官 |
| 七、八品 | 1 | 其餘在仕武將及入仕子女 |
| 無官職的一般文吏、未入仕者 | 0 | 保留一般婚配資格 |

## 範圍及史料

現有遊戲沒有完整封爵、授品和襲爵紀錄。職務按上表換算。首批個人爵位涵蓋魏 16 人、蜀 11 人、吳 9 人，詳見[對應表](../../../source/remake/consort_limits.py)。以人物編號、當前勢力及年月比對，王爵另查所屬王朝。無確月者以劇本分期近似。有些條目取後次進封為起算點。未收錄或轉投他國者按現職判斷，不由姓氏或父兄爵位推算。降爵、追封及改朝後的任命未作完整推演。

- 魏系參照《三國志》[卷三](https://zh.wikisource.org/zh-hant/三國志/卷03)、[卷四](https://zh.wikisource.org/zh-hant/三國志/卷04)、[卷九](https://zh.wikisource.org/zh-hant/三國志/卷09)、[卷十七](https://zh.wikisource.org/zh-hant/三國志/卷17)、[卷十九](https://zh.wikisource.org/zh-hant/三國志/卷19)、[卷二十](https://zh.wikisource.org/zh-hant/三國志/卷20)及《晉書》[卷一](https://zh.wikisource.org/zh-hant/晉書/卷001)、[卷二](https://zh.wikisource.org/zh-hant/晉書/卷002)。
- 蜀系參照《三國志》[卷三十三](https://zh.wikisource.org/zh-hant/三國志/卷33)、[卷三十四](https://zh.wikisource.org/zh-hant/三國志/卷34)、[卷三十五](https://zh.wikisource.org/zh-hant/三國志/卷35)、[卷三十六](https://zh.wikisource.org/zh-hant/三國志/卷36)、[卷四十](https://zh.wikisource.org/zh-hant/三國志/卷40)、[卷四十四](https://zh.wikisource.org/zh-hant/三國志/卷44)。
- 吳系參照《三國志》[卷四十七](https://zh.wikisource.org/zh-hant/三國志/卷47)、[卷四十八](https://zh.wikisource.org/zh-hant/三國志/卷48)、[卷五十二](https://zh.wikisource.org/zh-hant/三國志/卷52)、[卷五十八](https://zh.wikisource.org/zh-hant/三國志/卷58)、[卷五十九](https://zh.wikisource.org/zh-hant/三國志/卷59)。

## 查詢和驗收

軍議、婚配命令、聯姻與 AI 按原有時點共用候選查詢。每次查詢先建一次名額表，讀取一次各城太守。結束即丟棄。任免、婚變、死亡、改投、繼承、年月和事件分支均在下一次查詢重新判定。同旬不跨行動快取，無新增換旬階段及存檔欄位。

- [25 項回歸](limits.txt)檢查同旬任免、五職兼任、稱帝分支、玩家與 AI 名額、120 人讀檔與第 121 人拒絕等。初測發現舊讀檔驗證仍限制 8 人。現按可能的帝位及年代檢查歷史上限，當前命令另外查現職。[其他 96 項回歸](family.txt)涵蓋外交、家族 AI、婚變、戶籍與家譜。另見[前端測試](strategy.txt)。
- [配對結果](check.txt)涵蓋 30 個劇本各兩張地圖。以[同一選項](../kin54/options.json)取得[對照](before.jsonl)與[改後](after.jsonl)名冊統計。60 組開局存檔摘要、婚姻數及亂數抽取數完全相符，無缺樣。名額統計只計入當次可選男性，並非已婚人數或實際納妾數。開局未設五職專官，2 人級另用任命測試。未評估多年人口變化。
- [繁中](zh-Hant.png)與[日文](ja.png)使用 225 年 7 月全域劇本，核對同一位曹丕在預覽與現有婚姻中的名額。[操作紀錄](ui.txt)。221 年 7 月曹丕在遊戲內正妻空缺，不能直接進入納妾選單，因此另用 225 年測試。

## 復算

在專案根目錄執行，需已安裝遊戲依賴和瀏覽器測試套件。對照由相同腳本在 plan.json 指定的基準原始碼上運行。開局只讀資料，無須執行完整戰役。對照目錄只解壓原始碼時會缺少遊戲資料，也不能直接使用主目錄的原生行軍模組。以下先確認共用資料一致，再連結唯讀輸入，指定 Python 行軍後端。已驗證可逐位元組重建對照。

```sh
set -e
mkdir -p build/kin55
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=python
base=$(python3 -c 'import json; print(json.load(open("docs/verification/kin55/plan.json"))["baseline"])')
control=$(mktemp -d build/kin55/control.XXXXXX)
git archive "$base" source | tar -x -C "$control"
git diff --exit-code "$base" HEAD -- game/config game/assets/map-presentation.json
ln -s "$PWD/game" "$control/game"
PYTHONPATH="$control/source" python3 tools/kin55/openings.py >build/kin55/before.jsonl
export PYTHONPATH=source:tests
python3 tools/kin55/openings.py >build/kin55/after.jsonl
python3 tools/kin55/compare.py build/kin55/before.jsonl build/kin55/after.jsonl
python3 -m unittest test_remake_family_ages
python3 -m unittest test_remake_officer_bonds test_remake_family_ai test_remake_family_changes test_remake_households test_remake_lineage
node tests/test_remake_strategy.cjs
python3 -I -S -B game/serve.py --port 18947 &
server=$!
curl --retry 15 --retry-connrefused --retry-delay 1 -fsS http://127.0.0.1:18947/ >/dev/null
node tools/kin55/ui.cjs 18947
kill "$server"
shasum -a 256 -c docs/verification/kin55/SHA256SUMS
```
