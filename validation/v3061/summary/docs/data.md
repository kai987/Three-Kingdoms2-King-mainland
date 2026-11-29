# 数据与来源

所有原始资产优先从固定归档读取，用旧清单核对 152 个成员的 SHA-256。本归档单独保留新证据和原账派生表。新增 N2、N3 小段侧录以原开局、原正式引擎、原配置和旧回执为身份。 [V3.0.6 固定归档](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/9b50bc8f4593481128293afdf250884710207d93/validation/v306) · [逐文件核对输出](../checks/source-archive-sha256.log)

| 数据文件 | 口径与关联键 |
| --- | --- |
| [city-ledger.csv](../data/city-ledger.csv) | 扶风、义阳、葭萌的两个臂。原事件 `commit`、`sequence` 唯一标定过账，`event_tick` 未记录时为空。归属为单独记录。粮食有原过账类别、场所、入账前后及有据可查的运队 |
| [city-windows.csv](../data/city-windows.csv) | 每旬开结余额，城餐前及扣餐本身、城餐之后按过账来源分别累计。空对象表示这阶段无过账 |
| [city-meals.csv](../data/city-meals.csv) | 按实际扣餐日期和旬对齐。居民、驻军均用实账口径。现役及预备兵各自的 `*_unrounded` 是按原兵数与费率给出的有理数，整数实际应付合并结算。共同取整差额为 `joint_rounding`。饥损用原检查点逐武将损失，不从合计兵数反推 |
| [departure-tasks.csv](../data/departure-tasks.csv) · [departure-creation-receipts.csv](../data/departure-creation-receipts.csv) | 语义匹配及期末状态。原来记为 `other_actual_departure` 的所有任务独立核验均为实付 `transfer` 命令。`ai_sortie` 任务对应实付 `depart` |
| [activity-decomposition.csv](../data/activity-decomposition.csv) | 共同、仅关、仅开、歧义互斥，例如 A 臂的任务可为零。各类按指标回加。分配失败或开放状态在任务表单列 |
| [battle-identities.csv](../data/battle-identities.csv) · [sortie-identities.csv](../data/sortie-identities.csv) | 独立的战斗及实发 AI 出征身份，包含原回执顺序。一个战斗 ID 只计一次 |
| [ambiguous-movement.csv](../data/ambiguous-movement.csv) | 已实测的移动日未能唯一关联到某个原始创建任务，保留原因和已知状态 |
| [stall-spans.csv](../data/stall-spans.csv) · [stall-daily-inputs.csv](../data/stall-daily-inputs.csv) | 每段和每日实际军队粮。用 `after_refill × denominator + credit` 与 `units × mandatory` 比较基本起行门槛。`hold_no_price_observation` 只表示该日价格字段缺失。该字段自身无法判定是否有持令等待。缺餐用实际应付减实付 |
| [original-analysis.json](../data/original-analysis.json) | 诊断计划冻结前版本的原证清单、模式比较、各城期初期末、逐笔军粮锚点、首个业务及 RNG 分歧，以及窗末开放资产 |
| [N2 侧录摘录](../data/N2-on-actual-decision-excerpts.json) · [N3 侧录摘录](../data/N3-on-actual-decision-excerpts.json) | 只读重建的决策摘录。按 `commit`、`ordinal` 在原样侧录中复查。锚定原事件位置及实际源码模块、函数和行号 |

新增诊断以 48 次历史推进为界。每次都与原成功命令的领域状态摘要、RNG、原始事件位置和值核对。侧录仅输出指定命令节点，其他推进只生成核对回执。原始时间、策略、不可比臂及失败含义以归档和计划为准。 [冻结计划](../checks/diagnosis-plan.json) · [诊断校验清单](../checks/diagnosis-verification.json)
