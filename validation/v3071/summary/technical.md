# 完整 CI 与交付身份

最终工具提交 `04ab575495a28d20fd663e5bb9260fbe80f8f963` 在 GitHub 手动验证 `46467770046` 第 1 次运行通过。实际计划为 full，publish=false。33 个作业通过、2 个按完整流程适用范围跳过，失败、取消及缺少的预期作业均为 0。

| 运行面 | 实际完成 |
|---|---|
| 证据测试登记 | 27 项通过，含本轮 7 项 |
| Python 战役 | 2,050 项通过，1 项按后端条件跳过 |
| Rust 战役 | 2,051 项通过 |
| Native Rust | 16 项通过 |
| WASM 参考向量 | 24,689 项通过 |
| Node | 66 个脚本 |
| 浏览器 | 桌面 58、触控 58，116 次首轮通过 |
| 长程战役 | 8 个回归分片、16 条后端执行，1,378 个完成旬 |
| Pyodide | 使用构建产物的浏览器引擎验证通过 |

Python 跳过记录为 `test_restore_with_older_native_library_keeps_scalar_checks (test_remake_hazard_marches.HazardMarchTests.test_restore_with_older_native_library_keeps_scalar_checks) ... skipped 'Native fallback is exercised by the Rust regression job'`。完整 CI 的两项作业跳过分别为 `docs-check` 和 `scoped-tests`。新增 7 项的完整测试名称、执行日志、受控推进量及各战役运行分片均可从下方文件核对。

发布候选验证了构建实际产物 ID `15401083251`，归档 SHA-256 `fa20f844299b9f5b5bdc247069a827cce3b6c43c4d32ad016a57cfcb1cb05f33`，内容 SHA-256 `8d8fa49d7d79dcbedee5b1bf2ec45ff5f850cb8f801bb503b4f726b686757570`。六个浏览器分片和最终 gate 核对的是同一产物，计划没有发布权限。本轮沿用既有 WASM 和浏览器覆盖口径。WASM 向量只对实际产物跑一次；第二重建产物没有再单独跑向量。307 专项机制的正例来自 Python/Rust 战役测试及封存原件；浏览器上的真实粮道救援回归属于既有 305 覆盖。

[GitHub 实际运行](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46467770046) · [实际计划](checks/github-test-plan.json) · [新测试执行日志](checks/github-offline-step.log) · [作业和产物身份](checks/github-acceptance.json) · [技术与经济判定](checks/stage-status.json)
