# History 2.1　天下歸晉

從史實組選「279 年 11 月・天下歸晉」。可操作司馬炎、孫皓、郭馬，也可觀戰。一般地圖 159 城，全域 213 城。晉方開局可在「歷史抉擇」決定是否東征，再決定是否由賈充統籌。取消視窗仍能重選。推到當月下旬未選時，非死亡、非投降事件沿用原有的史實處理。

## 兵力、史料與推定

[《晉書》武帝紀](https://zh.wikisource.org/zh-hant/晉書/卷003)記載咸寧五年十一月的六路與總兵力二十餘萬。[羊祜傳](https://zh.wikisource.org/zh-hant/晉書/卷034)記伐吳規畫。[賈充傳](https://zh.wikisource.org/zh-hant/晉書/卷040)記大都督與副手楊濟南屯襄陽。開局取 21 萬，以下出發城和兵數是為配合地圖與每將兵額所作的推算。其餘留守、在野和城防也屬劇本配置。

| 主將 | 史載方向 | 遊戲集結城 | 配兵 |
|---|---|---|---:|
| 司馬伷 | 涂中 | 廣陵 | 30,000 |
| 王渾 | 江西 | 合肥 | 40,000 |
| 王戎 | 武昌 | 汝南 | 30,000 |
| 胡奮 | 夏口 | 弋陽 | 30,000 |
| 杜預 | 江陵 | 襄陽，含賈充、楊濟 | 40,000 |
| 王濬、唐彬 | 巴蜀順江東下 | 巴東 | 40,000 |

[孫皓傳](https://zh.wikisource.org/zh-hant/三國志/卷48)記郭馬起兵，遊戲讓郭馬據南海。既有人物庫在此時沒有可用的高句麗繼任君主，國內城採中立配置。晉沿用內部代號 wei。六路從實際駐城出發，玩家自行下令，電腦仍要滿足行軍、補給、外交及兵力條件。優先攻擊目標不保證六軍同旬出發。三月起建業事件需要東征成立、吳方仍守建業、孫皓在位、王濬在晉等條件。有晉軍取得接近據點且沒有待處理的吳軍或運輸隊，才可選擇投降。玩家可拒降。電腦控制的吳至多剩四城才會循此事件降晉。

## 追加事件

- 219 年八月起的水淹七軍依[關羽傳](https://zh.wikisource.org/zh-hant/三國志/卷36)採漢水秋汛。于禁、龐德、關羽須在相應勢力。魏可預先撤離低地，保住軍糧。按史勢會使襄陽損失三成現糧，士氣下調 20。撤防不取消原有襄樊戰事。
- [諸葛亮傳](https://zh.wikisource.org/zh-hant/三國志/卷35)的陳倉、武都陰平、祁山分別落在 228、229、231 年。姜維十一役採 240、247、248、249、250、253、254、255、256、257、262 年的分法，包含迎援與救援行動。參照[郭淮傳](https://zh.wikisource.org/zh-hant/三國志/卷26)、[陳泰傳](https://zh.wikisource.org/zh-hant/三國志/卷28)、[後主傳](https://zh.wikisource.org/zh-hant/三國志/卷33)、[姜維傳](https://zh.wikisource.org/zh-hant/三國志/卷44)。事件月份與可選期間是遊戲窗口，各次耗糧和士氣為設計值。
- [各事件資料](../../../source/remake/history_stories.py)含中日文、月窗、人物及城池條件。既有伐吳與建業結局沿用原識別碼。史書段落講述原來的結果，實際兵損、城池易手及將領生死仍由遊戲結算。虛構劇本不觸發。新增 16 幅 2172 × 724 圖，封面預覽 1672 × 941，UHD 由同一稿升頻至 3840 × 2160。原畫留在本機，雜湊見 cover.sha256 及 sources.sha256，轉檔使用 cover.sh 與 render.cjs。

## 重現

基線 codex/history-2 的 96307fd68e3cba7784f6bcc4f49965f05e4dfa5f，main 為 6868983ffacb585fd5061128a497ab6644ee991c。沿用 263 年的地圖、人員庫及規則，獨立編譯新增劇本。[來源設定](../../../game/config/supplements/279-11.json)與[編譯器](../../../game/jin_opening.py)為輸入。舊劇本要求 29 份原始位元組完全一致。初次回歸查出舊版 map-realms.js 的通行資料來源指紋過期，重跑 node game/build_map_bridges.cjs --passages 後只有這一個來源指紋改變，653 段、287 橋，過橋與通行資料無差異。

[分支結果](windows.txt)為 12 個舊劇本固定地點、時間和前置條件的 56 × 2 組測試，要求每組只觸發一次、不額外抽亂數。北伐另以未改歸屬的劇本測試，把時鐘帶到目標月份，避免改劇本開局年份造成君主已過世。[實戰續行](turns.txt)使用種子 2026，開局後連續觀戰 15 旬，每旬匯出精簡存檔、重建工作階段、讀回比對。列依序為旬序、年月日、建業歸屬、吳方城數及已決事件。建業第二旬結束後歸晉，280 年四月吳仍有 34 城。三月拒降與歸降另用固定條件驗證。未從 219 年連續模擬到 280 年。

[瀏覽器結果](browser.txt)用 Chromium 檢查本機與靜態版的 30 個選項、封面尺寸及事件圖，分別走東征節度和暫緩分支。首次本機測試遇到開場事件在點擊前才出現，已讓腳本等候並正常關閉彈窗。需安裝專案 Web runtime、Playwright 及 Chromium，在倉庫根目錄執行。

```sh
export PYTHONPATH=source:tests
shasum -a 256 -c docs/verification/history21/SHA256SUMS
python3 -I -S -B game/build_campaigns.py --check
python3 -I -S -B game/jin_opening.py --check
python3 -B game/build_history_arc.py --check
python3 -B docs/verification/history21/windows.py | diff - docs/verification/history21/windows.txt
python3 -B docs/verification/history21/observe.py | diff - docs/verification/history21/turns.txt
python3 -B -m unittest test_remake_jin_opening test_remake_history_arc test_remake_historical_campaigns test_remake_dlc_campaigns test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries test_remake_web_build.WebReleaseArtifact test_remake_dated_events test_remake_events test_remake_browser_runtime
node tests/test_remake_browser_scope.cjs
node tests/test_remake_browser_boot.cjs
node tests/test_remake_loading_cover.cjs
node tests/test_remake_events.cjs
python3 -I -S -B game/build_web.py --output build/history21/web
node docs/verification/history21/browser.cjs
node docs/verification/history21/browser.cjs --pages
```

最終回歸共 126 項 Python 測試通過，耗時 140.351 秒。上列四組 Node 檢查通過，兩個瀏覽器開局批次的登錄清單合計覆蓋 30 個劇本且無重複。只實跑了本輪的兩條瀏覽器操作路徑，未跑全部 84 個瀏覽器案例。靜態包 5,694 個檔案，內容 SHA-256 為 `92c6ef4b78b75fae8920c6ab5fc74ca093d2972096b541922002c1fa3132a8a6`。未發布。
