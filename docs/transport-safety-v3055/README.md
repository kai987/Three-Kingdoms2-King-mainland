# V3.0.5.5 後期調糧決策與軍糧時序

本版補採赤壁 AI211 當時實際使用的預算、候選、過濾、存糧和日糧權重。遊戲規則沿用 V3053。補採是命令外的離線工具，透過 CPython 的本地程式碼監測讀取已執行的函式與區域變數。Web 遊戲、正式 AI、存檔 schema 和業務規則版本無新增入口。每條診斷記錄在完整命令成功後才提交。

- [預先凍結的入口、對照及執行範圍](diagnostic-plan.json)
- [離線補採器](../../tools/economy-balance/v3055_capture.py)
- [歷史重放入口](../../tools/economy-balance/v3055_replay.py)
- [獨立核對](../../tools/economy-balance/v3055_verify.py)
- [道路機會與重複條件派生](../../tools/economy-balance/v3055_road_counts.py)

重放使用 V3053 歸檔的兩個精確起始存檔和各 72 條完整觀戰命令。診斷開關兩側逐命令比較完整狀態、亂數、原有業務事件順序和實際呼叫數。決策事件另存，附加舊原帳游標。區分實際軍糧 Planner 的需求、觀察計量中的請求、道路援糧，以及因前置條件未執行的檢查。原始 ZIP、成員及來源索引保留在驗收分支。

開發者重放需 CPython 3.12 以上。V3053 原運行和本輪記錄使用 CPython 3.13.16、ARM64 Rust 後端。以原 Rust 1.93.0 建置，並設定 PYTHONHASHSEED=0 保留獨立進程的寫帳順序。核對只讀資料不需要瀏覽器。驗收歸檔的離線複算入口直接讀已記錄的證據和原包，不需重放遊戲。

完整 Web CI 在現有必需作業呼叫以下命令。註冊的既有旅程測試和本輪測試各執行一次。缺少資料、載入錯誤、缺少預期測試、跳過或失敗會令步驟退出失敗。

    python -B tools/economy-balance/run_v3055_evidence_tests.py
