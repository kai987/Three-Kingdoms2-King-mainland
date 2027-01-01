# 外交、人物數值、觀戰與四處出海航線

開發分支 `codex/outlets75`，對照和要求見 [plan.md](plan.md)。沿用專案的地圖、存檔和戰役規則，未修改原始地形、美術或歷史人物的原始數值。

## 人物數值

戰鬥和子女能力預估原已按中性統率 50 處理缺值。人物庫、開局預覽、在局武將、文吏、家譜與婚姻列表改用同一有效統率。只處理空值，原有 0 和其他數字保留。統率不加星號，政治的估算註記仍保留。君主忠誠仍顯示橫線。未入仕文吏尚無忠誠對象，未參加戰役的人物沒有經驗紀錄，分別顯示「未入仕」和「無紀錄」。史料生卒年等缺項不補造數字。

| 30 期，種子 75 | 人物庫筆數 | 缺原始統率 | 在局人物 | 另生成文吏候選 | 缺必要數值 |
|---|---:|---:|---:|---:|---:|
| 核心 | 33,217 | 2,371 | 12,167 | 4,276 | 0 |
| 全域 | 37,857 | 6,991 | 16,807 | 6,586 | 0 |

[逐期原始結果](ratings.tsv)按劇本與地圖計數，缺原始統率者按人物 ID 去重後 236 人。開局沒有已入職的隨機文吏，另於每城生成一名候選，不儲存。人物庫查五維及體力上限，在局另查年齡、現有體力、兵力、經驗、非君主忠誠，候選查五維、體力、兵力和經驗。靜態家譜中 480 筆附能力的記錄有 22 筆原缺統率，逐一驗證有效五維。無能力資料的純史料親屬不新增數值。子女另以出生、入仕及讀檔測試核對。不是對所有歷代玩家存檔的普查。

## 外交與觀戰

- [日文外交婚](ja-match.png)中邪馬臺國主的統率為 50。[親善](ja-goodwill.png)改按可派出使者的城池之資金、兵糧或寶物現存量降序顯示，切換種類預選首城，同值保持原序。單次限額與出使資格獨立檢查，不更動軍議、交易或 AI 的城池順序。
- [預覽](zh-Hant-chance.png)使用現有命令條件，固定結果按 0% 或 100% 顯示，條件不足另標示無法執行。親善在使者到達時按當時條件結算。50% 為褐色，越高綠色越深，越低紅色越深。逐一測試 101 個整數及羊皮紙底色對比度，最低超過 4.7 比 1。聯姻與綜合交涉用相同色階作為成功率欄底色。
- 玩家檢視中同分外交感情共用使者估算，求援與交易共用當次盟友餘糧，一個盟友的出兵候選共用一次進攻路徑查詢。命令、換旬、讀檔後重建，無跨狀態快取。測試確認同旬再查可見庫存及外交變化，預覽不消耗命令書和亂數。
- [瀏覽器記錄](ui.jsonl)使用官渡全域開局，日文 1500 × 940 滑鼠與繁中 390 × 844 觸控模擬。點選吳地後下拉選中吳，重繪保留，仍為觀戰直到明確點擊接管。切換同盟使者顯示 72% 與 43%，另核對無法勸降的 0%、聯姻、綜合交涉以及三種親善庫存。測試使用本機 Chromium，沒有實體手機或幀率測量。

## 航程與相容性

以下是四個口門受調整區間的遊戲里程，不能直接代替整條城際航程。採用 [上輪試算](../bohai73/sections.tsv)的逐段係數，鎖定端點、匯合點及 GIS 河海分界，統一更新七段派生資料、冰況、畫線和 34 條運輸路線。維持原計價速度類別、港標、兩汊通道、通行條件及共用海段。既有存檔按原圖版本重播，需新開局才套用這輪里程。

| 口門 | 原來 km | 本次 km | 縮短 |
|---|---:|---:|---:|
| [淮水](outlets-huai-844.jpg) | 167.1619 | 155.4779 | 6.99% |
| [長江](outlets-yangtze-844.jpg) | 157.8733 | 147.3770 | 6.65% |
| [錢塘江](outlets-qian-844.jpg) | 181.8194 | 172.5823 | 5.08% |
| [遼水與玄菟支流](outlets-liao-844.jpg) | 195.4938 | 184.3832 | 5.68% |

[七段線形](transport.geojson)、[里程](distances.tsv)與[水面](water.tsv)可交叉核驗。GIS 18 組及四季核心、全域、16 像素近景 48 組均未取到陸格，局部四鄰連通。新線距陸格至少保持原值與 2 格之間的較小值。實裝包以 1580 和 844 像素寬分別核對核心、全域，另關閉道路取樣。569 條道路的既有驗收腳本仍列出第 480 號路約 0.02069 地圖單位的岸邊例外，低於原有 0.021 門檻，本次未改道路或水體。

[時間配對](timing.tsv)按 30 期、兩地圖、雙方向、12 個出發月計算。3,312 組有向行程共 39,744 筆月份配對，17,698 筆不變，11,332 筆少一天，8,074 筆少兩天，2,640 筆少三天。無延長。另有 [384 組未啟用](skipped.tsv)，未納入雙方向及月份展開。這是當月規則的航程試算，未模擬途中動態事件。

## 驗證與重現

[檢查記錄](checks.txt)保留分批執行結果，各批有重複測項，不能相加。首次驗證發現手機觸控可能轉選鄰城，已在觸控起點保留實際領地。測試曾因開局預覽未退出、單一使者無法配對、關路畫面轉用 SVG、快取測試載入範圍與舊橫線斷言停止，已修正並重跑。包在工作樹提交前構建，記錄內 commit 為對照版本，另逐檔核對實裝內容與 [SHA-256](SHA256SUMS)。

在儲存庫根目錄，使用專案既有地圖依賴、Rust 行軍核心、Chromium 和遊戲資源。

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
source tools/map-502/env.sh
export PYTHONPATH="$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export NODE_PATH="$PWD/tools/browser-tests/node_modules:$NODE_PATH"
mkdir -p build/outlets75
shasum -a 256 -c docs/verification/outlets75/SHA256SUMS
python3 tools/gis/physical.py before
python3 tools/outlets75/compile.py --check
python3 tools/map-555/compile.py --check
python3 tools/bohai73/compile.py --check
python3 tools/outlets75/water.py
python3 tools/outlets75/timing.py
python3 tools/punjab/check.py --roads
python3 tools/map-555/audit.py
python3 tools/gis/physical.py after
python3 tools/outlets75/ratings.py > build/outlets75/ratings.tsv
diff docs/verification/outlets75/ratings.tsv build/outlets75/ratings.tsv
python3 -m unittest test_remake_diplomacy test_remake_bohai test_remake_terrain_fields test_remake_historic_roads test_remake_survey_march test_remake_coastal_ice test_remake_households
python3 -m unittest test_remake_diplomacy test_remake_battle_command test_remake_generated_officers test_remake_civil_staff test_remake_civil_staff_campaign test_remake_officers test_remake_lineage test_remake_view_transport test_remake_city_preview test_remake_households
bash tools/map-545/check.sh
for name in diplomacy_ui strategy civil_staff lineage officer_choices officer_controls officer_selection realm_management map_bohai map_navigation map_render_cache library_status placement_ui portraits capacity_ui
do
  node "tests/test_remake_$name.cjs"
done
bash tools/outlets75/ui.sh
python3 -I -S -B game/build_web.py --output build/outlets75/site
bash tools/outlets75/maps.sh
```
