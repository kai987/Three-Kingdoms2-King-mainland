# V3.6.0 換旬與地圖操作

本輪對照為 `580bcf39ca82b24944d51f73890271a0053ba671`。主線基準、劇本、種子、暖機及門檻見 [plan.json](plan.json)。不變更經濟參數、隨機抽取順序、戰役存檔格式或 GIS。未加入另行評估中的物產交易實驗。

## 換旬

每個劇本各做三輪配對，每次啟動新行程並先暖機一旬。每輪取連續八旬的平均 CPU 時間，再按三輪取中位數。使用全域、史實壽命、普通難度、觀戰、原生 Rust 行軍核心。中期輸入是先前自動觀戰產生的 [第 99 旬快照](turn99.json.gz)，載入後以遊戲實際回傳的旬次做配對。兩個版本共計 96 次計時，48 對完整視圖與精簡存檔的 SHA-256 逐旬一致，存檔含亂數狀態。

| 劇本 | 命令及視圖，毫秒／旬 | 加上視圖和存檔序列化，毫秒／旬 | 全程降幅 | 行程峰值記憶體，MiB |
| --- | ---: | ---: | ---: | ---: |
| 210 年 11 月開局 | 559.44 → 537.03 | 638.74 → 616.50 | 3.48% | 509.6 → 504.3 |
| 209 年 6 月中期 | 940.30 → 870.75 | 1044.03 → 974.82 | 6.63% | 611.4 → 649.6 |

兩組等權的完整時間從 841.39 降至 795.66 毫秒，減少 5.43%。峰值為 macOS 的行程最大常駐記憶體，包含載入與校驗。中期多用約 38 MiB，增幅 6.25%，在追加試驗的 10% 上限內。這些數值只適用於本次本機樣本。用戶端的等待時間還包括 Worker 往返和畫面更新。

- 勢力財政報價採用同一套規則。從開始預測到傳回預算只讀取一次同城同制度的農業係數，跨屯田改制重新計算。基礎收入沿用原有分期、季節、工程與產能條件。地方災損、徵兵與當月收益仍逐月套用。命令完成或拋出例外即丟棄本次資料，同旬下一筆命令會重新讀取人員、政策、農田與工程。
- 冬季行程預測用整數公分母累加路段，不逐段捨入。結冰時截止，抵達後才補算餘日口糧。以 120 組固定種子案例核對原分數算法。
- 物流檢視與地理資料共用容器複製函式。獨立啟動伺服器及瀏覽器專用 Worker 在標準回收門檻為 700 或 2000 時一次調為 14000。保留循環回收與其他自訂門檻，匯入函式庫不修改執行環境。
- [第一輪](first.json)只改算法與檢視，完整耗時減少 1.40%。最初基準目錄缺少 Rust 連結，在首個樣本前停止。補齊後重跑。依[補充計畫](second-plan.txt)再測啟動配置。初版只識別 700，實測環境為 2000，故中止並保存 [7 組已完成記錄](inert.json)，未納入統計。[最終原始資料](turns.json)包含每次指令耗時、全程耗時、記憶體與校驗值。最終對照無缺樣。

## 地圖

以 Chromium 156 的桌面 1440×920、觸控指標模擬 390×844 各交替三輪。每輪 36 幀，每幀三次位移，再集中送出六次縮放輸入。兩種寬度的縮放視口寫入均由六次降至一次。每輪拖曳各寫入兩次，起點、終點、縮放、圖標數及手勢結束狀態均一致。三輪拖曳幀距 P95 的中位數，桌面為 83.3 → 83.3 毫秒，窄螢幕為 49.9 → 33.3 毫秒。單輪差異較大，不能據此推斷實體手機幀率。詳見[逐幀記錄](map.json)。

主地圖保留每筆移動與縮放的世界座標變化，在繪製前合併同一幀的提交。放開、取消、再次按下或執行相機命令時同步對齊。沒有更改河道、區界、港標、道路、地圖素材與點選規則。

## 重現

在根目錄按專案測試文件備妥 Python、Rust 原生行軍核心與 tools/browser-tests 的鎖定依賴。實測為 macOS arm64、Python 3.13.16。下列指令使用新的輸出目錄。地圖測試另開終端執行 `python3 -I -S -B game/serve.py --port 18960`。

```sh
D=docs/verification/perf60
B=$(mktemp -d)
mkdir -p "$B/base/build"
git archive 580bcf39ca82b24944d51f73890271a0053ba671 source | tar -x -C "$B/base"
ln -s "$PWD/game" "$B/base/game"
ln -s "$PWD/build/march-core" "$B/base/build/march-core"
export PYTHONPATH=source:tests PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
shasum -a 256 -c "$D/SHA256SUMS"
python3 tools/perf60/turns.py verify "$D/first.json"
python3 tools/perf60/turns.py verify "$D/turns.json"
node tools/perf60/map.cjs "$D/map.json" verify
python3 tools/perf60/turns.py "$B/base/source" "$B/rerun.json"
node tools/perf60/map.cjs "$B/map.json" http://127.0.0.1:18960/
bash tools/perf60/check.sh
```

## 瀏覽器換旬補測

基準為上列對照，候選程式為 `4ceb30365a81d23b3135fa1b0a430a49eeac639b`。各自依 [網頁建置說明](../../web-deployment.md)產生靜態包，分別置於本機 HTTP 伺服器的 control 與 new 目錄。自同一觀戰檔各前進六旬，另開瀏覽器環境無計時掛鉤重放。比對存檔與完整視圖，使用未掛鉤的 control_ms，含畫面更新與存檔。這是單組短測，不能代表所有劇本與裝置。

```sh
PYTHONPATH="$B/base/source:$PYTHONPATH" python3 tools/perf60/turns.py save 1 "$B/mid.json"
for arm in control new
do
  node tools/browser-tests/profile-observer.mjs --decisions "http://127.0.0.1:18961/$arm/" 6 "$B/mid.json" >"$B/$arm.jsonl"
done
python3 tools/perf60/web.py "$B"
python3 tools/perf60/web.py "$D"
```

本機回歸涵蓋 219 項 Python 測試、45 份地圖測試腳本及 Worker 語法檢查，均通過。隔離建置基準時，初次缺少美術來源，使用符號連結也遭資產檢查拒絕，改用同版實檔，並補齊原生核心後完成打包，未放寬檢查。

六旬的存檔與完整視圖逐旬吻合，平均實際耗時 1934.67 → 1792.50 毫秒，下降 7.35%。原始紀錄見[對照](control.jsonl)及[候選](new.jsonl)。[本機回歸紀錄](tests.txt)
