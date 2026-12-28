# 本土與域外文吏胸像

> 此頁保留舊版量測。現役 1,139 張小稿已[改用新圖集直接裁取](../art34/README.md)。復算本頁時先在獨立工作樹切至 `2f89e6e4a1320311965024b16ba1504d24559ffb`。

[同尺寸對照](../art31/gallery.html?compare=1#zhouhu) · [本土全組與域外選樣](../art31/civil.jpg) · [規則](../../art-development.md) · [範圍修訂](plan.md)

從本機工作樹打開校閱頁即可選組。勾選「本土同尺寸對照」時，上排顯示五張本土成品，下方顯示該組二十張實裝圖。縮放時兩組仍共用同一欄寬。

## 取景與選角

基準為 `67972ff840e5d31b6e815f5a55954e839a031080`。沿用使用者選定的 homefull2.png 為構圖參照。多人原稿各格的頭頂位置不同，早期整行切圖時首排有約 19% 頂空。現按冠頂或髮髻逐格定位，盡量保留兩肩、衣領和胸前衣紋，原稿缺肩領時補畫。移除招募、事件及對話中對現役方圖的二次直幅裁切。沒有改動封面、帝服或混合來源子女專用圖。

- 本土七男十三女。保留參照稿四格，其他從候選稿選用。本土共用一庫，以臉形、眉眼、鼻唇、髮飾和衣冠區分人物。域外六十一組各六男十四女，891 張沿用舊稿重新取景，329 張採用補繪稿。各地擬名角色為美術設計，避免以單一面貌概括一地居民。維持原人物鍵、次序和抽取權重，舊檔的現役同鍵人物會顯示新圖。
- [實裝圖清單與 SHA-256](../art31/portraits.json)收錄本輪 1,240 張文吏及沿用的 35 張其他畫像。各值依次為相對路徑、候選鍵、水平角、俯仰角、稿名、格號（從零起）、取景左、上、邊長、輸出邊長及部分服飾資料。候選鍵中舊有的 tight 字樣只供識別。所有文吏輸出 274 × 274 WebP。原稿取景邊長本土 252～508、域外 135～1,248 像素。本土 4 張、域外 1,135 張經放大輸出，放大未增加原畫細節。
- [域外頂空測量](headroom.txt)採成品中央約七成寬度、第一行至少四個灰階小於 165 的像素作髮頂估值。目標 5%～10%，中位數 18 像素（6.6%），最小 5、最大 21 像素，1,067 張在目標內，153 張低於 5%。暗底本土沒有套用亮底閾值。量測無法辨認所有飄髮及髮飾，仍須並排看圖。下頜位置中位數為本土畫高 64.1%、域外 71.0%，均未超過 80% 的個別上限。兩組人物的冠高、髮式和頸肩比例有別。
- [方向及相似度結果](results.txt)以成品作雙向估測，水平絕對值不超過 25°，俯仰大於 −10° 且不高於 16°。正面不作抬頭，篩選時本土正面俯仰不大於零，域外沿用平視容差且小於 5°，實測最高 4.156°。將 1,245 位常服武將的正上權重併入平視。按[實際抽取權重](../art31/selected.json)分男女複算，域外各組等權，正上零抽取，五個方向與參照最大差 0.8935 個百分點。此為整庫統計，各地小組分布可以不同。
- 本土二十人 190 對 SFace 最高相似度由 0.827 降至 0.734，男女各自組內平均及峰值均降低。計入異性配對後總平均由 0.497 升至 0.505。域外各組內最高 0.837。相似度只供找出需要複查的畫像，不能代替眼神、表情與辨識度的人工判讀。

## 遊戲尺寸與大典

[Chromium 實測](sizes.txt)使用實際元件及遊戲樣式，單位為 CSS 像素。斜線後為 390 寬的窄屏值，未列者與 1,440 寬相同。

| 位置 | 常服武將 | 本土及域外文吏 |
| --- | --- | --- |
| 名冊、圖鑑 | 32 × 40 | 40 × 40 |
| 人物詳情 | 128 × 160 ／ 96 × 120 | 160 × 160 ／ 120 × 120 |
| 單挑 | 96 × 120 ／ 64 × 80 | 120 × 120 ／ 80 × 80 |
| 對話、精簡對話 | 48 × 60、32 × 40 | 48 × 48、32 × 32 |
| 事件 | 52 × 65 ／ 32 × 40 | 52 × 52 ／ 32 × 32 |
| 招募、家族 | — | 招募 64 × 64 ／ 48 × 48，家族 70 × 70 |

普通文吏不提供[大典冕服](../art31/gallery.html#court)。有對應配置的十七人為劉宏、劉辯、劉協、曹操、曹丕、曹叡、曹芳、曹髦、曹奐、劉備、劉禪、孫權、孫亮、孫休、孫皓、袁術、司馬炎。對局按在位者、國號及日期判定。曹操自 217 年十月獲特許。劉宏大典圖本次展開實測為 320 × 320。

## 復算

[原稿歸檔](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/1dcd44423a96479db4f6a2196a1bd52be07c5086)含上版 43 個及本輪 66 個 PNG，依[舊稿](../art31/originals.sha256)及[新增稿](originals.sha256)逐一驗證。以固定原稿重製成品，生成工具重新繪畫不保證像素相同。另存[繪圖指令](prompts.json)、[域外候選格序](slots.json)、[選用格](../../../tools/art32/choices.json)、[個別取景](../../../tools/art32/framing.json)和[844 張未採用候選](unused.csv)。候選檔名的格序從一起算。全數 2,084 個候選與 20 張舊本土成品均成功量測。

在乾淨工作樹依[上版環境](../art31/README.md)和[量測模型](../turn25/README.md)準備套件。先取回基準歷史。publish.py 預設逐檔比對，只有明確加上 `--install` 才覆寫遊戲與報表。本輪 188 個 Python 測試和 11 組前端測試通過。靜態網站 1,275 張編碼逐一解碼，校閱頁載入 64 組共 1,288 張，含前版保留的 13 張大典圖。驗收涵蓋組件、靜態網站及校閱頁，沒有逐劇本手動遊玩。

```sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art32/raw build/art32/baseline
git archive 1dcd44423a96479db4f6a2196a1bd52be07c5086 | tar -x -C build/art32/raw
(cd build/art32/raw && shasum -a 256 -c ../../../docs/verification/art{31,32}/originals.sha256)
git archive 67972ff840e5d31b6e815f5a55954e839a031080:game/assets/court/people/bust | tar -x -C build/art32/baseline
source tools/map-502/env.sh
node tools/art32/pack.cjs
python3 -B tools/art32/measure.py
python3 -B tools/art32/publish.py
python3 -B tools/art32/framing.py | diff - docs/verification/art32/headroom.txt
node tools/art32/sizes.cjs | diff - docs/verification/art32/sizes.txt
python3 -B tools/art31/gallery.py
node tools/art31/review.cjs
python3 -B game/build_web.py --output build/art31/site
node tools/art31/browser.cjs
export PYTHONPATH="source:tests:$PYTHONPATH"
python3 -B -m unittest test_remake_civil_staff test_remake_civil_staff_campaign test_remake_households test_remake_world_campaign test_remake_portrait_static test_remake_civil_portrait_static test_remake_retainer_portraits test_remake_portraits test_remake_generated_officers test_remake_clerk_pool test_remake_family_ages test_remake_family_ai test_remake_family_changes
for suite in mian portraits civil_portraits portrait_eras officer_paintings imperial_portraits events dialogue loading_cover civil_staff court_dress; do
  node "tests/test_remake_${suite}.cjs" || exit 1
done
```
