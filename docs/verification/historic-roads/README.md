# 歷史道路與關隘試行

開發分支 `codex/historic-road-network`。對照為 `codex/council-oil-preview` 的 `332e44b10dd7a27845a131893991cb9d510da3e3`。保留原劇本和舊檔路網。新局從「戰役規則 → 自訂規則 → 歷史道路與關隘試行」開啟，也可在網址末尾加 `#roads` 預選。經濟與兵損尚未通過長期評估，普通入口預設關閉。規則隨存檔鎖定。

## 試玩

- 234 年選蜀，進入「路網・災情 → 古道」。切換[儻駱道](screens/1440-tangluo.jpg)、子午道與祁山道，查看高亮線、沿途關隘與谷口。[手機版](screens/390-tangluo.jpg)同樣可用。各劇本只列出當期有完整線位的路線。
- 選漢中，在[軍議 → 軍情 → 關隘](screens/posts.jpg)調兵駐守興勢圍。封鎖後前往京兆，儻駱道暫停，子午道仍依自身條件通行。解除本站封鎖不消除地震、水災或其他關隘的封鎖。
- 看[合肥至濡須口](screens/1440-ruxu.jpg)的岸路、巢湖水道及長江共用段。到 263 年全域再查看[旄牛道](screens/1280-maoniu.jpg)與安上道。

## 線位、年代與推定

[道路目錄與節點](../../../source/remake/road_stations.py)共 43 條、73 處，涵蓋所列 40 條，以及孟津道、敖倉轉運道和街亭道。名稱可串接多段既有交通線。實際新增 10 條陸路分支及 1 條水陸線，重測米倉道與子午道。成都直達越巂的舊捷徑拆回經犍為的路段。其餘多數古道沿用分期城際路線。牛渚借用合肥至丹陽的陸線，節點位置按各段相對里程估計。史料用於走向和情境，現代高程、氣候與推定折點用於遊戲測算，里程不作考古定線。

| 區域 | 實裝與參考 |
| --- | --- |
| 秦嶺、巴山 | [漢台區古道資料](https://www.htq.gov.cn/hzshtqzf/zjht/lswh/201703/01718974180a46c6a060771a9df6a9fd.shtml)及[《三國志》卷三十五](https://zh.wikisource.org/zh-hant/三國志/卷35)。陳倉、褒斜、儻駱、子午分線，儻駱道整修專用。米倉只查漢中與巴西。祁山道經武都向天水，隨南安分段。 |
| 關中、中原與太行 | [商於古道](https://zhuanti.mct.gov.cn/xcszbwg2022/shanxi2/detail/2018.html)及[太行古陘](https://wenwu.hebei.gov.cn/system/2025/05/26/030344163.shtml)。武關連京兆與南陽，南鄉存在時核對通行權。八陘分列，河內至上黨可分選白陘或太行陘。 |
| 遼西、西域 | 依[武帝紀](https://zh.wikisource.org/zh-hant/三國志/卷01)沿用 207 年七月盧龍開通、傍海道停通，八月復行為遊戲界點。全域按[卷三十所引《魏略》](https://zh.wikisource.org/zh-hant/三國志/卷30)分中道、新道、南道，沿用西域駐地分期。 |
| 江淮與東南 | [呂蒙傳](https://zh.wikisource.org/zh-hant/三國志/卷54)、[賀齊傳](https://zh.wikisource.org/zh-hant/三國志/卷60)。合肥新接岸線沿原水面入長江。黟、歙列為山道節點，始新標在新都一側，另開閩越和騎田嶺分支。 |
| 南中 | [張嶷傳](https://zh.wikisource.org/zh-hant/三國志/卷43)載舊道復通與繞行安上。以張嶷任期中段的 246 年七月為遊戲界點，上旬開放並於前一旬結算通報。未另設部族談判任務。 |

## 行軍與關隘

保留十類地形分段計時與既有坡度、高程、季節、部隊和輜重規則。12 條重測陸線共 4,446.2 公里、875 段。儻駱 250.5 公里、子午 285.4 公里、米倉 256.8 公里、武關 402.6 公里。路線短不保證耗時少。這 12 條線的基礎運力百分比按 `80 − round(45 × 險道里程 ÷ 全程)` 計算，另計工程。陰平基礎值 15，常規商品及牛運排除。數值屬平衡試設。

每令 1 本命令書。駐防從所屬城扣 100 預備兵、20 金，補足 600 糧。每旬軍議結算一次，每站耗 20 糧，有兵有糧時對由該段攻入本城的守軍士氣加 3，同段不疊加。普通站容糧 1,800，斜谷邸閣、赤岸府庫、烏巢、敖倉各 6,000。可分批運入、調回或撤兵。斷路 30 金，雙方受阻 3 旬，可花 50 金搶修。關稅從實際商品運費分出一成，同筆不重複課徵。節點跟隨所屬城易主，現階段不單獨攻城或劫倉。

玩家與觀戰共用軍議結算。AI 只在所屬城遭對應路線進攻且預備兵、糧、金與命令書足夠時調防，每勢力每旬至多一處。開局建一次路目及站點索引。分期、劇本或投影切換時更新地圖，通行、所屬、駐兵與封路狀態按當前局面重讀。同旬發令後即時生效。駐兵計入全軍守恆，存檔校驗站點、所屬城、分段、兵糧與封鎖期限。

## 驗收與停止條件

| 項目 | 門檻與結果 |
| --- | --- |
| [分期](opening.json)與[勘察頁](shore.json) | 30 個劇本 × 核心、全域共 60 組，未配對 0。初始歸屬不變，四條優先路線具備，儻駱與子午不共用路段，雙向分段和誤差小於 1 米。勘察頁 30 期增補線與全域一致。 |
| [測繪](survey.json)、[分段](corridors.geojson)與[水面](water.json) | 原始封存 2,897 個物件核對一致。水陸格網逐段檢查，陸 11,289、通海 379、內流 28 個區間。9 津、3 橋，10 處通海，2 處敦煌西線內流。四季近景、核心、全域關閉道路後各檢 12 處，144 次均需四鄰連通。初次縮圖有 4 次未辨清，調整武關及西域南道過河位置後未解 0。水面、岸線和圖磚未改。 |
| 實機 | [234 全域](1440-map.json) 42 條、[234 核心](390-map.json) 39 條、[263 全域](1280-map.json) 43 條逐條選取，要求各有唯一陸線高亮與節點、濡須另有水線，關閉後清除。實際駐兵、封路並核對搶修與圖上警示。 |
| [觀戰](observer.json) | 同版僅切換道路，3 劇本 × 2 種子 × 2 組 × 12 旬，共 144 旬。6 組配對完整，12 個終點壓縮檔重讀一致。出錯、漏配或重讀不一致即停止。短期樣本未自然觸發駐防，另以 234 年漢中進攻京兆測魏軍調防且不重複扣兵。 |

下表為試行減對照的第 12 旬差額。兵損是累計值，金、糧是城池庫存，在途數為行軍隊數。234 年種子 2026 的兵損差距最大，對照 81,103，試行 93,343。未定位到特定戰鬥，不將差異歸因於單一道路。這批資料僅驗證短期運轉，不作長期經濟准入。

| 劇本 | 種子 | 兵損 | 金 | 糧 | 在途 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 184-02 | 2026 | −502 | +169 | +262 | 0 |
| 184-02 | 2027 | +5,695 | +279 | +2,996 | −1 |
| 234-02 | 2026 | +12,240 | −77 | −12,255 | +2 |
| 234-02 | 2027 | +108 | −59 | −1,289 | 0 |
| 279-11 | 2026 | +4,636 | +87 | −3,200 | 0 |
| 279-11 | 2027 | 0 | 0 | −356 | 0 |

[測試摘錄](results.txt)記錄首輪未通過的位置與重測結果。回歸涵蓋 173 項 Python 測試、120 份 JavaScript 測試、6 項構建檢查與原軍議介面的四組瀏覽器案例。調整行軍和地震封鎖顯示後，另重測其中 17 項 Python 測試、路線選項及三組古道瀏覽器案例，逐線核對往返的陸上筆畫數。

## 復算

在專案根目錄使用 Python 3.13、Node 24 及 tools/browser-tests 的 Playwright 和 Chromium。資料準備見[地形測繪](../terrain-fields/README.md)和[原始封存](../../../gis/README.md)。先比對 survey.json 內 8 個輸入的 SHA-256。測繪與驗證腳本會覆寫同名輸出，在乾淨副本重跑。截圖受字型及繪製時序影響，另按選項、路線和錯誤清單比對。兩組瀏覽器各用一個獨立本地服務，避免同一戰役被另組改寫。

```sh
shasum -a 256 -c docs/verification/historic-roads/SHA256SUMS
export PYTHONPATH=source:tests:tools/economy-balance PYTHONDONTWRITEBYTECODE=1
python3 -B tools/gis/physical.py verify
survey_python() {
  uv run --no-project --with rasterio --with opencv-python-headless --with pillow --with shapely --with scipy python "$@"
}
survey_python tools/historic-roads/derive.py
survey_python tools/historic-roads/water.py
survey_python tools/punjab/check.py --roads
python3 tools/historic-roads/verify.py opening
python3 tools/shore/openings.py
node tools/historic-roads/shore.cjs
python3 tools/historic-roads/verify.py observer
python3 -m unittest -q test_remake_historic_roads test_remake_frontier_seats test_remake_public_works test_remake_road_disasters test_remake_hazard_marches test_remake_terrain_fields test_remake_logistics test_remake_road_history test_remake_route_hazards test_remake_march_preview test_remake_transport_capacity test_remake_seismic_damage test_remake_seismic_recovery
bash tools/map-545/check.sh
python3 -I -S -B game/serve.py --port 18830 &
preview=$!
python3 -I -S -B game/serve.py --port 18832 &
control=$!
trap 'kill "$preview" "$control"' EXIT
node tools/historic-roads/smoke.cjs http://127.0.0.1:18830/ build/road-network
bash tools/council-25/check.sh http://127.0.0.1:18832/ build/road-network/final
```
