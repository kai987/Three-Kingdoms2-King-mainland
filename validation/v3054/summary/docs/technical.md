# 技术与测量范围

本轮只改离线工具、回归切片与说明。基准 `10a2d0cf…` 和当前开发提交 `cec0fe64…` 的 `source`、`game` 和工作流树完全一致，历史固定地图及剧本配置的内容指纹一致。规则、存读和生产观察器沿用原实现。七个离线回归以及从原包完成的独立复算均通过。另用独立的历史记账实现核查八个前置余额切片、98 条分类差额和 744 笔军事收据。

现有范围规划器在本地以 V3053 为可信比较点时发现新分析路径未登记，回退完整验证。远端手动入口也按缺少可信基准回退，实际为 `full=true / publish=false`。CI 的技术回放与经济模拟计数分开。 [本地规划](../checks/local-ci-plan.json) · [实际计划](../checks/github-test-plan.json)

## 本轮 GitHub 验证

开发提交 `cec0fe6416e9b6dd6925071e5c8f4c6e61a2e71e` 的第 1 次完整 CI 已通过，总计 **33 个作业通过、2 个按计划跳过**。Python 执行并通过 **2,016** 项，1 项仅适用于原生后端、在 Rust 通过。Rust 执行并通过 **2,017** 项。66 个 Node 脚本检查通过，WASM 与 24,689 个 Python 参考向量一致，Pyodide 314.0.7 实际回放通过。 [GitHub CI](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46251529206) · [运行与构建凭证](../checks/github-acceptance.json) · [WASM 和 Pyodide 日志](../checks/github-build-runtime.log)

繁体中文桌面及日文触控 Chromium 各通过 **58** 项，6 个分片全部通过。种子 **3** 和 **2026** 各推进 **144 旬**，两个后端的领域状态、存档、命令及随机数通过比较。已核对门禁记录中的制品 SHA-256 与 GitHub 制品摘要一致。 [浏览器执行明细](../checks/github-browser-case-sets.json) · [跨后端报告](../checks/github-soak-merged.json)

## 离线性能

在同机用 Python 3.13 从已校验流水计算 584,370 条记录的六层图和配对，wall **4.53 秒**，最大 RSS **454.52 MiB**。一次从解包和验证开始的完整复算，重新比对 11 个派生文件、15 份城市和军粮责任输出、10 个历史经济矩阵输出，wall **49.31 秒**，系统报告最大 RSS **454.02 MiB**。各自为实测单次的程序范围，不把两个独立进程的峰值相减或加总。当前规则未变，历史 60 个游戏探针、180 个计时旬按原比较身份复用。 [测量原数与范围](../checks/offline-performance.json)

## 历史 V3053 表述更正

V3053 的精确运行 `46244367031 / attempt 1` 共有 35 个作业，33 成功、2 项依计划跳过。Python 报告了 2,017 项，其中 **2,016 通过，1 跳过**。Rust **2,017 通过**。被 Python 跳过的 `test_restore_with_older_native_library_keeps_scalar_checks` 在 Rust 执行并通过。原 66 个 Node 检查和 116 个浏览器用例仍属 V3053 历史证据。

历史自然运行的 **445.0625–497.1875 MiB** 覆盖载入、准备、推进、序列化与压缩关闭。取样发生在 `verify_run` 和后续独立核对之前。历史三组游戏探针比较的是同一 V3053 引擎中的 3052 和 3053 路径。 [历史原计数及 RSS 口径](../../corrections/v3053/technical-wording.json)
