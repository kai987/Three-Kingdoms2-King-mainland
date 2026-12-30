# 糧、肉、魚的戰役試行

新局展開「進階設定與劇本資料 → 農政試行」。⑨至⑪逐級包含前一項，並啟用農牧面積、農政 5、官牛商隊及產業 8。預設關閉，舊存檔不補發食物或改寫規則。長期經濟平衡尚未准入。

| 選項 | 玩家操作 |
| --- | --- |
| ⑨ 糧肉魚與災損 | 「軍議 → 糧肉魚」查常態產量、災損、產出預估、月需、上次供應及倉存。物產圖可分選主糧、乳肉、魚類、淡水、近海、家雞、鴨鵝、山地雞與雞鴨兼養。 |
| ⑩ 食品加工、牲畜與商隊 | 同頁可指定不加工、乾製或鹽漬，查看效期、耗鹽、繁育與出欄。「貨市」可買賣肉畜、脯臘和乾鹽魚，按到岸價或時間排序。「商路」顯示尚未交付的路段。 |
| ⑪ 漁場、水軍與遠征供給 | 擴建漁場，在水軍基地編隊，查看分工、徵用和遠征領用。可用生產頁既有經營委任交由電腦處理。 |

[繁中產量表](zh-Hant.jpg) · [日文產量表](ja.jpg) · [擴建後繁中窄屏](zh-Hant-small.jpg) · [擴建後日文窄屏](ja-small.jpg)

## 來源與供應

- 沿用[設計試算的十二個樣區](../../production-trade/food/README.md)和有效農牧面積。先從無災月產分出牧群乳肉，再從其餘份額劃出家養、淡水與近海供給，整數尾差歸田糧。開局鎖定各城家養與漁業基準，增田、屯田與農具不會再按比例增加魚獲。農牧基數縮至不足時，按剩餘基數約束分配。無主地可查物產，不向勢力納糧。
- [《史記》卷一二九](https://zh.wikisource.org/wiki/史記/卷129)提供稻魚、魚陂及地方物產的較早參照。[《後漢書》卷九十](https://zh.wikisource.org/wiki/後漢書/卷90)記烏桓的肉酪飲食。[《三國志》卷三十](https://zh.wikisource.org/wiki/三國志/卷30)記州胡畜牛豬及乘船市買。家禽依本輪提供的地域資料分區，中原、河北以雞為主，江漢與三吳偏鴨鵝，成都一帶雞鴨兼養，南中山地偏雞。禽種合併在家養肉類，不分設各品種存欄。內陸按水網樣區、內河端點、乾區及一般陂塘估算，海捕限指定沿海地區與島嶼。各比例、災損、價格與時限為遊戲參數。
- [分區與衝擊表](../../../source/remake/food_regions.py)區分旱、澇、蝗、颱風、雪、霜、寒潮、冰雹及沙塵。當月各旬傷害按來源相加，最高 100%。田作沿用原農災、氣候、分成結算。重颱風可使近海停捕，重旱使淡水減半，蝗災不再扣魚獲。存有餘畜時另按劇本種子、年月、城域判定畜疫，病死不折肉。
- 月產先扣留養，餘量按均一口糧單位供應。⑩起每頭折 10 份，最多以當月乳肉和家養產量的兩成留養，繁育受種畜量、畜疫與三倍種畜規模限制。主動出欄花一張命令書。先保留種畜，耕牛、挽畜、戰馬不進入肉畜帳。
- 食物滿足同一筆軍民需求。主糧走原官倉。鮮肉、魚分三旬供應，按當地比例供餐。不加工時先吃鮮品。加工時常膳以 15% 起，按牧群比重提高，純牧地可到 100%。預留本月後續各旬所需，缺糧即放寬鮮食比例，還不足時動用耐藏品及餘畜，最後才計短缺。無肉或無魚沒有獨立饑荒判定。產需差為產出扣留養與需求後的預估，實際倉存另受徵收、折耗、軍需和調運影響。
- 鮮品只在本地供應。每城每旬最多處理 200 份。乾製保留六成，有效 3 旬。鹽漬保留八成，有效 9 旬，實際加工每百份耗一批鹽，未滿百份進一，零成品不扣鹽。依次用海鹽、井鹽、岩鹽、湖鹽和相容舊鹽。更改工藝免費。折耗含加工損失、過期和失貨。
- 每批肉乾 50 份 15 金、乾鹽魚 50 份 12 金、肉畜 5 頭 18 金。同勢力免貨款，買方負擔運費。每次 1 至 3 批，使用既有道路、河海、季風、通行與互市條件。活畜陸路每日 15 公里，耐藏品 20 公里。發運先扣貨、託管貨款、佔用運力，成交後才付賣方。按最早仍能交付的效期先出，轉運不延壽。過期、易主或連續受阻三旬會失貨，退還仍存續買方的貨款，運費不退。食品採金錢結算，未另接易貨、護送及發酵配方。
- 漁場以 40 人為基準，每級另需 20 人，兩次分別花 120、240 金及一張命令書，按實際漁戶占基準的比例調整捕撈。牧戶需 20 人，加工需 10 人。各職共用人力簿，水軍編隊優先徵調漁戶，封存後可復工。已發放的月產不追回。遠征只在己方城站按當日需求領用耐藏品，先保留居民及駐軍缺口。出發預算仍按主糧，部隊不攜帶獨立的跨站鮮貨庫。

## 換旬與計算複用

1. 玩家與觀戰共用策略佇列。每月 21 日水軍防務之後，AI 與已委任城市按勢力最多做一次採買或漁場投資。優先補兩旬內缺糧且沒有在途貨物的城，限 20 日內可達、實付不超過該城金錢四分之一。否則僅考慮自產不足月需、常態漁獲至少 240、存金至少 1,200 的城。擴建前要求至少三張命令書，留兩張給其他行動。電腦有鹽優先鹽漬，無鹽乾製。
2. 換旬時先處理行軍，再讓每單商隊走 10 天。到旬末才抵達的貨不能倒補首日部隊。跨月時在官倉入帳前按城結算一次，關閉上月災損，分離田糧、留養及三旬額度。每旬只走一次軍民扣糧，先清失效批次、供餐再加工。首月首次收成前使用開局糧。生產、商隊、用餐與 AI 分別記年月或旬號，重入時跳過或拒絕重複處理。
3. 食物來源只按該劇本圖錄建立一次，切換圖錄重建。變更城主時保持產地，解除原主的加工設定。公用水陸圖、災害彙總及在途人員只在一次讀取、估價或結算中複用。易主、封路、換季、外交或運單改變後重查通行。編隊、封存、工程、人口、運輸、宰畜、工藝或庫存改變後用新帳簿重算。提交交易時按當前路線、效期、貨款和運力重報價，不能用舊報價重複取貨。

## 驗收範圍

[凍結設定與門檻](plan.json) · [原版](baseline.tsv) · [開局配對](openings.tsv) · [原版逐旬](control-final.tsv) · [分段逐旬](stages.tsv) · [統計](summary.txt)

基線為開發分支 `codex/han-184-authorities` 的 [f2c594e6](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/f2c594e6d40ab064fd2aa1846e620456a4c46164)。同一批劇本，種子 18402。30 劇本各取普通與全域兩圖，60 組共 9,620 條有主城記錄，無未配對，開局倉糧不變。無災常態分項總額為田糧 18,705,096、乳肉 1,296,523、魚 1,471,041，總計 21,472,660。逐城常態總額與基線絕對偏差之和為 0。此項先於人手、災損及留養修正。

| 全域觀戰 | 原版期末主糧 | ⑨ | ⑩ | ⑪ | ⑪與對照差 | ⑪期末肉魚 | ⑪累計遠征領用 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 184 年二月起 6 旬 | 7,770,052 | 7,742,837 | 7,740,909 | 7,735,151 | −0.45% | 4,368 | 386 |
| 208 年十月起 12 旬 | 8,091,224 | 7,951,123 | 7,942,631 | 7,966,040 | −1.55% | 7,279 | 2,495 |

四組共 72 次實際觀戰換旬，各旬軍民結算一次，人口與職業合計相符，未出現負庫存或未供足口糧的城次。各窗口末存讀一致。期末主糧不含肉魚、肉畜及待發份額。各組的戰爭與人口會分歧。耗時含觀戰命令、視圖和觀測器，並行驗收有負載差異，未設定效能准入線。

[早版 AI](late-ai.tsv)在換旬末才決定投資，兩個窗口都沒擴建漁場。[重現差異](late-ai.diff)記錄時點與門檻。改為防務後決策並限制投資後，兩個窗口分別累計擴建 3、10 級。208 年⑪期末主糧差距從 −2.29% 變為 −1.55%，但加工、過期與失貨合計折耗從 32,463 升至 34,758。短局無在途食品運單或艦隊期末樣本，耗鹽僅 0、2 批。不能從這兩局推論長期交易頻度、鹽價、軍事勝率或多冬季平衡。兩個對照窗口達到預定旬數後停止，未擴大准入範圍。

[專項測試](../../../tests/test_remake_food.py)另設供需與庫存條件。吳縣至會稽需 12 日，第一旬未到，第二旬到貨沿用原效期。江夏至武昌需 6 日，50 份魚交割後才付 12 金。另測到期拒收、同旬不重售、缺糧委任、畜疫死亡、缺鹽與缺工、重複結算、失效存檔。吳縣 40 位漁戶抽調 20 位為水手後，月漁獲預估從 1,456 降至 728，封存回復，擴建一級到 2,184。實際調動領用 12 份魚，庫存 100 降至 88，軍糧收據與存檔相符。

[145 項回歸](py-final.txt)及[38 項補測](extra.txt)通過。[前端檢查](js-tests.txt)含軍議、命令書、劇本預覽及 42 組地圖檢查。六個 CI 分片清單涵蓋 240 個模組，未執行整套遠端 CI。初次回歸發現停用食物規則時水軍缺員提示被替換，已恢復原檢查。另補登原本未列入 CI 的農牧面積測試。[靜態建置](build.txt)是提交前的工作樹，commit 欄記基線。[瀏覽器](browser.txt)測繁中、日文實際新局，確認鹽漬設定、擴建、貨市查價、九類物產篩選與 430 像素寬的表格。首輪改善了末欄文字對比和免費設定的命令書提示。

## 復算

使用本提交、Python 3.13.16、Node 24.18.0、專案測試依賴及 Playwright Chromium。在根目錄執行，結果放到 build，校驗清單涵蓋程式、劇本、規則與驗收輸出。逐旬表末欄為每次實測毫秒數，重跑比較其餘欄。首次比對可先讀取歸檔資料。

```sh
set -eu
d=docs/verification/food-stages
b=build/food-stages
p=tools/food-stages
shasum -a 256 -c "$d/SHA256SUMS"
python3 "$p/summarize.py" "$d" | diff "$d/summary.txt" -
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/build/m325/node_modules"
mkdir -p "$b/base"
git archive f2c594e6d40ab064fd2aa1846e620456a4c46164 source | tar -x -C "$b/base"
test -e "$b/base/game" || ln -s "$PWD/game" "$b/base/game"
PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/openings.py" control > "$b/baseline.tsv"
shasum -a 256 -c "$d/control.sha256"
python3 "$p/openings.py" > "$b/openings.tsv"
PYTHONPATH="$b/base/source:$PYTHONPATH" python3 "$p/turns.py" 0 > "$b/control-final.tsv"
python3 "$p/turns.py" 1 2 3 > "$b/stages.tsv"
python3 "$p/summarize.py"
for f in baseline openings; do diff "$d/$f.tsv" "$b/$f.tsv"; done
for f in control-final stages; do
  cut -f1-17 "$b/$f.tsv" > "$b/$f.values"
  cut -f1-17 "$d/$f.tsv" | diff "$b/$f.values" -
done

# 在獨立副本復算早版決策
mkdir -p "$b/late"
git archive HEAD source | tar -x -C "$b/late"
test -e "$b/late/game" || ln -s "$PWD/game" "$b/late/game"
patch -s -d "$b/late" -p1 < "$d/late-ai.diff"
PYTHONPATH="$b/late/source:$PYTHONPATH" python3 "$p/turns.py" 1 2 3 > "$b/repeat.tsv"
cut -f1-17 "$b/repeat.tsv" > "$b/repeat.values"
cut -f1-17 "$d/late-ai.tsv" | diff "$b/repeat.values" -

python3 -m unittest test_remake_food test_remake_terrain_fields test_remake_industry test_remake_mining test_remake_march_supply test_remake_strategy test_remake_ten_day_calendar test_remake_logistics test_remake_grain_economy test_remake_grain_market
python3 -m unittest test_remake_production_trade test_remake_winter_agriculture test_remake_battle_supply
for i in 1 2 3 4 5 6; do python3 tools/ci/run_campaign_tests.py --shard "$i" --shards 6 --list-only; done
node tests/test_remake_strategy.cjs
node tests/test_remake_order_confirm.cjs
node tests/test_remake_preview_factions.cjs
bash tools/map-545/check.sh
python3 game/build_web.py --output "$b/site"
python3 -m http.server 8974 --bind 127.0.0.1 --directory "$b/site" &
web=$!
trap 'kill "$web"' EXIT
node "$p/browser.cjs"
```
