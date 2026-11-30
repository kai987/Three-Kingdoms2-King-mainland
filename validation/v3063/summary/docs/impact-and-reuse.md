# 改动影响与证据复用

开发以 `a43df5eaacd48644ea756f3f088b9f7a1319ea2f` 为基线。实际生产差分只进入 `StrategicAI.provisioned()` 的独立动态天气判断。开发额外提交测试、执行前冻结合约及 CI 注册。game 树仍为 `b8ee6ee79bf0d1d29a55605a7caf50a47f48c731`。地图、剧本、游戏资产、保存结构和前端代码与固定基线一致。选路、日结、救援、经济、天气、运输及任命继续使用其原实现。[实际源码差分](../../raw/final-source.diff.gz) · [固定身份](../checks/source-identities.json)

| 旧证据在 V3.0.6.2 固定归档中的成员 | 原身份与结论 | 本次触及的调用与复用范围 |
| --- | --- | --- |
| `summary/checks/protocol.json`、`stage-status.json`、`effects.json`。`raw/entered-advances.jsonl` | 源码 `1e56aea46c376693008e5d3aac3d9f1b08ce28a6`，source 树 `22b1f318e09b9406af30b460edd4d1df19efc0e8`，旧观战 game 树 `dd1d9c680855d41103d0b8d857e517c2f0dab89d`。B 为 306 开、3062 关，C 两者都开。实际 202 次旧专项。 | 新路径排除 306-on。四组合及真实 plan 空结果回退锁定关键分支。沿用旧事实和否决。从这些证据没有推导新版本自然战局等价。 |
| `raw/190/{B,C-window}/` 的餐账、期末资产和紧凑存档。`raw/N3/C-window/` 的流水和期末资产 | 上述旧执行。190 尚在途，葭萌入仓和三条失败关闭可追溯。 | 缺口判断经新真实日结回归。日推进与运输无业务差分。只读按旧时间及资产复算，无 190／219 续跑和 N2／N3 重启。 |
| `raw/N{2,3}/performance-*.json`、`summary/docs/technical.md` | 原 ARM64 Rust 真实命令计时。旧 N2／N3 共 28 次完整窗口，按旧指标通过。 | 本轮以真实 wraps 验证受影响函数的调用次数。原整旬性能不充当新源码的整旬计时，无本轮 P95。 |
| `summary/browser/browser-proof.json`、`summary/checks/observer-transaction.json` | 原本地特性 UI、事务失败注入、截图和构建对应旧 HEAD，原证据继续有效。 | 本轮无 UI 变更，执行现行 CI 的实际桌面和触控。新用例通过正式 Session 预览、真实日结及救援验证 opt-in 边界。没有为新 HEAD 重拍特性页面或重做旧观察器故障注入。 |
| `summary/checks/github-ci.json`、`verified-candidate.json`、`summary/attempts/github-*-jobs.json` | 原 46307445807 是 `a43df5ea…` 的完整门，之前有三次取消且含失败 job。 | 当作原记录及勘误。本次门禁独立关联修复后的 commit、实际 run 和构建证据。 |

旧完整归档 134 项摘要，表中直接引用的 31 个成员均有单独记录。原局部对照 N2 停滞 10→30，N3 停滞 92→112、行军实缺 13,323→16,524、饥损 5,977→7,704，继续 `rejected`。原 V3.0.6 准入继续 `rejected`，旧有限自然筛查和本轮新自然专项都 `not_run`，完整经济准入和本轮经济效果均 `not_evaluated`。306 和 3062 默认关闭，无新增 3063 开关。[旧证据摘要](../checks/old-receipts.json) · [旧归档](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/aa923a0079f868a727b3d679e2ba5380ab63d753/validation/v3062)
