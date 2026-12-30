# ⑫ 民市與實際產銷計稅

新局在「進階設定與劇本資料 → 農政試行」選⑫，包含第八階段礦冶和第十一階段糧肉魚。進入己方城市的「軍議 → 民市」可對帳及出售貨物。「生產」負責開礦、製造和採集，「貨市」可比較跨城交易。**本版預設關閉**，舊存檔的計算與指令保持原狀。

## 城池的錢從哪裡來

舊制以人口、統治度及「60 加產業點數除以三取整」相乘，再按初始條件換算月金。開發產業與委任工作可以直接提高點數。試行取消兩個來源，停用開發產業指令，並從開發、委任和救災選項中移除。舊資料格式的當期欄位固定為零，初始欄位保留原劇本值，兩者均不參與月金。工坊等級、技術、勞力與真實庫存繼續有效。

| 帳目 | 入帳規則 |
| --- | --- |
| 戶稅 | 使用劇本當期的城池基準月金，乘以本城百人數與統治稅率的乘積，再除以開局時兩者的乘積，向下取整。百人數捨去零頭，分母至少一個百人單位。城級、設施損毀與災害按既有規則調整。無礦城仍有居民稅源。 |
| 生產市稅 | 礦場、鹽場、製造與造船、特產採集和馬匹出欄按實際入庫批數計。每批按基價除以 10 向上取整，最多 3 金。採礦與冶煉是兩次實際作業。只對已完成的作業計稅，開礦投資、開局庫存、停工、排程中與滿倉未產的貨均不計。 |
| 對外交割市稅 | 貨物、食品、肉畜、耕牛在跨勢力成功交割後，按實付運費三分之一向上取整，計入原賣城的運輸服務。以物易物等雙程訂單等雙方交割，合計兩程實付運費。境內調撥、在途、退貨及失效單不計。 |
| 常規月金 | 戶稅加上述兩類市稅。市稅合計最多為受災調整後戶稅的四分之一，取整，超額不累積。民政和商運履職的月度加成仍另結。 |
| 已收貨款 | 民市成交當場入庫。外銷沿用原訂單的結算，僅在交割時記現金部分。此處顯示毛額，應另看原料、薪俸、運費和建設成本。售貨本金不再加入月金。 |

這些價格、比例與需求量均為試算參數。以 208 年吳郡為例，原有 3 批絲帛。民市出售 1 批後，庫存剩 2 批，城金由 2900 至 2920，月金仍是 84。另行採集 1 批絲帛會產生 3 金市稅，若其餘條件不變，預估月金為 87。

[繁中桌面](zh-Hant.jpg) · [繁中窄屏](zh-Hant-small.jpg) · [日文桌面](ja.jpg) · [日文窄屏](ja-small.jpg)

## 交易與委任

- 民市每次買入一批本城民用品，花一張命令書，價格為基價的三分之二向下取整。每月需求為人口除以一萬向上取整，上限六批，依當前人口重估。售後仍須達到該貨物的自留量。軍馬、軍械、船隻、鑄金銀與糧食不進此市場。可售清單見 [CIVILIAN](../../../source/remake/city_revenue.py)。
- 「民市售餘貨」、農商均衡的商運工作、軍團興業及自動經營共用同一成交入口。自動出售優先選價高的貨，每種至少留四批，尊重更高的自留量。農商均衡無餘貨時仍可開墾。AI 設工坊改看可用工匠人數。推演任務「復興」改為修復最多八個百分點的城損，完好時不可接取。
- 新局參數為 `city_revenue=1`，須有 `industry=8`。民市遵守存貨、售價、當月餘額和命令書檢查。易主時清除前任的未結稅額及收款記錄，已消耗的當月需求仍保留。穩定城主不重建帳本。

## 換旬與複用

1. 玩家及觀戰共用生產和運單入口。採集、出欄、竣工入庫各記一次。既有逐旬工坊和商隊的完成標記防止同旬重跑；每月 21 日採礦先共用現有勞力與在途庫存索引。市稅寫入只查該城，沒有額外全圖掃描。
2. 每次查看只讀，戶稅沿用人口、統治、災損和月份等既有快取條件。當月營業額在基準收入快取外讀取。進貨、出貨、調整預留、改變人口、易主、花費命令書或換月後，都查當下狀態。外月預測不沿用本月市稅。新增、移除與易主隨既有城池同步處理。
3. 換月時由 `Campaign._monthly_calendar` 以結算當時的城市狀況計入每座有主城的常規月金，然後按帳期僅關帳一次。留上月摘要，清當期計數及需求占用。重複或跳月關帳會報錯。存檔校驗城市、城主、帳期、可用欄位、金額及需求範圍。

## 本次驗收

[固定設定與判定門檻](plan.json) · [對照原始值](control.json) · [試行原始值](trial.json) · [逐筆差異](summary.txt) · [洪災復算](flood.txt) · [SHA-256](SHA256SUMS)

對照使用 `dbcf492dc61156f5778d654a86d68591132c6c2c`。兩邊都用同一份 [劇本規則](../map-567/rules.json)、種子 18402、農政 5、官牛運輸、十類地形、耕地、礦冶 8 和食物 3。普通圖災害版 19、全域版 20。兩邊只有試行開關不同。

- 29 個本篇加 279 年補充劇本，普通與全域共 60 組，9620 筆有主城開局配對，缺配 0、城金差 0。試行將每城當期和參考產業改成 999 和 1，月金影響 0。
- 初查把開局庫存和月金預測一起比，發現月金不完全相等。保留所有差異，庫存仍以零差異驗收。泰山 20 筆、雁門 4 筆月金預測各多 1。全部為二級洪災、設施損毀 4。逐筆在對照版只恢復舊產業值，保留人口和其他損失，結果全部與試行相同。
- 全域觀戰兩組共 18 旬配對，起始金糧到各旬的觀察值均未發現負數，兩邊各自存讀往返一致。下表為最後一旬全部有主城市合計。原始資料中 `starts` 為城金與月金預測，`turns.realms` 為金、糧與城數，`activity` 為月界摘要，耗時 `ms` 僅供參考。

| 劇本 | 觀戰 | 對照金 | 試行金 | 對照糧 | 試行糧 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 184 年 2 月 | 6 旬 | 90,968 | 90,870 | 4,132,611 | 4,139,234 |
| 208 年 10 月 | 12 旬 | 172,382 | 175,049 | 7,806,930 | 7,815,866 |

**經濟未通過預設啟用門檻。** 逐旬全圖金、糧相對差異最高約 2.13%、1.50%，均未超過 5%。逐勢力逐旬有 73 筆金、47 筆糧超過 15%，另有 27 筆僅一邊仍有城，均保留在逐筆差異內。合計 147 筆，包含跨旬重複勢力。首筆在 184 年第 5 旬，金鄰持金 108 對 261。208 年第 12 旬有九個勢力只在一邊有城。這只衡量是否持城，不能單憑它斷言破產或滅亡。自動決策與戰局會分叉。按計畫止於兩個固定短窗，不延長、不據此推斷長期平衡。

觀戰月末摘要的「特產採集與馬匹出欄」合計欄及礦、鹽兩欄有入帳，未觀察到自動民市售貨或對外交割。這兩項以定向交易測試另驗。後續平衡應另量測商隊成交頻度、小勢力薪餉與失城前的支出。

### 技術記錄與復算

[新增 12 項](features.txt) · [開發及換旬等 175 項](core.txt) · [生產貿易等 70 項](production.txt) · [介面回歸](js-tests.txt) · [網頁建置](build.txt) · [雙語瀏覽器實測](browser.txt)

在專案根目錄執行。驗收使用 Python 3.13、Node 24，依賴沿用專案環境。建置記錄中的 commit 是建置時的父提交，內容包括當時工作樹，以內容雜湊與本目錄清單核對。六份 shard 清單只檢查 241 個測試檔分配，並未執行全套遠端 CI。

```bash
set -eo pipefail
d=docs/verification/city-revenue
p=tools/city-revenue
b=build/city-revenue
base=dbcf492dc61156f5778d654a86d68591132c6c2c
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/build/m325/node_modules"
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/compare.py" "$d" | diff "$d/summary.txt" -
mkdir -p "$b/base"
git archive "$base" source | tar -x -C "$b/base"
test -e "$b/base/game" || ln -s "$PWD/game" "$b/base/game"
PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/compare.py" control
python3 "$p/compare.py" trial
python3 "$p/compare.py" "$b" | diff "$d/summary.txt" -
PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/flood.py" | diff "$d/flood.txt" -
python3 -m unittest -v test_remake_city_revenue
python3 -m unittest test_remake_city_development test_remake_domestic test_remake_faction_domestic test_remake_disaster_response test_remake_disaster_costs test_remake_seismic_damage test_remake_terrain_fields test_remake_ten_day_calendar test_remake_command_books test_remake_strategy
python3 -m unittest test_remake_food test_remake_production_trade test_remake_industry test_remake_mining
for i in 1 2 3 4 5 6; do
  python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only | diff "$d/shard-$i.txt" -
done
for f in strategy development_supply_ui order_confirm command_books preview_factions; do
  node "tests/test_remake_$f.cjs"
done
GITHUB_SHA="$base" python3 game/build_web.py --output "$b/site"
python3 -m http.server 8976 --bind 127.0.0.1 --directory "$b/site" &
web=$!
trap 'kill "$web"' EXIT
node "$p/browser.cjs"
```
