# 獨立復算

在歸檔分支的工作樹根目錄使用 Python 3.13。獨立復算只依賴標準庫、附 SHA-256 清單的原始封包及新採集與事務收據。

```sh
shasum -a 256 -c validation/v3056/SHA256SUMS
python3.13 -B validation/v3056/summary/sources/v3056_verify.py \
  validation validation/v3056/summary/checks/frozen-plan.json \
  validation/v3056/summary/attempts /tmp/tk2-v3056-proof.json
cmp /tmp/tk2-v3056-proof.json validation/v3056/summary/data/independent-proof.json
```

原封包權威位置為同一分支的 `validation/v3053/bundles`，有各 ZIP 及成員指紋。核算只在記憶體讀取已核對的命名成員，拒絕重複或越界成員。第 51 條已存世界及舊對照另引用 `validation/v3055/summary/replays`。 [來源映射](../checks/sources-and-input-map.json)

如要實際重放而非離線驗算，於開發分支工作樹提供已核對的 ARM64 Rust 原生庫和 CPython 3.13。以已核對的歸檔工作樹的 validation 路徑當作第一個位置參數。輸出目錄須為新位置。案例 ID 及窗口見凍結計畫。故障案例按合同以非零退出。

```sh
PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust python3.13 -B \
  tools/economy-balance/v3056_replay.py \
  /path/to/archive-checkout/validation build/v3056-recheck/B1-on --case B1-on
python3.13 -B tools/economy-balance/run_v3055_evidence_tests.py
```

原 V3.0.5.3 執行沒有封存原生庫指紋。新重放記錄了使用的庫摘要、平台、Python、Rust 後端及所有領域與事件比對。嚴格對照依來源樹、遊戲樹、固定輸入和實際軌跡成立。 [精確來源](../checks/sources-and-input-map.json)
