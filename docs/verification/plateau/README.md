# 青藏高原全域勢力與開場四景

開發分支 `codex/plateau-realms-covers`，基準 `d02624f2e3f44296ae2b1a5867d3395d6d2ab2d0`（menus-kushan-atlas），核對時 main 為 `6868983ffacb585fd5061128a497ab6644ee991c`。本次以既有全域第四版為對照，僅新開全域戰役使用第五版。讀入舊戰役沿用原版圖，不在途中增設勢力。

## 史料與設計界線

- [《後漢書·西羌傳》](https://zh.wikisource.org/wiki/後漢書/卷87)記湟中起事。沿用北宮伯玉等既有人物，湟中羌以湟水上游為遊戲據點。
- [《三國志·蘇則傳》](https://zh.wikisource.org/zh-hant/三國志/卷16)記西平麴演、蘇則與梁燒羌。梁燒羌暫置黃河上游。兩部定居位置、首領、疆界、五條山路及各年代的獨立建制皆為推定。
- [阿里考古](https://www.xizang.gov.cn/xwzx_406/bmkx/201812/t20181216_20407.html)與[象泉河流域研究](https://www.ivpp.cas.cn/cbw/rlxxb/xbwzxz/202008/t20200827_5677885.html)提供文化區線索。象雄暫置札達一帶，無法據此確定三世紀王都或版圖。高原三地納入現有西北高寒冬季規則。
- 麴演起事為史實劇本紀事，220 年二月至五月為遊戲窗口。西平與金城屬魏、蘇則在魏且麴演在世未仕時可觸發。玩家與觀戰共用歷史事件檢查，每次讀取當下城主與人物索引，無跨行動快取。寫入收據即完成，讀檔後不重發，不改城主、人物生死或 AI 計畫。

## 門檻與結果

- [29 個對照](../menus-kushan/openings.txt)按劇本代號匹配，第四版目錄雜湊 29/29 相同，未配對 0。固定種子 3127，三勢力各開局 29 次，87/87 正確持城、各兩名武將，精簡存檔讀回再匯出完全一致。[逐劇本結果](openings.txt)依序為代號、據點數、第五版目錄 SHA-256。
- Python 86 項通過，含事件重入、條件不符、載入、舊版目錄、冬季山路與靜態資產。Node 8 組及兩個地圖重建檢查均通過。全域追加 54 據點、45 勢力、76 條雙向路線，另保留一條舊檔路線。
- Chromium 本機與靜態版均以 1920 × 1080 驗證四張開場畫的解碼尺寸為 3840 × 2160，切換經典封面，進入 208 年赤壁全域，核對 196 分區、三方城主及首領肖像，再以象雄進入指令和名冊。兩條流程均無頁面或 HTTP 錯誤。最初腳本未關閉開場事件，修正等待與對話操作後重跑。另以 1280 × 720 主動攔截第一張細化圖，確認僅該圖改用原版。
- 靜態包於基準 HEAD 加工作區改動建置，5,635 個檔案，781,385,210 bytes，content_sha256 為 `7cfa61ac06d37ca9fe4de97927be64c2cac12d96f2700cb39830ae738d141ee0`。未執行全量 CI、長期平衡模擬或線上部署。

## 復驗

從儲存庫根目錄執行，需已安裝 Playwright 及 Chromium，並使 Node 可解析 playwright。靜態測試僅使用本機 18937 埠。

```sh
set -e
export PYTHONPATH=source:tests
mkdir -p build/plateau
shasum -a 256 -c docs/verification/plateau/SHA256SUMS
python3 -B -m unittest test_remake_world_campaign test_remake_historical_campaigns test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries test_remake_linked_weather test_remake_winter_transport
python3 -B docs/verification/plateau/openings.py > build/plateau/recheck.txt
diff -u docs/verification/plateau/openings.txt build/plateau/recheck.txt
for t in loading_cover events map_realms world_chart portraits civil_portraits map_people map_geography
do
  node "tests/test_remake_$t.cjs"
done
python3 -B game/build_world_chart.py --check
python3 -B game/build_land_chart.py --check
node docs/verification/plateau/browser.cjs
python3 -I -S -B game/build_web.py --output build/plateau/web
node docs/verification/plateau/browser.cjs --pages
```

四張原 WebP 保留。逐張依原構圖以 ImageGen 補繪細節，再由 cwebp 1.6.0 輸出 UHD 與輕量版本。實際填滿畫面所需的像素寬超過 1800 且未開啟節省流量時使用 UHD。八份 PNG 工作底稿僅保留於本機，順序和摘要見 [source-art.sha256](source-art.sha256)。具備底稿者執行 `bash docs/verification/plateau/render.sh` 即可重新編碼並逐位元組比較。實測 30/30 相同。僅具 Git 內容者可用 SHA256SUMS 核對成品並執行上述測試。
