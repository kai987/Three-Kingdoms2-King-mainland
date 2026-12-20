# 城政決策與整合驗收

原始門檻與對照見 [plan.md](plan.md)。基線的[全量驗證](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50620193365)另暴露了跨版本整合問題。以下把決策對照與修復後的回歸檢查分開記錄。

## 同種子對照

以 208 年十月、種子 2026、玩家選魏及觀戰兩種方式檢查吳的決策。每版各 12 筆，依座位、情境與到達旬配對。原始值見 before.jsonl 和 after.jsonl。

- 丹陽統治度 49、無金、只剩一令。基線治理仍為 49，候選整頓一次到 50，不花金、不抽亂數。觀戰連續三旬為 49、49、49 與 50、50、50。玩家在進入第二旬時轉入戰鬥，兩版均停於此，不推算玩家後兩旬。
- 12 筆開發的在途名冊掃描由 25 次降為 1 次，戰場掃描和城政同步各由 13 次降為 1 次。版本 17 的對照決策、花費及亂數抽取相同。這些是呼叫次數，不能推算整體換旬耗時或勝率。
- 版本 18 的自動城政在勢力緊急調糧後、選擇性建設前，依本旬命令簿和現有歸屬執行一次整頓。觀戰走相同入口。失城、冷卻與既有回執會阻止重複介入。付費開發僅在當次批次複用名冊，發兵、換將、進出戰鬥、轉移城池或讀檔後重新取值。每筆指令仍檢查金額、剩餘命令和最新開發數值。
- 263 年進攻漢中的糧餉約束另測。扶風擇軍一次，兩個較大的候選都無法負擔時改帶第四人，預計可到達 14,606 人。核對糧餉、行軍安全和規劃不改庫存，另以換旬實際出兵檢查。該測試不併入上述 12 對。

## 回歸與重現

以 Python 3.13、Node 24 及專案測試環境執行。從本版根目錄執行下列命令，原始對照程式使用基線的 source 和 tests，共用相同的開局資料、工具及原生行軍核心。兩份原始紀錄均保留，不以重新量測覆蓋。

```sh
set -e
v="$PWD/docs/verification/governance-ai"
shasum -a 256 -c "$v/SHA256SUMS"
python3 -B "$v/check.py"
mkdir -p build
d=$(mktemp -d "$PWD/build/governance-check.XXXXXX")
git archive 578aa176707ff8370cee251683dd9c04776c8e37 source tests | tar -xf - -C "$d"
mkdir "$d/build"
ln -s "$PWD/build/march-core" "$d/build/march-core"
ln -s "$PWD/game" "$d/game"
ln -s "$PWD/tools" "$d/tools"
(cd "$d" && python3 -B "$v/measure.py") > "$d/before.jsonl"
python3 -B "$v/measure.py" > "$d/after.jsonl"
cmp "$v/before.jsonl" "$d/before.jsonl"
cmp "$v/after.jsonl" "$d/after.jsonl"
PYTHONPATH=source:game:tests python3 -B -m unittest -v $(cat "$v/regression.list")
python3 -B game/build_web.py
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --project=desktop-chromium --workers=1 --grep "$(paste -sd '|' "$v/browser.list")"
```

regression.list 涵蓋 204 項定向測試，全部通過（349.601 秒）。本機瀏覽器分三輪重跑。首輪 18 項中 10 項通過，第二輪重測 8 項並加入絕收復原，9 項中 7 項通過，最後重測襄陽座標和郡名兩項均通過。browser.list 列出 19 個不同場景。校準既有路程、合法通行和疆域名稱時保留到達、退回、資源守恆與城址別名檢查。舊運輸存檔和原索引維持原樣，當前地圖的命令與到達旬另存在 map-224.json。

cleanup.txt 記錄五份本機舊靜態網站產物的工作目錄名、工作樹提交、建置提交、檔案數、位元組及清理前清單摘要。共 25,761 個檔案、3,413,397,363 位元組。僅移除可再建置的產物，保留工作樹、來源、原始素材、存檔與驗收紀錄。

[候選 858751cd 的全量驗證](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/50624273457)在觸控瀏覽器的歷史災情定位失敗。以手機尺寸本機重現後，為選中城市的單一圖標補上斜向空位搜尋，並追加圖標須在可視範圍內的斷言。以同一份網頁建置複查 194、208、217 年的定位及存檔。觸控和桌面 Chromium 都通過。

```sh
node tests/test_remake_map_disasters.cjs
node tools/browser-tests/node_modules/@playwright/test/cli.js test --config tools/browser-tests/playwright.config.mjs --workers=1 --grep 'Map 1[.]6 links'
```
