# 曹操、劉備、孫權的寫實歷史油畫

[曹操新舊對照](cao.jpg) · [劉備新舊對照](liu.jpg) · [孫權新舊對照](sun.jpg) · [逐張資料](installed.json) · [角度和面相比對](audit.json)

![每排由左至右為常服、日常朝服、大典冕服。最後一排為孫權晚年。](all.jpg)

## 參照與取景

對照圖左欄為 [85cd3992](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/85cd3992c78348f87f7dc67e23c5c3e14775b860) 的舊畫，右欄為重繪。採用[《諸葛恪圍新城》](../../../game/assets/loading/history/record-183.webp)的自然側光、膚色冷暖、布甲質感與遠景層次。人物容貌屬本作美術想像。這次重設三位君主的容貌和常服，人物鍵、在位資格、衣冠切換日期和存檔保持原樣。

| 人物 | 主要參照 | 造型 |
|---|---|---|
| 曹操 | [南征荊州](../../../game/assets/loading/refined/river-dusk.webp)、[決水圍鄴](../../../game/assets/loading/history/record-030.webp)、[受封魏公](../../../game/assets/loading/history/record-143.webp) | 眉峰高挑，雙目深陷。陣前黑巾赤氅，朝服取殿內斜光。217 年十月受賜冕服，沿用魏王身分。 |
| 劉備 | [進兵益州](../../../game/assets/loading/history/212-12.webp)、[成都稱帝](../../../game/assets/loading/history/record-154.webp) | 長耳、較瘦的臉頰和溫和眼神。松下青氅、蜀道與山間霧氣延續至宮室遠景。 |
| 孫權 | [合肥撤軍](../../../game/assets/loading/history/215-08.webp)、[武昌稱帝](../../../game/assets/loading/history/record-163.webp) | 青年用紫氅短鬚，朝服用赭紅織錦。保留江上船陣和眉骨、下頜。242 年起三套服飾各有灰髮長鬚版。 |

18 幅單人原稿均為 1254 × 1254。12 幅採用稿各直接取 1080 × 1080，人物沒有放大。6 幅中間稿保留在封存分支。1169 轉頭 27.84° 超限，1170 正面微仰，1172、1175 冠頂留白不足，1174、1179 上方樑柱被霧氣截斷，均以同號 b 稿替換。六張 176 像素舊制縮圖同步更新，網頁遊戲仍從正式畫像取圖。

四幅大典版先畫有紋飾的冠座與橫簪，再依[冕板比例與油畫材質](../art47/README.md#冕板比例與油畫材質)繪製圓弧前緣、朱綠內襯、金邊和白玉珠。以冠座為中心，前、後短邊中點等距，各十二旒，每旒十二珠。四張大典像均依[統一規則](../../art-development.md#大典平冕)自前後各自的掛點量至末珠，前四寸、後三寸，同排等長。後排在髮髻、冠座及橫簪後方，受遮擋部分不另補珠。掛點和冕板中心以寬 1024 的合成座標記錄，取景框和頂空以原生像素記錄。舊版僅改冠飾的像素差檢查須在原基準版本執行。

## 複核

- 頂空目標 5%～10%，實測 75～90 像素。雙向量測後依遊戲鏡像判讀。最大水平絕對值 22.79°，俯仰介於 −4.77° 和 6.68°。兩張正面均收下頜。按未取整數據判定，12 張皆符合[美術規則](../../art-development.md)。
- 重新讀取 1,316 張在用畫像。只比較至少含一張本輪新圖的配對，扣除重複及同人後共 15,693 對。同人換裝與年代另列 21 對。以更新後的整庫重測，跨人物達 0.85 的[兩對](review.jpg)均為晚年孫權與對馬國主。依序是常服 0.85670、朝服 0.86416。兩人都有灰眉白鬚，對馬國主眉弓外挑、鼻翼較寬、下頜鬚短。孫權眉形平直、鬚尖長，各版本相符。人工保留。
- 12 組人物、事件和戰場回歸及封面檢查。網頁包逐一核對正式圖片與名冊、圖鑑、戰場、單挑、詳情，共 6,580 次。Chromium 分別以 1120 和 390 像素檢查對照頁的圖片解碼、放大切換及版面。窄屏使用區域網路網址測試。

## 從封存重算

[封存分支的固定版本](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/481732472ed80b81d7e29211c39071dff9256bc1/art45)含參照、原稿、生成提示、各輸入檔案雜湊。複算從封存原稿開始，生成模型再次繪製時不保證像素一致。須有完整 Git 歷史、[封面環境](../art40/README.md)及[人物量測模型](../turn25/README.md)。本次使用 Node 23.7.0、Sharp 0.35.6、WebP 1.6.0、MediaPipe 0.10.35、OpenCV 4.13.0、NumPy 2.2.2。兩個模型的 SHA-256 由量測程式檢查。

```sh
source tools/map-502/env.sh
git fetch origin codex/art-review-31-validation-archives
mkdir -p build/art51/replay
git archive e21d3cd7ad86ead0649f721bb18b761d0cd5d749 art51/input | tar -x -C build/art51/replay
(cd build/art51/replay && shasum -a 256 -c ../../../docs/verification/art47/material.sha256)
export ART51_INPUT=build/art51/replay/art51/input
mkdir -p build/art45/replay
git archive 481732472ed80b81d7e29211c39071dff9256bc1 art45 art40/input/ornament.png art40/input/support-1.png | tar -x -C build/art45/replay
(cd build/art45/replay && shasum -a 256 -c ../../../docs/verification/art45/inputs.sha256)
export ART40_INPUT=build/art45/replay/art40/input
export ART45_INPUT=build/art45/replay/art45/input
node tools/art45/references.cjs
diff -r -x '*.jpg' build/art45/ref build/art45/replay/art45/ref
node tools/art45/assemble.cjs --check
python3 -B tools/art45/audit.py
bash tools/art39/test.sh
node tests/test_remake_survey_art.cjs
node tools/art45/gallery.cjs
node tools/art45/check.cjs
shasum -a 256 -c docs/verification/art45/SHA256SUMS
```

本機頁在 `build/art31/local/covers40/oil45/index.html`。若已開啟預覽服務，可將該頁網址傳給 `check.cjs` 作為第二種視窗的測試入口。
