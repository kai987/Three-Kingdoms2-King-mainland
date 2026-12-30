# 由封面預選劇本與勢力

基準為 `5e5a674385565a980a0981165d2e7eabfd3f8ae9`。先前封面只負責顯示和關閉，底下的選單早已繪製。本次按下「開始遊戲」時先記住與題注相同的畫面，再用原有劇本選單更新日期、勢力、資源摘要與本據地。換圖中的選擇以當前題注為準，不採用尚未載入的圖片。新戰役仍由選單確認建立。再次開啟主選單、手動切換、讀檔及觀戰沿用原流程。

## 選擇依據

以畫作所屬的劇本為準，與畫面發生年份及翻譯文字無關。以下是遊戲預設選擇。群像畫沒有唯一主角時，反董聯軍和二袁選袁紹、群雄割據選曹操、河北爭亂選袁尚。白馬取關羽作戰一方的曹操，沒有更改開局人物歸屬。經典封面的黃巾之亂及減少動態效果時的張角傳道均選黃巾軍。

| 劇本開局 | 封面與預選勢力 |
| --- | --- |
| 184-02 | 張角傳道、黃巾起義、廣宗選張角，長社火攻選何進 |
| 188-06 | 漢廷選何進 |
| 190-01、191-10 | 反董卓聯盟、二袁選袁紹 |
| 194-06、196-06 | 群雄割據、奉迎獻帝和遷許選曹操 |
| 198-03 | 下邳選呂布 |
| 200-01 | 白馬、官渡選曹操 |
| 202-06 | 河北爭亂選袁尚 |
| 207-09 | 白狼山選曹操，三顧與隆中對選劉備 |
| 208-10 | 南征選曹操，長坂選劉備，周瑜督戰與黃蓋火攻選孫權 |
| 211-07 | 潼關選馬超，對應本劇本馬氏勢力 ma_teng |
| 212-12 | 入蜀選劉備 |
| 215-08 | 張遼突陣選曹操，孫權躍津選孫權 |
| 217-07 | 定軍山黃忠選劉備 |
| 219-07 | 水淹七軍選劉備，白衣渡江選孫權 |
| 221-07 | 夷陵前夕選蜀漢，陸遜火攻選孫吳 |
| 225-07、227-02、234-02 | 南征、出師表、八陣圖、木牛流馬、五丈原選蜀漢 |
| 238-01、249-01、263-05 | 遼東、正始之變、甘露之變、陰平選曹魏 |
| 279-11 | 伐吳選西晉，使用該劇本的 wei 識別碼 |

## 重現與判準

沿用專案瀏覽器測試環境。從倉庫根目錄執行。

```sh
export PYTHONPATH=source:tests
d=docs/verification/cover-entry
shasum -a 256 -c "$d/SHA256SUMS"
node tests/test_remake_loading_cover.cjs
node tests/test_remake_capacity_ui.cjs
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries
python3 -B game/build_web.py --output build/web
cmp game/app.js build/web/app.js
cmp game/loading-cover.js build/web/loading-cover.js
runner=tools/browser-tests/node_modules/@playwright/test/cli.js
node "$runner" test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'pixel loading cover animates|observer speed changes cadence|recovery callback waits for title'
node "$runner" test --config "$d/playwright.config.mjs" --workers=1 --max-failures=1
```

Node 以真實劇本清單核對全部 40 幅的選擇及勢力存在性，要求重複點擊與延遲載圖後仍只交接一次。靜態網站使用 Chromium 桌機鍵盤與手機觸控模擬，逐張載圖，只推進輪播時間。抽查長社、荊州、長坂、周瑜、定軍山、陸遜，要求劇本、勢力、焦點、摘要一致且尚未建立戰役。周瑜及定軍山再確認實際開局，陸遜改選勢力及劇本。另測經典封面、觀戰和恢復入口。結果見 [results.txt](results.txt)，未做全量戰役測試或實機 Safari 驗證。
