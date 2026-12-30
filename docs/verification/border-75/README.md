# 共邊柔化 75%

[遊戲洛陽近景](luoyang.jpg) · [桌面滑桿](start-1440.jpg) · [手機滑桿](start-390.jpg) · [本機預覽](http://127.0.0.1:18837/#v=75&date=mainland184-02&scope=core&layer=realm&x=1052&y=487&z=19&raw=0)

[基準與門檻](plan.json)以 06f96054c 的滑桿 75% 為準。[改動前雜湊](baseline.sha256)記錄舊版三份遊戲資產及當時匯出的 level-75.json（另存 golden.json）。[復核](compare.log)以該版本還原完整開局，驗證舊表及新輸出。原始資料及門檻見[地圖開發規則](../../map-development.md)、[輸入](inputs.sha256)及[派生資料](derived.sha256)。

* 共邊的原始弧長樣本 P 與受限平滑樣本 S 先取 P + (S − P) × 0.75，再按原有 0.045 誤差與 1/64 單位擬合。沿用原岸線保護和交點。基表 971 弧中 173 弧由岸線與界河規則接管，餘下 798 弧加南亞 10 弧及西域 4 弧，全數與凍結的 75% 控制點吻合。滑桿仍可選 0% 到 100%，保留網址內的指定值。
* [30 個劇本 × 2 種範圍](verified.json)共 10,862 筆城池。全部地圖更新了城界和勢力外框，原點選輪廓、歸屬、界河、標題位置和共邊引用全數一致。預覽的視窗裁切範圍隨控制點更新。[地理快取](physical-after.log)前後 14 項通過。[基表驗證](verify.log)的 6,340 處分期城址均在區內，雙向偏移最大取樣值 0.7301，近岸 0.2237 地圖單位。[全檔拓撲](topology.log)檢查了開局實際使用的 780 條可調弧及 563 段固定線，無新增交叉。另 32 條未在開局使用，只計入[端點及曲線檢查](check.log)。
* [43 項地圖回歸](maps.log)、[七個遊戲視角](game.json)、[滑桿與分享](browser.json)、[興古邊緣點選](pick.log)和[打包測試](paired.log)通過。觸控及手機視窗使用 Chromium 模擬。首次逐值比較遇到 JavaScript 負零，將其按 JSON 規則記作 0，未放寬容差。[首次打包測試](paired-initial.log)兩個裝置都預期木鹿為普通城。按既有 frontier_openings.py 的大城設定修正斷言，保留其餘四城的普通城檢查，遊戲城級未變。[打包清單](bundle.json)中的提交號為測試時工作樹基底。

## 復算

從專案根目錄執行，保留基準提交。套件沿用[原預覽](../border-slider/README.md)的版本及路徑。地理驗證另以符號連結載入 Shapely，使 SciPy 使用相容的 NumPy。

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=source:tests:tools/economy-balance
B=build/border-75
D=docs/verification/border-75
mkdir -p "$B" build/han-autonomy
python3 tools/gis/physical.py before
PYTHONPATH=build/han-autonomy/gis python3 tools/map-558/curves.py
shasum -a 256 -c "$D/inputs.sha256"
ln -sfn "$PWD/build/ui33/deps/shapely" "$B/shapely"
PYTHONPATH=build/han-autonomy/gis:$B python3 tools/map-558/verify.py
python3 tools/border-slider/openings.py
node tools/border-slider/compile.cjs
PYTHONPATH=build/han-autonomy/gis python3 tools/border-slider/samples.py
PYTHONPATH=build/han-autonomy/gis python3 tools/han-curves.py
node tools/border-slider/check.cjs --geometry
shasum -a 256 -c "$D/derived.sha256"
python3 "$D/compare.py"
PYTHONPATH=build/ui33/deps python3 tools/border-slider/topology.py
bash tools/map-545/check.sh
python3 -I -S -B game/build_web.py --output "$B/web"
sed 's@../browser-tests/@../../tools/browser-tests/@g; s@build/m558/@build/border-75/@g' tools/map-558/playwright.config.mjs > "$B/playwright.config.mjs"
tools/browser-tests/node_modules/.bin/playwright test --config "$B/playwright.config.mjs" -g 'World campaign toggles districts' --workers=1
python3 tools/gis/physical.py after
shasum -a 256 -c "$D/SHA256SUMS"
```

分別啟動 `python3 tools/border-slider/serve.py` 及 `python3 -I -S -B game/serve.py --port 18838`，在另一終端驗證。

```sh
node tools/border-slider/browser.cjs
node tools/council-25/maps.cjs http://127.0.0.1:18838/ build/border-75/game
node docs/verification/border-75/pick.cjs
```
