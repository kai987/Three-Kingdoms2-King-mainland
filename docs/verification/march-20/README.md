# March 2.0 青藏高原行軍

開發分支 `codex/chibi-zhou-yu`，對照 `1608e3b9d7dd1ceb1bba04c7b194d78fec9e25af`。開始時 main 為 `5d157e46ffd27769c218a6608f5e563e40a1cbaa`。只改新開全域的五條山路，保留普通戰役及舊全域各自的路程和存檔識別。三幅介面概念圖不打包。

## 地形和規則

路徑沿用[高原據點的設計假說](../plateau/README.md)。以 208 年 10 月的城池座標與全域道路折點為輸入，每條路按球面段長等距取 101 點。對既有 Map 2.17 Terrarium 第 6 級地形瓦片做雙線性取樣，分十段取中位數，相鄰段共用端點。`profiles.txt` 依道路原方向記錄，單位為米。最高值是最高一段的中位數。遊戲離線讀常數，不請求地形服務。

| 雙向山路 | 舊日數 | 新日數 | 已含過橋日 | 分段最高值 | 載量上限相對基準 |
|---|---:|---:|---:|---:|---:|
| 西平—湟中羌 | 7 | 7 | 1 | 2913 | 75% |
| 湟中羌—梁燒羌 | 16 | 19 | 0 | 3400 | 75% |
| 梁燒羌—鄯善 | 113 | 142 | 0 | 4236 | 65% |
| 于闐—象雄 | 64 | 144 | 1 | 5694 | 45% |
| 象雄—呾叉始羅 | 95 | 166 | 2 | 5437 | 45% |

速度、適應、折損和載量均為遊戲調校值，無史實傷亡率或個人醫療預測含義。海拔自 2500、3500、4500、5000 米逐級減速，五檔相對普通山路速度為 100%、85%、65%、45%、30%。按各段耗時相加後向上取整，再加原有橋日。短程可能取整到相同日數。既有載量規則按最窄路段限載，行程拉長時沿用每日耗糧與貨損。未獨立模擬牲畜。

- 軍隊與運輸隊由同一每日補給入口處理，玩家與觀戰共用。各高原路段每完成十個標準行軍日及末段尾數結算一次。每日用糧和沿岸襲擾之後，按到達該進度時的現役兵力整隊取整，再分攤到帶兵武將。停滯不重扣。時鐘與收據一同存入，讀檔重算進度、編制、扣兵結果及次數。
- 適應以該段起點及段內累積行軍日估算，不保留跨行程居住史。結算日遇雪減速且口糧權重升高時，折損率上浮 25%，當日缺糧另上浮 50%，兩者相加。預覽以正常天候、一萬兵為樣本，實際人數有取整差。暫時不適影響普通攻擊和反擊的有效兵力，十日內衰減，戰場按戰鬥輪次推進。該部分不計入永久折損。
- 策略 AI 按預期到達兵力判斷，運輸應急選路納入高原風險。路段進度表只依賴固定地形、方向與天數，整條路的快取鍵保留路段順序。當次補給批次按行程報價重用表，改道或換批次重取。兵力、天氣、缺糧與實際進度每次讀取現值。

## 驗收

明確門檻為五條路的日數及橋日逐條一致、其他道路零差異、舊版識別逐個吻合、208 年 10 月種子 3127 的玩家與觀戰首旬均減 5 人、中途存讀數據相等、重複處理零額外扣兵、非法收據全部拒絕。運輸例只在測試內將象雄設為己方。靜態網頁以單個 Chromium 驗證地圖與出征確認步驟均顯示高原提示，取消返回且無頁面例外。未做全量 CI、行動裝置、多年經濟平衡或全線實際行軍測試。

首次瀏覽器腳本停在選將畫面，補上選將與下一步。首次戰鬥測試發現第 19 日抵達後的 1% 不適被提前捨去，改為恢復期內向上取整。兩次初試均不計入最終通過數。

## 復驗

從儲存庫根目錄執行。需 Python、NumPy、SciPy、專案網頁建置相依套件、Node、Playwright 和 Chromium。首次取樣加 `--fetch` 下載公開瓦片並核對 `game/map-source/extent-tiles.sha256`，已有快取可移除該參數。

```sh
set -e
export PYTHONPATH=source:tests
mkdir -p build
d=docs/verification/march-20
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$d/survey.py" --fetch > build/march20-survey.txt
cmp "$d/profiles.txt" build/march20-survey.txt
python3 -B "$d/catalogs.py" > build/march20-catalogs.txt
cmp "$d/catalogs.txt" build/march20-catalogs.txt
python3 -B -c 'from tools.ci.run_campaign_tests import load_registry; load_registry()'
python3 -B -m unittest -v test_remake_plateau_march test_remake_world_campaign test_remake_coastal_passage test_remake_march_preview test_remake_march_supply test_remake_route_hazards test_remake_hazard_marches test_remake_transport_capacity test_remake_winter_forecast test_remake_strategic_ai
python3 -B game/build_web.py --output build/web
unzip -p build/web/runtime/python.zip source/remake/plateau_march.py | cmp - source/remake/plateau_march.py
cmp game/app.js build/web/app.js
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config "$d/playwright.config.mjs" --workers=1
```

## 本輪結果

Python 3.13.16 的 154 項測試全部通過，含 9 項高原專項。`results.txt` 保留專項名稱、整組總數、靜態包摘要與 Chromium 實測。Node 24.22.3 的桌面版操作通過 1 項，壓縮包內的高原模組及網頁 app.js 逐位元組比對相同。`catalogs.txt` 每列依序為劇本、開放據點數、路線總數、變更路線數、舊全域與新全域 SHA-256。29 個劇本全部配對成功，各有 5 條路變動，無未配對樣本。

于闐國主 1850 兵連續兩旬降到 1845、1818，讀取緊湊存檔後不變。觀戰首旬同為 1845。模擬運輸隊護衛 950 兵降至 947，500 糧存餘 453。湟中羌到梁燒羌的短途實測進入戰鬥，抵達時的不適在恢復後歸零。舊版于闐出發存檔繼續使用 64 日行程。
