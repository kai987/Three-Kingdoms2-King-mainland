# ⑲ 復算與重播

[計畫](plan.json)沿用[⑱](../grain-flow/plan.json)的劇本、歷史對照與種子。[原始設定](../tax-long/plan.json)指定觀戰、全圖、災害、地形、人口、食品、農政、產業及貿易。只更換財政試行版本。命令在版本庫根目錄執行，使用 Python 3.13 並保留斷言。互動圖需安裝專案的 Playwright 和 Chromium。

## 不執行遊戲的獨立復算

```sh
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
d=docs/verification/grain-security
p=tools/grain-security
b=build/grain-security
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/report_security.py" "$d/raw" "$b/rebuild/report"
diff -r "$d/report" "$b/rebuild/report"
cmp "$d/index.html" "$b/rebuild/index.html"
node "$p/viewer.cjs" "$d"
```

報表直接使用逐旬原始檔、官俸及交易分錄，沒有讀取遊戲引擎或依賴前版報表數值。基準組 candidate 指⑱，original 指原⑰。前者取自 grain-flow/raw/final，後者依種子取自 tax-long 或 fiscal。第 0 幀為開局，後續 180 幀為結算後的日期。每幀各勢力陣列順序列於 fields。城庫金糧不含已獨立存放的工程雇金與工糧。

- [配對清單](report/runs.csv)列出實跑旬數、狀態、存檔 SHA-256 及中止原因。每個劇本依次對照本次完整制度與⑱、原⑰。同日同勢力有城才成對，單邊持城記為 oneSided。[逐筆越界](report/exceptions.csv.gz)中 full 為直接對照，original-final 為長期歷史對照，星號代表全圖。比率先合併分子分母，期末庫存差異為各局百分比變化的中位數。
- [分步原始檔](raw/)按組別、種子與劇本編號排列。5 為賦役階段。debt 加入協還糧商款，works 再加工程專儲，forecast 再加提前補庫與同勢力運費支援，final 加售貨籌俸和糧俸採購。每一步使用獨立程序。分步只比較指定五局，最後一步取自正式 90 局，不增加樣本權重。
- [五局診斷](diagnosis/)以 9eb371c0 的原始引擎重播⑱，逐幀及存檔摘要比對。rows 每列為有糧商款、當期欠俸或缺糧的月初城池，欄位見 fields。欠俸依當月金糧實付診斷，與主測試每旬統計尚欠官員人次分列。
- audit 的 counts 記錄逐幀政策、發俸、工程等增量。flow 內 rows 同步記錄市糧與商隊，balance 為未清本金，其餘為增量。[⑱欄位](../grain-flow/reproduce.md)之外，debtAid 與 debtSent 是代還收支，已含於 repaid。payGrain、payCost 是補買糧俸數量及實付價款，payAid、paySent 是其中由外城負擔的部分。raised 是委任售貨實收。freightAid、freightSent 和 carrierGrant 是同一筆運費補助在收貨、供貨和發運端的紀錄。按幀核平，不能重複計收。
- [勢力明細](report/realms.csv)逐局記錄每個勢力的持城旬數、欠俸人次、冬季城旬及其中缺糧城旬。before、after 取各版全部日期，pairedBefore、pairedAfter 僅取雙方同日都持城的日期，不要求城池數相同。
- [年度財政](report/treasury.csv)以開局為起點，每 36 旬彙總一次。balance 取該年末尚欠餘額，其餘為期間總和。arrears 統計逐旬掛帳的官員人次。goldMissing 和 grainMissing 分列發俸當時未能付足的金額與糧量，對照各自的原定應付額。
- [運單](report/orders.csv)列出出發及結案的遊戲旬號。出發在旬號遞增後，以 start 減一取發運幀。交割發生於遞增前，以 end 減一取交割當時的日期。earlyBooked 和 earlyShipped 只計七、八月的派單數與發出量。earlyReceived 只計其中在九月前已送達的糧量，排除退回及在途。送達按商隊結案認定，易主時沿用待領機制。互動圖顯示已完成旬次。
- 專儲餘額由每班開工檢查及讀檔驗證。若有未能排工的正式樣本，workers.py 另行重播，核對該班人手、工糧、雇金與全部觀測幀。

## 從遊戲重跑

請用乾淨的建置目錄，先依專案說明備妥 Python、Rust、瀏覽器依賴與原生行軍核心。以下接續上方變數，並行數可調低。保留原始歸檔與主測試分開，執行時間和併行日誌順序不作相等判定。

```sh
export PYTHONPATH="source:tests:${PYTHONPATH:-}" MARCH_CORE_BACKEND=rust
python3 game/build_march_core.py --check
mkdir -p "$b/base/build" "$b/tests"
git archive 9eb371c033a5e3fe48304addb99f4e2108e7dba2 source | tar -xf - -C "$b/base"
ln -s "$PWD/game" "$b/base/game"
ln -s "$PWD/build/march-core" "$b/base/build/march-core"
python3 -c "import json; print(*json.load(open('$d/plan.json'))['focus'],sep='\\n')" |
  PYTHONPATH="$b/base/source:$PYTHONPATH" xargs -P 5 -n1 python3 "$p/replay.py" >"$b/replay.log" 2>&1
python3 "$p/observe.py" steps 8 >"$b/steps.log" 2>&1
python3 "$p/observe.py" final 8 >"$b/final.log" 2>&1
python3 "$p/workers.py"
python3 "$p/report_security.py" "$b/raw" "$b/fresh/report"
diff -r -x initial.csv -x recheck.csv "$d/report" "$b/fresh/report"
cmp "$d/index.html" "$b/fresh/index.html"
sh "$p/check.sh"
sh "$p/browser.sh"
```

另以獨立程序再跑一次種子 20810 的 210 年十一月局。逐旬原始檔解壓後與 audit、flow 各自逐位元組比對，見[重播摘要](tests/confirm.txt)。此局只計一次。要重跑此項，可在空白建置目錄用下列指令，再以解壓後的內容計算 SHA-256。

```sh
python3 "$p/observe.py" one final 20810/210-11
```

## 首次篩查與例外

初次 15 局分步觀測中有兩局中止。[清單](report/initial.csv)單列實跑與未配對旬數，保留[原幀](initial/raw/)、[日誌](initial/steps.txt)、[原始差異](initial/before.patch)。完整修正後重跑全部 15 局。以下是兩個不同問題。

- 18402 的 198 年三月局在完成 170 旬後中止。鮮卑東部當月易主，代還 10 金時已減債，但新帳跳過本地買賣，尚未寫入還款額。[重播](initial/cause.txt)確認原因。現已在代償時同步寫入分錄。
- 20810 的 210 年十一月局在完成 76 旬後中止。武都購糧後易主，接管帳保留 12 金債務，但前任的當旬 7 金賒購已從新帳移除。觀測器改在實際購糧時記錄，仍以全圖未清餘額核平。[交易追蹤](initial/trace.txt)保留兩份記錄。

若需重演初次篩查，在另建的乾淨複本依序套用下方的官倉修正前補丁與 `git apply --unidiff-zero docs/verification/grain-security/initial/before.patch`，再執行 steps 和 cause.py。trace.py 用修正後版本執行。首次介面檢查與玩家席位測試的失敗輸出保存在 initial，與修正版檢查分列。本機 Web 建置將對照提交識別字作為固定輸入，實際內容看 [web.json](tests/web.json) 的 content_sha256。

## 官倉退糧的重播

197 年七月局在兩個種子易主時觸發倉存校驗。18402 完成 54 旬，26305 完成 48 旬。[桂陽追蹤](before-carry/replay.txt)顯示滿倉八萬糧，工程退回十五糧時超額欄已經結算。現將同一次核倉移到產業歸屬更新之後。滿倉仍能收回原物，超額時不能繼續入庫。最高等級本據的存檔另核對超出絕對上限的部分不得多於停工工地剩餘工糧。

[先行版](before-carry/raw/)包含當時已啟動的 29 局和 15 局分步測試。[首輪正式日誌](tests/final.txt)涵蓋先行 29 局及後續 61 局，[複跑日誌](tests/recheck.txt)記錄前 29 局和 15 局分步重跑。只收錄修正後結果進入主比較。[核對表](report/recheck.csv)列出兩次狀態、未配對旬數、存檔摘要，復算檢查所有已完成幀與重跑的相同前段。原先已完成的樣本另比對整份存檔摘要、官俸和糧運分錄。用 `git apply --unidiff-zero docs/verification/grain-security/before-carry/before.patch` 還原核倉前版本，執行 `python3 tools/grain-security/carry.py` 可重現第一次中止。另建複本操作，勿覆蓋正式紀錄。

## 本機檢查

[一般回歸](tests/regression.txt) · [經濟及事件](tests/extra.txt) · [舊版糧市](tests/circulation.txt) · [工糧新制](tests/security.txt) · [CI 規則](tests/ci.txt) · [介面](tests/ui.txt) · [雙語瀏覽器](tests/browser.txt) · [互動圖](tests/chart.txt)

CI 規則測試以故意改寫的檔案驗證錯誤校驗碼會被拒絕，故輸出包含 observation 的失敗訊息，該組以最後的 110 項測試結果為準。此前一次本機測試執行期間修改了檢查清單，導致執行中的 shell 讀到半行並中止，見[中止輸出](initial/check-prior.txt)。固定腳本後已從頭執行。
