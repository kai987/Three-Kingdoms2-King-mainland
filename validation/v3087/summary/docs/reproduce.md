# V3.0.8.7 复算

在本版代码检出目录执行。A5 和 A6 分别指向验收归档中的 validation/v3085 和 validation/v3086，R 指向本版归档的 validation/v3087/raw。A5 固定于 de4a8a9242291d878a3074c415ec4a98c6388220，A6 固定于 be3abb600240d68259e27675add3b9584c904f73。三个归档只包含可发布的自然观战及生成资料。

```sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
T=tools/economy-balance
O=build/replay-v3087
mkdir -p "$O"
python3 -B "$T/v3087_inputs.py" "$A5" "$O/input"
python3 -B "$T/v3087_inputs.py" "$A5" "$O/positive-input" --comparison
python3 -B "$T/v3087_incident.py" "$O/input" "$O/incident"
python3 -B "$T/v3087_diverted.py" "$O/positive-input" "$O/diverted"
python3 -B "$T/v3086_fixed.py" "$A6/raw/original" "$A5" "$O/closure"
for i in 0 1; do
  TK2_OBSERVER_RUNTIME_ROOT="$BASE_CHECKOUT" python3 -B "$T/v3087_observe.py" "$O/paired/control" "$i"
  python3 -B "$T/v3087_observe.py" "$O/paired/release" "$i"
  python3 -B "$T/v3087_observe.py" "$O/unobserved" "$i" --verify-unobserved "$O/paired/release"
done
python3 -B "$T/v3087_results.py" "$O" "$O/recalculated"
```

BASE_CHECKOUT 为本次登记的 main 基准及其 Rust 构建。独立种子在首次观测前登记于 protocol.json。第 226 队来自原档中存在的实际改道，属于事后选取的正例。单独核对两组共 360 旬的领域状态、随机数和全部记录，再分别汇总两边的收据。相同的领域树也可用于核对不同版本的观测器是否影响战局。

仅复算已归档数据和浏览器下载时可执行以下命令。浏览器验收矩阵包括第 1638 队 4 旬、第 226 队 5 旬及其他三组各 2 旬。移动端为日语触控，桌面为繁体中文。每一步下载存档比对完整领域状态及随机数，然后重新加载。

```sh
python3 -B "$T/v3087_results.py" "$R" "$O/from-archive"
python3 -B "$T/v3087_results.py" "$R" "$O/browser-inputs" --browser-inputs
PYTHONPATH="$T" python3 -B -c 'from pathlib import Path; import sys; from v3086_results import browser; browser(Path(sys.argv[1]),Path(sys.argv[2]))' "$O/browser-inputs" "$R/public"
```

daily-position.csv 保存真实逐日位置。arrival-quotes.csv 的每行是一条在第 4096 天可询价的线路，同一城市可能有多个报价。funded-comparison.json 保存成功改道、余粮与人员的实际接收。independent-comparison.csv 分全样本及返程接收城被攻占样本；两者都记录该队整个生命周期的金额和期末未结数。事件以战略旬结算，路程按独立的每日时钟推进。
