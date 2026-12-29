# 城郭中軸版

[概念版](../map-400-forts/README.md) · **中軸版** · [民居版](../map-400-forts-towns/README.md)

點選表頭的城名可開啟透明原圖。

| 比例 | [普通城](../../../art/map-400-forts/axis/normal.png) | [大城](../../../art/map-400-forts/large.png) | [巨城](../../../art/map-400-forts/axis/giant.png) |
| --- | :---: | :---: | :---: |
| 等寬 | <img src="../../../art/map-400-forts/axis/normal.png" width="240" alt="普通城"> | <img src="../../../art/map-400-forts/large.png" width="240" alt="大城"> | <img src="../../../art/map-400-forts/axis/giant.png" width="240" alt="巨城"> |
| 近景 | <img src="../../../art/map-400-forts/axis/normal.png" width="145" alt="普通城"> | <img src="../../../art/map-400-forts/large.png" width="180" alt="大城"> | <img src="../../../art/map-400-forts/axis/giant.png" width="210" alt="巨城"> |
| 圖標 | <img src="../../../art/map-400-forts/axis/normal.png" width="29" alt="普通城"> | <img src="../../../art/map-400-forts/large.png" width="36" alt="大城"> | <img src="../../../art/map-400-forts/axis/giant.png" width="42" alt="巨城"> |

## 原版驗收記錄

用 ImageGen 分兩次以 art/map-400-forts 下同名原稿為唯一參照，透明背景。每幅提示詞由 prompts.json 的 prefix 接 variant 中對應欄位組成。各採用首次輸出，複製後 cmp 一致。沒有固定生成種子。保留前版，大城直接引用前版。沒有替換遊戲貼圖。

普通城寬 1551，門洞、縣署中心目測均約 x=776。巨城寬 1463，中門、內門、正殿中心均約 x=730。目測偏差皆在圖寬 2% 內。巨城外牆左右前後四個轉角各一樓，內牆亦然。外城三門道與內城單門道上方另有正門樓，不計入角樓。屋瓦、植栽與光影存在細節差異。

以 alpha 大於 127 的像素集合與其水平鏡像計算交集除以聯集。普通城約 0.9968，巨城約 0.9987，最外圈主體像素皆為零。這一項只量外形與鏤空，建築位置另作目測。大城是斜視參照，未套用對稱門檻。無未配對樣本。

## 複查本版

從專案根目錄執行以下命令。環境準備與三版批次複查見[概念版說明](../map-400-forts/README.md#三版複查)。

```sh
shasum -a 256 -c docs/verification/map-400-forts-axis/SHA256SUMS
node docs/verification/map-400-forts-axis/audit.cjs | cmp - docs/verification/map-400-forts-axis/checks.txt
```
