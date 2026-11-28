# V3.0.4.3 验收文件

[实际验收报告](summary/docs/v3043-review.md) · [数据表](summary/data/) · [阶段状态](summary/checks/stage-status.json) · [分包索引](bundle-index.json)

各 ZIP 可以独立解压到同一个空目录。六个 matrix 分包解压后位于 raw/matrix/。然后把 summary/checks/matrix-plan.json 和 matrix-completed.json 分别复制为该目录的 plan.json 和 completed.json。使用 Python 3.11 或以上从验收根目录执行以下命令。

    python3 -B summary/sources/v3043_verify.py RAW_ROOT/raw/matrix summary/checks/protocol.json REVIEW_OUTPUT

复算程序只需要 Python 标准库。使用 SHA256SUMS.txt 检查下载内容。preflight 和 preflight-ordered 是修正导出前的批次，preflight-linked 和 preflight-final 通过独立复算。

原 R01 至 R04 见 [V3042 验收分支](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/df4e9be6c2e9c9d515753fca0dec96f2afb41e86/validation/v3042)。

可用下列一个命令核对目录和各 ZIP 的 SHA-256、解压到独立临时目录、从原账重建全部统计表，并复算受控 R03／R05 和跨背景期初。

    python3 -B summary/sources/verify_delivery.py . /tmp/v3043-recomputed.json

[3634 第 715 旬原始危险状态](raw/checkpoints/3634-same-state/)有输入快照、旧报告和本轮三版本实测。还可从本验收目录用指定源码回放。将 `TK2_SOURCE_ROOT` 设为源码提交的检出目录，再执行以下命令。

    PYTHONPATH="$TK2_SOURCE_ROOT/tools/economy-balance" TK2_OBSERVER_RUNTIME_ROOT="$TK2_SOURCE_ROOT" MARCH_CORE_BACKEND=rust \
      python3 -B summary/sources/replay_3634.py raw/checkpoints/3634-same-state/danger-state-3634.save.json.gz \
      raw/checkpoints/3634-same-state/archive-reference.json /tmp/v3043-convoy-3634.json
