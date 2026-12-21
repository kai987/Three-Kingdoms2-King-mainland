# 全域戰役的貴霜據點與選單驗收

基準為 `1dfa9c29eb00169b2bc20356a2340a0f788c3193`，沿用歷史劇本封面分支。這次在 `codex/menus-kushan-atlas` 驗收，不變更回合階段與消耗規則。沒有線上帳號、合併或部署操作。

## 史料與取捨

[華盛頓大學的拉巴塔克銘文解讀](https://depts.washington.edu/silkroad/exhibit/kushans/essay.html)列出迦膩色迦時的娑枳多、憍賞彌、華氏城、瞻波。[《伊朗百科》](https://www.iranicaonline.org/articles/kushan-dynasty-06-archaeology-india/)另有印度境內貴霜考古資料。城址選點、分區、兵糧、守臣、道路與全部劇本沿用貴霜歸屬均屬遊戲推定，不能從銘文推得每年都實控六城。新增八幅正面守臣像為生成插畫。各城沿用貴霜本地文吏池。

青海可接續既有西平城、184 年涼州起事及既有人物麴演。[《後漢書·西羌傳》](https://zh.wikisource.org/wiki/後漢書/卷87)記湟中羌參與起事，[《三國志·蘇則傳》](https://zh.wikisource.org/zh-hant/三國志/卷16)有湟中、梁燒諸羌與西平麴演叛亂。建議以聚落或限時事件建模。西藏阿里的[故如甲木與曲踏墓地](https://www.xizang.gov.cn/xwzx_406/bmkx/201812/t20181216_20407.html)及[公元三至四世紀人群研究](https://www.ivpp.cas.cn/cbw/rlxxb/xbwzxz/202008/t20200827_5677885.html)可供象雄文化區參考。未確定同時代王名、王都與疆界。兩地本輪只做史料評估。

## 門檻與實測

- 29 個劇本逐一用貴霜開局，種子 3127。全部增加 51 座據點，總計 181 至 205 座。六城各兩名武將，全部通過存讀往返，沒有未配對樣本。openings.txt 每列依序為劇本、總城數、基礎及全域目錄 SHA-256。
- 新局保留 42 個地方勢力。刪去新局的秣菟羅至耽摩栗底直達邊，增加七段陸路。71 條現役雙向路線，1 條舊檔專用。第 1 至 3 版全域存檔仍按對應路網載入。第 4 版沿用同一地理快取生命週期。邊界曲線只影響顯示，兩側共用曲線。測試逐格核對分區、不重疊、城址、面積，另用對角階梯檢查內段控制點共線。
- 65 項 Python 測試、10 組 Node 檢查與兩個地圖產物檢查通過。208 年赤壁劇本實測 193 區。Chromium 連本機服務及本機靜態包各跑一次，1380 與 390 寬度均通過指令頁籤、設定及取消檢查。主君框 32 × 40，名冊 28 × 35。方圖等比例裁左右，原始檔保留。首輪發現戰報標題和城市頁籤對比不足，調整後複驗。未執行完整 CI 或跨瀏覽器驗收。
- 本機靜態包 5,605 個檔案，內容 SHA-256 為 `8c6486f3c74ea5ec62397b4e0b03a366f010fa5aac2273644e2068e681538139`。建置時 HEAD 為上述基準，重建時用相同 GITHUB_SHA。瀏覽器腳本需要 Node 可解析 playwright，並已安裝 Chromium。

## 從專案根目錄重現

```sh
set -e
export PYTHONPATH=source:tests
d=docs/verification/menus-kushan
mkdir -p build/menu-atlas
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B game/build_world_chart.py --check
python3 -B game/build_land_chart.py --check
python3 -B -m unittest test_remake_world_campaign test_remake_diplomacy test_remake_web_build.WebBuildBoundaries
for suite in map_realms world_chart map_extent map_geography map_people diplomacy_ui portraits civil_portraits command_books audio_commands
do
  node "tests/test_remake_$suite.cjs"
done
python3 -B "$d/openings.py" > build/menu-atlas/openings.txt
diff "$d/openings.txt" build/menu-atlas/openings.txt
node "$d/browser.cjs"
GITHUB_SHA=1dfa9c29eb00169b2bc20356a2340a0f788c3193 python3 -I -S -B game/build_web.py --output build/menu-atlas/web
node "$d/browser.cjs" --pages
```
