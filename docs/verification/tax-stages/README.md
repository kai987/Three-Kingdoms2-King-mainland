# ⑬ 賦役簿與⑭ 民廩

新開戰役時，在「進階設定與劇本資料 → 農政試行」選⑬或⑭。點己方城池，打開「軍議 → 賦役」。⑭包含⑬全部功能。兩檔都以[⑫ 民市](../city-revenue/README.md)為基準，預設關閉，舊存檔不加稅、不補發存糧。

[⑬ 桌面](zh-Hant-13.jpg) · [⑬ 窄屏](zh-Hant-13-small.jpg) · [⑭ 桌面](zh-Hant.jpg) · [⑭ 窄屏](zh-Hant-small.jpg) · [日本語](ja.jpg) · [日本語・縦画面](ja-small.jpg)

## 怎麼下令

選本城、所屬軍團或全勢力領地，調整田租、戶調。下方免費試算所選範圍，表格對照本城已發布政策和上次決算。試算使用當前收成、人手、庫存和災情，月底可能變動。確認發令才消耗一張命令書，下次月結按當時的有效政策入帳。整批檢查通過才扣令，未變更的城市不重置期限。軍團和全境指發令時所屬的城池。此後可逐城覆寫，新附城市從常賦起算。

| 項目 | ⑬ | ⑭ |
| --- | --- | --- |
| 田租 | 免租、75%、常額 | 增加前線戰時 125%，超額部分向民廩借 |
| 戶調 | 蠲免、75%、常額、戰時 125% | 同左，另可允許民戶織帛抵金 |
| 民糧 | 減收當月留民，不建立庫存 | 逐城記民廩、救濟、借款、還款及舊債 |
| 災情 | 沿用災害損失，可人工減免 | 另可選自動蠲免，預設不開 |

- 兩個百分比都指常額的倍數。可以隨時減徵。每城每三個月最多上調一次，一次最多各升一檔。可在同一令中同時調整兩項。不能從免租直接跳至常額。
- 戰時加徵限正在交戰或符合既有農政前線條件、沒有欠糧的城池。最長三個月，實借、退出前線或到期時結束加徵。災情三級當月停止加徵。政策中的其他減免保留。
- 開啟自動蠲免後，二級災情田租至多 75%、戶調至多常額，三級免田租、戶調至多 75%。已免部分不恢復。沿用現有災損定級，網頁新局包括殘留設施損失。未啟用災害成本模組的對照局只讀區域災情報告。災損已在收成與戶稅基準中計過一次。
- 表中的「官倉淨入」只列本筆收成和借還。城池「月淨糧」另含肉魚供給、戶口、駐軍、俸糧及民政加成，和當前庫存是不同讀數。民市貨款另列。月收預估不保證政令發出後至月界的天候、戰局及勞力不變。

## 差額怎麼算

沿用[設計案 B](../../production-trade/tax-burden/README.md)的整數算法。令 I 為分離肉魚、計入農政災損後能入官倉的主糧。先扣除民食及屯田官得，餘額才有可調田租。每平方公里實耕暫配一糧，純牧地不計，所有折價與倍率均為遊戲試行值。

```
Q = min(實耕平方公里, max(0, I − 民食 − 屯田官得))
本期定額 = floor(Q × 有效田租倍率 / 100)
減租 = max(0, Q − 本期定額)
實借 = min(max(0, 本期定額 − Q), floor(期初民廩 / 2), 官倉空位 − I)
官糧變動 = I − 減租 + 實借 − 實還
民廩變動 = 減租 − 實借 + 實還 − 逐旬濟民
實收金 = floor(⑫戶稅 × 有效戶調倍率 / 100) − 30 × 折帛批數 + ⑫市稅
```

常額已包含在 I 內。滿倉未收部分記在原官倉帳上，不能再進民廩。借入糧不參與民政加成，官員獎勵以扣除減租、納帛後的常規收入計。市稅沿用⑫的實際入庫、交割與原上限，不隨戶調蠲免。賦役簿中的「徵收能力」沿用統治度折算，政令不重乘一次。

⑭每月在產帛地用現有居民勞力簿的餘額安排織戶，既有軍需、礦務、工坊及漁牧優先。每 50 人可織一批，最多兩批，每批折 30 金。只有當月能織、足額可抵、扣除在途和在製預留後能入庫的整批才折納。直接交入本城絲帛庫存，可在民市或貨市出售。織戶按政策上限排班，未抵部分仍以金繳納。折納本身不再收生產市稅。

**234 年二月，成都。** 開局民食 5,901、實耕 2,197、可入倉 11,619。改輕租後留民 550，官倉預計入 11,069。戶調由 128 金降為 96 金。再納帛一批，實收 66 金和一批帛。發令後尚未結算，民廩仍為零。[瀏覽器實測](browser.txt)

## 借還糧與易主

民廩從零開始，不能發給軍隊或直接調到別城。每旬先結肉魚與官給，民廩只補仍未吃足的本地居民當旬缺口，同步扣庫和沖減缺糧。借款當月登記原借方，次月起前兩期各還本金整除三的數量，第三期還尾差。先保留已承諾的轉運、軍需、戰略糧及當月軍民所需。還不足的部分累積到以後月份，有欠款禁止再借。城池易主保留民廩和欠款，取消原政令，新主可用一張命令書承接。原借方收復時重新承擔。

[逐月實測](loan.txt)使用 234 年蜀的四個前線開局，各自獨立執行八次月界。二月發輕租，三月恢復常額，六月發戰時令。由正常開局庫存開始，不加物資。用共用換旬入口隔離 AI 軍事行動。表內借款發生在七月。

| 前線 | 三月留民 | 七月借入 | 八月至十月償還 | 十月欠糧 |
| --- | ---: | ---: | ---: | ---: |
| 漢中 | 242 | 121 | 40、0、0 | 81 |
| 永昌 | 102 | 51 | 17、17、17 | 0 |
| 武都 | 23 | 11 | 3、3、5 | 0 |
| 巴東 | 119 | 59 | 19、19、21 | 0 |

漢中首跑的「到期必定還清」假設未成立。官糧不足時保留 81 糧債務，另有 161 民糧補居民缺口。覆核時保留同一樣本，逐月檢查官民守恆、欠款和救濟，再逐一測其餘三城。期限是應付日，不能保證足額清償。這四組是額外的機制測試，不作長期經濟結論。

## 開發與驗收

- 新局沿用⑫、三級糧肉魚、官倉與分區農牧，追加 `taxation=1` 或 `taxation=2`。新帳僅存於 `extension.taxation`。同一 `strategy` 指令入口接受 `levy` 與 `accept_tax_debt`，前者只接受範圍和政策，金額、欠款、人力均由後端計算。每次下令即更新下一月政策，不能倒改已結清的月帳。
- 玩家與觀戰共用 `_monthly_calendar`。日期推進、城市同步、糧肉魚分帳後，每個有主城市執行一次 `taxation.post`，常規收入送交民政加成與原市稅結帳。每城有已結月份，全體結完才推進總帳。跳月、重結與漏城均報錯。另由每旬一次的 `settle_turn_grain` 在居民缺糧時動用民廩。
- `taxation.batch` 每次報表或月結建立一次，集中讀取交戰、主城、貨物預留及借款城的可用庫存。預覽復用現有實耕、用工與駐軍口糧，僅為玩家城市提供四檔差額試算。換旬、換月、易主、發令、交割、工坊排程、用工、災情、戰況、駐軍與庫存變更後不得沿用舊批次。同旬前後兩次合法動作要讀到新的庫容。
- 本輪只做⑬、⑭。徭役徵雇、隱戶、人口流動、分國稅制事件與 AI 主動調稅留待後續。AI 未下令時使用常賦。⑫原有的勢力收支差異仍在。**常賦零漂移只證明本次增量的相容性，沒有通過長期經濟准入。**

### 證據與邊界

對照為 `c2d16910a92d3abd8211e976b8401425db3b6206` 的⑫。以[本次設定](plan.json)和[⑫設定](../city-revenue/plan.json)固定種子 18402，兩組各自對照。同一批劇本輸入檔的 SHA-256 見[清單](SHA256SUMS)。

| 檢查 | 結果 | 原始記錄 |
| --- | --- | --- |
| 29 個正式劇本與 279 年補充劇本，各兩種地圖 | ⑬、⑭各 60 個開局、9,620 條有主城市記錄，未配對及差異各 0 | [⑫](stage0.json) · [⑬](stage1.json) · [⑭](stage2.json) |
| 全圖觀戰 | 184 年二月、208 年十月各 6 旬，234 年二月 12 旬。各檔 24 旬，剔除新增帳本後戰役狀態差異 0，存讀往返一致 | [比較](summary.txt) |
| 234 年蜀，玩家模式 | 真實換旬命令和存讀，開局至三月初 4 個節點一致。第三旬執行相同布陣與撤退流程 | [玩家紀錄](player.txt) |
| 原設計 B 定額與借款公式 | 985 個城次 × 4 檔 × 2 種民儲，共 7,880 筆一致。另 15,760 筆含隱戶假設，依範圍排除 | [復算](design.txt) |
| 前線借還 | 四城各 8 個月，全數對帳。漢中另有到期欠款 81 | [逐月帳](loan.txt) |
| 介面 | Chromium，⑬繁中及⑭繁中、日文。切換本城和全境，核對發布前後的試算、同令禁重發和窄屏表格 | [瀏覽器](browser.txt) · [網頁建置](build.txt) · [JS 測試](js-tests.txt) |

開局記錄每座城按庫金、庫糧、預估月金、分糧後主糧排序。狀態摘要取戰役序列化資料，僅移除 `extension.taxation`，保留亂數、軍隊、城市、命令書等其他欄位。玩家與觀戰對照各用自己的輸入，不混合兩種災害設定。

另附[賦役專項](features.txt)、[城池與回合](core.txt)、[生產貿易](production.txt)、[設施](facilities.txt)、[寶物](treasure.txt)、[歷史與道路](history.txt)、[外交](diplomacy.txt)、[CI 規則](ci.txt)回歸。CI 規則測試刻意修改臨時樣本，預期出現一次校驗警告，判定看結尾的測試結果。六份 shard 清單確認 242 個測試檔不漏不重，未執行全套遠端 CI。

### 試跑中修正的問題

1. 第一版測試在旬糧結算與回合推進之間驗證整份存檔，改在完成食物交割和換旬後核對。區域災害對照設定沒有啟用殘損計價，故另按網頁設定開局檢查三級殘損。未改動原對照設定。
2. 玩家腳本首跑只處理到達，第三旬因戰場待命停止。補齊實際戰場指令後由開局重跑全部三檔，未刪除遇戰樣本。
3. CI 的 194 年六月重建先發現劇本和產生器不一致。獨立輸出目錄比較 29 個正式劇本，差異都只在寶物容量、防災上限的舊格式欄位。直接改產生器又觸及地圖幾何來源檢查，因此復原產生器，在它讀取的規則表分開舊版序列化欄位與實際上限。舊劇本檔、產生器、幾何來源和既有校驗均未修改。[重建與上限](catalogs.txt)核對舊檔標識及實際上限 100。重建摘要的 capacity 99 指武將席位。
4. 兩項設施測試仍把防災 99 視為全免。現在明驗 99 仍受部分災損、100 才全免。兩項遷都測試依照現行人口儲存範圍及寶物容量更新，事件自身最多取得 99 件寶物的限制不變。相容性修正與稅制實作分開提交。

## 本機復算

使用 Python 3.13、Node 23.7 及專案既有 Python、Rust、Chromium 依賴。建置時用基準提交標示未提交工作樹，成品與原始碼以內容雜湊核對。以下在專案根目錄執行。重跑計時和瀏覽器像素會依環境不同。

```bash
set -eo pipefail
d=docs/verification/tax-stages
p=tools/tax-stages
b=build/tax-stages
base=c2d16910a92d3abd8211e976b8401425db3b6206
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/build/m325/node_modules"
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/pairs.py" "$d" | diff "$d/summary.txt" -
python3 "$p/design.py" | diff "$d/design.txt" -
python3 "$p/loan.py" | diff "$d/loan.txt" -
python3 "$p/catalogs.py"
python3 -B game/build_campaigns.py --check
mkdir -p "$b/base"
git archive "$base" source | tar -xf - -C "$b/base"
test -e "$b/base/game" || ln -s "$PWD/game" "$b/base/game"
for script in pairs player; do
  PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/$script.py" 0
  for stage in 1 2; do python3 "$p/$script.py" "$stage"; done
done
for i in 0 1 2; do
  cmp "$d/stage$i.json" "$b/stage$i.json"
  cmp "$d/player$i.json" "$b/player$i.json"
  cmp "$b/player0.json" "$b/player$i.json"
done
python3 "$p/pairs.py" "$b"
python3 -m unittest -v test_remake_tax_stages
python3 -m unittest test_remake_city_revenue test_remake_city_development test_remake_domestic test_remake_faction_domestic test_remake_command_books test_remake_ten_day_calendar test_remake_strategy
python3 -m unittest test_remake_food test_remake_mining test_remake_industry test_remake_production_trade
python3 -m unittest test_remake_facilities test_remake_facility_campaign
python3 -m unittest test_remake_treasures test_remake_treasury_campaign test_remake_treasure_transport
python3 -m unittest test_remake_historical_campaigns test_remake_route_timing
python3 -m unittest test_remake_diplomacy
python3 -m unittest test_remake_ci_gate test_remake_ci_scope test_remake_ci_scoped_runner test_remake_ci_shards
for i in 1 2 3 4 5 6; do
  python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only | diff "$d/shard-$i.txt" -
done
for f in strategy development_supply_ui order_confirm command_books preview_factions; do
  node "tests/test_remake_$f.cjs"
done
GITHUB_SHA="$base" python3 game/build_web.py --output "$b/site"
python3 -m http.server 8977 --bind 127.0.0.1 --directory "$b/site" &
web=$!
trap 'kill "$web"' EXIT
node "$p/browser.cjs"
```
