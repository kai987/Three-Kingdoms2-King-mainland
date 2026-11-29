# V3.0.5.5 驗收說明修訂

V3.0.5.5 已提供九江至新都當次候選、下單、實交、返鄉及糧帳錨點。「報價完整」的涵蓋範圍止於當時已列的選擇結果、原收據及可核對資料。逐模式原查表、實際短路、容量能力的範圍，以及同一次真實季節預測的去返權重和分向取整，由 V3.0.5.6 兩臂的有序補採補齊。 [本版報價](../../summary/docs/quotation.md)

舊 `failed_transaction_rollback=passed` 僅證明獨立 Capture 緩衝與世界配合時的測試結果。真實 Recorder／PublishedMeasurements 的 open、serial、嵌套請求／收據及後續寫流失敗不在該項證明範圍。V3.0.5.6 採取明確失效與重建，`failure_isolation=passed`、`recovery_equivalence=passed`、`same_instance_rollback=not_applicable`。 [本版觀察合同](../../summary/docs/observation.md)

原驗收、故障記錄、經濟結果及業務規則身份仍可按原 Git 路徑核對。 [V3.0.5.5 狀態](../../../v3055/summary/checks/stage-status.json)
