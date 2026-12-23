# 正面三等城郭與民居

開啟 art/map-400-forts/towns/index.html 可檢視等寬、近景與原圖標框三檔對照。巨城直接引用中軸版。普通城主街兩旁各三戶民宅，留有通往縣署的通道。大城以雙闕夾一門道，四座角樓分據四角。小尺寸可見城郭大小、門樓與屋頂差異，院落生活細節適合近景。未更新正式遊戲素材。

使用 ImageGen 分別編輯普通城、大城。prompts.json 中的 refs 以 art/map-400-forts 為根目錄，各加 .png，按順序引用，皆使用透明背景。兩次均使用首次生成原件並以 cmp 核驗，生成無固定種子。沒有未配對項。普通城門樓與縣署中心目測約 x=772，大城門道與正堂約 x=731，巨城延用前版約 x=730。三幅皆在圖寬 2% 以內。checks.txt 記錄透明與輪廓核對。以 alpha 大於 127 的像素集合與其水平鏡像計算交並比，外形皆達 0.99 以上。該值不檢查內部建築細節。

從專案根目錄複查

```sh
shasum -a 256 -c docs/verification/map-400-forts-towns/SHA256SUMS
node docs/verification/map-400-forts-towns/audit.cjs | cmp - docs/verification/map-400-forts-towns/checks.txt
```
