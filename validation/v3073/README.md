# V3.0.7.3 调兵资格与共享人员约束验收

本轮交付一个默认关闭的生产候选。普通货运因「本旬已发运」停止报价时，3073 可在三项储备达标后进入原调兵服务。原服务继续根据共享人员、留守、目标需求与容量、路线、口粮和正式过账决定是否建队。

| 问题 | 结果 |
| --- | --- |
| 有合法余量时能否在货运之外调兵 | Python、Rust 均通过。襄阳先发一队货运，再由另一名武将率队前往南郡，源城留 2 人。第 1 日物理抵达，第 10 日正式接收。|
| 余量为零时能否保持共享约束 | 两后端均实际得到名额 0，既有货运仍在途，路线和口粮没有被求值。拒绝没有额外扣书、扣粮或创建任务。|
| N3 历史窗口是否复现和恢复原任务 | D0 四条命令严格复现旧 D。T 仅在第 68 条命令的巴郡首次进入分支，实际名额 0，原任务没有创建。除 3073 字段外，四条命令的状态、RNG、有序事件与实际军餐均一致。|

- [受控证据与计数](summary/docs/controlled.md) · [配对结果](summary/data/controlled-pairs.csv)
- [历史决策与范围](summary/docs/historical.md) · [逐条比较](summary/data/historical-prefix.csv) · [巴郡完整判定](summary/data/bajun-command-68.json)
- [原始历史文件及共享账](history/) · [在途开放责任](summary/data/historical-open-custody.json)
- [源身份](summary/checks/source-identity.json) · [事前合同、输入及绑定](protocol/) · [测试与阶段状态](summary/docs/technical.md)
- [文件索引](file-index.json) · [SHA-256](SHA256SUMS.txt)

## 复算

开发提交 `5378f051fad471aff178c4cbf1f559673af2f095` 包含离线比较器。先在该提交工作区取得原 V307、V3072 和 V3062 验收 Git 对象。保持本验收分支独立检出，并把下方绝对路径替换为本地归档根。比较器从已归档的两臂原账重新校验原存档、顺序流水、接收与任务证据，不推进游戏。

```sh
git fetch origin codex/node-wait-decision-v307-validation-archives \
  codex/domestic-transfer-attribution-v3072-validation-archives \
  codex/node-refill-city-meals-v3062-validation-archives
python3 -B tools/economy-balance/v3073_report.py \
  --raw-root /absolute/path/to/validation/v3073/history \
  --output build/v3073-recalculated.json
cmp build/v3073-recalculated.json /absolute/path/to/validation/v3073/summary/data/historical-comparison.json
python3 -B /absolute/path/to/validation/v3073/summary/sources/verify_archive.py
```

旧 V3071 与 V3072 报告由原 V3072 只读工作区的旧分析入口复算。相应输出保存在 [V3071](summary/data/inherited-v3071/) 和 [V3072](summary/data/recomputed-v3072/)。旧实验的 D/P、D/B 拒绝结论仍属于旧试验。本轮自然、性能与完整经济状态分别为 `not_run`、`not_run`、`not_evaluated`。
