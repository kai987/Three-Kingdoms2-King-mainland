# 家族、人物名單與孕期結算驗收

[範圍與門檻](plan.md) · [原始測試輸出](checks.txt) · [建置摘要](builds.json) · [檔案雜湊](SHA256SUMS)

## 人物名單

同一劇本 mainland208-10、魏、種子 2026，分別使用 Chromium 1440 × 930 日文與 390 × 844 繁中觸控模擬。每例使用全新戰役，沒有使用玩家存檔。手機為瀏覽器模擬，未測實體手機。

| 視口 | 改前婚配頭像邊長（CSS px） | 改後 | 操作紀錄 |
| --- | --- | --- | --- |
| 桌面 | [44 與 74.80](before-1440-portraits.png) | [兩張均 74.80](after-1440-portraits.png) | [對照](before-1440.json) · [修改後](after-1440.json) |
| 手機 | [44 與 70.39](before-390-portraits.png) | [兩張均 70.39](after-390-portraits.png) | [對照](before-390.json) · [修改後](after-390.json) |

- 閻柔與呂廣蓮的實際婚配預覽已對齊。用遊戲頭像元件在對應樣式容器另測混合來源。普通對話 48、緊湊對話 32、事件 52（手機 32）、家系圖 58。每組外框寬高差皆為 0。保留獨立人物詳情的較大尺寸。
- 左側查「安」按武力、右側查「子」按智力，捲至 38 px。取消後狀態不變。確認後兩人離開普通婚配候選，婚姻、命令書用量、修訂號各加一。原版左側跳回未篩選的 159 人，修改後由 15 人減至 14 人。下一位的配對資格有別，右側從 9 人更新為 7 人。兩邊搜尋、排序、捲動位置及下拉框與表格的順序都符合預期。外層位置在各自版本內維持，手機預覽高度改變使操作前的基準位置從 968 變為 981 px。
- 拜訪後保留人物篩選、城市和兩側婚配名單，語言切換後仍可接續。只有本次軍議保存介面狀態，資格、費用、親密度和新配對預測均從最新戰役重建。手動換另一位發起人時回到原有的史實配偶優先排序。仍符合納妾條件者可以繼續納妾。
- [其他選單操作](menus.json)覆核調動、文吏及軍議返回。其餘人員管理、城池開發及內政調整以 Node 測試和程式檢查補充，未逐個操作所有劇本。
- [初次試跑](trials.json)在兩版本以「文」搜尋時均無可選的目標，逾時停止，未取得手機配對。換用預測欄位包含的「子」重跑雙方。另保留第一版結果，隨後改善窄屏五維換行和其他人員操作的捲動恢復，再用相同輸入跑最終版。

## 遊戲內的孕期分布

每胎總率沿用受孕時年齡分組。12 個區間權重合計 100.02%，各區間占全部妊娠的比例為該組總率乘以該區間權重再除以 10002（權重按萬分之一計）。首檔在第 30 天結算，之後每 10 天一檔，末檔在第 140 天結算。

玩家和觀戰都在家庭換旬結算。以戰役種子、雙親和受孕旬固定所屬區間，與原有風險抽取分開。只有到達該旬才判定一次，雙胞胎不加倍。同旬重入、讀檔不重新抽取。舊存檔沿用預產期，已過去的區間不追溯。分娩維持 28 旬，產後恢復 6 旬。這些數字僅為遊戲規則。

[逐段計數](windows.csv)使用相同雙親、受孕旬與 1 至 250000 號種子，每一組 25 萬次。這是獨立測試家庭模組的兩個抽取函式。完整結算及存讀另由回歸測試覆蓋。

| 受孕年齡 | 原設定 | 抽樣結果 |
| --- | ---: | ---: |
| 13–15 | 15.8% | 15.8068% |
| 16–19 | 11% | 11.0236% |
| 20–24 | 11% | 11.0236% |
| 25–29 | 9.85% | 9.8660% |
| 30–34 | 13% | 13.0152% |
| 35–39 | 20.85% | 20.8376% |
| 40–44 | 33.2% | 33.3000% |
| 45 以上 | 55.25% | 55.2676% |

總率最大絕對偏差 0.1000 個百分點。96 個分段最大絕對偏差 0.083944 個百分點。兩者均小於 0.6。窮舉 10002 個取值，12 檔與輸入權重逐一相符。

## 防災整備

[三張遊戲原圖的畫風對照](comparison.png)上排為諸葛恪圍新城、都江堰，下排為防災整備。[事件圖清單](../event-oils/provenance.tsv)把 prevention-improved 記為 native。這幅沿用圖的綠色、天空和水面反光明亮飽和，施工人物較小，木牌帶有紅勾清單。相較另兩幅以人物和土石筆觸為主的寫實歷史油畫，偏向明亮風景插畫。本次保留原資產。

## 重跑

在儲存庫根目錄使用 Python 3.13、Node 24、專案的 Rust 行軍模組與 tools/browser-tests 的 Playwright 1.64.1。靜態建置對照為 acd27f0cd24091e7b1e06c92305900ce8134afe5。修改版於提交前建置，故三份建置摘要的 HEAD 相同，實際內容見各自 content_sha256。

```sh
set -e
source tools/map-502/env.sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
export PYTHONPATH="$PWD:$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$NODE_PATH"
out=$(mktemp -d)
python3 tools/family78/check.py
shasum -a 256 -c docs/verification/family78/SHA256SUMS
python3 tools/family78/windows.py > "$out/windows.csv"
cmp "$out/windows.csv" docs/verification/family78/windows.csv
python3 -m unittest test_remake_family_ages test_remake_households test_remake_officer_bonds
MARCH_CORE_BACKEND=python python3 -m unittest test_remake_family_ages test_remake_households test_remake_officer_bonds
python3 -m unittest test_remake_family_changes test_remake_family_ai test_remake_civil_staff test_remake_civil_staff_campaign test_remake_lineage test_remake_ten_day_calendar
for file in tests/test_remake_*.cjs; do node "$file"; done
node tools/family78/comparison.cjs "$out/comparison.png"
```

對照及修改版分別在各自根目錄執行下列建置及靜態伺服器。對照用 19178，修改版用 19179，分開終端啟動。

```sh
python3 -I -S -B game/build_web.py --output build/family78/replay
python3 -B -m http.server 19179 --bind 127.0.0.1 --directory build/family78/replay
```

兩個伺服器就緒後，在保留上述 out 變數的修改版終端執行。

```sh
node tools/family78/lists.cjs "$out" 19178 before
node tools/family78/lists.cjs "$out" 19179 after
node tools/motion77/menus.cjs "$out" 19179
python3 tools/family78/check.py "$out"
```
