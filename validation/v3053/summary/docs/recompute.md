# 解压与独立复算

归档父提交保留了 `validation/v305`、`validation/v3051` 和 `validation/v3052`。固定实扣需要 V3043 归档的原参考输入。创建临时检出即可，无需从网络运行游戏、打开浏览器或重新模拟观战。

```sh
archive=validation/v3053
inputs="$(mktemp -d /tmp/tk2-v3053-fixed.XXXXXX)"
git archive 52b3bce52c987ff2bbd91b87d5965ed3ed498e3c \
  validation/v3043/inputs/original-v3042/reference | tar -x -C "$inputs"
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
python3 -B "$archive/summary/sources/v3053_recompute.py" \
  "$archive" "$inputs/validation/v3043"
```

若固定输入对象未在本地仓库，可先获取 `origin/codex/transport-infrastructure-v3043-validation-archives`，再按上面的精确提交提取。复算脚本用 Python 标准库核对压缩包和成员哈希，从原仓账与逐餐计算 45 条五层观战、两批修订报告和新生命周期，重新配对固定实扣，核对历史运队和人员再发运。输出与 Git 内的共享表逐项比较。脚本不读取游戏端统计汇总来重造指标。

每份新 ZIP 都可独立解压。开始文件、终档、完整命令指纹与 RNG、原始顺序事件、运行环境详见包内各观战目录和对应 manifest。

复现真实命令生成需从开发 SHA 检出，在 Rust 环境按 `tools/economy-balance/v3053_matrix.py --help` 使用历史输入的架构与哈希。归档的当前 SHA 与记录中的引擎 SHA 各有用途。Cmd 12 的完整选择前状态在同状态包内，作为诊断输入留存。

[包成员校验记录](../checks/independent-recompute.json) · [来源及版本关系](../checks/sources-and-input-map.json)
