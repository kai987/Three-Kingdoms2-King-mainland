# V3.2.1 長坂與換旬驗收

基線為 `8ef71e32e2b644341f4dcc397a8e905ccab09a20`，包含隆中對、甘露之變與前三十一幅史實畫。測試分支為 `codex/changban-turns`。主線起點為 `3fc26a1175baeb349ffd4bd48cd43b26d5daf331`。本次只改附圖與結算實作，兩邊使用同一批遊戲資料。

## 長坂

[《三國志》卷三十六〈趙雲傳〉](https://zh.wikisource.org/wiki/三國志/卷36)記載趙雲在當陽長坂抱著年幼的劉禪，保護甘夫人脫險。龍膽亮銀槍、青釭劍、盔甲與坐騎是本作美術設定，傳文沒有記載當時的配兵。208-09 用於排序，畫面只標年份。四幅開場畫之後有 24 幅劇本圖和 8 幅附圖，依畫面題材排序。玩家在 208 年 10 月「赤壁之戰」可直接查看長坂附圖。未新增裝備、事件或存檔欄位。

[原稿校驗碼](sources.sha256)依序對應初稿、加銀槍、加腰間青釭劍。三份原稿留在本機，最後一份以 [render.sh](render.sh) 和 cwebp 1.6.0 製作 1672 × 941 預覽與放大至 3840 × 2160 的 WebP。瀏覽器測試控制輪播計時器，實際載入圖檔，在 1280 × 800 及 390 × 844 核對三人、槍尖、握槍的手、劍首、劍格及劍鞘取樣點，並檢查 32 幅圖無重複、隆中對與赤壁之間出現長坂。完整順序另由 Node 測試比對。

## 回合

- 玩家結束一旬、AI 和抵達命令，與觀戰共用同一個記憶體內戰局複製方法。每個有效命令只複製一次，重複 AI 回執不執行。AI 受降仍先隔離試算，避免因部隊或糧隊無法返回留下半套結算。只解碼當次在記憶體產生的資料，存檔讀取仍走 JSON 驗證。
- 單點移動從最小成本前驅首次抵達目的格即可停止，同一格的進入成本與來向無關。全圖候選照常展開。沒有跨命令保存路徑，部隊移動、地形、相性、機動力或占位一變，下次立即重算。
- 先固定通過標準。每旬輸入、每個命令及返回視圖、旬末精簡存檔、亂數位置須逐一相同。每旬 AI 完成一次。三組配對的整體每旬平均耗時，取中位數後至少下降 3%。不以個別劇本的極值推算整體。

### 測量方式與結果

macOS、Python 3.13.16，行軍後端固定為 Python，種子 2026。每輪先匯出並載入各開局，連續執行四旬。玩家使用赤壁通常的士燮、全域的劉璋。觀戰測赤壁通常、赤壁全域與天下歸晉全域。計時包含 CampaignSession.command 返回視圖，含當旬需要的抵達和結算，排除建局、存讀校驗、雜湊、畫面繪製與網路。每次以新程序依 A1、B1、B2、A2、A3、B3 順序串行執行。

| 每旬平均耗時的中位數 | A 基線 | B 候選 | 縮短 |
| --- | ---: | ---: | ---: |
| 玩家 | 667.34 ms | 629.07 ms | 5.73% |
| 觀戰 | 357.22 ms | 340.64 ms | 4.64% |
| 全部 | 483.92 ms | 456.01 ms | 5.77% |

[逐組時間與 CPU 時間](timings.txt)由 A1 至 B3 六份 JSONL 復算。60 對旬末存檔及亂數狀態、108 對命令的返回視圖相同。天下歸晉觀戰僅縮短 0.59%，接近波動幅度。樣本只涵蓋開局，無法據此預測所有存檔或瀏覽器的耗時。

預跑時東吳第二旬抵達後進入玩家戰鬥，第一次士燮預跑在第二旬抵達後需確認戰果。兩次各留下第一旬的單邊記錄 [trial](trial.jsonl) 和 [trial2](trial2.jsonl)，未計入配對。腳本補上戰果結算後，五組基線完整預跑記錄見 [trial3](trial3.jsonl)。正式對照沒有剔除任何一旬。

### 複驗

在專案根目錄使用 Node 24、專案 Playwright 和 Chromium，先完成瀏覽器依賴安裝。請在本次發行版執行，保留基線 Git 物件。

```sh
d=docs/verification/changban
python3 -B "$d/report.py" "$d"
sh "$d/run.sh" "$(mktemp -d)"
export PYTHONPATH=source:tests
python3 -B -m unittest test_remake_ten_day_calendar test_remake_battle_grid test_remake_diplomacy test_remake_ai_council test_remake_web_build.EventSceneStaticBoundaries test_remake_browser_runtime
node tests/test_remake_loading_cover.cjs
python3 -B game/build_web.py --output build/web
diff -rq game/assets/loading/history build/web/assets/loading/history
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config "$d/playwright.config.mjs" --workers=1
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --grep 'Liu Bei can make three visits|observer speed changes cadence' --workers=1
shasum -a 256 -c "$d/SHA256SUMS"
```

### 獨立計數

另以原有的 12 旬觀戰腳本做 cProfile 計數，時間不併入上表。單點尋路 176 次、AI 批次尋路 1,057 次，兩版相同。尋路從優先佇列取出格子的次數從 714,777 降到 618,093。11 次 AI 受降試算改用記憶體副本，次數不變。兩版觀戰輸出移除時間後逐行一致，見 [A](profile-a.jsonl)、[B](profile-b.jsonl) 與 [本機檢查摘要](results.txt)。

```sh
set -e
d=docs/verification/changban
t=$(mktemp -d)
git archive 8ef71e32e2b644341f4dcc397a8e905ccab09a20 source/remake | tar -x -C "$t"
ln -s "$PWD/game" "$t/game"
for variant in a b; do
    if [ "$variant" = a ]; then src="$t/source"; else src="$PWD/source"; fi
    MARCH_CORE_BACKEND=python PYTHONPATH="$src" python3 -B -m cProfile -o "$t/$variant.prof" docs/verification/ai-v320/bench.py >"$t/$variant.jsonl"
done
python3 -B "$d/counts.py" "$t/a.prof" "$t/b.prof" "$t/a.jsonl" "$t/b.jsonl"
```
