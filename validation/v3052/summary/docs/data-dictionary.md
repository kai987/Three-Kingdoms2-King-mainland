# 验收数据字段

## 经济和过账

| 字段 | 含义 |
| --- | --- |
| `scenario`、`seed`、`strategy`、`group`、`layer` | 剧本、开局随机种子、AI 策略、实验臂、引擎版本 |
| `city_food_required`、`city_food_paid`、`city_food_missing` | 居民与驻军实际应付、实付及差额 |
| `resident_due`、`garrison_due` | 扣粮时点居民、驻军各自应付，二者相加为本餐应付 |
| `shortage_city_turns`、`longest_city_shortage_streak` | 实缺城旬和单城最长连续实缺旬数 |
| `march_food_required`、`march_food_paid`、`march_food_missing` | 行军部队逐日实账，不含单列的运队押运口粮 |
| `march_hunger_days`、`march_hunger_losses`、`convoy_hunger_losses` | 进食失败的实际部队日和相应人员减员 |
| `requested_grain`、`timely_at_original_deadline`、`timely_received_grain`、`unresolved_grain` | 原冬季请求口径，按 11、12、1、2、3 月。保留原期限、更新后期限及实际实收 |
| `matured_orders`、`timely_positive_receipt_orders`、`small_factions`、`surviving_small_factions` | 订单及时率和小势力存续的原分子分母 |
| `sequence`、`commit`、`posting_seq` | 单次观测全局事件序、已提交命令序、仓库过账序 |
| `balance_before`、`balance_after`、`delta`、`category` | 单个真实账目变化及业务来源 |
| `owner_at_meal`、`starting_owner`、`owner_transfers` | 扣粮城市的实际权属和已提交转属关系 |
| `exact_recovery`、`alert`、`threshold` | 逐指标算术相等、严格警戒是否触发、警戒定义。表里保留所有比较 |
| `final_active_troops`、`final_population`、`ai_sorties`、`battles` | 期末暴露、实际出征和战斗。出征顺序为该运行的实际事件 |

`city_food_paid` 和 `march_food_paid` 属于真实扣账。跨旬城市开支、市场支出、途中补给和货粮转袋分别保留。比率无分母时为 JSON `null` 或 CSV 空白。真实发生数为 0 时保留数值 0。

## 生命周期和资格

| 字段 | 含义 |
| --- | --- |
| `episode`、`unit_kind`、`unit_id`、`owner`、`run` | 原始需求与真实部队身份。不同运行的同号可指不同部队 |
| `birth_sequence`、`birth_people`、`birth_source` | 实际发运／行军创建身份及同命令顺序 |
| `issued`、`deadline`、`first_need` | 首次请求、未滚动的原期限和当时估算粮量 |
| `attempts`、`road_received`、`road_received_by_deadline` | 实际下单、实交和在原期限内实交，期末预测份额不计入 |
| `latest_assessment`、`last_meal_missing`、`final_bag`、`initial_meal_losses` | 末次已评估需求、最后实餐缺口、期末袋粮和同 ID 跨旅程实际饥损 |
| `city_received`、`retreat_received`、`entered_battle`、`origin_lost` | 实际业务转换。直接城市接收只陈述人员与粮袋最后处理 |
| `predecessor`、`journey_index`、`battle_id`、`successor_marches` | 真实转换记录，原旅程、途中折返和战斗承接按真实身份串联 |
| `event_schema=2` | 独立于存档业务版本的只读追踪。观察值放在原账，游戏存档不含这些字段 |
| `corridor_entries`、`donors`、`short_circuit`、`corridors_capped` | 各次实际扫描尝试及首个短路状态。搜索最多四条满足几何要求的走廊、每供方三名押运人 |
| `custody_rejected`、`escape_rejected`、`home_preference` | 合法接收后保货返乡的拒因、无安全撤离原因、对同走廊回源的实际评估结果 |
| `road_open`、`road-duty-endpoints.csv` | 活动道路任务数和独立的任务／人员开放责任。已结束需求与仍在途运队是不同对象 |

`not_evaluated` 表示前置门槛导致本次没有执行后续评估。受控行为、历史证据补采和自然新样本各有原账身份。第 720 日当天即视为原期限成熟。跨观察窗的期末袋粮和期末任务按截尾处理。

## 性能和身份

`execution.json` 记 PID、开始时间、引擎 SHA、协议 commit／blob／SHA-256、后端、命令和完整观测边界。自然运行 RSS 是单进程从准备至输出的高水位。探针分别记录三次单旬 CPU／墙钟、同机配对、准备／热身、序列化、压缩关闭、存档大小及 RSS。P95 取 nearest-rank，512 MiB 门槛只约束探针。候选开关默认关闭。

[运行清单](../checks/simulation-manifest.json) · [原始输入和路径](../checks/sources-and-input-map.json) · [事前协议](../checks/protocol.json)
