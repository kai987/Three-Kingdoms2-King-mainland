# Court Miu 印文字型

以開發分支 090f8f38d2bea8ef17e9a139d087b3b9ba33c95b 為對照。只更換劇本及寬屏戰役印章的字型與印框，不改動印文、人物名稱、存檔或回合。僅對既有的 faction(owner) 結果檢查一次字集。

## 設計與授權

查閱[方正字跡繆篆](https://www.foundertype.com/index.php/FontInfo/index/id/6568)時未確認有免費嵌入網頁及重新分發的授權。[霞鶩篆書](https://github.com/lxgw/LxgwSeal)的字體風格為小篆。兩者都未打包。參考[李輝的繆篆研究](https://www.fdgwz.org.cn/Web/Show/4430)，以方折盤曲、適合印面的筆畫重新設計。為了讓小尺寸的印文易讀，部分字形保留今文字形特徵，未按出土印拓逐字摹刻。

字型與 tools/court-seal 下的原創筆畫均依專案 MIT 授權。每字採 20 格座標和獨立筆寬，以 M、L、H、V、Z 記錄中心線。產生器不讀入第三方字型。筆畫或別名字集變動後須同步更新遊戲中的人名篩選。固定印文有史傳、假想、主君，並覆蓋設計樣張的漢印、丞相、東漢、曹操、漢記、軍令。人名若有缺字則整枚使用原字型。窄屏的橫排人名保留正文字型。

## 驗收與重現

在根目錄執行，沿用專案的 Chromium 測試依賴。產生字型時使用 Python 3.13.16、fontTools 4.57.0、Shapely 2.1.2、NumPy 2.5.5。一般遊玩和網頁建置不需要安裝這些字型工具。

```sh
export PYTHONPATH=source:tests
python3 -B tools/court-seal/build.py
python3 -B docs/verification/court-seal/coverage.py
shasum -a 256 -c docs/verification/court-seal/SHA256SUMS
node tests/test_remake_officer_controls.cjs
python3 -B -m unittest test_remake_web_build.EventSceneStaticBoundaries test_remake_web_build.WebBuildBoundaries.test_local_script_and_stylesheet_versions_hash_the_published_contents
python3 -B game/build_web.py --output build/web
cli=tools/browser-tests/node_modules/@playwright/test/cli.js
for suite in court-seal court-menu-v2 court-alignment court-mirror; do
  node "$cli" test --config docs/verification/$suite/playwright.config.mjs --workers=2
done
node "$cli" test --config tools/browser-tests/playwright.config.mjs --workers=1 --project=desktop-chromium --reporter=list -g "succession updates live faction names"
```

門檻為字集與篩選完全一致、字形不越框、授權內嵌、TTF 轉存不丟字、相同環境重建 WOFF 逐位元組相同。測試從赤壁進入，涵蓋繁中桌面 1672×941 和日文觸控 390×844，檢查各自可見的印章，切換 197 年假想劇本並回到 208 年，驗證曹操及中立名稱。每頁字型只下載一次且回應 200，頁面例外為零。另驗證既有選單、鏡像框、繼位與讀檔。初次改用另一個名稱函式時武將控制測試失敗，已恢復既有名稱入口並重跑。本輪指定案例全部通過，未執行全量 CI。結果見 results.txt。coverage.py 另產生 build/ui33/Court-Miu.zip，內含桌面與網頁字型、筆畫來源及 MIT 條款。
