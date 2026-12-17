# Map 2.3 驗收與復算

[輸入及門檻](plan.md) · [糧食地圖](../../map-23.md) · [本機測試輸出](functional.txt)

使用 `codex/disaster-1-12` 的 `6596186f` 作為對照。`git merge-base --is-ancestor` 確認包含 `09831f6f`、`48b7e80d`，因此直接從該提交建立 `codex/map-2-3`。只增加既有視圖的前端讀取和本機腳本路徑。未啟動發佈流程。

## 逐城驗證

[coverage.py](coverage.py) 以獨立戰役建立 29 個劇本的首旬，開啟觀戰、分級官倉與災害版本 13，固定種子 2026。將已提交視圖交給網頁所用的 `map-grain.js`，再從戰役收入、文官加成、軍民口糧、俸糧、官倉及災情逐城計算預期值。指標沿用本作規則，非獨立的農業或人口模型。

[逐劇本結果](coverage.jsonl) 的 4,053 個據點均相符，29 局讀取前後存檔一致，無漏項。共 718 城月淨糧為負，1 城不足 90 日，240 城有災害農損，三者可重疊。因此採用隨指標變化的長條，保留獨立的庫存警示。赤壁 140 城中 25 城虧糧、3 城減產。此為固定開局樣本，不代表多年缺糧率。

Node 測試另用合成資料涵蓋 0、29、30、89、90、300 日，空城、舊規則、資料缺漏、結轉、俸糧、運輸可見性、回程與貨糧合計。相同修訂讀取一次城池及運輸隊，語言與專題切換不增加計數。HTTP 測試由實際服務回傳模組原始位元組並驗證存讀。

## 瀏覽器

使用專案既有 Playwright 與 Chromium，單工執行，不開錄影和追蹤。對象為本機靜態網站的 `http://127.0.0.1:18917/Three-Kingdoms2-King-mainland/`，桌面 1280 × 800 及模擬觸控 390 × 844。建置結果中的提交欄為建置時的 HEAD，本次程式變更已在工作樹中。截圖留在本機暫存區，未加入網站或 Git。

1. 首次案例尚未登記，範圍檢查阻止啟動。登記進地圖、經濟、後勤、存讀群組後，桌面案例執行至日文標題，遊戲的用語處理將「兵糧一覧」顯示為「糧一覧」。已改用「食糧一覧」並檢查實際顯示。
2. 兩種視窗各執行 Map 2.0、2.2、2.3、寶物運輸和 Disaster 1.12，合計 10 項通過。赤壁選曹操，開啟分級官倉與災害版本 13。江陵月淨糧 −12,962、可支應 102 日。切換四項指標及篩選，取消保留視野，全螢幕點城定位，唯讀操作前後存檔未變。涿縣（`fanyang`）實際買糧後同旬顯示 40,250。再載入種子 2 第 4 旬進度並切換日文，夷洲顯示減產 13%，含上月 5%。
3. 目視檢查發現部分糧食數字會被河埠標記遮住。調整帶正負號的寬度及河埠避讓，新增配置測試與全螢幕文字、河埠邊框相交檢查。最後一版的桌面及觸控各通過一次，實測兩個視窗內糧食城名與河埠交疊數均為 0。瀏覽器主控台無錯誤或警告。再跑全部 29 局，輸出逐位元組相同。未在最後一次文字排版修改後重跑其他八項瀏覽器案例。

## 復算

需專案既有 Python、Node、Playwright 及 Chromium，由儲存庫根目錄串行執行。`build/web` 為專案建置輸出。

```sh
set -e
v=docs/verification/map-23
shasum -a 256 -c "$v/SHA256SUMS"
out=$(mktemp)
nice -n 15 python3 -B "$v/coverage.py" > "$out"
cmp "$v/coverage.jsonl" "$out"
python3 -B -c 'import json,sys; rows=list(map(json.loads,open(sys.argv[1]))); print(len(rows),[sum(r[k] for r in rows) for k in ("cities","loss","low","crop")])' "$out"
for f in tests/test_remake_map_*.cjs tests/test_remake_browser_scope.cjs; do nice -n 15 node "$f" || exit 1; done
env PYTHONPATH=source:tests nice -n 15 python3 -B -m unittest -v test_remake_http_server.HTTPGameIntegrationTests.test_real_game_save_load_gzip_and_shutdown_audit
nice -n 15 python3 -B game/build_web.py
nice -n 15 node tools/browser-tests/node_modules/@playwright/test/cli.js test --config docs/verification/map-22/browser.config.mjs --workers=1 --reporter=list --grep 'Map 2[.][023] |Disaster 1[.]12 |manual treasure transport'
```
