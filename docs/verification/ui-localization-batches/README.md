# 雙語介面重複更新檢查

[驗收設計和復算步驟](plan.md) · [最小 DOM 計數](results.json) · [Chromium 計數](browser.json) · [玩法評估](../../gameplay-expansion-review.md)

兩種語言各測一次，以下每列為一種語言的結果。繁中和日文得出的次數相同。基線直接在新回歸測試上首次失敗於走訪次數 129 對預期 1，完整基線由同一腳本的 `--compare` 讀取。未排除樣本，輸出摘要有逐組配對。

| 輸入及計數 | 對照 | 修改後 |
| --- | ---: | ---: |
| 最小 DOM 的 128 列同批變更，子樹走訪 | 129 | 1 |
| 同批元素處理 | 513 | 129 |
| 同批文字處理 | 640 | 128 |
| 次批重複通知，屬性與文字各自處理 | 2 | 1 |
| Chromium 原生通知，清單及移入原文區的按鈕，子樹走訪 | 130 | 2 |
| Chromium 下一批重新插入按鈕，子樹走訪 | 1 | 1 |
| 各 16,000 條繁中動態文字或日文網址，快取峰值 | 16,000 | 12,000 |
| 預填 12,000 筆後觸發一筆新缺譯，診斷筆數 | 12,001 | 9,001 |

新增節點的覆蓋範圍只在當次觀察通知有效。單筆通知仍直接處理，原文以節點為鍵保留，劇本翻譯變更時重建字典。翻譯快取及缺譯診斷各自達上限後，加入新項前移除最早插入的四分之一。缺譯清單只供近期診斷，用戶顯示內容不受淘汰影響。此處的項目數不能換算成桌面應用記憶體用量，走訪次數也不能換算成換旬加速比。

對照 game/i18n.js 的 SHA-256 為 `52ef6816ddd1fc0354b0f3020f9c2ef3eaeeaa97618ac0b50c3f17288446ac8d`。補充回歸在 Node 24.18.0 及 Python 3.13.16 通過八份 Node 測試和 71 個 Python 測試。測試了語系資源、瀏覽器啟動、專題圖、糧運、教學、史事與外交。未跑全套戰役平衡或完整網站發佈。

```sh
for suite in i18n_runtime i18n_batches browser_boot browser_client map_grain map_topics tutorial diplomacy_ui
do
  node "tests/test_remake_${suite}.cjs" || exit 1
done
PYTHONPATH=source:tests python3 -B -m unittest test_remake_locales test_remake_message_locales test_remake_history_arc test_remake_diplomacy
```
