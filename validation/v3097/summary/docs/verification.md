# 验收数据和复算

开发基线在 protocol.json，原档取自上一版归档提交 b0865f7def652de6ecd19f3a276b07215009c877 的 validation/v3096。inputs 工具按该归档的 SHA-256 清单校验开局和两份逐旬摘要。固定复放从第 152 旬开始，最后结算第 180 旬，存档推进到第 181 旬。原始输入、复放窗口、两组预先选定的独立种子与随后固定的两组补充种子在同一份协议中。

| 数据表 | 阅读方法 |
|---|---|
| shipments、journeys | 货粮和押运口粮分账，逐段核对领粮、外部补给、去返程消耗、船上或车上结转、归队余粮与真实人员收容 |
| escorts | 下令时的城内名册、兵数、资格和占用原因。相同来源、货量、期限下，没有更轻合法人选的组标为无法执行 |
| received-lot、target-invoices、meals | 目标仓每次变动后新增货粮的可证范围、期限城餐和实付。不同笔支出的单笔上界不可相加 |
| liucheng、liucheng-ledger、liucheng-inbound | 第 152 旬初到第 180 旬餐前的柳城收支及实际魏军运单，保留餐后与运输时序 |
| campaigns、paired | 分开列全图应付、实付、实欠、战事、运输和押运成本，以及同城同主可比结果；归属变动单列 |
| verified.json | 原档逐旬验证、每次下令前状态与随机数、两次轻兵方案无法执行时的完整状态比对 |
| raw/*/events.json.gz | 城餐、耗粮、归队、押运人、仓库流水、真实命令书等引擎事件。固定个案含逐日押运供餐与每个原始行程 |

固定组名称的两位分别对应第 152 和第 157 旬。0 表示照常，1 表示在原诊断规则选中指定来源、目的地后真实下单，L 表示仅接受兵数严格更少的合资格替代人。第 308 队的同档三组是 10、11、1L，三组均已加派第 287 队。01 是补充验证，在没有第一笔的历史中，第 157 旬没有选中该报价，实际发运为零。每条路径只按本次支付产生的订单身份跟踪，跨局复用的数字编号单独处理。

从项目根目录执行，parent 指向上一版归档的 validation/v3096，archive 指向本版归档的 validation/v3097。归档中的 raw 已含全部输入，单独复算表格无需推进游戏。

```sh
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -B tools/economy-balance/v3097_results.py "$archive/raw" "$parent" build/v3097-recomputed
diff -rq "$archive/summary/data" build/v3097-recomputed
```

重新进行模拟时，先运行原生构建检查，再重建近端存档。独立组使用固定的同一存档配置和种子。

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
python3 -B tools/economy-balance/v3097_inputs.py "$parent" build/replay-3097/fixed
for mode in 00 10 11 01 L0 1L; do
  python3 -B tools/economy-balance/v3097_run.py build/replay-3097 227-02 936101 "$mode"
done
for mode in normal neighbour; do
  python3 -B tools/economy-balance/v3097_run.py build/replay-3097 227-02 937101 "$mode"
  python3 -B tools/economy-balance/v3097_run.py build/replay-3097 200-01 937102 "$mode"
  python3 -B tools/economy-balance/v3097_run.py build/replay-3097 227-02 937103 "$mode"
  python3 -B tools/economy-balance/v3097_run.py build/replay-3097 208-10 937104 "$mode"
done
```

浏览器六个窗口覆盖两队去程、实际归队和柳城两种付款结果，交替使用日文触控和繁中桌面。通过界面载入原档，逐旬推进、下载、再载入；每次对照完整领域状态与随机数。初次生成夹具时，对普通 JSON 的对象键进行了排序，三份普通档在个别全图决策上偏离参考状态。已在原生引擎复现这种差异。最终夹具按游戏导出顺序写入，并用实际写入的字节生成参考值。此验收覆盖游戏导出的普通档与紧凑档。手工重排旧式普通 JSON 的键可能影响后续决策。
