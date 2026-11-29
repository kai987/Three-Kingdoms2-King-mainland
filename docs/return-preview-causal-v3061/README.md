# V3.0.6.1 返程糧預覽

`logistics.return_grain` 顯示當前已提交狀態下的返程參考。反向路線的尋路入口和模式沿用既有規則。普通軍隊使用原出發方、同一批武將、當前兵力和已公開的天候估算。起點袋糧、定點餘額及本軍特定預約均以零起算。只有當前由本方控制的城池可以供糧。倉糧扣除既有補糧預約後，才可用於估算並限制可選備糧。若合法庫存無法支付基本糧、路線或分段無法估出，欄位為空值。敵方起點的返程參考亦為空值，乾等或戰果不入估算。

返程參考合計各段按 V3.0.6 計算的裝糧額，沿用原有定點餘額的段間算法。這是目前可籌措情況下的行程估算，實際領取和返庫依遊戲結算。未來戰後的兵力、餘糧、天候與接收權可變動。機制只用於開啟規則 306 且符合普通軍隊預算適用條件的 `attack` 和 `transfer`。運隊沿用原返程查詢和口徑，包含押運、貨糧、預備兵、途耗與容量。

`logistics.weather.outlook.return_grain` 仍以去程預計到達時點做季節推估。一次請求只做一次反向尋路與一次適用的返程預算，三個展示分支共用。沒有新增跨請求快取。相同 revision 內的輸入仍依正式 API 驗證；下一次查詢讀取當時的人員、歸屬、倉糧、承諾、日期和天候，無需手動清理快取。

歷史回歸使用 V3.0.6 開源驗收歸檔 `9b50bc8f4593481128293afdf250884710207d93` 的 `validation/v306/raw/190-on/boundary-42.save.json.gz`。原檔為第三者觀戰，軍糧規則開關在該已驗證前態尚未切換。機制測試顯式啟用規則 306。正式玩家 API 與頁面測試另外將觀戰視角改為原軍隊勢力，並從正常讀檔入口匯入。必要的 fixture 身份和前向報價基準在測試中固定。

[固定原檔及來源](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/9b50bc8f4593481128293afdf250884710207d93/validation/v306/raw/190-on/boundary-42.save.json.gz) · [驗收歸檔](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/codex/return-preview-causal-v3061-validation-archives/validation/v3061)
