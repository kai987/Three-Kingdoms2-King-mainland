# 礦場、鹽場與工坊驗收

[操作與史料](../../production-trade/minerals.md) · [產地輸入](../../../tools/minerals/sites.csv) · [未配對](../../../tools/minerals/unmatched.csv) · [檔案校驗](SHA256SUMS)

本輪以開發分支 `codex/han-realm-market-atlas` 的 `5550f5f0f4a77cf7a84364ca038841025a5ffdca` 為對照，保留現有地形、疆域、三至七階段與存檔入口。對照組用第七階段，實驗組用第八階段。門檻是技術可用、原有入口相容與可逐筆核帳，沒有長期糧價、軍備供需或勝率的准入結論。第八階段維持選用。

## 驗收項目與結果

| 項目與門檻 | 結果 |
|---|---|
| 60 個候選逐一歸檔。上圖者在 30 期 GIS 全須有陸格與轄區，入口偏移最多 3 個等距圓柱投影地圖單位 | [58 × 30 共 1,740 次](survey.txt)，未匹配 0。11 處入口微調，最大 2.15。另兩處候選鹽瀆、扎瓦爾留在未配對檔，未進遊戲 |
| 每劇本普通及全域開局各一次，場址集合吻合，無開局虛增鐵鹽，壓縮存檔往返逐位元組一致 | [60 組通過](openings.txt)。普通每局 47 處、34 至 35 城，全域每局 58 處、44 至 45 城 |
| 同月只採一次，預覽及採收各掃一次運單，滿倉或未入庫不減儲量。易貨雙方不提前入帳，重詢不得再賣已出貨的庫存 | [單元及整合案例](../../../tests/test_remake_mining.py)涵蓋全部 58 處、尾批、同城競爭最後倉位、預留、易主、監造、鐵製農具、海鹽換銅礦、存讀及委任。交易試驗預置一批海鹽並開採兩批銅礦 |
| 208 年十月吳，玩家、觀戰接手均須在第六回合達成一次開採、一批消耗、一批銅材，過旬重讀存檔；184 年二月漢另驗易主 | [逐旬紀錄](turns.txt)中丹陽兩次均達標。觀戰途中監造離城兩次，接手另委在城人員。洛陽在首次採收前落入黃巾，鐵生溝停工，產量 0。後者只作易主案例 |
| 所有原有戰場與編號保持，新增擴展區都能載入 | [相容性檢查](compatibility.py)移除增量後重建原檔 SHA-256 相同。原 240 份地形、335 個戰場不變。州胡、印度、絲路 9 座據點新增 270 筆年代綁定 |
| 網頁須能定位、篩選、開工、停復工，查圖無寫入，瀏覽器無頁面錯誤 | [Chromium 紀錄](browser.txt)驗全域 58 處、10 個品類、6 處遺址附近、44 處區域推定、8 處地質推定。普通地圖 47 處切換兩種投影再切回，入口投影還原誤差小於 0.003 |
| 既有回歸與新增測試一併通過 | [測試輸出](tests.txt)。另跑的 CI 與生產貿易組也包括礦冶，兩組件數不可相加 |

### 畫面

[產地總覽](atlas.jpg) · [全域清單](sites.jpg) · [洛陽鐵生溝定位](entrance.jpg) · [開設及預估產量](production.jpg) · [日文窄螢幕岩鹽](salt-ja.jpg)

地圖使用自繪 SVG 圖標。坑道按礦種著色，鹽田以井架、波浪及湖面分別表達，岩鹽用鹽礦坑口。點選時有金色角框。截圖為 184 年二月漢開局，桌面 1536 × 930，窄螢幕 440 × 820。原 PNG 由腳本寫到 build/mines，這裡保存 JPEG 供目視。

### 排除與重跑

早期 184 年一般戰鬥腳本碰到長戰，達到 180 條命令上限，未列為連續生產成功樣本。正式換旬試驗採 536 戰場規則，處理選位、支援、攻城、繼任及委任野戰。初跑在大宛遇缺失戰場，補錄擴展區後重跑。舊生成器因戰略線改道已無法復現既存的部分戰場，故保留 `dae82476` 的 6 條原進場線，僅在生成戰場時使用。觀戰切換時另修正新占領記錄校驗，仍核對實際城主及接手史。測試不把離城監造當成在職。這些結果不涵蓋全部劇本的長期推演。

## 復算

在本次提交的倉庫根目錄執行。使用 Python 3.13、NumPy、Node 24、專案鎖定的 Playwright 與 Chromium。開局依 [5.67 規則](../map-567/rules.json)及[共用樣本入口](../industry/sample.py)，種子 18402，農政 5、官牛商隊開啟。兩張圖的劇本清單、條件和斷言列於腳本。

```sh
set -eu
d=docs/verification/minerals
mkdir -p build/mines
shasum -a 256 -c "$d/SHA256SUMS"
node tools/minerals/survey.cjs --show >build/mines/survey.txt
python3 -B "$d/compatibility.py" >>build/mines/survey.txt
python3 -B tools/map-531/build.py --check >>build/mines/survey.txt
diff -u "$d/survey.txt" build/mines/survey.txt
for name in openings turns
do
    python3 -B "$d/$name.py" >"build/mines/$name.txt"
    diff -u "$d/$name.txt" "build/mines/$name.txt"
done
(cd tests && python3 -B -m unittest test_remake_mining test_remake_industry test_remake_strategy test_remake_strategy_lab test_remake_command_books test_remake_battle_grid test_remake_survey_march test_remake_locales test_remake_message_locales test_remake_browser_runtime)
PYTHONPATH=source:tests python3 -B -m unittest test_remake_ci_scoped_runner test_remake_ci_shards test_remake_mining test_remake_production_trade
for name in command_books order_confirm strategy map_topics map_survey
do
    node "tests/test_remake_$name.cjs"
done
```

改動產地輸入後用 `node tools/minerals/survey.cjs --write` 重建場址表，去掉參數即驗證版本庫成品。戰場日常重建使用倉庫內的地形樣本 `tools/map-531/relief.npz`。如需從本地 GIS 原始快取重新取樣，另驗 `shasum -a 256 -c docs/verification/minerals/raw-SHA256SUMS` 再用 `python3 -B tools/map-531/build.py --sample --check`。原始快取不在本次提交內，封版地形不變。

網頁檢查請在一個終端執行下列命令。另開終端分別執行 `node docs/verification/minerals/browser.cjs` 與 `node docs/verification/minerals/browser.cjs --core`。可用環境變數 MINES_URL 指定測試站。

```sh
python3 -B game/build_web.py --output build/mines/site
python3 -m http.server --bind 127.0.0.1 8944 --directory build/mines/site
```
