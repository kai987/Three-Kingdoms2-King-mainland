# V3.0.7.1 货粮损耗与原任务缺失归因

| 验收项 | 结果 |
|---|---|
| 固定生产树 | **passed**，source 与 game 的 Git 树完全一致 |
| N2 货损金额 | **passed**，D−P +946，D−B +237，P−B −709 |
| N2 同源与原因 | 同源组闭合，原决策上游解释 **partial** |
| N3 原任务 | **passed**，P 派出并合法接收，D 未创建 |
| N3 当场决策 | **partial**，已定位实际阶段和战略过滤，内政预览未采集 |
| 等待链与终止 credit | **passed**，历史等待 0，合法零程接收 4 |
| 运行轨迹等价 | **passed**，N3 P/D 共 8 条正式命令全部封存 |
| 最终工具 CI | **passed**，33 作业通过、2 依计划跳过，`publish=false` |
| 原 V3.0.7 效果 | D/P **rejected**（2 项），D/B **rejected**（4 项） |
| 自然验证 / 完整经济准入 | **not_run** / **not_evaluated** |
| 产品默认规则 306 / 3062 / 307 | **off / off / off** |

- [货损来源、N3 实际分支及限制](summary/cargo-and-original-task.md)
- [等待证据、历史拒绝与四支军队 credit](summary/wait-and-credit.md)
- [本轮推进、回滚、重试、执行量](summary/checks/execution-counts.json)
- [源树、固定原件和新工具身份](summary/checks/source-identity.json)
- [事前合同](protocol/contract.md) · [执行协议](protocol/protocol.json) · [输入索引](protocol/inputs.json) · [额外原窗口对照签名](protocol/archival-cross-check.json)
- [技术验收汇总](summary/technical.md) · [机器可读状态](summary/checks/stage-status.json)
- [最终工具 CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46467770046) · [CI 证据](summary/checks/github-acceptance.json)
- [文件索引](summary/checks/file-index.json) · [SHA-256](SHA256SUMS.txt)

本轮两次执行本地证据登记测试，各消耗 3 个受控 runner，合计 6 次进入、4 次提交和 2 次控制性回滚。第一遍失败的是人工构造歧义组的测试断言，保留原日志；改正符号后全登记通过。日历推进预算对本地和 CI 分别记账。真实 N3 历史推进 8 次，全部提交并封存，失败、回滚、重试均为 0。N2、B、自然、新种子、延长窗口和性能的新增推进均为 0。归档中只存诊断旁路原始记录、回执哈希和重算结果。与旧逐行完全相等的重放镜像通过原归档路径及新回执哈希查验。

## 复算

需要本项目 Git 仓库能读取三个固定 Git 对象。当前开发 HEAD 是 `04ab575495a28d20fd663e5bb9260fbe80f8f963`，原完整数据归档是 `edef0b42427ae3dcb4300fa4777faa14896b358d`，上游录制参考是 `aa923a0079f868a727b3d679e2ba5380ab63d753`。后两者的具体路径、大小和 SHA-256 见输入索引。以下命令从项目工作区执行，`TK2_V3071_PROOF` 指向本归档的 `validation/v3071` 绝对路径，`TK2_V3071_WORKTREE` 指向一个尚待创建的工作树。

```sh
git fetch origin codex/node-wait-attribution-v3071 codex/node-wait-decision-v307-validation-archives
git fetch origin aa923a0079f868a727b3d679e2ba5380ab63d753
git worktree add --detach "${TK2_V3071_WORKTREE}" 04ab575495a28d20fd663e5bb9260fbe80f8f963
cd "${TK2_V3071_WORKTREE}"
python3 -B tools/economy-balance/v3071_analyze.py \
  --output build/v3071/recompute --diagnostic "${TK2_V3071_PROOF}/raw/diagnostics"
diff -qr build/v3071/recompute "${TK2_V3071_PROOF}/summary/data"
python3 -B "${TK2_V3071_PROOF}/summary/sources/seal.py"
```

复算过程不运行历史游戏命令。诊断命令及各臂原始输入、后端、停止点、输出摘要均见原封存记录。测试登记入口是 `tools/economy-balance/run_v3055_evidence_tests.py`。本轮 CI 是针对独立开发分支 HEAD 的 full 手动验证，生产源码与旧证据的身份分别留档。

[开发提交](https://github.com/kai987/Three-Kingdoms2-King-mainland/commit/04ab575495a28d20fd663e5bb9260fbe80f8f963) · [原效果与测试身份](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/edef0b42427ae3dcb4300fa4777faa14896b358d/validation/v307)
