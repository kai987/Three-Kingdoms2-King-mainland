# V3.0.5.3 验收归档

开发提交 `10a2d0cf31a813551c3a747d8026a63f4f07cac8`。范围为 V3052 接收字段修正、赤壁 AI211 的有界诊断和默认关闭的 3053 候选验证。归档保留原始账务及负结果。

- [总体审查](summary/docs/v3053-review.md)
- [赤壁 AI211 首处分歧与逐旅程解释](summary/docs/red-cliffs-ai211.md)
- [五层 24 个月结果](summary/docs/economy-24-months.md) · [逐场 CSV](summary/data/matrix/scenario-scores.csv)
- [接收与兼容](summary/docs/lifecycle-and-compatibility.md) · [V3052 派生修正](corrections/v3052/)
- [性能](summary/docs/performance.md) · [CI 和浏览器证据](summary/docs/technical-ci.md)
- [复算方法](summary/docs/recompute.md) · [SHA-256](SHA256SUMS)

| 归档 | 文件下载 | 成员清单 |
| --- | --- | --- |
| 五局 B1 原账 | [ZIP](bundles/v3053-matrix-B1.zip) | [JSON](bundles/v3053-matrix-B1.manifest.json) |
| 五局 B2 原账 | [ZIP](bundles/v3053-matrix-B2.zip) | [JSON](bundles/v3053-matrix-B2.manifest.json) |
| 固定实扣、历史运队、人员复用 | [ZIP](bundles/v3053-fixed-history-escorts.zip) | [JSON](bundles/v3053-fixed-history-escorts.manifest.json) |
| 三臂同状态与稳定轨迹补采 | [ZIP](bundles/v3053-diagnostic.zip) | [JSON](bundles/v3053-diagnostic.manifest.json) |
| 60 个独立性能样本 | [ZIP](bundles/v3053-performance.zip) | [JSON](bundles/v3053-performance.manifest.json) |

每个 ZIP 可单独解压。历史数据以不可变 Git 路径引用。
