# 漢廷國號、商路與物產圖

184 年二月與 188 年六月開局的漢廷，從劉宏在位、189 年四月劉辯繼位、九月劉協繼位，直到玩家另立繼承者，勢力名都用「漢」。君主欄、人物圖、事件與旗號沿用各自的資料。舊版何進開局保留原有顯示。此規則只適用於啟用漢廷的劇本，其他勢力與後期劇本不變。

選勢力和戰役曾分別套用 46% 與 14% 的勢力填色，且後者取消了飽和度調整。現在兩者使用同一條樣式，填色 46%、飽和度 82%、混合模式 color。選取描邊、季節底圖與縮放造成的局部差異保留。可單獨關閉「勢力色」。

## 在戰役中查看

地圖底部原有疆域、軍事、糧運、人口與災情。新增兩個唯讀專題。切換後選最右側的一覽按鈕，在「地圖顯示」選擇指標，點城名即可定位。

| 入口 | 顯示內容 |
| --- | --- |
| 商路 → 貿易一覽 | 區域市場每千糧買賣金額與現貨，藍低橙高。玩家查己方，觀戰查全域。未啟用區域市場的舊局不虛構報價。 |
| 在途貨物 | 區域購糧、官牛、實物交易與易貨。色塊標出發送與接收城，清單按運單列節點。等待和折返另標。已完成的貨物不重計。 |
| 工坊月供、邊境互市 | 既有月供約定及已設互市。供貨約定不保證通行或當月成交。 |
| 物產 → 物產與礦產 | 查看原有工坊特產、原料、牛源、馬產及各項工藝。全覽用簡稱，清單列完整名稱。 |
| 鐵材與鹽 | 藍色標記鐵材，黃色標記鹽。兩者皆為城級產地，鹽未細分海鹽、井鹽或岩鹽。遊戲尚無獨立金銀銅礦、礦脈座標、蘊藏量或採掘量。 |

[漢廷開局](han.jpg) · [市場清單](market.jpg) · [日文全屏鐵鹽圖](minerals-ja-full.jpg) · [窄屏鹽產地](mobile-ja.jpg)

## 184 年二月全域

[207 城逐城表](cities-184.csv) · [全劇本計數及輸入摘要](coverage.json)

| 經濟區 | 原有工坊 | 地域生產與優勢舉例 |
| --- | --- | --- |
| 遼東、西北 | 馬匹 | 皮革，部分城有軍馬、耕牛 |
| 河北、關中 | 鐵器 | 鐵材，擅長農具、霹靂車 |
| 中原 | 農具 | 鐵材、絲帛，擅長農具、霹靂車 |
| 漢中、巴蜀 | 木材、絲帛 | 木材、連弩、木牛與流馬。成都、雒城、犍為另有鹽與蜀錦優勢。南中部分城有藤材與馬產 |
| 荊襄、江東 | 木材、絲帛 | 木材、造船，江東另有絲帛 |
| 江淮 | 鹽 | 壽春、廬江、合肥、廣陵都有木材與鹽 |
| 荊南 | 茶葉 | 茶葉、木材，部分城有馱馬 |
| 嶺南、海外 | 香料 | 嶺南有木材、藤材，合浦、交趾、南海另有香料。海外依城另有畜產 |

各類可以重疊。皮革 74 城、木材 60 城、香料 49 城、鐵材 46 城、絲帛 44 城、藤材 16 城、鹽 7 城、茶葉 4 城。牛源 63 城，馬產 46 城，其中 31 城軍馬每季上限 3 批、9 城軍馬 2 批、6 城馱馬 1 批。造船有優勢的城共 15 座。

產地代表潛力，能否下單還取決於遊戲規則、資金、設施、技術、史實年代、存量及通行條件。「農政試行」③ 開放牧場，④ 開放地域生產與工坊，⑤ 開放造船場與船隊。藤甲限假想劇本。此版保留原有預設值、價格與收支算法。

## 驗收與復算

對照為開發分支 `3d3768c104ddfe50ef87518e208e78b6ae27e4bb`，查核時遠端 main 為 `022aac8b60ace8cbc43a5783c0887edc22bbf4d4`。沿用[漢廷繼承驗收](../han-court/README.md)。本輪只調整勢力顯示與專題圖，不重建 GIS 或更改存檔格式。

- 以兩份可玩目錄為準，30 劇本各查核心與全域，60 組共 10,850 個開局城次，產地與現有規則逐城比對，缺失及差異皆須為零。地理索引重建時清除目錄快取，每份目錄每城只讀一次產地規則。產地不攜帶庫存或交易權限。
- 每個新快照或不同投影、活躍城池集合重建顯示資料，切換專題和篩選沿用同批資料。區域訂單按運輸隊編號關聯當前貨量，實物易貨分別列出雙向貨批。測試涵蓋同旬價格變動、隱藏敵方資料、已送達、改道、等待與觀戰。繼承測試同月重複觸發兩次，兩位繼承者各建立一次。
- Chromium 靜態版固定全域 184 年二月、玩家漢、種子 18402、原有糧產。選單與實機均有 9 個「漢」標籤，填色參數須相同，關閉時不透明度為零。16 個己方市場、鐵鹽 53 城逐項比對。切換與定位前後戰役狀態序列化一致。全屏及 360 至 1536 像素五種視窗寬度檢查工具列，允許最多 1 像素捨入差。[實機記錄](browser.json)
- 初次檢查包含三個待處理項目。驗收腳本改讀正式目錄以排除 index.json 並納入 279 年補充劇本，改等候開局事件並逐一關閉，繁體詞表以原生成器補齊 6 條缺項後重跑。首次圈標在密集城池互相遮擋，最終改為按共用城界填色。實機樣本沒有在途訂單，混合貨物與觀戰可見性另以固定資料回歸。未進行長期經濟平衡測試。

[回歸記錄](results.txt)包含 220 項 Python 測試與地圖、語言、策略及瀏覽器客戶端檢查。CI 閘門測試刻意修改臨時檔案來驗證摘要校驗失敗，該項預期輸出為 `observation: FAILED`，套件最終結果為 OK。

在專案根目錄執行。靜態建置與瀏覽器需按專案 Web 驗收環境安裝相依項。

```sh
shasum -a 256 -c docs/verification/han-atlas/SHA256SUMS
python3 -B docs/verification/han-atlas/coverage.py
cmp build/han-atlas/coverage.json docs/verification/han-atlas/coverage.json
cmp build/han-atlas/cities-184.csv docs/verification/han-atlas/cities-184.csv
PYTHONPATH=source:tests python3 -B -m unittest test_remake_industry test_remake_han_court test_remake_historical_succession test_remake_succession_depositions test_remake_regional_market test_remake_grain_market test_remake_view_transport test_remake_http_server test_remake_map_military
PYTHONPATH=source:tests python3 -B -m unittest test_remake_locales test_remake_message_locales test_remake_strategy test_remake_ci_scope test_remake_ci_gate
for test in map_topics map_military map_people map_grain map_realms map_survey browser_client i18n_batches i18n_runtime strategy
do
  node tests/test_remake_$test.cjs || exit 1
done
python3 -B game/build_web.py --output build/han-atlas/site
python3 -m http.server --bind 127.0.0.1 8943 --directory build/han-atlas
```

另開終端機執行 `node docs/verification/han-atlas/browser.cjs`。截圖與記錄輸出至 `build/han-atlas/`。比對量測結果，截圖會隨瀏覽器、字型及動畫時點不同。
