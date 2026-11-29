# 从 Git 原件复算

需要三个独立 Git 工作树。这里用变量指向它们的绝对路径。用户本机游戏存档不参与。

| 变量 | 工作树和版本 |
| --- | --- |
| `ENGINE` | 开发分支最终源码 `a43df5eaacd48644ea756f3f088b9f7a1319ea2f` |
| `ARCHIVE` | V3062 验收分支，当前目录的 Git 根 |
| `V306` | 固定 V306 工作树 `9b50bc8f4593481128293afdf250884710207d93` 下的 `validation/v306` |
| `V3061` | 固定 V3061 工作树 `fa12b858069ac7da57bf8ebac994f7595320c3ba` 下的 `validation/v3061` |

## 校验和复算

```sh
cd "$ARCHIVE"
python3.13 -B validation/v3062/summary/sources/seal_archive.py validation/v3062 verify
python3.13 -B validation/v3062/summary/sources/evaluate_v3062.py "$ENGINE" "$V306"
(cd validation/v3062 && shasum -a 256 -c SHA256SUMS.txt)
```

复算器通过 Git 对比固定观察提交之后的测试登记、唯一日文错误文本修改和报告内日文目录摘要，验证最终源码的领域、剧本输入无差。若只需查表，可直接读取提交的 Markdown、CSV、JSON 及单份 gzip 原件。独立解码核对存档格式和 SHA。复算会重写同目录派生表，期望产生相同内容。将 `V3061` 作为固定参照时，`protocol.json` 的 `original_3061_files` 给出成员摘要。

如需验证本轮封存的 CI 可下载原凭证，可先解压 `summary/checks/github-evidence.zip` 到独立目录，在源码工作树执行最终 HEAD 的对照。下列 `CI_EVIDENCE` 为解压地址。

```sh
cd "$ARCHIVE"
python3.13 -B validation/v3062/summary/sources/verify_github.py "$CI_EVIDENCE" \
  validation/v3062/summary/checks --head a43df5eaacd48644ea756f3f088b9f7a1319ea2f \
  --run 46307445807 --attempt 1
```

如需 GitHub 原件直接下载，`collect_github_run.py` 接受 `"$ENGINE" "$CI_EVIDENCE" --head ... --run ... --attempt 1`。GitHub 附件留存时间有限，档内 ZIP 保存了原文字凭证。

## 重新推进固定窗口

完整重演需固定观察源码 `1e56aea46c376693008e5d3aac3d9f1b08ce28a6` 的独立工作树 `OBSERVED_ENGINE`。按冻结协议使用 macOS ARM64、Python 3.13.16、hash seed 0 和归档中的原生 Rust 库。该库来自项目的固定工具链构建，解压摘要必须为 `a44d04ba026bd3614d47d64794fb030923c09e7d69467e5ab7d88f95752f121d`。本地重新链接的库可能因构建环境而有不同二进制摘要。协议要求来自归档 Git 工作树的原件。使用空的独立 `REPLAY_OUT` 输出路径。

```sh
cd "$OBSERVED_ENGINE"
mkdir -p build/march-core
gzip -dc "$ARCHIVE/validation/v3062/pinned/march-core-darwin-arm64.dylib.gz" > build/march-core/libmarch_core.dylib
shasum -a 256 build/march-core/libmarch_core.dylib
RUNNER="$ARCHIVE/validation/v3062/summary/sources/v3062_run.py"
PROTOCOL="$ARCHIVE/validation/v3062/summary/checks/protocol.json"
export MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0
for case in N2 N3 190 219; do
  python3.13 -B "$RUNNER" "$V306" "$REPLAY_OUT" "$PROTOCOL" preflight "$case"
done
for case in N2 N3; do
  python3.13 -B "$RUNNER" "$V306" "$REPLAY_OUT" "$PROTOCOL" paired "$case"
done
for case in 190 219; do
  python3.13 -B "$RUNNER" "$V306" "$REPLAY_OUT" "$PROTOCOL" local "$case"
done
for case in N2 N3; do
  for arm in B C; do
    python3.13 -B "$RUNNER" "$V306" "$REPLAY_OUT" "$PROTOCOL" performance "$case" --arm "$arm"
  done
done
```

先跑窗口复算即可审阅现有结论，重演与 CI 不是重算所需。每次前台计时跑在独立进程，先关闭其他大量进程。相同结果的计时环境仍可影响 CPU 与 RSS。局部四门已触发否决，复现保持两条 C 自然的 `not_run` 口径。

新侧录的失败隔离可以在任一同领域源码的开发工作树运行 `python3.13 -B "$ARCHIVE/validation/v3062/summary/sources/check_observation_transaction.py"`。使用合成城池夹具，真实提交命令，单独记失败注入与恢复。
