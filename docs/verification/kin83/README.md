# V3.8.2　史實女性與地圖縮放驗收

[事前計畫](plan.md) · [六人逐劇本登場表](openings.csv) · [電腦和觸控測試](performance.md) · [逐幀記錄](browser.json) · [回歸記錄](checks.txt) · [地圖測試](maps.txt) · [校驗清單](SHA256SUMS)

依[上輪優先名單](../map82/women.md)將六個家譜身分連到史實名冊。家譜仍為 612 人、608 條關係，女性 118 人中 83 人可對應遊戲名冊，35 人只在家譜中顯示。虞氏保留為家譜人物。六人都沿用黃底姓氏牌，沒有新增圖檔。兩種瀏覽器均確認牌面底色與姓氏。

![曹叡家譜中曹霖的生母仇昭儀](mother.png)

## 年代與關係

問號標記推定值。生年、五項能力、登場地與勢力編制都是遊戲設定。史書沒有給出六人的完整生卒年。登場與入仕按既有規則分別取生年加 13、加 15。開局已到設定卒年即不再生成。戰役開始後沿用壽命及人物登場規則。

| 人物 | 生卒年 | 登場／入仕 | 史料與分期依據 |
| --- | --- | --- | --- |
| 仇昭儀 | 189?–243? | 202／204 | [三國志卷二十](https://zh.wikisource.org/zh-hant/三國志/卷20) 載為曹丕昭儀、曹霖生母。依本作曹霖 207 年出生推定 206 年已入曹家。曹魏。 |
| 劉夫人 | 158?–188? | 171／173 | [三國志卷五魏略注](https://zh.wikisource.org/zh-hant/三國志/卷05)及[卷二十](https://zh.wikisource.org/zh-hant/三國志/卷20)合讀。曹昂、曹鑠、清河公主生母，丁夫人撫養曹昂。據曹昂及清河公主遊戲生年和早卒記載估算，184 年隨曹操屬漢。 |
| 蔡氏（羊衜妻） | 189?–250? | 202／204 | [晉書羊祜傳](https://zh.wikisource.org/zh-hant/晉書/卷034)記蔡邕為羊祜外祖父、景獻皇后與羊祜同母，並載夏侯霸降蜀後羊祜居母喪。參照[后妃傳](https://zh.wikisource.org/zh-hant/晉書/卷031)及[後漢書列女傳](https://zh.wikisource.org/zh-hant/後漢書/卷84)連接蔡琰、羊徽瑜。曹魏，陳留轉泰山的分界 213 年取自女兒遊戲生年前一年。羊衜僅在家譜中。 |
| 袁夫人 | 185?–253? | 198／200 | [三國志卷六](https://zh.wikisource.org/zh-hant/三國志/卷06)及[卷五十吳錄注](https://zh.wikisource.org/zh-hant/三國志/卷50)。袁術女，袁氏敗亡後歸江東。198 年開局隨父，200 年已屬孫氏，201 年起估為孫權側室。辭后位，不補生子。 |
| 周氏 | 207?–256? | 220／222 | [三國志程秉傳](https://zh.wikisource.org/zh-hant/三國志/卷53)記黃武四年迎周瑜之女，按 225 年初至[孫登卒年](https://zh.wikisource.org/zh-hant/三國志/卷59) 241 年處理。東吳，未指定生母。 |
| 董貴人 | 180?–200 | 193／195 | [後漢書皇后紀](https://zh.wikisource.org/zh-hant/後漢書_(四庫全書本)/卷102)及[獻帝紀](https://zh.wikisource.org/zh-hant/後漢書/卷9)。董承女，劉協貴人。入宮年取 197 年推定。196 年 6 月按河東，197、198 年按潁川。200 年正月以董承案後為開局界線。 |

[逐劇本資料](openings.csv)含 29 個基礎劇本及 279 年補充劇本，核心與全域各跑一次。world 為 0／1，future 為尚未登場，past 為已過世，family 為已登記未入仕，serving 為在仕，free 為在野。配偶欄只記實際成立的開局婚姻。在沒有獨立漢廷及可操作劉協的劇本，董貴人在漢廷所在區域列為在野，不編入控制該地的軍閥。夫婿僅為家譜人物的蔡氏同樣只在史實家譜連接配偶。

開局已入仕者與選單預覽共用同一套任職分配。加入名冊時不調整原駐軍、武將帶兵和庫存。預覽只快取一份名冊，切換劇本或切換至不同的全域資料時重建。開局尚未入仕者及月初登場者共用登場查詢。當期有新登場人選才為六人建立一次勢力駐地索引。佔領、易主、君主移動、武將死亡及跨月後不沿用索引。預定城不屬該勢力時優先君主所在城，209 年 6 月袁夫人因此在會稽。入仕後不按史料強行調動或重辦婚姻。保留舊名冊的存檔指紋和編號，舊局讀入不增員。60 組新開局逐一存讀後校驗一致。

## 地圖

以同一個黃巾全域觀戰舊檔連續變焦、反向縮放與拖動。渲染工作執行緒的編號跨地圖唯一，臨時變焦或拖動期間不替換顯示中的畫面。接收時先比對相機範圍、貼片、圖層數量及來源節點。對不上時捨棄整組，重新繪製一次，連續失敗退回 SVG。底圖檔、清晰度、投影原始資料及遊戲規則未改。

[逐幀結果](performance.md)的自然操作組在前後兩版都未重現原截圖黑塊。故障注入組能讓舊版顯示偏移的圖層，修正版已擋下。這能驗證防護，原裝置合成器是否有其他問題仍未知。Chromium 觸控測試模擬手機尺寸和 DPR，未量測實體手機。4K 項為 3840×2160 實體像素的瀏覽器視口，包含操作面板。WebKit 桌面連續滾輪的中位間隔仍達 219.5 毫秒，兩版都有卡頓。Chromium 縮放也有長幀。所有配對中位數均未超過預設 15% 退步複核線。

調整預覽前另做了 [WebKit 的 iPhone 13 視口補測](webkit.json)。這組用合成的雙指指標事件逐幀往返三輪，每版各 96 個間隔。地圖從 3 倍到 10.2 倍再回到 3 倍，P50 由 227 到 233 毫秒，P95 由 315 到 339 毫秒。未見越界或底圖節點消失，沒有頁面錯誤。這組與 Chromium 的輸入及採樣方式不同，不宜橫向比較。另以測試攔截暫時放寬無 GPU 時的雙指預覽條件，提交鏡頭的峰值只有 7.98 倍，未通過 9 倍門檻，且 P95 升到 454 毫秒。保留 trial 原始記錄，未採用該改動。

首次家譜回歸有兩項舊斷言失敗，分別為女性總數 79 增至 85、赤壁孫權家新增袁夫人。校正後重跑。[第一次遠端驗證](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53192499578/job/164721005338)在策略測試遇到 63 與 58 的差異。五位新增人物具有可入戰役的婚姻，蔡氏的丈夫僅在史實家譜出現。現已逐對驗證婚期、雙向索引及家譜專屬例外。初期試排曾納入備選虞氏，已依上輪名單改回蔡氏並重跑全部開局。逐幀比較在名冊調整前以舊檔進行，載入的舊名冊和地圖程式不變。確定名單後再跑錯位注入、字牌、投影與瀏覽器操作驗收。各次建置內容摘要見 browser.json 的 build0、prebuild、build1 及調整預覽後的 build2。未提交存檔或包含完整存檔內容的資料。

[第二次遠端驗證](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/53193759778)檢出 184 年河南、227 年魏郡的預覽少列新人物，184 年漢廷現役數仍預期為 54 人。修正後漢廷開局為 55 人，劉夫人帶兵為零。逐劇本重跑兩種範圍，六人登場、身份、配偶、任職和城市不變。42 組有新增任職紀錄的開局因初始化途徑改變而更新校驗值，全部均可往返讀檔。以簡易 HTTP 伺服器並行跑瀏覽器開局時有三組連線重設或中斷及一次事件等待逾時，另以專案靜態伺服器重跑。驗收保留全部原有逐城及資源檢查。打包比對的本地參照起初未開啟史實女性，產生大型差異訊息時停止。兩端統一使用遊戲的名冊設定後重跑。30 份劇本預覽的各勢力在仕及全局在野人數均與新開局相符。另用 build2 及原始私人存檔複測兩種 Chromium 視口的三種異常回包，結果與 build1 相同。

## 重算

在根目錄使用專案 Python、Node 24、Rust 核心及已安裝瀏覽器的 Playwright，載入 tools/map-502/env.sh。事前計畫指定的對照提交在獨立工作樹執行相同打包命令，輸出至此工作樹 build/kin83/old 絕對路徑，將輸出 JSON 存為 build/kin83/build0.log。SAVE 指向原始私人存檔。直接從封存資料重算統計只需執行 python3 tools/kin83/report.py。

```sh
export PYTHONPATH="$PWD/source:$PWD:$PWD/tests:$PWD/tools/shore:$PWD/tools/river-oil:$PWD/tools/map-558:$PYTHONPATH"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
B=build/kin83
T=tools/kin83
mkdir -p "$B"
python3 tools/kin37/build.py && python3 tools/kin45/generate.py
python3 "$T/openings.py" > "$B/openings.csv"
cmp "$B/openings.csv" docs/verification/kin83/openings.csv
bash tools/map-545/check.sh
for file in game/*.js; do node --check "$file" || exit 1; done
for file in tests/test_remake_*.cjs; do node "$file" || exit 1; done
python3 -B -m unittest test_remake_lineage test_remake_han_autonomy test_remake_households test_remake_officer_bonds test_remake_city_preview test_remake_faction_counts test_remake_browser_runtime test_remake_web_build test_remake_bohai
python3 -I -S -B game/build_web.py --output "$B/new" > "$B/build2.log"
# 在另一終端啟動 python3 -m http.server 19192 --bind 127.0.0.1 -d build/kin83
for arm in old new; do
  for client in chromium touch large 4k webkit; do node "$T/zoom.cjs" "$arm" "$client"; done
  for client in chromium touch; do node "$T/fault.cjs" "$arm" "$client"; done
done
for arm in old new trial; do node "$T/ios.cjs" "$arm"; done
for client in chromium webkit; do node "$T/ui.cjs" "$client"; done
tools/browser-tests/node_modules/.bin/playwright test -c "$T/playwright.config.mjs" --output "$B/pw" -g 'city road beds|map mouse/touch pan'
# 以專案靜態伺服器自動啟動 build/web 執行開局比對
python3 -I -S -B game/build_web.py --output build/web
tools/browser-tests/node_modules/.bin/playwright test -c tools/browser-tests/playwright.config.mjs --workers=1 -g 'batch of real Worker openings|observer speed changes cadence'
# 收集重測時 build0.log 與 build1.log 分別對應對照和第一次名冊定版，build2.log 為預覽修正版。
python3 "$T/report.py" --collect
```
