# 女性武將登場與入仕

適用於劇本名錄中的女性武將。以當年減生年計歲，滿 13 歲登場，滿 15 歲取得入仕資格。生年、原始記載和存檔人物識別碼均保留。子女仍從出生起記入家譜，地方文吏維持原登場規則。

- 在「武將圖鑑 → 已登場未入仕」查看居城。在「軍議 → 家族」開啟家族試行即可安排婚配。13、14 歲可參加本地婚配，符合君主家族資格者也可以談判。仍須符合親屬、配偶及親善條件。一般婚配男性滿 15 歲、女性滿 13 歲。
- 未入仕者有獨立居籍，不占武將席位，沒有官俸、指揮兵力、任官、派遣、出征或提前登用資格。聯姻改變居籍時不會直接入仕。開局原配兵力轉回該城預備兵，預覽同步計算。
- 開局和每月初在登場結算一次處理待仕名冊。滿 15 歲後，有歸屬者先在原定城池或婚後居城入仕，滿額改查同勢力其他城。全境額滿者保留居籍，次月再查。無歸屬或勢力已亡者進入在野名冊。玩家、AI 及觀戰使用相同入口。
- 名錄只在讀入劇本時建立。可用城池在同次結算共用一次掃描，每人入仕後立即更新空位。家族視圖或命令重建居地和人選，易主、遷居、婚姻、出征、出缺及跨月都能讀到新狀態。完成時移除待仕紀錄，重複結算不重發人員或裝備。
- 舊檔先按原規則驗證。非城池階段、待繼位或涉及在位君主、行軍及羈押等情況，暫緩整批遷移，到後續安全命令結束再檢查。舊檔已存在的未滿 13 歲人物保留識別碼，達齡前隱藏並排除婚配。

## 驗收範圍

對照版本、種子及門檻見 [plan.json](plan.json)。[基礎劇本](openings.jsonl)有 29 份，另驗[補充與全域劇本](extended.jsonl)中 279 年十一月一般模式和 30 份全域模式，共 60 次開局。每份以首個持城勢力開局，檢查全圖人物、俸祿、兵力、婚配名單、重入和存讀。一般模式名錄有 54 名女性，全域模式有 55 名。每種模式各有 22 份開局含未入仕者，共 53 人次、37 人。無重複入仕、提前任官或兵力差額。

[外交樣本](pairs.jsonl)只統計 29 個基礎劇本首個持城勢力的候選組合，含 9 個零配對開局。合計 549 組通過身份和親屬初篩，尚未計入庫存、報價及空位。跨年測例隔離 AI 出征以穩定兩國歸屬，曹憲 14 歲由遼西遷吳郡，209 年正月滿 15 歲後只入仕一次。滿額測例另以固定容量檢查等待、異城補缺及查詢次數。[舊檔](legacy.jsonl)來自對照版本生成的五份開局，驗證兵力守恆與再次載入。

279 年全域舊測試在對照版本就因 236 城預期失敗。現行劇本已納入毗陵與襄城，測試逐一驗證兩城和 238 城總數，保留原有其餘 213 城的核對。沒有改動地圖或劇本。

## 復驗

在倉庫根目錄執行。使用 Python 3.13、Node 24 和專案的 Playwright Chromium。舊檔對照需本機已有計畫所列 Git 物件。[結果](results.json)記錄測試數與瀏覽器路徑。

```sh
export PYTHONPATH=source:tests:tools/economy-balance PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
v=docs/verification/women-debut
d=build/women-debut
mkdir -p "$d"
shasum -a 256 -c "$v/SHA256SUMS"
python3 tools/officer-bonds/women.py > "$d/openings.jsonl"
python3 tools/officer-bonds/women.py --extended > "$d/extended.jsonl"
python3 tools/officer-bonds/openings.py > "$d/pairs.jsonl"
python3 tools/officer-bonds/legacy-women.py > "$d/legacy.jsonl"
for n in openings extended pairs legacy
do
  diff -u "$v/$n.jsonl" "$d/$n.jsonl"
done
python3 -m unittest -v test_remake_households test_remake_family_ai test_remake_family_ages test_remake_family_changes test_remake_officer_bonds test_remake_clerk_pool test_remake_civic
python3 -m unittest -v test_remake_dated_events test_remake_events test_remake_historical_campaigns test_remake_historical_succession test_remake_succession_depositions
python3 -m unittest -v test_remake_campaign test_remake_ten_day_calendar test_remake_retainer_openings test_remake_jin_opening test_remake_equipment_campaign test_remake_save_transfer test_remake_civil_staff_campaign
python3 -m unittest -v test_remake_city_preview test_remake_session_cache test_remake_officers test_remake_officer_relations test_remake_generated_officers test_remake_world_campaign
node tests/test_remake_library_status.cjs
node tests/test_remake_events.cjs
node tests/test_remake_preview_factions.cjs
sh tools/officer-bonds/check-marriage.sh
```
