# 文吏 4 × 3 圖集與直接取景

> 本頁為 `760bb5702a64b973dece22fbdc6b11f8dce4cf4a` 的驗收紀錄。實裝名冊已隨[同勢力文吏重繪](../art35/README.md)更新。復算本頁數據請使用原版本。

[完整人物校閱](../art31/gallery.html) · [本土與域外示例](../art31/civil.jpg) · [美術規則](../../art-development.md#地方文吏與子女畫像) · [驗收範圍](plan.md) · [量測結果](results.txt) · [所有候選](trials.csv)

以 `2f89e6e4a1320311965024b16ba1504d24559ffb` 實裝圖為基準。原取景框小於 274 的本土 4 人及域外 1,135 人逐人重繪，包括[先前四人試樣](../art33/README.md)。原來足夠大的 101 張文吏、混合來源子女專用圖及帝服沿用原檔。1,240 張文吏的成品都是 274 × 274，原取景框小於成品的數量從 1,139 降到 0。角色、檔名、出現權重和存檔對應均維持原狀。

## 取景和選用

用 OpenAI 內建圖像工具按[統一繪圖指令](prompt.txt)重繪。特定補稿另記[繪圖指令與輔助參照](retakes.json)，其中 alsoUseRaw 指第二幅參照圖。每人以基準實裝圖作同尺寸參照。每格 362 × 362，參照四側各延伸 6 像素到取景框外，另留 38 像素分隔。標準原稿 1,448 × 1,086，共 4 欄 3 列。按左至右、上至下從零開始編號，從原稿的 `(362 × 欄 + 44, 362 × 列 + 44)` 直接取 274 × 274，僅編碼為 WebP。沒有縮放、旋轉、鏡像、補邊或挪動五官。原稿內每張人像可用的細節與整幅圖集的尺寸分開計算。重新生成會有差異，精確復算需使用歸檔原稿。

首輪 [p001 至 p095](pages.json) 包含 94 張滿版及一張 11 人版。補繪從同一人的基準圖再次出發，部分人物在不同格位各作一次嘗試。原則上按版號及格序選第一個通過所有條件的候選。同組相似度偏高或另有更貼近原貌的情況以[人工複核表](../../../tools/art34/reviewed.json)指定另一個合格候選。格名末兩位從 01 起算，[實裝名冊](../art31/portraits.json)格號從 0 起算。[採用表](best.json)將每個角色對應到唯一新格，未採用者亦保留雜湊和原因。

首輪採用 1,083 張，另有 56 張採用補稿。連同 33 張補繪圖集，按實際安排的 1,532 個格位記錄實測，393 個候選未採用。另外 p062 初稿與 y001 備選稿均為 1,491 × 1,055，與格線不符，整幅[退回](rejected.sha256)，沒有取格。p062 已用同一組參照重繪，y001 的人物均有其他合格稿。w002 的右邊界多一欄背景，寬 1,449，不改動任何格的起點或取景尺寸。

驃國（毗濕奴城）local-pyu-19 與 21、薩珊 local-sasan-11 與 24 的首輪配對相似度為 0.883 和 0.851。複核眉眼、髮飾後，改用 s001 的第 12 格和第 3 格替換各組前者，降至 0.793 和 0.789。鄯善 local-shanshan-12 舊圖白帽貼上緣，與淺色背景接近，灰階量測未能完整辨識。選用 t001 第 5 格補出帽頂上方的背景，保留臉與肩線的位置。另有狼牙脩、末盧、薩珊和西域長史府各一張經比對採用與原臉形或取景更接近的合格稿。

1,139 張新稿與舊圖的水平角差中位數 0.25°、最大 1.96°，俯仰差中位數 0.38°、最大 1.95°。雙眼中心及下巴單軸偏移最大 3.23 像素。頂空估計差本土不超過 1 像素、域外不超過 5 像素。全庫無人跨方向分組。

## 校驗

- 成品正向與鏡向估測取平均，水平絕對值不超過 25°，俯仰大於 −10° 且不超過 16°。正面本土不高於 0°，域外沿用小於 5° 的平視容差。左右以 ±10° 分組，微仰以 10° 分組。保持原組別，三軸估計差各不超過 2°。依[實際權重](../art31/selected.json)重算男女各方向，與常服武將分布的差距各小於一個百分點。
- 雙眼中心和下巴的單軸位移不超過邊長 2%，下巴高度落在 48% 到 80%。亮底以中間 190 像素內首行至少四個灰階小於 165 的點估計髮頂。暗底四人以橫座標 85 到 165 的帽頂或髮髻反光估計，灰階大於 62，亦須至少四點。留白估值從 1 到 27 像素，新舊差不超過 5 像素。少數舊圖留白小於新繪角色的一般目標，優先沿用原取景。
- 同人新舊 SFace 相似度低於 0.72 另繪。每組二十人的不同人配對達 0.85 需複查。這些數字只協助挑出可疑樣本，無法保證畫面完全相同。舊稿模糊處的眉眼、帽沿、髮絲和衣料花紋屬美術重建。抽看四名本土文吏及域外角度、頂空、相似度等邊界樣本，另以瀏覽器逐組檢查成品解碼和版面。
- 失敗原因中 limit 表示方向超限，zone 表示跨檔，angle 表示角差，frame 表示眼或下巴位置，gap 表示頂空，identity 表示同人相似度偏低，gutter 表示分隔色，missing 表示量測失敗。通過而未採用的備選格不記失敗原因。

## 復算及本機校閱

[原稿與退件](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/a44785d5954452c93066bffce9a95aed4d392e96/art34)保存在驗收歸檔分支。準備 [art31 的環境](../art31/README.md) 和 [turn25 的模型](../turn25/README.md)，保留開發分支基準歷史。使用 Node 23.7.0、sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0、Python 3.13.16、OpenCV 4.13.0、NumPy 2.2.2 和 MediaPipe 0.10.35。在乾淨工作樹執行，復算後逐檔比對，只有 publish.py 加上 `--install` 才會覆寫現役圖和名冊。

```sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build
git archive a44785d5954452c93066bffce9a95aed4d392e96 art34 | tar -x -C build
source tools/map-502/env.sh
node tools/art34/prepare.cjs
for f in docs/verification/art34/pages-*.json; do
  cp "$f" build/art34/
  node tools/art34/prepare.cjs "$f"
done
(cd build/art34 && shasum -a 256 -c ../../docs/verification/art34/{before,references,originals,rejected}.sha256)
python3 -B tools/art34/stage.py
python3 -B tools/art34/publish.py
python3 -B tools/art31/gallery.py
node tools/art31/review.cjs
python3 -B tools/art34/review.py
node tools/art34/check.cjs
python3 -B game/build_web.py --output build/art31/site
node tools/art31/browser.cjs
node tools/art32/sizes.cjs
```

直接打開 `build/art31/local/v34/index.html` 可逐人並排比對。切換原尺寸、詳情和名冊時兩版等寬顯示，窄屏依可用寬度縮小。遊戲網站只使用新成品，對照檔留在校閱目錄。

## 回歸測試

從歸檔原稿在獨立目錄重新產生全部 1,532 格，WebP 位元組、逐張量測和選用結果相同。1,499 份舊圖、參照、原稿和退件的 SHA-256 逐檔相符。實裝、網站建置及本機校閱目錄的 1,275 個名冊項目均與名冊雜湊一致。

188 個 Python 測試和 11 組前端測試通過。Chromium 在本機檔案及 HTTP 各驗證 62 組、1,139 對新舊圖，另在完整校閱頁檢查 64 組、1,288 張。遊戲元件核對 15 個人物框、51 個選人畫面及[兩種螢幕寬度](../art32/sizes.txt)，尺寸不變。包含舊檔、招募、家族與劇本回歸，未逐劇本手動遊玩。

```sh
export PYTHONPATH="source:tests:$PYTHONPATH"
python3 -B -m unittest test_remake_civil_staff test_remake_civil_staff_campaign test_remake_households test_remake_world_campaign test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits test_remake_portraits test_remake_generated_officers test_remake_clerk_pool test_remake_family_ages test_remake_family_ai test_remake_family_changes
for suite in mian portraits civil_portraits portrait_eras officer_paintings imperial_portraits events dialogue loading_cover civil_staff court_dress; do
  echo "Suite $suite"
  node "tests/test_remake_${suite}.cjs"
done
```
