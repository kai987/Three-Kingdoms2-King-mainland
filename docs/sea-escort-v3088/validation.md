# 独立观战与复算

以 `a8cec964012be8de361c260aa75ccae88abc2fd5` 为开发基准。原始归档为 `d6d0bfa18d10edb823a16fcecc4f21508297e74f`，第 260 队来自 `raw/paired/release/227-02-870701`。先核对 SHA-256 后从开局恢复中途存档。存档名的数字表示已推进的旬数，画面显示的是下一回合。候选准入及两个新种子在首次新观测前登记。[实验协议](protocol.json)

| 剧本 / 新种子 | 旬数 | 发运 / 接收运队 | 实收押运员 | 等待队日 | 口粮实耗 / 超过基础耗粮 | 原目的地实收 |
|---|---:|---:|---:|---:|---:|---:|
| 出师表 880801 | 180 | 359 / 340 | 333 | 242 | 162,392 / 41,962 | 680,689 |
| 赤壁 880802 | 180 | 379 / 354 | 352 | 298 | 152,261 / 40,131 | 703,429 |

两组期末均有运队在途，处于等待状态的运队数均为 0，运队饥损也均为 0。只看去程包含海段的运队，出师表 4 队全部接收，原目的地实收 158 粮；赤壁有 8 队，5 队已接收，原目的地实收 1,116 粮，其余仍在途。每个指标分别从基线和交付源码的真实收据汇总，差值均为 0。未启用新策略，结果用于验证运行一致性。

**指标口径。** 等待队日来自每日运队的等待状态及实际移动量。口粮实耗来自粮袋逐日扣账，“超过基础耗粮”为同一粮袋实耗与基础扣账的差；版本间额外耗粮则为两组实耗的差。接收须有真实结案收据。原目的地实收只统计货物卸入原目的城市的实际数量。缺少可达路线的成本留空。原版资源账户对照及未验证边界见本目录 README。

**复算。** 在本版代码工作树执行以下命令。A7 指向原始归档中的 validation/v3087，R 指向本版归档的 validation/v3088/raw。BASE_CHECKOUT 为基准代码及其 Rust 本机构建。复放使用真实游戏命令，在相同开局上分别进行有、无观测器的比较。

```sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
T=tools/economy-balance
O=build/reproduce-v3088
mkdir -p "$O"
python3 -B "$T/v3088_inputs.py" "$A7" "$O/input"
python3 -B "$T/v3088_incident.py" "$O/input" "$O/incident"
python3 -B "$T/v3088_fixed.py" "$A7" "$O/input" "$O/fixed"
for i in 0 1; do
  TK2_OBSERVER_RUNTIME_ROOT="$BASE_CHECKOUT" python3 -B "$T/v3088_holdout.py" "$O/paired/control" "$i"
  python3 -B "$T/v3088_holdout.py" "$O/paired/release" "$i"
  python3 -B "$T/v3088_holdout.py" "$O/unobserved" "$i" --verify-unobserved "$O/paired/release"
done
python3 -B "$T/v3088_results.py" "$O" "$O/data"
python3 -B "$T/v3088_results.py" "$R" "$O/from-published-records"
python3 -B "$T/v3088_fixed.py" browser "$R/fixed" "$R/public"
```

核心原始资料包括 550 天的位置及粮袋记录、各阶段实际仓储与人员资格、直接返航报价、陆路救援拒绝原因，以及每次真实卸货及归队收据。原生与浏览器存读回归覆盖八份自然存档，共 23 次前端推进。线上构建、引擎 SHA、逐文件校验及 CI 链接另存于独立归档。
