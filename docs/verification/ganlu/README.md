# 甘露之變

對照版本為 `d05e4a0d10449dbc6b188596b592999def6a5c15`（含隆中對和四幅封面）。劇本仍為 30 個。驗收要求歷史抉擇從 57 增至 58，事件圖從 200 增至 201，249 年史實劇本保留原封面，另有一幅標明 260 年的圖。兩條路線均須能取消、確認、存讀。確認後同一事件恰有一份紀錄，重複下令無效。

## 史料與呈現

- [《三國志》卷四及裴注](https://zh.wikisource.org/wiki/三國志/卷04)記甘露五年五月己丑曹髦卒，六月甲寅曹奐即位。遊戲按當時的月份開放抉擇，沒有把現代曆的六月當成政變月份。
- [《晉書》卷二](https://zh.wikisource.org/wiki/晉書/卷002)記戊子夜密謀與南闕阻駕。出宮人數採「數百人」，不指定恰好三百人。畫面和人物對話是劇情重構。
- [《資治通鑑》卷七十七](https://zh.wikisource.org/wiki/資治通鑑/卷077)記成濟兄弟被歸罪。[《世說新語·賢媛》注引《世語》](https://zh.wikisource.org/wiki/世說新語/賢媛)記王經母子遇害。這些後果列入「史載」，不直接刪除其他城池的武將，也不強制觸發日後的滅蜀和代魏。

## 遊戲規則

史實戰役 260 年五月，曹髦在位且人在洛陽，魏仍控制該城、沒有待決繼承，司馬昭、賈充在魏任職時出現。已結算、假想劇本和不支援歷史抉擇的舊檔不追補。人物出征或關閉壽命時不執行遇弒路線。查看時與下令時都按即時人事、城主與行軍狀態判斷。既有玩家和觀戰換旬入口共用同一套抉擇結算。

- **依循史勢**會讓曹髦遇弒，所領士兵歸洛陽預備兵，士氣最多降 10。司馬昭暫代勢力主將，沒有稱帝。六月換月時核驗五月史實紀錄、魏仍據洛陽、司馬昭仍掌權及曹奐資格。曹奐須在魏任職或可在魏城就地入仕，交接雙方都不能在外行軍。失去條件就保留當時局勢，不從他國奪人、不復活、不在後月補立。
- **聽從王經**按既有改寫規則在洛陽支出最多 50 金，士氣最多回升 4。開啟壽命時曹髦的壽限延後三年，仍可能戰死。魏玩家整月跳過時不因政變死亡，也不獲延壽。其他勢力及觀戰按條件在換旬時處理。

士氣、金額、延壽與代理主將皆為玩法設計。六月僅在對應月份查一次選擇紀錄，含最近 100 筆以外的歷史里程碑。不跨指令保存人物位置、候選資格或城池歸屬。

## 重跑

在專案根目錄依[測試環境](../../testing.md)準備 Python、Node 和 Chromium。測試只使用本機生成的戰役存檔。回放以 249 年 1 月、魏、普通難度、種子 2026 開局，停用 AI 自主下令以固定政局，實際逐旬執行換旬與到達。第 208 旬須已立曹髦，第 409 旬輸出抉擇前的 `build/ganlu/may.json`，決定出擊後再讀檔，第 412 旬須已立曹奐。瀏覽器從「讀取進度」匯入同一份檔，桌面採史實、觸控採改寫。這組輸入不衡量自由演化下事件發生的頻率。

```sh
export PYTHONPATH=source:tests
python3 -B game/build_history_arc.py --check
python3 -B -m unittest test_remake_history_arc test_remake_historical_campaigns test_remake_jin_opening test_remake_web_build.EventSceneStaticBoundaries test_remake_locales test_remake_message_locales test_remake_succession_depositions test_remake_historical_succession
for name in loading_cover dialogue events economy_supply_events; do node tests/test_remake_$name.cjs; done
python3 -B docs/verification/ganlu/replay.py
python3 -B game/build_web.py --output build/web
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/ganlu/playwright.config.mjs --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --grep 'Liu Bei can make three visits|published event backdrops' --workers=1
shasum -a 256 -c docs/verification/ganlu/SHA256SUMS
```

[美術轉檔](render.sh)只在原始 PNG 位於本機時使用。原稿另存，來源摘要見 [sources.sha256](sources.sha256)。南闕遇弒封面預覽為 1672 × 941，放大版由同一張圖縮放至 3840 × 2160，宮中密議圖為 2172 × 724。建置與測試直接使用已納入版本的 WebP。

## 驗收紀錄

- 初次改寫台詞只有一句，未通過雙語對話檢查。補上傳令與曹髦的對答後，兩條路線均通過。史實結果由傳令報告，遇弒的曹髦不會開口。
- 直接跳年或只呼叫內部換旬函式會略過命令書、文吏等同步，這兩組探索輸入沒有通過存檔檢查，未用作驗收。改用未修改的 249 年劇本逐旬執行戰役命令。首次統計只看最近 100 筆，六月漏計已歸檔的故事。修正腳本後從頭重跑，事件編號 22628，回合 409，至第 412 旬讀檔仍恰有一筆。
- 檢查生成器時發現曹髦未列入效果表，隆中對也會失去原有效果說明。補齊兩項後以生成器輸出為準，並加入自動比對。第一階段 106 項 Python 測試通過。加入這項檢查後另跑 19 項，其中 18 項為複驗。四組 Node 檢查均通過。
- 第一輪靜態網站在桌面、觸控均通過存檔匯入、取消和選擇，兩種裝置也都通過封面預覽、放大及全部 201 張事件圖解碼。生成器更新後，重新建置並複驗兩條路線與四個史料連結。未執行全量 CI，未發布。

見[實測輸出](results.txt)。建置時的 commit 為父版，實測包含尚未提交的本次變更，內容以 SHA256SUMS 與建置摘要核對。
