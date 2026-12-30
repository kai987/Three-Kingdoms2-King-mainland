# Disaster 1.12 驗收記錄

本輪從 `codex/historical-fronts` 的 `48b7e80dd22f43e5f194b799f94267358c5282c2` 建立 `codex/disaster-1-12`。套用該版兵力配置，未修改劇本。見[事前門檻](plan.md)及[玩法與引用](../../disaster-112.md)。環境為 macOS、Python 3.13.16、Node v24.18.0，依次執行。驗收檔與程式在同一開發分支。

## 結果

- 水旱試驗採赤壁劇本 140 城、種子 1 至 32，每種子從 208 年 10 月開始共 36 旬，合計 161,280 城旬。限定劇本初始開放清單，採用地區天氣引擎，無額外冬季設定，未進行 AI 經濟推演。全圖合計洪水 2,056 城次、旱災 1,616 城次，十二個月份各自均有兩種災情。沒有同城同旬水旱並存，沒有同城同月同種水旱重扣。這些條件在產生原始資料時逐城斷言。
- [逐月計數及逐城配對](sample.jsonl)中，上旬有颱風而本月尚未淹水者，以同城同旬相同區域傾向、降水讀數、既有濕潤與本旬天災配對。對照僅拿掉上一旬颱風訊號，並非舊版月初抽籤。464 對完整樣本，未配對 0。整體差值 +47.41 個百分點，超過預定 +20 門檻。這是對程式條件的驗證，沒有據此推估史實發生率或獨立風暴數。

| 上旬颱風 | 對照洪水 | 聯動洪水 | 差值（百分點） |
| --- | ---: | ---: | ---: |
| 輕 | 4 / 175 | 53 / 175 | +28.00 |
| 中 | 7 / 181 | 102 / 181 | +52.49 |
| 重 | 1 / 108 | 77 / 108 | +70.37 |
| 合計 | 12 / 464 | 232 / 464 | +47.41 |

- [定級農損與軍疫原始數據](exposure.jsonl)保留 3 月、10 月七類輕中重輸入和八次赤壁結算。種子 1，魏方 96,000 人暴露。全員駐守時從 9,603 減員增至 24,004。派 5,828 人赴江夏待戰時從 9,601 增至 24,000，該隊扣 1,457。差異源自逐將取整。啟用冬季 V2.3 和季節預報 231 後得到相同減員。用戰役換旬入口控制其他行動，不代表任意 AI 戰局。
- [執行記錄](tests.txt)保存首輪失敗節錄及最後通過輸出。首輪 76 項有一項舊測試沿用前線增兵前長安守軍，基線也得到首日 1,685、次日 269。分別測現行配兵及舊配兵 2,083、330。瀏覽器第一次因未登記案例而在啟動前停止，已在清單登記並核對範圍。
- [基線逐旬存檔](base.jsonl)與[首次對照](before-order-fix.jsonl)有 10 處不同，集中在版本 11 和 12。恢復舊版天災寫入日誌的次序後，[最終結果](candidate.jsonl)在 0、7、11、12 四組全部 31 旬逐行相同。這是受控對照，未逐個版本窮舉。
- Python 86 項通過，另將救災 AI 測試擴至版本 13，重跑該項通過，未重複計數。含玩家及觀戰共用結算、實際下令與 AI、主亂數、48 旬讀檔、篡改拒絕、當月產量、跨月及上限。Node 的案例清單、地圖、事件三組通過。靜態網站 5,157 檔，建置輸出中的提交為當時 HEAD，包含本輪未提交內容。Chromium 桌面、觸控兩組各跑 1.11 與 1.12 各一次，共 4 項通過。新版以種子 2 第 4、7 旬存檔檢查兩種語言之風後水災、5% 殘留、8% 直接減產、軍疫及瀏覽不改檔。
- 到此達成技術門檻，停止於實驗選項。未做全量 CI、跨平台瀏覽器或多年經濟平衡驗收。

## 從倉庫根目錄復算

以下指令需本機已安裝專案的 Playwright 及 Chromium。驗證腳本把重跑結果寫入暫存目錄。

```sh
set -e
v=docs/verification/disaster-112
d=$(mktemp -d)
git archive 48b7e80dd22f43e5f194b799f94267358c5282c2 source/remake | tar -x -C "$d"
ln -s "$PWD/game" "$d/game"
shasum -a 256 -c "$v/SHA256SUMS"
python3 -B "$v/check.py"
env PYTHONPATH="$d/source" nice -n 15 python3 -B "$v/replay.py" > "$d/base.jsonl"
cmp "$d/base.jsonl" "$v/base.jsonl"
export PYTHONPATH=source:tests
for script in replay sample exposure; do
  nice -n 15 python3 -B "$v/$script.py" > "$d/$script.jsonl"
  target="$script"
  if [ "$script" = replay ]; then target=candidate; fi
  cmp "$d/$script.jsonl" "$v/$target.jsonl"
done
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v test_remake_linked_weather test_remake_regional_hazards test_remake_historical_disasters test_remake_disaster_response test_remake_road_disasters test_remake_seismic_damage test_remake_facilities.FacilityTests.test_five_disaster_months_and_twenty_percent_threshold test_remake_facilities.FacilityTests.test_monthly_disasters_are_bounded_once_and_do_not_touch_officers_or_cargo test_remake_city_development.DevelopmentTests.test_disasters_reuse_residual_and_do_not_draw_or_touch_governance
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v test_remake_disaster_response.DisasterResponse.test_ai_once_in_player_and_observer_and_old_version_unchanged
for f in tests/test_remake_{browser_scope,map_disasters,events}.cjs; do nice -n 15 node "$f" || exit 1; done
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list --grep 'Disaster 1[.]1[12] '
```
