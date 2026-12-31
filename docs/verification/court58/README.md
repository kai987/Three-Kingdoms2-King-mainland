# 官渡合肥、河界、賦役與婚配驗收

基線、範圍與預設門檻記於 [plan.json](plan.json)。種子 2026，核心與全域使用同一份[設定對照](../kin54/options.json)。只比較開局及下列分支，沒有做多年經濟平衡推論。

## 合肥

[《三國志》卷十五](https://zh.wikisource.org/zh-hant/三國志/卷15)記劉馥入合肥空城。[《資治通鑑》卷六十三](https://zh.wikisource.org/zh-hant/資治通鑑/卷063)用作記事順序參考。正月孫策領有、四月遇刺觸發撤守、十月劉馥赴任的具體銜接為本局設定。

- 新開官渡劇本由孫氏實際領有合肥。孫策生還不自動撤守，正常攻佔仍有效。只有遇刺事件確實造成孫策死亡，且城屬孫氏、無駐將、無行軍指向該城時才置空。十月按原有赴任資格檢查一次。舊存檔不回填城主，孫策仍在時也不觸發劉馥入城。
- [四條路線](hefei2.txt)各觀戰 28 旬，關鍵點存讀一致。核心與全域在史實路線均於四月中旬轉空，十月上旬由劉馥入城。關閉壽命時均留在孫氏。
- [60 組配對](comparison.json)沒有缺樣。58 組存檔逐位元一致。兩個官渡開局 [只切換合肥歸屬](isolate.txt) 即重現新舊摘要，婚姻數同為 15。兩圖文吏候補女多 2、男少 1，造成零名額候補計數改變。非候補人物、所在城與名額集合逐項相等。

## 河界

[上次定位](../kin53/borders.txt)留下了三處端點偏差。舊版只分類已貼線的部分，共邊接點的一小段被留作實線，且航道可見時隱藏重合的黃色河界。本版在派生共邊上修正睢水 331、332 和淮水 363、364、935、936，從同一份線段繪製黃色虛線及航道遮罩。非勢力界保留普通航道。原地理封存、河寬、岸線、道路、航路和通行判定均未改動。重新編譯 653 段，287 橋，通行配置僅地圖程式來源雜湊改變。

- 共掃描 840 條共邊，另有 [47 組候選](tails.tsv)，修正 18 組。保留 16 組同向、7 組接點過遠、2 組受保護或上岸、2 組折返或既有接點，以及旱地、自交各 1 組。這 29 組沒有足夠條件判定應延伸至河中。
- 71 條弧更新。跨 30 期檢查環閉合、城點、重疊及空隙，[面積差](topology.tsv)均為零。160 條弧的 212 段河界涉及 79 條航段，最大允許偏差為 1/32 圖上單位。[185 個既有取樣](bank-offsets.tsv)全部通過。通用地圖回歸覆蓋 6,580 個城點、60 次易主。採現行開局的[勘察頁](survey.txt)共 6,586 個城點，兩者口徑按各自啟用的分期城點分列。
- [實機放大](river.jpg)和[勘察頁](survey.jpg)均以 208 年十月資料，僅在畫面測試副本把沛、下邳設為劉備，彭城設為中立，廣陵、九江設為孫氏，讓三條界線同時可見。開關航道都保持河界。地圖打包比對見 [ink.txt](ink.txt) 和 [shore.txt](shore.txt)。

## 賦役

[繁中](zh-Hant-tax.jpg)、[日文](ja-tax.jpg)及[手機](mobile.jpg)驗證滑塊、方向鍵與數字輸入。田租、戶調 0 至 125%，每旬役額 0 至 8%，步長均為 1 個百分點。早期存檔第一階段田租上限 100%。上調稅率仍限三個月一次，每次至下一個 75、100、125% 分界。超過 100% 依戰時加徵規則，役額超過 5% 依前線重役規則。

試算沿用本次逐城核算的收成、戶口、蠲免、徵借及償還上限，不為每個百分點重跑城政。輸入無效時清空預估並阻止發令。城池、軍團與全勢力均逐城取整再合計。[瀏覽器記錄](ui.txt)覆蓋單城、全勢力及雙語。另以固定收成與市稅核對結算、存讀及冷卻。

## 婚配

- 保留 AI 審議週期、欠俸與民生檢查、倉儲及俸糧預留、未來供養名額與命令書約束。合法配對依雙方平均五維 25 分、平均忠誠 15 分、預期子女 40 分、親密 10 分評比。每位君主另加 15 分、親生與過繼子女加 10 分。側室扣 5 分，候補扣 3 分。沒有對象才按個人條件考慮招親。每項期望枚舉 100 種資質與 17 種浮動，只快取單項數值，沒有消耗亂數。
- 婚費用外交折價，先金後糧，整筆擇一。新局每金 50 糧，舊單位存檔每金 5 糧。外交聘禮與聯姻費分開預留，拒絕不收費。使用本城可支配庫存，按糧齡出庫。自動決策按扣除預留的餘額判斷。
- [婚配提案](proposal.jpg)只處理玩家本勢力可婚、在職、年滿 17 歲的未婚隨機女文吏，不含候補、遊戲子女及招親生成配偶。年長者先安排。男性五維合計 350 為高能力分界，先未婚高能力，再可納妾高能力，最後其餘合資格者。各組依預期子女五維合計、本人五維、忠誠及穩定識別碼排序。原有親屬、姓氏、關係和名額限制有效。
- 主畫面與軍議試算唯讀。玩家結束本旬時重讀名單、關係、資源與命令書，逐筆執行並立即更新同旬名額、餘款和糧食，每次一令。缺糧缺金、缺令或暫無對象者下旬繼續顯示。觀戰沿用 AI 財政審議，不代替玩家消費。

## 驗收結果

[四組 Python 測試](tests.txt)共 450 項通過，[Node 回歸](browser-unit.txt)共 124 份腳本通過。稅率測試以相同收成與市稅核對試算及實收。早期測試曾把未發生的市稅 3 金固定寫入結算，後已改用試算的原始稅基。交易路線來源需重建，重建後 29 份基礎劇本均與編譯結果相符。

[首次遠端檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52971121667)在測試分組時因新增模組未登記而停止，戰役模擬無執行矩陣。以相同條件重現後，按既有家族 AI 分組登記，未刪減檢查。[分組與婚配回歸](registry.txt)共 20 項通過，含上列已測的 6 項婚配案例。

[第二次遠端檢查](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52971388706)發現君主歸屬報告所記日文語言包雜湊過期。用 `python3 tools/scenario-history/ruler_audit.py --write` 重建，僅 `japanese_sha256` 改變。君主與臣屬報告均已用 `--check` 比對通過。

## 復算

在倉庫根目錄使用本專案 Python、GIS、Rust、Chrome 及瀏覽器測試環境。檢查資料使用 [SHA256SUMS](SHA256SUMS)。開局前的四個檔案雜湊見 [before.sha256](before.sha256)，在基線提交上核對。

```sh
export PYTHONPATH=source:tests:build/m565/pkgs:build/perf31/pydeps PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=rust
mkdir -p build/court58
python3 tools/court58/hefei.py
python3 tools/kin55/openings.py >build/court58/after.jsonl
python3 tools/court58/compare.py
python3 tools/court58/isolate.py
python3 tools/court58/owners.py
python3 tools/court58/proposals.py
node game/build_map_bridges.cjs --passages
python3 game/build_campaigns.py --check
python3 tools/officer-placement/audit_campaign_stats.py --check
python3 game/build_message_locales.py
python3 game/build_locales.py
(
  source tools/map-502/env.sh
  export PYTHONPATH="$PWD/tools/shore:$PYTHONPATH"
  python3 tools/court58/rivers.py
  python3 game/build_web.py --output build/web
  python3 tools/river-ink/audit.py build/web
  python3 tools/shore/audit.py build/web
)
bash tools/court58/tests.sh
node tools/court58/survey.cjs
```

另啟獨立測試連線 `python3 -I -S -B game/serve.py --port 18947`，執行 `node tools/court58/ui.cjs 18947`。檢查用存檔與臨時伺服器不隨版本交付。原有 shore/openings.py 是 v12 與 v13 的舊版比對，在現行 184 年二月城點座標即停止。本次直接用現行全域開局重建勘察名單，保留舊版檢查。
