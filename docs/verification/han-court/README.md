# 漢廷開局與中平六年繼承

184 年二月、188 年六月的新戰役由漢靈帝劉宏領漢廷，旗號「漢」。何進仍在洛陽，兩個開局的官職分別為河南尹和大將軍。官職見[《後漢書》卷八](https://zh.wikisource.org/zh-hant/後漢書/卷8)及[卷六十九](https://zh.wikisource.org/zh-hant/後漢書/卷69)。189 年四月靈帝崩，劉辯即位。九月董卓廢少帝為弘農王，立陳留王劉協，見[卷八](https://zh.wikisource.org/zh-hant/後漢書/卷8)及[卷九](https://zh.wikisource.org/zh-hant/後漢書/卷9)。生年按本紀記齡折算，遊戲以即位年作出仕年，五維是本作設定。

## 戰役行為

* 核心與全域沿用既有 han 勢力。劉宏初始兵力為零，何進保留所部。漢廷多一名在職者，何進改按臣屬計俸，君主能力、忠誠關係與 AI 決策可影響後續戰況。190 年起的獨立劇本沿用各自開局。舊檔依目錄摘要還原原君主，不轉換戰局。
* 玩家與觀戰均在換月時由 succession_depositions.process 處理。史實壽命下，四月由劉辯接位，九月由劉協接位。靈帝所領兵力回原城，少帝被廢時仍存活。新帝入冊即完成，沿用既有繼承消息，沒有第二條出仕通知。二人不預先進入在野名單。八月何進遇害按原有抉擇處理，何進以漢臣身分參與。
* 漢廷換主、滅亡、有待決繼承或關閉壽命時，不執行這兩次指定交接。交接本身不要求董卓已入洛，也不移交城池或強制吞併。原有「董卓入洛」仍有獨立戰局條件。
* 皇帝不擔任運輸護衛，戰略 AI 將他留守。若手動出征等原因使在位者離城，或無空位容納新帝，於 189 年內後續月份再查。若靈帝直到九月或更晚才歸，直接由劉協繼位，避免同月換帝兩次。這是遊戲處理延誤的安排。每次查當下君主、在途名單與名冊，不跨指令快取。舊君不符、繼位者已登場時直接返回。
* [開局畫面](opening-zh-Hant.jpg)與[日文開局](opening-ja.jpg)使用同一立繪。人物詳情可看[靈帝](ling-zh-Hant.jpg)、[少帝](shao-zh-Hant.jpg)、[獻帝](xian-zh-Hant.jpg)。[四格原稿](portraits.png)由 OpenAI 圖像生成工具為本專案原創，供本遊戲使用。日常朝服無垂旒，容貌為想像。原稿 1254 × 1254，左上、右上、左下、右下依次為靈帝、少帝、幼年及成年獻帝。以 cwebp 1.6.0 直接裁出四張 622 × 622，不放大。獻帝自 200 年切換成年像。原稿與截圖均不列入遊戲預載。

## 復算結果

[事前範圍](plan.md)和[對照](baseline.json)涵蓋兩份索引。四份對照存檔及四份新檔均可讀回，所有原有在籍武將兵力、各城歸屬和錢糧預備兵一致。[其餘 28 個劇本](compare.json)目錄摘要不變。[靜態包](web.json)包含 30 份預覽、引擎模組及四張立繪。

188 年六月起實跑 48 旬，固定種子 18402，於 189 年三、四、八、九、十月各存讀一次。月表欄位依次為年、月、漢廷君主 ID、洛陽歸屬、君主是否在途。1196、1197、1198 依次為劉宏、劉辯、劉協。各次均跑到十月。

| 樣本 | 四月 | 九月 | 結果 |
| --- | --- | --- | --- |
| [關閉留守保護的對照](control.json) | 劉宏仍在押運 | 劉協 | 劉辯延至六月即位 |
| [漢廷玩家](player.json) | 劉辯 | 劉協 | 何進、十常侍、董卓入洛均按史事處理 |
| [核心觀戰](observer.json) | 劉辯 | 劉協 | 何進、十常侍兩事成立 |
| [全域觀戰](world.json) | 劉辯 | 曹操 | 五月戰局換主，洛陽歸孫堅。九月無對應少帝，沒有覆寫戰局 |

在倉庫根目錄執行下列命令。舊引擎由指定提交取出，劇本輸入以 SHA-256 核對。重播玩家採用既有退避策略，史事選記錄分支。瀏覽器測試需已安裝專案 Playwright 與 Chromium。原始存檔、靜態包及復算結果寫入 build/han-court。

```sh
export PYTHONPATH=source:tests PYTHONDONTWRITEBYTECODE=1
source tools/map-502/env.sh
d=build/han-court
v=docs/verification/han-court
bash tools/han-court/check-openings.sh
python3 tools/han-court/replay.py control > "$d/control.json"
python3 tools/han-court/replay.py han > "$d/player.json"
python3 tools/han-court/replay.py observer > "$d/observer.json"
python3 tools/han-court/replay.py observer world > "$d/world.json"
sh tools/han-court/portraits.sh
python3 game/build_web.py --output "$d/web"
python3 tools/han-court/check-web.py > "$d/web.json"
for name in baseline compare control player observer world web; do
  cmp "$v/$name.json" "$d/$name.json" || exit 1
done
bash tools/han-court/browser.sh
python3 -m unittest test_remake_han_court test_remake_youzhou test_remake_history_arc test_remake_historical_succession test_remake_succession_depositions test_remake_browser_runtime test_remake_ci_shards
python3 game/build_history_arc.py --check
for test in portraits portrait_eras imperial_portraits events dialogue i18n_runtime placement_ui; do
  node "tests/test_remake_$test.cjs" || exit 1
done
shasum -a 256 -c "$v/SHA256SUMS"
```

## 本次檢查

[首輪 203 項](python.txt)涵蓋幽州、史事、繼承、人物關係、家族、事件、語系、快取、戰略 AI、物流及網頁邊界。[第二輪 75 項](final.txt)覆查開局、存讀、人物靜態資產、太守與 CI 分組。[最後 62 項](last.txt)另含瀏覽器執行環境和延遲歸隊、滿城及舊檔測試。各輪有重複項。[前端檢查](client-final.txt)及[中日文瀏覽器紀錄](browser.txt)另列。首輪玩家試跑遇到戰鬥時暫停，正式復算使用專案既有的 resolve_player 完成戰鬥。全域戰時曹操接掌漢廷的訊息保留在結果中，不計作皇室即位。
