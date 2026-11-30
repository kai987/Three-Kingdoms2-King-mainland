# 复现和独立复算

## M1 基线和修复

使用仓库工作副本和已推送的 `3d65e74e89ed88b65dcf4898ce45ba77cbc850b4`。下列命令从该源码工作区运行。基线目录作为一个独立 Git 工作树，修复分支的自包含工具为两个引擎提供相同的输入，不需要上传的存档或手动修改天气。

```sh
evidence_tmp=$(mktemp -d)
git worktree add --detach "$evidence_tmp/base" a43df5eaacd48644ea756f3f088b9f7a1319ea2f

TK2_REFILL_ENGINE="$evidence_tmp/base" \
  MARCH_CORE_BACKEND=python PYTHONHASHSEED=0 \
  TK2_REFILL_TRACE="$evidence_tmp/baseline-actions.jsonl" \
  python3.13 -B tests/node_refill_affordability_fixture.py --expect baseline

MARCH_CORE_BACKEND=python PYTHONHASHSEED=0 \
  TK2_REFILL_TRACE="$evidence_tmp/fixed-actions.jsonl" \
  python3.13 -B tests/node_refill_affordability_fixture.py --expect fixed

PYTHONPATH=tests MARCH_CORE_BACKEND=python PYTHONHASHSEED=0 \
  python3.13 -B -m unittest -v test_remake_node_refill_affordability
PYTHONPATH=tests MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 \
  python3.13 -B -m unittest -v test_remake_node_refill_affordability
```

Rust 模式使用仓库配置的 1.93.0 工具链和原生行军核心。需要构建时执行 `RUSTUP_TOOLCHAIN=1.93.0 python3.13 -B game/build_march_core.py`。固定基线的退出成功表示缺陷得到复现。修复入口的退出成功才表示四个修复后预期已经通过。两种模式都断言相同输入 SHA-256、正式预览、真实调动、四军的日结和救援读数。完整新增单元由最后两条命令执行。[冻结合同](contract.md) · [机制说明](mechanism.md)

## 原账、调用和 CI 复算

在验收归档工作树根目录运行。该工作树自旧归档派生，原 `validation/v3062` 目录仍在原位置。旧账脚本只读原文件，校验固定成员，按序逐笔核对。复算路径输出须是单独的目录。

```sh
audit_tmp=$(mktemp -d)
python3.13 -B validation/v3063/summary/sources/audit_old_receipts.py \
  validation/v3062 "$audit_tmp"
cmp "$audit_tmp/old-receipts.json" validation/v3063/summary/checks/old-receipts.json
cmp "$audit_tmp/jiameng-warehouse.csv" validation/v3063/summary/checks/jiameng-warehouse.csv

(cd validation/v3062 && shasum -a 256 -c SHA256SUMS.txt)
(cd validation/v3063 && shasum -a 256 -c SHA256SUMS.txt)
```

`summarize_mechanism.py` 自原 JSONL 重建尝试与四臂对照。复制本轮归档到临时工作目录后，可将复制目录路径作为唯一参数重建并与发布的 `summary/checks` 文件比较。脚本验证每个进入动作和结束记录配对、原新节点结果相同及最终两后端的实际边界记录相等。

可用归档的 `github-evidence.zip` 和 `verify_github.py` 离线验证 CI。解压后将根目录作为第一个参数，使用含同一份 `local-focused-tests.log` 的临时输出目录作为第二个参数，传入技术报告里的 `--head`、`--run`、`--attempt`。完整运行的规则日志证实新增 7 个唯一 ID 每后端实际执行。成员及外层 SHA-256 可以先用本目录清单核对。[CI 回执](technical.md)
