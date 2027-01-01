# 家譜配偶順序與城池側欄驗收

[凍結範圍及門檻](plan.md)　[開局逐筆結果](families.tsv)　[回歸測試](checks.txt)

## 家譜

父親頁之前先比較婚期，沒有子女的配偶又單獨排在後面。這讓早入府的側室可能出現在正妻左方。現在父親與子女共用生母分組的排序，正妻在左、側室在右，同名分再看婚期。已解除的婚姻排在現有婚姻之後。同母子女按出生先後，連線隨生母整組移動。婚配候選、人物名分及存檔資料均未更動。

[劉備家譜修正前](family-before.png)　[修正後](family.png)

以基準提交 7aad3bdf47935b0fdc322fbe6d82db3b0edaf4d4 對照新程式。使用相同的武將與婚姻資料，核對配偶集合、橫向次序、節點唯一、母子連線和輸入資料不變。以一位有多位配偶的男性在一次開局出現為一筆，同人跨劇本或地圖重複計入。

| 資料 | 家庭筆數 | 修正前倒置 | 修正後倒置 |
|---|---:|---:|---:|
| 30 劇本各跑核心與全域 | 88 | 22 | 0 |
| 獨立史實家譜 | 13 | 7 | 0 |

60 組開局全部配對，原先 18 組出現倒置，包含官渡兩種地圖的劉備。使用普通難度、史實壽命、種子 74 與[開局設定](rules.json)。另測不同生育先後、無子、同名分先後、扶正及解除婚姻。瀏覽器以測試家庭重現甘氏先育子、糜氏後育女的情境，未使用玩家存檔。

## 城池側欄

舊版兩個區塊沿用紙色，折疊中的婚配提案卻繼承側欄的象牙色字。兩個區塊現在沿用各自介面的深色底、金邊及淺色字，軍議內的同款提案仍是紙色深字。

[舊側欄](before.png)　[典雅日文](court.png)　[展開提案](open.png)　[油畫繁中](oil.png)

| 介面 | 勢力名 | 折疊標題 | 展開標題 | 首段提案 |
|---|---:|---:|---:|---:|
| 典雅 | 10.02 → 11.50 | 1.06 → 10.83 | 6.17 → 14.60 | 6.05 → 14.86 |
| 油畫 | 10.02 → 10.52 | 1.08 → 9.65 | 8.91 → 12.36 | 8.60 → 12.32 |

以上為亮度對比值。Chromium 1440 × 900 讀取字色，暫隱文字，從實際底圖逐像素計算最低值，避開四周 2 像素。繁中及日文結果相同，四組對照齊全，均通過 4.5 門檻。另用 390 × 844 瀏覽器視窗檢查折疊色值、橫向溢出及家譜位置，未測手機實機。

使用官渡觀戰接管袁紹，在顯示層插入八則提案。父子女間切換只讀一次家譜，戰役版本不變。每輪最後一組測試交還 AI。最初的量測試跑有一筆舊版未配對，背景取樣含字色且下一組啟動逾時，已排除。改為隱藏文字、分開啟動服務並在末組交還 AI，舊版與新版均從頭重跑。[舊版紀錄](before-ui.jsonl) 和 [新版紀錄](after-ui.jsonl) 的 ratios 順序同表格，xs 與 phone 依次為糜氏、甘氏、女兒、兒子的橫座標。

## 復算

於有基準提交的完整倉庫根目錄執行。環境使用 Python 3.13.16、Node 23.7.0、Playwright 1.64.1 及 Chromium，先備妥專案原生核心與瀏覽器測試依賴。

```sh
set -e
source tools/map-502/env.sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
export PYTHONPATH="$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$NODE_PATH"
B=build/kinship74
V=docs/verification/kinship74
T=tools/kinship74
mkdir -p "$B"
shasum -a 256 -c "$V/SHA256SUMS"
node tests/test_remake_lineage.cjs
python3 -m unittest test_remake_lineage
node tools/kin38/rules.cjs > "$B/rules.json"
cmp "$B/rules.json" "$V/rules.json"
python3 "$T/openings.py" > "$B/rosters.jsonl"
tail -2 "$V/checks.txt" | shasum -a 256 -c -
node "$T/audit.cjs" > "$B/families.tsv"
cmp "$B/families.tsv" "$V/families.tsv"
bash "$T/check.sh" before 19075
bash "$T/check.sh" after 19076
python3 "$T/compare.py"
```
