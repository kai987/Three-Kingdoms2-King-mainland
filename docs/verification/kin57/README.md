# 補核養子與旁系輩分

[對照與門檻](plan.json)沿用 [kin56 的規則和 60 組開局](../kin56/)。補核範圍只涉及名額，沿用原有登場、忠誠、婚配血緣與繼承君位判定。玩家與 AI 共用的靜態親屬索引依史實女性資料開關分開保存，查詢期的君主、歸屬、過繼與職位仍隨行動更新。

- [《三國志》卷四十](https://zh.wikisource.org/zh-hant/三國志/卷40)記劉備收養劉封。忠誠度例外不抹去養子身分。208 年十月開局劉封名額 6，測試劉備去世後承襲 8。
- [《三國志》卷三十六](https://zh.wikisource.org/zh-hant/三國志/卷36)記馬岱為馬超從弟。沿用遊戲外交的馬氏關係，馬騰在位時馬岱按下一輩計 6，人為模擬馬騰去世後馬超承襲，馬岱不承襲。只知叔姪、祖孫的連結只計輩分，不補造中間一代的父子關係。支系依家譜明列的方向計算，避免把孫權的叔父當成姪子。
- [《三國志》卷九](https://zh.wikisource.org/zh-hant/三國志/卷09)載曹洪為曹操從弟，曹休為曹操族子。曹操在位時兩人分別為 8 和 6，曹丕在位時曹休為 8，曹洪改按其自身待遇。封爵資料從 36 人擴至 38 人。曹洪、曹休的封侯判定分別採 208 年九月和 220 年二月作劇本界點。依[《資治通鑑》卷七十](https://zh.wikisource.org/zh-hant/資治通鑑/卷070)及曹洪傳，遊戲將曹洪削爵至復封的區間設為 226 年四、五月。這些月份為模擬取值。

## 結果

三項新增斷言在[修正前](red.txt)均失敗，修正後[全部通過](green.txt)。[家族年齡與民政 53 項](tests.txt)通過。另有[關係、AI、婚變、家庭及家譜 96 項](group.txt)在完成旁系改動、補上兩人封爵前通過。完整回歸另以分支最新提交執行。

對照 [kin56 原始輸出](../kin56/after.jsonl)和[本次輸出](after.jsonl)，[60 組存檔摘要、開局婚姻數及隨機抽取次數相同](check.txt)，未配對 0 組。[逐人檢查](audit.txt)以相同開局比較兩版，只有 14 名固定武將的名額有差異，共 190 筆，含核心及全域的重複出現。前 60 行為劇本、地圖（0 核心、1 全域）及各人舊值和新值，之後為姓名、舊值、新值和出現次數。未測長期人口變化。

## 復算

在本提交的專案根目錄執行。對照使用 plan.json 所指提交的原始碼，需本地保留該提交。

```sh
set -e
export PYTHONPATH=source:tests PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=python
mkdir -p build/kin57
python3 tools/kin57/collateral.py >build/kin57/audit.txt
cmp build/kin57/audit.txt docs/verification/kin57/audit.txt
python3 tools/kin55/openings.py >build/kin57/after.jsonl
python3 tools/kin55/compare.py docs/verification/kin56/after.jsonl build/kin57/after.jsonl
python3 -m unittest test_remake_family_ages test_remake_civic
MARCH_CORE_BACKEND=rust python3 -m unittest test_remake_officer_bonds test_remake_family_ai test_remake_family_changes test_remake_households test_remake_lineage
shasum -a 256 -c docs/verification/kin57/SHA256SUMS
```
