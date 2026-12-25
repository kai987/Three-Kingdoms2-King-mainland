# Map 5.42 戰場回放效能

本輪僅調整用戶端取圖、面板和繪製。對照分支、提交和驗收條件見 [base.txt](base.txt) 和 [plan.md](plan.md)。沿用既有戰鬥結果，沒有新增結算或更動存檔。

## 同機重播

Chromium 在 3 倍鏡頭下以 20 隊、12 步的合成戰報重播。第一幀後每隔 65 毫秒推進一次模擬時鐘，共 24 次。兩版各開新頁，五組輪流交換先後。所有組的座標、步數與字幕相同。第 1、13、24 幀的畫布雜湊、標題和說明長度一致。三個水戰進度的畫布雜湊也相同，含暴雨。

|計量|對照|本版|
|---|---:|---:|
|初始化至純移動的舊戰鬥 PNG 請求|30|0|
|24 幀內重驗路徑|120|0|
|24 幀內重建快照|48|0|
|24 幀內選取戰場|48|24|
|部隊圖集繪製|480|109|
|DOM 變更，含屬性|1,200|46|
|其中子節點與字元變更|144|11|
|24 次動畫回呼合計中位數|12.5 ms|7.2 ms|
|三次像素讀回與雜湊合計中位數|107.1 ms|107.2 ms|

回呼耗時含計數及繪圖提交，下降 42.4%。此數據不含另列的讀回時間，無法推算完整 GPU 成本、幀率或換旬速度。時間僅供參考。五組都通過次數及畫面門檻，沒有丟棄配對。首次播放需要舊素材的計略時仍需等候 30 張圖，檔案共 124,400 位元組，第二次沒有新增請求。未使用新地形模組時保留原來的預載流程。

## 複用邊界

- 戰報入口先驗證並複製路徑，每次回呼只計算一次移動位置。公開查詢仍驗證輸入。面板在同一演出中只改變有差異的座標、步驟與字幕。切換演出、重掛視圖、選將、控制項或素材變更會刷新面板。單挑仍更新裝備。測試在相同版本號更改兵力和體力後重掛，確認讀到新值。
- 放大時依目前視窗裁減部隊，四周多留 24 個戰場單位，旗位仍採計畫外鄰隊。地表分類跟隨地圖重建。水戰只共用固定種子的水紋、船體尾流和雨線參數，天候、回放進度與戰果取自當前輸入。
- [play.txt](play.txt) 對照上一版的丹陽戰局，桌面及模擬觸屏均在戰日 2 結算，攻方損失 388、守方損失 18。[integration.txt](integration.txt) 和 [graphics.txt](graphics.txt) 記錄縮放點選、靜止重繪、335 種配置與 Canvas 回退。[frontend.txt](frontend.txt) 保留全部前端測試。

## 未配對階段

start.jsonl 為初始對照，first.jsonl 為第一輪改動，scene-first.txt 為戰報回歸。首次加入水戰檢查時測試頁漏載船隊腳本，未取得完整樣本，修正測試載入後記錄 water.jsonl。試刪面板底色使畫布雜湊改變，停止採用並恢復原繪法，見 rejected-hud.jsonl 和 retained-hud.jsonl。以上都未計入五組配對。

## 復算與重跑

在專案根目錄以 Python 3.13 復算既有資料。重跑使用 Node 24 和 tools/browser-tests 的 Playwright Chromium，Git 需含 plan.md 所列對照提交。

```sh
d=docs/verification/map-542-render
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B "$d/report.py" | diff -u "$d/report.txt" -
```

若本機尚未啟動遊戲，在另一個終端執行 `python3 -I -S -B game/serve.py --port 8602`。以下命令保留已歸檔原始資料，測量結果輸出到終端。

```sh
d=docs/verification/map-542-render
node "$d/bench.cjs"
node "$d/lazy.cjs"
node docs/verification/map-537-542/integration.cjs
node docs/verification/map-537-542/check.cjs 542
node docs/verification/map-537-542/browser.cjs
sh docs/verification/unified-districts/check.sh
```
