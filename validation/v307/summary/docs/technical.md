# 技术门禁与复算

## 版本身份

| 对象 | Git SHA |
| --- | --- |
| 固定开发基线 | `3d65e74e89ed88b65dcf4898ce45ba77cbc850b4` |
| 事前合同提交 | `10aa91ae3c7cd459c6bc55f142a51b536218712b` |
| 最终开发及效果引擎 | `4251a6868ce5db53d5784d64d46e2e30166e4af1` |
| 基线 source / game 树 | `3fd99ea7d135c7df556bdc02a45c403071a46422` / `b8ee6ee79bf0d1d29a55605a7caf50a47f48c731` |
| 最终 source / game 树 | `ca194d5ea83f40b5a919117e18793f1ce4d82098` / `51dddfeb0ace863c50c75c52dc2014243464e511` |

事前合同提交的 source 和 game 树与基线逐一核验一致。原合同的 SHA-256 是 `ed3b2c9f2a5102e4739fcd02fd2cd657f8f042d7592fb48017209a39b5b4fe19`，协议是 `6d066d10a7723bf2fe4e758ae9af4e582a71dc4d29f3a495638ea72ff9ef8e17`。最终执行前按同一协议冻结观察和判定脚本，保存精确版本与哈希。全部轨迹已封存后，离线复算适配了固定审计工具调用签名，并修正派生格式对已经走完原路的停滞计数。它们读取同一原账，生产引擎未变，判定阈值未变，历史推进未重跑。失败输出和差分随档保存。[事前文件](../sources/frozen/) · [实际执行文件](../sources/execution-freeze/) · [固定引擎校验](../../raw/execution-freeze.json) · [源码差分](../../raw/final-source.diff.gz) · [最初离线分析日志](../../raw/local-analysis.log) · [离线判定工具差分](../../raw/evaluate.py.offline.diff.gz) · [离线格式差分](../../raw/v307_observation_format.py.offline.diff.gz)

## 本地定向验证

最终 Python 和 Rust 各 8 项机制测试通过，每后端完成 32 个完整换旬、320 微日，另记录 107 次全部类型的游戏命令进入、101 次提交及 6 次预期拒绝或回滚。每后端另有 31 次正式载入，其中 26 次成功、5 次预期拒绝。两后端 298 条追踪按相同语义核对。15 个紧凑存档因序列化对象键序不同导致外层校验和不同。普通存档校验和相同，紧凑内容解码后相同，原地接收、非零返程和最终状态均保持实际一致。

本地合成共调用 9 次有状态验证程序，包含 3 次早期断言失败，累计 217 个完整旬、2,170 微日，独立微推进调用 0。全命令进入 777 次、提交 718 次、预期拒绝或异常回滚 59 次。早期失败的实际轨迹保存，随后调整受控场景准备和整数 oracle，并复测通过。单独的双向存读各经一次正式换旬接受同一路线上同一武将，实际回存 3 粮，最终状态和 RNG 相同。旧节点补粮 Rust 定向回归 17 项通过，离线运输与观察事务工具 20 项通过。最终原生及 WASM 可复现编译检查通过。[本地运行账](../checks/execution-counts.json) · [失败及最终原账](../../raw/mechanism/) · [跨后端存读](../../raw/cross-load/cross-load.json) · [离线定向测试](../checks/local-focused-tests.log)

## 历史证据复用

| 来源固定提交 | 复用成员及原运行身份 | 限定 |
| --- | --- | --- |
| `aa923a0079f868a727b3d679e2ba5380ab63d753` | N2/N3 的 `boundary-64.save.json.gz`、`boundary-64-assets.json`、`boundary-64-observer.json`，以及旧协议、效果和独立审计脚本 | 复用 3062 旧 B 的第 64 个命令真正结算后的状态。前期观察器只有摘要，旧否决保持历史身份。 |
| `7cc5ad0cdb36fb0ddc4f1dd9cdf9f985b5498037` | 3063 的机制、旧账更正、证据复用、源码身份和技术验收 | 继承已完成的独立节点补粮修复及中立通道正式报价 392 / 逐停点预测 397 的差异。旧 CI 只证明旧源码。 |
| `9b50bc8f4593481128293afdf250884710207d93` | 更早 306 固定协议 | 核对原有规则和历史否决身份。本轮未续跑 190 号与 219 号历史案例。 |

逐成员路径、大小和 SHA-256 均列于[原件与实际执行清单](../../raw/execution-freeze.json)。[旧 3062 固定归档](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/aa923a0079f868a727b3d679e2ba5380ab63d753/validation/v3062) · [旧 3063 固定归档](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/7cc5ad0cdb36fb0ddc4f1dd9cdf9f985b5498037/validation/v3063)

## 复算步骤

将开发分支与本归档检出到不同目录。在源码仓库获取固定的旧归档对象，命令中的路径变量应为各自的绝对路径。离线核算不会再推进任何战役。

```sh
git -C "$ENGINE" fetch origin aa923a0079f868a727b3d679e2ba5380ab63d753
git -C "$ENGINE" rev-parse HEAD HEAD:source HEAD:game
cd "$ARCHIVE/validation/v307"
shasum -a 256 -c SHA256SUMS.txt
audit_dir=$(mktemp -d)
python3 -B summary/sources/evaluate.py "$ENGINE" raw "$audit_dir"
cmp "$audit_dir/local-gates.json" summary/checks/local-gates.json
cmp "$audit_dir/local-window.json" summary/checks/local-window.json
python3 -B summary/sources/check_accounts.py "$ENGINE" --output "$audit_dir/accounts.json"
cmp "$audit_dir/accounts.json" summary/checks/soldier-and-credit-accounts.json
python3 -B summary/sources/check_mechanism.py --output "$audit_dir/mechanism.json"
cmp "$audit_dir/mechanism.json" summary/checks/mechanism-accounts.json
```

整数粮独立审计从顺序原账核对仓粮、袋粮、货粮和军餐，旧工具由固定提交导出后按 SHA-256 校验。账本中的小数余粮按缩放单位复算，兵员以已有逐日损失与期初期末实际人数核对，未闭合行程保留退出时的实值。[实际消费及资源审计](../checks/local-window.json) · [12 份期初期末存档的人粮独立验证](../checks/soldier-and-credit-accounts.json)

## 最终 GitHub CI

验证工作流 `Web campaign checks` 的 run `46363835868`，attempt 1，在最终源码提交 `4251a6868ce5db53d5784d64d46e2e30166e4af1` 上成功。计划实际为 `full=true`、`publish=false`。33 项任务成功，完整测试模式按政策跳过 `docs-check` 和 `scoped-tests`，必需任务无失败、取消或缺失。[GitHub Actions](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46363835868) · [实际选择器](../checks/github-test-plan.json) · [全部任务状态](../checks/github-ci.json)

| 检查 | 实际结果 |
| --- | --- |
| Python 战役规则 | 2,050 通过，1 项由 Rust 覆盖的原生后端专用用例按条件跳过 |
| Rust 后端战役规则 | 2,051 通过 |
| 307 特定机制 | 每后端 8 项、均通过，实际命令计数及救援、返程、故障回滚收据在对应任务日志 |
| Rust 原生与 WASM | 原生 16 项通过，24,689 条实际 WASM 对照向量通过，编译和原生/WASM 可复现性检查通过 |
| Node 与离线工具 | 66 份 Node 测试脚本、20 项离线证据测试通过 |
| Pyodide | 实际候选完成 69 请求、29 路线预览、独立 CPU 存档及 RNG 对照 |
| 完整 UI | 58 个登记用例分别在 1280 × 800 桌面和 390 × 844 触屏执行，6 个分片合计 116 次全通过，重试 0。307 开关默认值与依赖交互两个视口均通过，繁体中文与日文在实际页面及事件文字测试覆盖。 |
| 独立补给 UI | 两个视口共 4 通过、2 项旧 V2.1.1 专项按现有默认配置跳过 |
| 战役回放 | 八个执行任务、两后端合计 16 条实际战役。217-07 的种子 3、2026 分别在两个后端完整跑 144 旬，正式转录、存档、RNG 一致。184-02 的漢军连续线及 263-05 的晚期用例均完整跑 72 旬，黄巾继承线在正式结束时分别实际完成 42、71 旬，继承与终局已验证。 |

CI 两个特性机制任务各实测 107 次命令进入、101 次提交、6 次预期拒绝或回滚，以及 31 次正式载入。其场景与本地记录可核对为 32 个完整旬、320 微日，远端标记记录命令和收据，并未单独累计日数。战役回放共提交 7,318 次游戏命令，其中 1,382 次为推进请求，结算完成 1,378 旬、13,780 个完整旬内日历日，另有 492 次存档恢复。终局触发的推进请求另列，浏览器和通用规则分片未采集逐命令日数。[真实测试目录和计数](../checks/github-acceptance.json) · [回放执行明细](../checks/github-soak-index.json) · [浏览器分片](../checks/github-browser-case-sets.json)

候选产物 ID 为 `15351383516`。产物 ZIP 的 SHA-256 为 `eb7652a6fd5d3f9f88c594888f26e5a26a0b2cdeec16fe136e3a068462f4db95`，构建内容的 SHA-256 为 `233386445c82b23dcc22713fb5ebd57c83fa671e43bed4ac95fefa9a295a9f00`。生产者日志、各浏览器消费者、产物登记和最终门禁都指向同一候选。原始选定任务日志、分片结果、产物登记、计划、回放及已核验候选收据打包在独立归档目录。[候选核验回执](../checks/verified-candidate.json) · [原始 CI 证据](../../raw/github-ci-evidence.tar.gz)

CI 证据也可离线核验。使用上面创建的临时目录，解包后将原始工作流收据与该候选的实际日志逐项校对。

```sh
mkdir -p "$audit_dir/ci" "$audit_dir/verified"
tar -xzf raw/github-ci-evidence.tar.gz -C "$audit_dir/ci"
cp summary/checks/local-focused-tests.log "$audit_dir/verified/"
python3 -B summary/sources/verify_github.py "$audit_dir/ci/github" "$audit_dir/verified" \
  --run 46363835868 --attempt 1 --head 4251a6868ce5db53d5784d64d46e2e30166e4af1
cmp "$audit_dir/verified/github-acceptance.json" summary/checks/github-acceptance.json
```
