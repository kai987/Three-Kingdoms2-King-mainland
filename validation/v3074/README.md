# V3.0.7.4 节点决策验收

本次只考察区域采购与永久调兵对同城人员的竞争。在刘璋的巴郡，发运使用了唯一的离城名额，两项服务选中不同的人。生产规则沿用 V3.0.7.3。根据 H68 可以提出一个有边界的下一轮候选，其经济和军事效果仍待验证。

- [历史观察、成本对照与唯一后续候选](summary/docs/decision.md)
- [工程验证、执行预算和失败说明](summary/docs/validation.md)
- [S0 至 S3 逐阶段对账 CSV](summary/data/four-stages.csv)
- [两后端真实服务与四人反例](summary/data/synthetic-controls.json)
- [书令、路线、人员和装粮边界](summary/data/static-boundaries.json)
- [实际采购候选与拒绝原因](summary/data/procurement-alternatives.json)
- [真实过账和后续 19 本书令的用途](summary/data/actual-postings.json)
- [分项验收状态](summary/checks/stage-status.json)
- [CI 结果与真实测试记录](summary/checks/ci-results.json)
- [原始命令、存档、快照及封账](raw/history/attempt-1/)
- [全部本地合成原件，包括失败和标签错误](raw/controlled/)
- [开发源码](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/1bd25611cb0fb4ddd64c02c37acaf0e7a04fdb97)
- [上一轮固定原件](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/560f3abdfb3ccceb78b55894b018addb051450af/validation/v3073)
- [实跑 GitHub Actions](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46665289710)

## 从 Git 独立复算

在本归档的 validation/v3074 目录执行下列命令，将 DEV 指向另一个已签出上述开发提交的工作树。Python 3.13 可复算。复算过程读取 H 原件，不开启历史命令。若只有浅克隆，先取得两个开发及归档分支的完整历史对象，以便核验前代采集器及旧 T 原件。

```sh
DEV=/path/to/development-checkout
git -C "$DEV" fetch origin refs/heads/codex/domestic-transfer-eligibility-v3073-validation-archives
shasum -a 256 -c SHA256SUMS
python3 -B summary/sources/verify_archive.py --dev "$DEV"
```

[file-index.csv](file-index.csv) 记录交付成员的路径、字节数和指纹；[SHA256SUMS](SHA256SUMS) 也校验索引自身。Git 提交标识覆盖整套文件。合成交易和历史军餐属于不同观察范围。CI 的原始日志、计划、构建产物标识、逐项测试状态及未执行项在 summary/checks 下。
