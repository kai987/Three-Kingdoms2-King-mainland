# 最终工具 CI

在已推送的 `22cef809dc0383b495a95d2ecfee7a5e9277c2dc` 上执行第 1 次完整手动验证，实际计划为 `force_full=true`、`publish=false`。[GitHub Actions](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46519554245)

| 验证项 | 实际结果 |
| --- | --- |
| 作业 | 33 通过，2 按计划跳过，0 失败，0 取消，0 缺失 |
| 证据登记 | 31 项通过，本轮新增 4 项 |
| Python 战役 | 2,050 通过，1 按后端条件跳过 |
| Rust 战役 | 2,051 通过，0 跳过 |
| 原生 Rust | 16 项通过，并通过格式和 Clippy 检查 |
| Rust/WASM 向量 | 24,689 项通过 |
| Pyodide | 314.0.7，69 条真实请求，与 CPU 重放结果相等 |
| Node | 66 个交互与源码测试脚本 |
| 桌面与触控浏览器 | 桌面 58 次，触控 58 次。共 6 个分片，较早失败的测试尝试 0 次 |
| 专项浏览器补给 | 4 次通过，2 次按现有条件跳过 |
| 战役长程回归 | 8 个执行分片，16 条后端执行，完成 1,378 个后端旬 |

2 个按计划跳过的作业为完整验证模式下的 docs-only 检查和已由矩阵代替的局部检查。Python 按后端条件跳过的项目来自实际日志。详细检查见 [测试通过及跳过记录](../checks/github-acceptance.json)。

- `test_restore_with_older_native_library_keeps_scalar_checks (test_remake_hazard_marches.HazardMarchTests.test_restore_with_older_native_library_keeps_scalar_checks) ... skipped 'Native fallback is exercised by the Rust regression job'`

浏览器分片和最终 gate 核对了 Web 构建作业产生的同一候选 `15426781254`，归档 SHA-256 为 `49e9e274cae34814eb14e655a9d36fa8854ab96e7879480c084ce2c634f612f3`，内容 SHA-256 为 `a0e3f0ad58a27397f944d4c9f668d72b5f2a9cc8d31f2db5ac023865f0f6df5a`。向量实际读取 Git 中的 `game/wasm/march_core.wasm`，SHA-256 为 `b2fc9be871e2512f3861a32aec4a05c988caafb31b71e5b7fa0484b41ff62f75`。Linux 第二份重建经过跨平台清单检查，SHA-256 为 `769a62afc9fae9bfe50faa2c628efd3bf8ddf8c3682b47cbebc58d12cc141746`。该重建产物未单独执行向量。Pyodide 与浏览器使用 Web 构建候选，含当前默认玩法和原有粮道救援检查。307 的候选机制仍使用既有 Python/Rust 回归与封存原账验证。V3.0.7.2 只新增验证工具及其运行证据。

## 本轮新增的实际测试

- `test_v3072_attribution.DomesticTransferEvidenceTests.test_live_commands_preserve_world_save_rng_order_and_call_counts_after_rollback`
- `test_v3072_attribution.DomesticTransferEvidenceTests.test_real_services_scope_parent_short_circuit_and_exception`
- `test_v3072_attribution.DomesticTransferEvidenceTests.test_replayed_mirror_must_exist_and_match_arm_command_order_state_and_rng`
- `test_v3072_attribution.DomesticTransferEvidenceTests.test_shared_history_budget_keeps_failed_output_and_rejects_a_second_retry`

[执行日志](../checks/github-offline-step.log) · [实际计划](../checks/github-test-plan.json) · [候选身份](../checks/verified-candidate.json) · [原生二进制清单](../checks/native-binary-inspection.json) · [浏览器用例](../checks/github-browser-case-sets.json) · [长程验证](../checks/github-soak-index.json)
