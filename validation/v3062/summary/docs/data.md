# 原账、复算表与证据范围

## 原账和边界

- `raw/N2`、`raw/N3` 各有一次完整 B 的 72 个命令。B 的逐命令世界与 RNG 在 `B/receipt.json`，与原件字节、逐命令有序事件及事件类型数严格相符。沿用 `ordered-events-reference.json` 中指向固定 V306 的已有压缩原账。N2 为 99,140 行，N3 为 102,805 行。两条均无映射键顺序差异。
- `boundary-64.save.json.gz` 是完成命令 64 的压缩存档。`boundary-64-observer.json` 记录窗口前与复制后观察器状态及绑定回调的相同摘要。`boundary-64-assets.json` 与 `C-window-opening-assets.json` 逐项匹配，只允许世界摘要和 3062 字段不同。两臂借同一个窗口分析器计增量，既有去程、食用 credit、连续停滞、缺餐和开放请求保留。
- `raw/190`、`raw/219` 的 B/C 从固定的原始命令 42／51 存档读取。B 世界与 RNG 逐命令匹配原开启 306 的局部执行。两臂用该已提交边界的新窗口开始，历史统计观察器不可恢复。真实路线、现有库存、在途货物／军粮和端点随存档带入，观察器才有的旧请求状态用 `null` 表示。
- 每支队伍的 `journeys` 分开记录实际起点、目标、路段、工作量、当前时钟、最后连续零位移与缺粮、去程／返程、装粮、补粮、消费、余粮和 credit。城仓账和期末存档匹配。每臂真实在途责任以 `terminal-assets.json` 和对应存档为准。
- `actual-meals.jsonl.gz` 是只读支付侧录。`actual_unit_meal` 关联原事件的命令、tick、队种、单位、起讫、原流水顺序；`actual_city_loss` 按真实发生短缺时的逐官现役、预备兵和平民人头记录。没有城市损失事件的已观察足额餐按实际 0 计。

## 原字段

| 字段 | 含义 |
| --- | --- |
| `commit`、`ordinal`、`ledger_anchor` | 全局命令、该命令内独立侧录顺序、支付快照时的原账顺序 |
| `tick`、`phase`、`date`、`start` | 实际餐费日、阶段、当时战役日期及该段起始 tick |
| `owner`、`officers`、`route`、`source`、`target` | 独立于当局编号的任务关系。不同分支按任务身份及创建事件匹配。 |
| `D`、`units`、`rate`、`charge`、`before_credit`、`after_credit` | 整数分母、真实有效粮单位、当日费率、定点费额、扣餐前后余额 |
| `basic_weight`、`planned_weight`、`optional_budget` | 实际基本起行权重、原预算权重、备选权重 |
| `refill`、`node` | 本次扣仓前后与实收。适用 3062 时附法律上可兑付预约、自由仓粮、核心城餐、节点实际可领上限、基本和停驻餐两个缺额、非粮原因及预约支出。 |
| `bag_before_meal`、`bag_after`、`paid`、`missing_scaled` | 实际当餐前后军袋、实付粮和未付汇总的整数尺度。普通军队每次正数补袋接唯一实际仓库借方。 |
| `moved`、`position_before/after`、`retreat_before/after` | 正位移、真实工作量和餐前后撤回标记。是否物理到达见原事件，是否合法入城见接收或返程后续事件。 |
| `city_meal_settled` | 实际需付、实付、缺口、结算 tick、人口驻军预备兵及仓前后。与同顺序扣仓核对。 |
| `convoy_grain_daily`、`cargo_posting`、`convoy_terminal` | 回加每日路线／天气损耗及货物转口粮，逐运队核对装载与期末仓位。 |

## 派生表

- `city-meals.csv` 逐次实付与三类真实人员损失；`city-window-comparison.csv` 列双方餐次及分城市窗口总计。比较范围内虽有易主，城市全窗实际结算仍可追溯至势力和日期。
- `outbound-journeys.csv` 汇总每军缺口、饥损、第五日起的零移动日、实到、回撤请求、返程建立和接收。`paired-semantics.csv` 将共享、仅 B、仅 C、歧义身份分开，绝不跨局用单位编号合并。
- `focus-meals.csv` 为 178、159、190、219 的逐实际餐收支。`node-and-endpoint-events.jsonl.gz` 收录两窗口真实补给和端点关联，右侧原事件保存后续合法节点、实付、损失和到达标记。
- `transport-custody.csv` 保留开窗带入／窗口发运、每支运队支付、实收、运动、货耗和闭合／开放。终点之前任一口粮不足和丢失可回到原始逐日记录。
- `opening-state-index.csv` 说明窗口前态、RNG 和带入责任。`reconciled-asset-index.json` 附仓粮、单位袋粮、运粮的真实期初期末存量与存档校验。
- `arm-totals.csv` 是各窗口各臂合计。C 只在 64 之后开启的试验与开局起生效的自然筛查使用不同入口和不同命名。两次开局 C 都未执行。

复算器独立验证正数扣仓与付款顺序、粮袋及 credit、战后接收和继任返军货款、运队装载与货耗、命书余款、前态和终局存档。实收归属以已记载的实体和交易为限，期末结存不反推历史消费。实际观察器在开关关闭时的完整历史等价，以及 65 命令关闭侧录的同状态计时，提供不同范围的无副作用对照。旧 190/219 在窗口前的观察器衍生欠款保持不可用。

[复算器](../sources/evaluate_v3062.py) · [否定样本实际结果](../checks/negative-receipts.json) · [分项判断](../checks/effects.json)
