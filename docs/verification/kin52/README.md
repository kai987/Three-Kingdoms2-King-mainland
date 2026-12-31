# 官渡劇本合肥分期

[範圍、種子與版本](plan.json)沿用首輪的核心、全域兩組[開局選項](../kin51/options.json)。本輪取代 kin51 將劉馥提前派往合肥的安排。原有啟動參數與庫存配置不變。

## 時序與例外

- [顧雍傳](https://zh.wikisource.org/zh-hant/三國志/卷52)記載曾任合肥長，未明載由孫策任命或任職於建安五年。正月至三月將孫策名義所屬標為推定，四月起顯示無主空城。實際控制以當局為準，不給孫氏稅收、駐軍或太守。
- [劉馥傳](https://zh.wikisource.org/zh-hant/三國志/卷15)記載嚴象遇害後，曹操表劉馥為揚州刺史，劉馥單馬入空城置州治。[通鑑卷六十三](https://zh.wikisource.org/zh-hant/資治通鑑/卷063)將此事排在十月條目之後，未明載確月。四月與十月為劇本約定。
- 僅官渡之戰。十月前一般 AI 出兵規劃暫留無主、無駐將的合肥，玩家可自由進兵。十月上旬由共同換旬流程檢查一次，記入 dated_events.hefei。已有佔領、行軍目標衝突或劉馥不再適合從汝南赴任時跳過。原部曲留汝南作預備兵，劉馥一人進城，由太守同步流程任命。當次直接讀取所有權、主君、駐地、出征、健康及職務，未快取。舊檔不追溯改判。
- 首輪按正月曹軍駐防導致 [CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/52947671305) 的既有開局報告與固定預覽校驗失敗。本輪保留原報告、原門檻及雜湊。[統計](stats.txt)覆核 4,115 個城市預覽，[固定預覽與實局](node.txt)四組均通過。獨立 JS 測試另發現新標籤函式未在擷取範圍，已移到共用區段。見 [124 組 JS](javascript.txt)、[97 項事件與 AI](dated.txt)、[58 項開局](opening.txt)、[翻譯](locales.txt)和[雙語瀏覽器](ui.jsonl)。
- [原版](pre.txt)一般 AI 在核心六月、全域二月搶先入城。[本版](post.txt)兩圖均十月入城。[30 劇本雙圖](after.jsonl)與 [e3efe45d2 對照](../kin51/before.jsonl)共 [60 組配對](summary.json)，無缺漏，開局存檔雜湊全數還原。雙圖各觀戰 76 旬，讀回兩版本共 4 份舊檔、途中重讀 16 次，39 筆出生相差 28 旬，29 筆再次受孕間隔至少 6 旬，見[逐階段紀錄](long.txt)。不據此推論長期經濟。
- 玩家測試遇戰撤退。初驗誤以為每局都應赴任，兩個曹操樣本均在九月前失去汝南。因此另驗九月下旬的實際歸屬與駐地，再驗十月未強調劉馥。[2026](player2026.txt)留九江，[88](player88.txt)留東郡，[孫氏 2026](playerwu.txt)汝南未失則單騎赴任。三組都在交接前後各存讀一次。

## 復算

使用已建置的 march-core、專案測試依賴及 Playwright Chromium。從本提交在空的驗收輸出目錄執行，另開本機測試服務於 18947。

```sh
set -eu
export PYTHONPATH=source:tests PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 MARCH_CORE_BACKEND=rust
B=build/kin52
mkdir -p "$B" build/kin51
node tools/realm47/options.cjs
for version in e3efe45d2 65fd78d7c; do
  dir="$B/$version"
  mkdir -p "$dir/build"
  git archive "$version" source/remake | tar -x -C "$dir"
  ln -s "$PWD/game" "$dir/game"
  ln -s "$PWD/build/march-core" "$dir/build/march-core"
  label=early
  if [ "$version" = e3efe45d2 ]; then
    label=old
    PYTHONPATH="$dir/source:$PYTHONPATH" python3 tools/kin52/stages.py > "$B/pre.txt"
    PYTHONPATH="$dir/source:$PYTHONPATH" python3 tools/kin50/openings.py > "$B/before.jsonl"
  fi
  PYTHONPATH="$dir/source:$PYTHONPATH" python3 tools/kin51/hefei.py --baseline
  for i in 0 1; do cp "build/kin51/old$i.json" "$B/$label$i.json"; done
done
python3 tools/kin52/stages.py > "$B/post.txt"
python3 tools/kin50/openings.py --check > "$B/after.jsonl"
python3 tools/kin50/compare.py "$B"
python3 tools/kin52/observe.py
python3 tools/kin52/player.py 2026
python3 tools/kin52/player.py 88
python3 tools/kin52/player.py 2026 wu
python3 tools/officer-placement/audit_campaign_stats.py --check
python3 -m unittest test_remake_node_refill_affordability.NodeRefillAffordability.test_formal_preview_and_actual_cold_node_four_combinations
sh tools/kin52/check.sh
node tools/kin52/ui.cjs
shasum -a 256 -c docs/verification/kin52/SHA256SUMS
```
