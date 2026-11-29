# 精确提交的技术验收

GitHub Actions 对 `10a2d0cf31a813551c3a747d8026a63f4f07cac8` 的手动第 1 次完整验证通过。计划为 `full=true`、`publish=false`。33 个作业通过，2 个按策略跳过，分别为纯文档检查和被完整矩阵替代的范围测试。候选构建 ID、ZIP SHA-256、构建内容指纹与 verified-candidate 的远端记录一致。

- Python 和 Rust 各通过 2,017 项游戏测试，各 6 个分片，测试文件集合相同。
- 66 个 Node 检查脚本、Rust 编译与格式检查、WASM 重建和向量对照、实际 Pyodide 314.0.7 构建烟测通过。
- 两个中期种子 3 和 2026 各完整执行 144 旬，通过 Python/Rust 指令、终档与 RNG 汇合验证。
- 繁中桌面 1280×800 与日文触控 Chromium 390×844 各通过 58 项，合计 116 项，全部首次通过。使用同一候选构建运行游戏控制；截图显示真实交付 96 粮、物理抵达第 35 日、接收第 40 日和第 8 旬解除冷却。触控只是 Chromium 模拟。
- 本地 24 项定向测试在 Python 与 Rust 均通过。当前候选引擎另重放 95 条旧规则真实命令逐条对比，3053 有效选择在观察开和关两种配置下的三条完整状态与随机流也相同。

[Actions](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46244367031) · [机器可读证明](../checks/github-acceptance.json) · [繁中桌面](../checks/browser/desktop-road-relief-returned.png) · [日文触控](../checks/browser/touch-road-relief-returned.png)
