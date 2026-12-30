# 南海礦產與稱銀交易驗收

對照為 `codex/kushan-crossings-products` 的 `819382a69b8717f74ed2893c0cdb7a4976e35f46`。本輪分支 `codex/south-seas-minerals`，範圍為 184 至 279 年的 30 期全域及普通地圖。[史料、容量與交易規則](../../production-trade/minerals.md#吳使所聞與南海貨市) · [地圖](south.jpg) · [錫礦篩選](tin.jpg)

## 證據及限制

- 《太平御覽》卷七九〇引《異物志》記金鄰出銀，另引《外國傳》記相對位置。據此不能確定吳使親見稱銀，也無法將銀礦定位到特定古井。遊戲保留原有金鄰地望假設，以桂河流域作產區示意。泰西宋托礦並未移入金鄰。林邑、扶南和頓遜參照地質資料，未採用古代礦山遺址等級。任一事件都不會直接增加資源。
- 以[金鄰等五處原始輸入](../../../tools/minerals/sites.csv)驗證兩種投影。初查廣南採到附近地點檢索中心，復核後改為 Bông Miêu 礦山條目的 108°24′39″E、15°24′27″N。入口依網格定位，偏移上限 3 地圖單位，不能跨區或落水。新場只有 Romchek 入口微調 1.611。全數 63 場 × 30 期共 1,890 次匹配，原有 58 處未動。[年代及投影](survey.txt) · [五處獨立水面檢查](land.txt)
- [未配對表](../../../tools/minerals/unmatched.csv)中的宋托、磅同金山和達瓜巴均在現有城區之外，沒有修改疆域或挪動候選點。初查拉廊另有概略點，實裝以 Bangrin 座標為準。原有鹽瀆及扎瓦爾繼續保留，共 150 次未配對檢查。任一期變為可配對須重新審核。[結果](unmatched.txt)
- 經濟維持第八階段選用，未做長期物價、獲勝率或產能准入測試。金鄰稱銀沿用整批實物，沒有引入歷史銀重、無限收購、貨幣增發或新的轉運捷徑。低品位錫礦的容量及可開採性屬遊戲假設，委任經營不主動投資。

## 回歸

| 項目 | 判定與結果 |
|---|---|
| 存檔 | [基準](baseline.txt)與[實驗](openings.txt)使用種子 18402、觀戰、相同開局參數。普通 47 場不變，全域 58 至 63 場。60 組舊檔載入後與各自新局壓縮存檔相等，重讀後仍然相同，逐城核對人口、職業與餘額。僅對完整舊場址表補五筆空場，殘缺新檔仍拒絕。已採舊場另測保留數量 |
| 礦冶與運輸 | [20 項](mining.txt)含全場單次採收掃描、付費開工、缺工、庫存、AI 跳過貧礦、林邑至交趾海運報價。208 年十月另向扶南試驗庫存加入一批銀換取金鄰兩批香料，要求雙向實運、重詢不能再賣、存讀後同旬重複結算只交割一次。沒有測量歷史銀價 |
| 介面 | [Chromium](browser.txt)核對 184 年全域物產 48 城 63 處，金屬 39 城 50 處，金銀各 7 處，錫 3 處。逐一點選五個場址驗證城市和圖標，切換繁中、日文及窄屏。無頁面錯誤，修訂號不變。[打包記錄](build.txt)的提交值為基準，實測內容另列摘要 |
| 其他 | [42 組地圖](maps.txt)、[事件](events.txt)、[軍議](strategy.txt)、[產業、使節、網頁等 Python 回歸](regression.txt) |

沿用產業結算入口。開設在命令成功時付費，每旬人力分派後推進工程，廿一日先採收再完工。完成標記、讀取不結算與玩家觀戰同規則維持不變。貨市讀取當下所有者、權限、存貨、倉容、人力和通路。只有城市集合可重用礦點索引，庫存或工程變動後的下次查詢立即可見。

## 復算

使用含基準的 Git 副本，從根目錄執行。下例將舊版源碼放在獨立的建置目錄，不切換現行分支。使用本專案的 GIS、Node、Playwright 和 Chromium 測試環境。

```sh
d=docs/verification/south-seas
b=build/south-seas
base=819382a69b8717f74ed2893c0cdb7a4976e35f46
mkdir -p "$b/reference"
git archive "$base" source | tar -x -C "$b/reference"
test -e "$b/reference/game" || ln -s "$PWD/game" "$b/reference/game"
export PYTHONPATH=source:build/m410/packages:build/m411/packages:tests
export NODE_PATH="$PWD/build/m325/node_modules" PYTHONDONTWRITEBYTECODE=1
PYTHONPATH="$b/reference/source:$PYTHONPATH" python3 -B -c 'import runpy,sys,remake; assert "reference" in remake.__file__; runpy.run_path(sys.argv[1])' "$d/openings.py" --baseline
shasum -a 256 -c "$d/baseline.sha256"
python3 "$d/openings.py"
node tools/minerals/survey.cjs --show
node tools/minerals/survey.cjs --unmatched
python3 "$d/land.py"
python3 -m unittest test_remake_mining
python3 -m unittest test_remake_industry test_remake_production_trade test_remake_strategy test_remake_southern_mission test_remake_southern_route_pairs test_remake_web_build test_remake_view_transport test_remake_browser_runtime
node tests/test_remake_events.cjs
node tests/test_remake_strategy.cjs
bash tools/map-545/check.sh
python3 game/build_web.py --output "$b/site"
(
  python3 -m http.server 8956 --bind 127.0.0.1 --directory "$b/site" &
  server=$!
  trap 'kill "$server"' EXIT
  PUNJAB_URL=http://127.0.0.1:8956/ node tools/punjab/browser.cjs
)
shasum -a 256 -c "$d/SHA256SUMS"
```
