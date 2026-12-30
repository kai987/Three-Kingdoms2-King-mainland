# 復礦與城池人力簿驗收

對照取自開發分支 `codex/mines-saltworks` 的 [a1142b22](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/a1142b2277f9e19d6dd692f99e7d7f0228572406)，當時開設一律 60 金，即時建成。新分支 `codex/mine-reopening-labor` 在第八階段內加入[分檔復建、逐旬工糧及人力調用](../../production-trade/minerals.md)。普通及全域沿用原有場址，不改 GIS、礦藏容量、月採收單價、劇本初始人口及第三至第七階段規則。舊版的即時開設驗收請切換至對照提交復算。

驗收僅判定人力、資糧、庫存及進度能否逐筆核對，沒有測定數十年後物價、缺工和軍備平衡。第八階段維持預設關閉。

## 對照條件與結果

| 檢查 | 門檻與觀察 |
|---|---|
| [雙地圖開局](openings.txt) | 29 份主劇本與 279 年 11 月追加劇本，各跑普通與全域。60 組全部配對。普通 4,270 筆，全域 6,580 筆，每一城各項人數非負，加總等於常住人口。每局 47 或 58 處全數停產，無預扣。讀取視圖及壓縮存檔往返不能改動存檔 |
| [工程與人力測試](../../../tests/test_remake_mining.py) | 洛陽 580 金、530 糧可啟動荒廢舊礦，任一少 1 即拒絕。連續 15 旬，每旬重呼結算，人力只彙整一次，工程只推進一旬。耗工糧 360 與開採糧 10。人口降至 5,900 時待工 590、缺 10，工程不動。停工釋出人員，同旬可改派 |
| 水軍、商隊、屯田 | 餘力 19 不可編 20 名水手。水軍 20、趕牛 14、運輸 16、民屯 500 合計 550。卸編、收隊與改軍屯後餘力回復。海鹽換兩批銅礦，買賣雙方分別佔用 15、20 人，交割後釋出。賣方若只餘 19 人，不得報價 |
| [換旬與重讀](turns.txt) | 208 年十月吳，玩家及觀戰兩組各換 11 旬。丹陽銅陵施工 6 旬用 300 人，第 7 回合已建成，採量仍為零。第 10 回合有一批原礦，第 11 回合有礦工 120 及冶工 100，第 12 回合有一批成品且只消耗一批原礦。兩組月採收入口各 3 次。軍政與人口演變可不同，對照的是產業結果 |
| 易主 | 184 年二月漢另換 3 旬。第 4 回合洛陽易主，停工並保留剩餘 10 旬，無產出。達成易主條件即停止，不計入完工配對。每組最多 420 次操作，無一觸限 |
| [雙語實機](browser.txt) | Chromium 桌面 1536 × 930 與窄畫面 440 × 820。184 年漢從物產點入鐵生溝，確認畫面含金、人、日、糧。常住 203,100，可調 20,310 降至 19,710，停工與復工逐項還原。人口頁與生產頁一致，日文工程欄無水平溢出。頁面例外 0 |

[洛陽施工](work.jpg) · [人口簿](population.jpg) · [日文窄畫面](work-ja.jpg) · [自動測試輸出](tests.txt)

初驗時，舊版即日建成的測試無法再直接驗收冶煉、枯竭及擴建。現先驗收工期再檢查後續動作。瀏覽器腳本初次未展開進階設定，已改由實際入口進入。洛陽的工程斷言依荒廢檔檢查 12 旬，丹陽依新礦檔檢查 6 旬。修正後將開局及逐旬腳本各執行兩次，兩份文字紀錄均逐位元組相同。

## 復算

從本提交的專案根目錄執行。使用 Python 3.13.16、Node 24.18.0 和鎖檔中的 Playwright。開局與逐旬使用種子 18402、農政 5、官牛運輸及產業 8。逐旬另固定戰鬥規則為 536，依照腳本在需要時重新委任監造。驗收讀取既有劇本、規則和場址表，不須下載外部礦產資料。

```sh
set -e
d=docs/verification/workforce
mkdir -p build/workers
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$d/openings.py" > build/workers/openings.log
diff -u "$d/openings.txt" build/workers/openings.log
python3 -B "$d/turns.py" > build/workers/turns.log
diff -u "$d/turns.txt" build/workers/turns.log
(cd tests && python3 -B -m unittest test_remake_mining test_remake_industry test_remake_strategy test_remake_strategy_lab test_remake_command_books test_remake_production_trade test_remake_locales test_remake_message_locales test_remake_browser_runtime test_remake_logistics test_remake_regional_market test_remake_winter_agriculture)
for name in command_books order_confirm strategy map_topics map_survey
do
  node "tests/test_remake_$name.cjs"
done
npm ci --prefix tools/browser-tests
tools/browser-tests/node_modules/.bin/playwright install chromium
python3 -B game/build_web.py --output build/workers/site
python3 -m http.server --bind 127.0.0.1 8946 --directory build/workers/site &
server=$!
trap 'kill "$server"' EXIT
node "$d/browser.cjs"
```

瀏覽器實測截圖原檔寫到 `build/workers/`，歸檔圖由 macOS `sips -s format jpeg -s formatOptions 88` 轉存。檢核以人數、文字與版面斷言為準，日期、字型、測試耗時與動態畫面不作跨機逐像素比對。
