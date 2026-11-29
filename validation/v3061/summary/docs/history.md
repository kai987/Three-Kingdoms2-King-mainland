# V3.0.6 执行记录补充

| 运行及 attempt | 源码任务 | 结果 |
| --- | --- | --- |
| [46283836226 / 1](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46283836226) · `8b51709d5285bb6117d7b919d25a7051179012d5` | [141411869810](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46283836226/job/141411869810) | 总体取消。源码任务在 Current campaign and source builds 已实际失败，后续源码步骤跳过 |
| [46284022442 / 1](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46284022442) · `e5c1c8c9fa9755fe9cc93ad7456076d54308379f` | [141412628943](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46284022442/job/141412628943) | 总体取消，同一个源码步骤已实际失败，剩余验证依赖未全完成 |
| [46284522129 / 1](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46284522129) · `3e57aa98dab33c849c4f3eeb796e055bf0e527e9` | [141414406072](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46284522129/job/141414406072) | 旧版本最终全量门禁成功，已修复生成审计文件 |

两个失败均有真实日志保留，`tools/scenario-history/ruler_audit.py --check` 在 `docs/ruler-affiliation-audit-20261027.json` 报告过期。正式运行与最终代码之间唯一 diff 是该 JSON 的 `japanese_sha256`。初次冻结、正式运行和旧最终受测身份的 `source` 与 `game` 树一致。本轮使用新 HEAD 和新验证运行。 [失败日志与实际任务元数据](../attempts/historical-ci) · [逐文件索引、旧运行精确身份与失败诊断](../checks/historical-execution-supplement.json)

| 已知的旧推进 | 完整次数 | 出处 |
| --- | ---: | --- |
| 6 个正式自然臂 | 432 | 各臂 `execution.json` 的 complete |
| 两个历史节点、各两臂 | 200 | 两个 46 旬和两个 54 旬的正式收据 |
| 局部餐探针的初始执行 | 200 | 原日志末尾的实际命令编号 |
| 缺粮及驻军损失纯度补采 | 432 | 六个 `city-purity.json` |
| 既有正式命令性能 | 28 | 四组各七条实际性能样本 |
| 初次缺粮驻军补采的导入失败 | 0 | 六份 `ModuleNotFoundError` 日志 |
| 合计下界 | **1,292** | 关于已知完成推进的历史下界 |

存档兼容、其他工程 fixture 与 CI 行程单独计。本轮两段新历史重建有 48 次推进、48 次提交和封口，无历史调用失败、重试或回滚。世界摘要、全部 RNG 和原事件逐笔一致，分别核对 5,451 和 59,015 条原事件。它们用于解释旧数据，不是新增自然试验。 [本轮诊断回执](../checks/diagnosis-verification.json)
