# 武將胸像、年代與帝服重繪

[美術規則](../../art-development.md#人物立繪與頭像) · [本輪計畫](plan.md) · [原圖與建議](base.json) · [實裝對照](installed.json) · [統計](results.json) · [檔案校驗表](SHA256SUMS)

![遊戲詳情元件中的十八張武將胸像](frames-1080.png)

[窄螢幕](frames-390.png)以同一批畫像核對。依序為趙雲、司馬懿、孫權的早晚版，曹操常服及大典、劉禪朝服及大典、劉協幼年及成年，另列關羽、張飛、周瑜、諸葛亮、孫尚香及小喬。圖中姓名和印章由遊戲繪製。

## 範圍

對照 [24f7a1bd](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/24f7a1bdc18b4fa65e2ce7fc0e1d053da56f791c)。1,316 張中曾列正面仰頭 312 張、頂部貼邊或截斷 951 張、頂緣臨界 15 張、清晰度待查 4 張，全部重繪。保留 34 張原檔。成品涉及 1,234 名角色，合計 1,282 張。含 1,233 張一般立繪、41 張按年份切換的立繪、4 張日常朝服、4 張大典冕服。劉禪的冕服是其主立繪，劉協另分幼年及成年。文吏、混合來源子女、封面與劇本資料不變。

依原有路徑逐格參照人物面貌、年齡、氣質、髮鬚、盔甲和服色，保留城樓、軍營、宮室或山水等有景背景。維持原有換裝、年代、鏡像、人物鍵與存檔關係。人物樣貌、場景和紋飾屬美術創作。畫幅改為近景方形胸像，完整呈現頭飾和肩領。一般武將的詳情桌面 160、窄螢幕 120，名冊 40，戰鬥選單 26，展開冕服最大 320 像素。戰場畫布在原 32 × 40 位置置中顯示 32 像素方圖。

## 製作與檢查

- 使用內建 ImageGen，按舊稿尺寸、冠飾和服裝選擇四乘四、三乘三、二乘二圖集或單幅。參照排版與成品分離。原稿逐格找分界，取原生方形區域，以 Sharp 直接裁取並編碼為 WebP。成品邊長 274～1,254 像素，當中 797 張為 274。沒有把小圖放大交付。
- [首輪位置](first.json)及[補稿](retakes.json)按原圖編號與格序對應。重複編號供同人擇一，source 為先前候選圖。參照[繪圖指令](prompts.json)、[原稿雜湊](sheets.json)、[逐格紀錄](all.json)和[人工退稿](review.json)。243 張原稿共 2,669 個候選，1,951 個通過篩選，當中 669 個備選。僅角度不符 496、僅頂緣過近 154、兩者皆有 35、相似度不足 1、人工退稿 32。未配對 0。原稿分支只收作畫原件，遊戲使用單張 WebP。
- 所有新圖正向、鏡向均有效。依顯示方向水平角介於 −24.8354° 與 24.949795°，俯仰角介於 −9.986065° 與 15.996925°。絕對水平角小於 10° 時不允許抬頭。正面 433、左 354、右 375、左上 56、右上 64。以圖檔計數，含換裝。小數是模型讀數，不代表同等量測精度。
- 頂空以最高冠飾及髮尖為準，優先選取頂部留景 5%～10% 的胸像。Vision 分割中央區域後的首個有效掃描列用於初篩，低於 1.8% 不採用。分割估計中位數 6.57%，1,008 張落在目標帶，164 張偏低，110 張偏高。細簪、羽飾、冕板及深色髮冠會影響估計。另看頂緣、極值、分期並排與縮圖，人工排除截冠及取景過遠、過近的候選。保留個別差異，未把每張認定為精確達到 5%～10%。
- [相似度紀錄](compare.json)分列同人 98 對及不同人物 SFace 分數達 0.85 的 1,748 對，後兩欄依次為舊圖與新圖分數。新舊同一版本相似度下限 0.55，實際中位數 0.893。並排查看分期與換裝、新舊低分及不同人物最高分樣本。相近的盔甲、冠帽和鬚髮仍可能相似，未逐對判讀全部跨人物提示。未藉修改其他角色的身分或服裝消除提示。全庫 1,316 張成品均有不同的 SHA-256。

## 復算

[驗收歸檔 a7afdb55](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/a7afdb55c82cbd5acda1720613bc3b6df02821ff/art37/raw)保留 243 張原稿。由專案根目錄執行。使用 Node 23.7、Sharp 0.35.6、libvips 8.18.8、libwebp 1.6.0。下列復裁只需取景座標和原稿，不依賴姿勢模型或生成服務。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art37
git archive a7afdb55c82cbd5acda1720613bc3b6df02821ff art37/raw | tar -x -C build
shasum -a 256 -c docs/verification/art37/SHA256SUMS
node tools/art37/replay.cjs build/art37/raw
python3 -B tools/art37/results.py | diff - docs/verification/art37/results.json
```

復裁核對輸入、格序、各方框不重疊、指令雜湊、逐格編碼與實裝內容。2,669 格全部復現，1,282 個安裝檔逐位元組相同，另查 34 個保留檔。對照頁可執行 `python3 -B tools/art37/gallery.py` 生成於 `build/art31/local/officers37/index.html`，需要本機 Git 有基準提交。可按姓名查找並點圖查看原尺寸。

重新量測使用 macOS Vision、MediaPipe 0.10.35、OpenCV 4.13.0、NumPy 2.2.2，沿用[角度與人臉對齊方法](../turn25/README.md)。將以下模型放在 `build/m520/`。從空的本輪建置目錄解出原稿，先編譯 `swiftc -O tools/art37/head.swift -o build/art37/head`。依序執行 `node tools/art37/crop.cjs`、`python3 -B tools/art37/measure.py`、`python3 -B tools/art37/collect.py` 及 `python3 -B tools/art37/compare.py`。不加安裝參數即可檢查候選。不同 Vision 版本可能影響頂緣估計，以歸檔方框核對最後輸出。

| 模型 | SHA-256 |
|---|---|
| model.task | 64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff |
| sface.onnx | 0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79 |

邏輯回歸 `bash tools/art37/logic.sh` 共 188 項。使用專案瀏覽器依賴及 Web 執行環境，`bash tools/art37/test.sh` 覆蓋 12 組前端測試、30 個劇本、42 個分期切換點、95 組朝服與冕服顯示、事件、對話、戰鬥及窄螢幕。Web 構建成功，Chromium 解碼 1,316 張，名冊、圖鑑、戰場、單挑、詳情共 6,580 次顯示檢查。對照頁的本機檔案與 HTTP 各解碼 1,282 張新圖。
