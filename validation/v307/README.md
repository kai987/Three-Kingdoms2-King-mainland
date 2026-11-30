# V3.0.7 节点滞留决策与救援到达约束

唯一候选 307 在玩家换旬与观战共用的旬末入口运行。符合条件且连续十日没有实际位移的部队，只有在已有在途救援足以支持起行、自己能够支付交接日军餐时继续等候。否则按同一条已核准的可支付路线撤回，或在满足接收条件的当前节点归城。

| 判定 | 结果 |
| --- | --- |
| 工程实现与正式生产入口 | passed |
| 定向机制、存读兼容、资源对账、批次计算约束 | passed |
| 最终 GitHub 完整 CI | passed，33 个任务成功，2 个按计划跳过 |
| N2、N3 固定前态与原账 | passed |
| D/P 局部增量效果 | rejected |
| D/B 局部组合效果 | rejected |
| 307 新撤回合法接收 | passed，历史窗口 4 次实际归城 |
| P/D 固定前态性能 | passed，测量旬没有触发处置 |
| 条件自然筛查 | not_run，0 次推进 |
| 完整经济准入 | not_evaluated |
| 历史 306、3062 业务准入 | rejected，原身份与原结论保留 |
| 306、3062、307 产品默认值 | off / off / off |

- [规则、机制测试与边界](summary/docs/mechanism.md)
- [赤壁配对、未闭合责任与性能](summary/docs/effects.md)
- [技术门禁、源码身份与离线复算](summary/docs/technical.md)
- [完整文件 SHA-256](SHA256SUMS.txt) · [文件与字节数索引](summary/checks/file-index.json)
