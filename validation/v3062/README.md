# V3.0.6.2 节点补粮与城市供餐验收

**局部效果否决。** 葭萌城餐缺口由 2,155 粮降至 0，军队缺粮和饥损却增加。扶风城餐缺口由 2,162 降至 990，原来经过扶风的第 178 号任务未发起，停滞天数也增加。两条 C 组自然筛查按协议停止在 `not_run`。双开关默认关闭，原 V306 仍为 `rejected`，完整经济准入为 `not_evaluated`。

| 项目 | 记录 |
| --- | --- |
| 候选政策、适用路径与兼容性 | [合同](summary/docs/candidate-contract.md)、[机制与兼容](summary/docs/mechanism.md) |
| 局部结论与队伍轨迹 | [结果](summary/docs/effects.md)、[分项判断 JSON](summary/checks/effects.json) |
| 技术门禁与构建 | [技术验收](summary/docs/technical.md)、[最终分项状态](summary/checks/stage-status.json) |
| 可直接查看的数据 | [各城逐旬实餐](summary/data/city-meals.csv)、[逐城窗口对照](summary/data/city-window-comparison.csv)、[各臂合计](summary/data/arm-totals.csv)、[军队履历](summary/data/outbound-journeys.csv)、[每支运队](summary/data/transport-custody.csv) |
| 固定输入与原件 | [事前冻结协议](summary/checks/protocol.json)、[源码身份](summary/checks/source-identities.json)、[实际推进明细](raw/entered-advances.jsonl)、[文件索引](summary/checks/file-index.json) |
| 复算及历史更正 | [复现入口](summary/docs/reproduce.md)、[数据字段](summary/docs/data.md)、[V3061 文字更正](summary/docs/prior-corrections.md)、[SHA-256 清单](SHA256SUMS.txt) |

本目录包含 174 次效果研究和 28 次无观察器计时，共 202 次专项推进。各次成功提交并封口。三个 GitHub 工作流的技术结果有独立记录。两条开关继续以独立实验配置交付。
