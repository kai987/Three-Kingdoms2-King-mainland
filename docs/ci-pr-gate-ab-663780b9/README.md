# 全量 CI 的双进程 A/B 实测

实验基于 `663780b933e44df3c86bd585191d7fb63f8fb9b7`，四次手动全量验证使用同一个提交 `df8c2a781e2e805e3e18ad2dc8846fcaa4add038`。A 每个战役分片使用一个进程，B 在同一 runner 的两个独立工作树中各运行一个进程。两种配置使用同一套测试、分片、浏览器配置和构建流程。测量从首个作业启动到最终合并检查成功结束。表内时间单位为分、秒，累计 runner 时间可以超过整轮时长。

| 运行 | 最终检查 | 战役累计 runner 用时 | 最晚完成的前置作业 |
| --- | ---: | ---: | --- |
| [A1](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46664349381) | 19:01 | 113:20 | `browser-ui (desktop-chromium, 1)` |
| [B1](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46671675915) | 20:33 | 67:58 | `browser-ui (touch-chromium, 2)` |
| [A2](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46678830905) | 21:03 | 106:04 | `browser-ui (desktop-chromium, 1)` |
| [B2](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46683131121) | 16:53 | 63:34 | `browser-ui (desktop-chromium, 3)` |

两组使用 A 减 B，正数表示双进程节省时间。实测分别为 -92 秒、+250 秒。预设条件是两组各节省至少 60 秒，本轮未达标。

## 覆盖

每次均为首次尝试，34 个适用作业成功。每个后端运行 188 个模块，逐个分片核对了测试名称、数量、跳过项和文件清单。Python 登记 2102 项（跳过 1 项），Rust 登记 2102 项（跳过 0 项）。桌面和触屏各运行 59 个用例，全部首次通过。

## 同仓并发

每次启动前分状态查询仓库在途工作流。事后核对作业时间戳时发现，A2 的启动检查漏掉了一条仍在跑的手动验证。A1、B1、A2 与同仓其他手动验证实际重叠，B2 没有观测到同仓重叠；四次均未观测到同仓 PR 作业重叠。样本负载不同，配对差值包含调度波动。详细区间见 `measurements.json`。

- A1：[46665289710](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46665289710)（`workflow_dispatch`）
- B1：[46674173644](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46674173644)（`workflow_dispatch`）
- A2：[46676410940](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46676410940)（`workflow_dispatch`）
- B2：没有观测到同仓其他作业同时运行。

## 复算

在本目录运行以下命令，以归档的 GitHub 原始作业时间戳复算两组差值，并比对四次覆盖。

```sh
shasum -a 256 -c SHA256SUMS
python3 recompute.py
```

原始 GitHub 日志与工件可用期间，在含测量提交的项目仓库中运行下面的命令，即可重新校验一个样本。用表内的其他运行 ID 和对应的 A 或 B 重复执行。校验程序核对 GitHub 工件 ZIP 的 SHA-256、每个后端的模块清单、每个分片的 unittest 身份和跳过记录，以及浏览器的实际尝试结果。

```sh
python3 verify_run.py 46664349381 df8c2a781e2e805e3e18ad2dc8846fcaa4add038 A /tmp/tk2-ci-verification
```
