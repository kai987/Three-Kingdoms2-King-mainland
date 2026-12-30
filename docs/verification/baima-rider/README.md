# 白馬之戰封面

基準 60fad333389bf45defb8b1855520023667ba380d。只替換 baima 的標準版 1672 × 941 與圖鑑版 3840 × 2160。沿用 200 年官渡劇本、曹操勢力、原有題注與左側選單。圖鑑版由同一張 1672 × 941 新畫輸出，並非原生 4K 作畫。

首版調整黑馬的馬頸遮擋、鞍上雙腿和持蓋者，近景士兵驚呼的神態過於相似，未採用。第二版再分別調整五人的眉眼與嘴形。人工檢視成品可見遠側右手藏在黑馬頸後，兩隻靴子分居鞍座兩側且大致齊平，持蓋者雙手握住同一支直桿。沿用原關羽面部圖層、直矛與環首刀。遊戲選單的漸暗遮罩會蓋住部分左側士兵，劇本圖鑑可查看整幅無遮罩畫面。

使用專案原美術輸出流程，來源 PNG 由本機 generated_images 保存。從專案根目錄重現，先準備鎖定的 Web runtime、Playwright Chromium、ffmpeg、cwebp 和 Pillow。render.sh 只寫入上述兩個 WebP。比對前後的雜湊、直矛採樣、載入與尺寸檢查見 results.txt。標準版與 4K 版均須載入成功，兩種實機尺寸皆須通過封面到劇本再至圖鑑的操作。

```sh
d=docs/verification/baima-rider
mkdir -p build/baima-revision
sh "$d/render.sh"
shasum -a 256 -c "$d/SHA256SUMS"
python3 -B docs/verification/cover-order/shaft.py
node tests/test_remake_loading_cover.cjs
PYTHONPATH=source:tests python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries.test_historical_covers_have_distinct_previews_and_4k_art_at_both_entry_points
python3 -B game/build_web.py
TK2_STATIC_TEST_PORT=8947 node tests/browser_static_server.mjs build/web &
server=$!
node "$d/preview.cjs"
kill "$server"
```
