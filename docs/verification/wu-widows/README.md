# 二喬在孫吳的開局與婚姻紀錄

基準為 `d7f626e259d878369939cf8b1e13c3cfdf150e30`。本次僅改 211 年以後（含 211 年）開局時仍在世的二喬。貂蟬沿用下邳在野的設定，三人的生卒與登場年不變。

## 戰役

- 讀取劇本時政權與居城各確定一次。二喬在孫吳廬江任職，開局帶兵為零，不參加初始兵力分配。只有新開局配置人員。讀取舊檔和逐月結算都不重設歸屬。
- 啟用開局婚姻紀錄時，家族名冊與本局家譜從同一份登記讀取孫策和大喬、周瑜和小喬的舊婚姻。婚年 199、喪偶年 200 與 210 沿用本作分期。只查兩對人物和本局名冊，無須掃描候選人或寫入存檔。丈夫只在家錄顯示，無法出仕。舊婚姻不參與配偶名額、生育或家族異動。玩家再婚後仍可查原婚姻。親子關係沿用原紀錄，沒有從婚姻推斷生母。
- [調整前](before.csv)及[調整後](after.csv)使用種子 2026、實裝路線、史實女性、開局婚姻、觀戰席位。門檻為 30 個劇本各兩種地圖全部完成，居城、歸屬、婚姻對象與年份全數符合，其他武將駐地、全體起始兵力和城池物資零差異。實測 60 組全數配對。每種地圖有 12 個劇本受影響，大喬 11 個、小喬 12 個，238 年僅小喬在世。
- 初次核對發現兩項差異。舊邊城測試假定在仕名冊只有調動，現獨立核准兩個指定的廬江零兵席位，原有逐人比對保留。兵力表只登錄在仕者，二喬由無列變為零。改用每位實際人物的兵力比對，保留城池庫存及其餘駐地的逐項校驗。
- 以 211 年潼關、217 年漢中及 238 年遼東的上一版全域壓縮存檔測試。讀檔後人員沒有強制改隸，原樣輸出一致。另測再婚後重讀、同一畫面重讀及歷史家譜隔離。以 211 年資料在 Chromium 1440 與 390 像素視口測試軍議婚姻記錄及家譜元件，確認中文和日文喪偶標示與年份。此項採用獨立元件測試，未啟動完整戰役介面。

## 盛裝分齡畫稿

![上排青年，下排中老年，依次為貂蟬、大喬、小喬](art/before-after.png)

| 人物 | 推定年齡 | 場景 | 轉頭 | 俯仰 | 側傾 |
| --- | --- | --- | ---: | ---: | ---: |
| [貂蟬](art/diaochan.webp) | 50 歲 | 長安月夜、緋色鳳紋衣 | 7.99° | −3.34° | −3.36° |
| [大喬](art/daqiao.webp) | 55 歲 | 皖城雨霽、青玉雙鳥 | 22.72° | −0.65° | 1.14° |
| [小喬](art/xiaoqiao.webp) | 53 歲 | 江東夕照、花枝金燕 | −15.10° | −6.35° | −0.38° |

三人各用原盛裝畫作參照。場景、外貌與服飾屬美術想像。每張原稿 1254 × 1254，依[取景參數](art/export.sh)直接輸出 1080 × 1080，未放大。貂蟬首稿轉頭 25.35° 超過 25° 上限，重繪後通過。[實際角度與原稿雜湊](art/angles.json)按 `tools/faces90/audit.py` 的量測方法取得。原稿、方圖及 274、160、40 像素縮圖均檢查過髮頂、肩線、下頜與眼神。畫稿單獨保存，沒有覆寫遊戲立繪或改動分齡切換。

## 複驗

從專案根目錄執行。基準快照、遊戲輸入與本輪樣本均可由 Git 取回。

```sh
set -e
p=docs/verification/wu-widows
d=build/ladies-late
mkdir -p "$d/baseline"
git archive d7f626e259d878369939cf8b1e13c3cfdf150e30 source | tar -x -C "$d/baseline"
ln -sfn "$PWD/game" "$d/baseline/game"
PYTHONPATH="$d/baseline/source" python3 "$p/verify.py" > "$d/before.csv"
PYTHONPATH=source python3 "$p/verify.py" "$d/before.csv" > "$d/after.csv"
diff "$p/before.csv" "$d/before.csv"
diff "$p/after.csv" "$d/after.csv"
PYTHONPATH="$d/baseline/source" python3 "$p/save_check.py" before
PYTHONPATH=source python3 "$p/save_check.py" after
PYTHONPATH=source:tests python3 -m unittest test_remake_historical_scenarios test_remake_placement_completion \
  test_remake_lineage test_remake_family_changes test_remake_save_transfer test_remake_women_lifespans
node tests/test_remake_lineage.cjs
node tests/test_remake_strategy.cjs
shasum -a 256 -c "$p/SHA256SUMS"
```
