# 人物轉頭與俯仰校訂

[俯仰前後對照](pitch.jpg) · [文吏轉頭對照](angles-clerks.jpg) · [武將轉頭對照](angles-officers.jpg) · [平冕](ceremony.jpg) · [四組專屬肖像](four.jpg) · [現役名冊](cards.jpg) · [20° 至 25° 樣本](wide.jpg)

依[本輪計畫](plan.md)與[美術規則](../../art-development.md)檢查全部可調用的單人畫像。對照為[文吏擴充階段](../frontier-clerks/README.md)提交 `b2a0c4828bb0042c55efaabee8c182c87ff9d119`。逐一量測正式 WebP，依服裝與分期套用畫面鏡像。僅在離線驗收使用模型，遊戲沿用原先的肖像鍵與尺寸。

| 項目 | 校訂前 | 校訂後 |
|---|---:|---:|
| 有效量測 | 2,609 | 2,609 |
| 左右偏轉大於 25° | 584 | 0 |
| 仰角大於 16° | 202 | 0 |
| 低頭達 10° | 59 | 0 |
| 兩軸同時超限 | 41 | 0 |
| 去重後超限 | 804 | 0 |

[全量結果](results.json)包含各類極值及重畫數。左右實測範圍 −24.970140° 至 24.941795°，俯仰 −9.954370° 至 15.993605°。模型根據繪像估算姿勢，保留六位小數供比較。小數位數不代表量測精度。圖說只顯示一位小數，例如文吏範例的夫餘舊圖左轉 25.04°，畫面標成 25.0°，仍須重畫。

- 804 幅包括 450 幅常服名冊圖、13 幅分期、2 幅獨立帝服、1 幅對話人物、51 幅混合來源子女、287 幅域外文吏。其中 252 幅為現役文吏，35 幅為舊鍵。其餘 1,805 幅逐檔雜湊相同。[更換前](before.json)和[更換後](after.json)依序列出類別、左右、俯仰、SHA-256、邊長及鏡像。部分大典服飾為該角色的預設立繪，歸入常服名冊。
- 第一批 584 幅，補查俯仰增加 220 幅。[分組](sheets.json)及[追加分組](pitch.json)以既有畫像為逐格參照，使用內建 ImageGen 重畫。[追加一](retry1.json)改善部分過於集中的正面構圖，[二](retry2.json)、[三](retry3.json)、[四](retry4.json)處理剩餘角度，[五](retry5.json)處理冕旒。共量測 1,168 個候選。[未採用](unused.json)有 161 個超限、197 個備選及 6 個冕旒待修原稿。部分補稿以先前的原稿為參照，見分組中的 ref。
- [成品清單](installed.json)按原路徑列候選格、角度、雜湊與來源框左上角及邊長。[切線](cuts.log)以相鄰像素差定位。z04 第四條直線曾受髮緣干擾，複核後採 836 像素，重新切分、估測及選圖。格內有效邊長 199 至 1,254 像素，607 幅正規化至比來源格稍大的既有輸出尺寸。保留檔案尺寸不能增加原稿細節。465 幅武將另按雙眼、口及下巴重算[小圖取景](frames.json)。
- 6 幅大典圖的生成稿珠串數量或位置不穩。先取無旒畫稿，再按 [5.64](../map-564/README.md) 的製作工具定位前後兩端，各十二旒、每旒十二珠，後旒依髮冠遮擋。曹髦用珊瑚，曹丕、劉禪、孫亮、曹操及袁術用白玉。只在製作階段繪製，重新測量合成後的成品。
- [常服對照](officers.json)按 1,245 人計。方向 0 至 5 為左上、正上、右上、左、正面、右。[文吏權重](selected.json)依次列來源、方向、左右、俯仰、雜湊、萬分比。61 組各六男六女，組別等權且男女分算，與常服六方向相差最多 0.000872 個百分點。單一地區、家屬避重後的條件機率可能不同。
- 732 張現役文吏無檔案重複，同組 4,026 對均未達 SFace 0.85 複核值。州胡與東濊第二舊鍵分開重畫後，舊鍵測試的不同圖數由 447 增為 448，已新增兩鍵不同的斷言。全庫仍有六對早期相同圖檔，皆為原有州胡別名或舊鍵，詳見結果。武將同人不同期、不同服裝不互比。對同人物有複數合格候選者，兼顧原貌與降低跨人相似度。[複核名單](near.json)中武將 323 對，子女專圖 42 對，部分五官仍相近，造型、表情或服飾有別。此值僅供插畫複核。[圖一](review-1.jpg) · [圖二](review-2.jpg) · [圖三](review-3.jpg) · [圖四](review-4.jpg) 。每兩幅一對，按分數降序。
- [回歸](regression.log)涵蓋 10 組 Node 與 125 項 Python 測試。[30 個劇本](replay.json)共 4,768 組招募對照，查驗角色、亂數與精簡存檔重載。[瀏覽器](browser.json)讀取[靜態建置](build.json)的中文名冊、日文事件與子女畫像。建置記錄的 commit 是建置時的父提交，內容依工作樹雜湊辨識。

## 由封存原稿復算

使用含本版程式與驗收資料的獨立工作樹。沿用[文吏環境](../frontier-clerks/README.md)及[兩個模型](../map-520/README.md#從歸檔原稿複算)，安裝 sharp、cwebp 及 tools/browser-tests 的 Playwright 和 Chromium。版本、平台可能影響編碼及浮點結果。以[封存原稿](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/cac2713ae21890361a7f327555ccbba6dfa0ef6e)為固定輸入，[提示詞](prompts.json)僅記錄創作過程。重送相同提示詞無法保證同圖。

以下命令會還原該工作樹的指定人物資產，再重新產生成品。從空的 build/turn25 起跑。每階段遇到差異便停止，檢查切線、參照、未匹配圖與結果。

```sh
set -eo pipefail
. tools/map-502/env.sh
d=docs/verification/turn25
b=build/turn25
t=tools/turn25
mkdir -p "$b/raw"
git fetch origin codex/turn25-validation-archives
git archive cac2713ae21890361a7f327555ccbba6dfa0ef6e | tar -xf - -C "$b/raw"
git restore --source=b2a0c4828bb0042c55efaabee8c182c87ff9d119 --worktree -- game/assets/{court,officers,frontier} game/officer-paintings.js game/portraits.css source/remake/local_portrait_data.py
bash "$t/recheck.sh"
cmp "$b/cuts.log" "$d/cuts.log"
PYTHONPATH=source python3 -B "$t/replay.py"
bash "$t/regression.sh"
python3 -B game/build_web.py --output build/clerks/site
node "$t/browser.cjs"
shasum -a 256 -c "$d/SHA256SUMS"
```

本輪另在隔離目錄從 66 份封存 PNG 和原版遊戲檔重算。初次從子目錄提取對照檔時，Git 未識別該目錄，已改在倉庫根提取並啟用管線錯誤檢查。補齊輸入後，全部 804 幅成品逐檔相同，前後量測、候選選擇、未採用項、相似度、取景、樣式、角度對照圖與權重亦相同。回歸針對原基準執行。交付時主線已更新至 022aac8b，僅涉及 CI 及其文件與測試，未改動人物資料。
