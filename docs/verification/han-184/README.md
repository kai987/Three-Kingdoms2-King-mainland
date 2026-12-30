# 中平元年二月的管治與地圖題名

開新局後在「勢力一覽」按管治類別篩選，再按城名可定位。開局預覽、城池提示、跳轉選單與實局共用標示。地圖以實際控制者優先，易主便撤下原有的地方管治。舊局沿用原來的軍事歸屬，讀檔不改寫開局。

[逐城對照](seats.tsv)按核心圖（world 0）、全域圖（world 1）排列。district 取地圖郡域資料，seat 是開局城名，例如清河一欄在本期顯示甘陵。previous 和 military 是改動前後的軍事控制者，administration 是開局管治，local_title 是未編入軍事勢力時的地圖名稱。

| 開局管治 | 核心圖據點 | 全域圖據點 | 劇本處理 |
| --- | ---: | ---: | --- |
| 朝廷直轄 | 7 | 7 | 河南、河內、河東、弘農、京兆、左馮翊、右扶風 |
| 地方漢官 | 108 | 108 | 漢軍在司隸外的據點、地方軍政首領及按州標示的自治郡 |
| 地方義軍 | 2 | 2 | 涿郡劉備、下邳孫堅 |
| 黃巾占領區 | 8 | 8 | 潁川、南陽、渤海、東郡、沛、平原、安平、甘陵 |
| 獨立部族 | 4 | 81 | 核心圖含高句麗、烏桓、朱崖、夷洲。全域另含西河南匈奴及 76 處域外政權據點 |
| 未建城 | 1 | 1 | 呂宋保留可設城地點，不列入五種管治 |

全域圖的獨立類是合併篩選，列內另標「域外政權」，不表示所有王朝皆屬部族。全域西河改由南匈奴控制，西域長史府列地方漢官。數字按據點計，一個勢力可以分屬幾類，例如漢廷在洛陽直轄，在廣陽經地方漢官治理。

## 史料與取捨

- [《後漢書·郡國志一》](https://zh.wikisource.org/wiki/後漢書/卷109)列司隸所轄七郡。本作以此作為核心直轄圈。河南、京兆原已屬漢，另五處由軍事中立改屬漢。這是劇本的指揮範圍推定，郡國志本身沒有提供當月駐軍實控圖。
- [《後漢書·孝靈帝紀》](https://zh.wikisource.org/wiki/後漢書/卷8)二月記安平、甘陵響應，四月才記廣陽黃巾殺刺史郭勳、太守劉衛。兩個響應區在二月開局歸張角，廣陽仍屬漢。區域響應不等於全郡每縣陷落。[皇甫嵩傳](https://zh.wikisource.org/wiki/後漢書/卷71)有廣宗戰事及鉅鹿太守郭典參戰，故不據張角籍貫把整個鉅鹿郡交給黃巾。
- [《三國志·先主傳》](https://zh.wikisource.org/wiki/三國志/卷32)和[《孫破虜討逆傳》](https://zh.wikisource.org/wiki/三國志/卷46)載聚眾起兵、募兵討賊。義軍據點表示遊戲中的集結地，並未假定兩人已經割據全郡。沿用既有軍事角色和部分後設城址，包括武威的馬騰，分類不證明人物當月已就任該地官職。
- [《三國史記·故國川王》](https://db.history.go.kr/ancient/level.do?levelId=sg_016_0030_0010)記男武為王名。原地圖對高句麗優先取君主欄，現以政權名「高句麗」標示。域外勢力及烏桓亦同。地圖取短名，如目支國寫目支，安息帝國寫安息。國內城、君主、列傳和正式國號保留原文。

核心圖的軍事中立點由 100 減至 93，其中 90 處分州標為地方漢官，另有兩處海島部族和一處未設城地點。全域由 99 減至 92。自治郡保留本地庫藏，沒有新增可操作的州級軍團、稅收合併或外交關係。地圖依州分色，仍按原有地圖區界繪製。此輪未驗證長期戰局平衡。

## 驗收

- [凍結條件](plan.md)與[兩圖逐期結果](compare.tsv)。30 篇共 60 組配對，未配對 0。184 年兩圖各 7 處軍權變化，逐城金、糧、預備兵、在籍武將以及全局初兵相同。新舊兩版各兩份存檔匯入後再匯出相同。其餘 58 組目錄識別未變。
- [題名與開局比對](names.txt)涵蓋 10,850 筆預覽與實局城主、2,391 筆勢力題名，另以 1,745 筆域外題名替換君主欄複驗。高句麗與烏桓另有實際改派在籍武將的回歸。篩選前後遊戲狀態相同。首輪全域漏列使用獨立編號的西河，補入後兩種語言均為 206 處已建據點。
- [網頁建置](build.txt)記錄建置時的父提交與工作區內容摘要。[瀏覽器輸出](browser.txt)、[繁中篩選](filter-zh-Hant.jpg)、[日文窄屏](narrow-ja.jpg)涵蓋兩種語言、核心與全域預覽、全域實局和五種篩選。實機採 1440 × 930 和 430 × 830。
- [65 項戰役與路網測試](python.txt)、[42 組地圖回歸](maps.txt)、[選單互動](preview.txt)均通過。修改地圖顯示後，路網來源檢查偵測到摘要改變，重建[津橋清單](bridges.txt)後僅 map-realms.js 的 SHA-256 變動，653 段、287 橋及實際交叉資料不變。
- 地圖沿用同一批次的城主、標題與本據資料，逐城查表，開局版本、地圖範圍、語言、城主或題名改變時重取。篩選只操作本次一覽的列，不執行換旬、結算、尋路或修改軍權。

## 由根目錄復算

使用 Python 3.13.16、Node 24.18.0、專案測試依賴及 tools/browser-tests 的 Playwright 1.64.1 和 Chromium。舊版程式要從封存的 source 目錄載入。腳本會拒絕誤用新版開局。先在本版乾淨工作區驗證檔案，再重建樣本。

```sh
set -e
d=docs/verification/han-184
b=build/han184
shasum -a 256 -c "$d/SHA256SUMS"
mkdir -p "$b/base"
git archive a8b216b65ae7a138e78204b709c0b1020640df24 source | tar -x -C "$b/base"
test -e "$b/base/game" || ln -s "$PWD/game" "$b/base/game"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$PWD/build/m325/node_modules"
PYTHONPATH="$b/base/source:build/m410/packages:build/m411/packages" python3 tools/han-184/baseline.py
shasum -a 256 -c "$d/baseline.sha256"
python3 tools/han-184/check.py
node tools/han-184/names.cjs
node game/build_map_bridges.cjs --passages
git diff --exit-code -- game/config/route-passages.json "$d/compare.tsv" "$d/seats.tsv"
python3 -m unittest test_remake_han_court test_remake_youzhou test_remake_world_campaign test_remake_songjian_luxing test_remake_dated_events test_remake_route_render_source
node tests/test_remake_preview_factions.cjs
bash tools/map-545/check.sh
python3 game/build_web.py --output "$b/site"
python3 -m http.server 8971 --bind 127.0.0.1 --directory "$b/site" >"$b/server.log" 2>&1 &
server=$!
trap 'kill "$server"' EXIT
curl -fsS --retry 5 --retry-connrefused http://127.0.0.1:8971/ >/dev/null
node tools/han-184/browser.cjs
```
