# 方法、边界与复算

最新远端 main 基线为 `300c8b2f4f0a709730ee09f008da61b6d30af026`。固定输入来自 V3.0.9.5 的独立验收归档 `240a3c5a3ff64a8188f50270956dd0003cc72af6`。第 82、120、101 旬的存档均从原开局逐旬重建，逐个校对原始完整世界哈希和随机数，再保存为紧凑存档。窗口包括目标欠粮旬及其后六次城餐。读取两种独立种子的比较结果前，分别固定了月末市场方案与附加的邻城及时发运方案。

## 记账口径

- 每旬分别观察势力紧急调度、后续调度、可选调度的前后状态。先分清当时是否已有真实可见缺口和只有在假定需要一餐时的运力，再区分硬性现金、工资留存、已批准的出征命令书和可执行运输。没有预警的运力报价不触发固定干预。首次行动用同一决策点的完整世界哈希与照常组配对。
- 原游戏的需求时间线使用实际在册人口、驻军、预备兵、计划到期收入及工资。普通运队同一旬边界的卸货在城市扣粮后，河埠并表使用引擎的到货顺序。有天气、通行等限制的到货和已获准未发出的运输均不能当作现粮。邻城的最低保留量、未付承诺、政策、岗位、已占名额、预计安全去程和实际合法返程分别列出。只有通过真实发运命令的运队进入成功组。
- 上一版正常照常规则、四旬可见缺口的本地购粮和相邻普通运粮、月末预测现金情况下的实付上限、只看当餐的较窄现金报价分别运行。现金敏感性试验只动用当时官库现款，绝不把未来收入先发放。它允许比较“形式上付得起”和“能保护下一次以及后续工资”的差别。额外核验了第 120 旬收到实际援粮后，及第 121、122、123 旬的下令时点；不把已知的 9 粮作为选择条件。
- 正式的新战役维持当前规则。独立现金诊断仅在月末正式紧急调度后、下一次城餐存在预计缺口且常规工资留存阻止本地买粮时启用。只选现款可付且有合法人员、市场、命令书的交易，常规收入与已经挣得的民政金用于预估月末工资余量。实付工资在真实发薪后再审计。附加邻运诊断按现行路线成本和政策，要求等到下一旬就赶不上同一预计供餐，可实际卸货并保护供粮城；每势力每旬最多一个额外诊断订单。
- 全图比较同时列出真实欠付、最长连续城旬、供粮城、开放或不可配对的城市、各项金粮工资、买粮金和命令书、军需和军事行动。对照的供粮城包括实际新增运队的来源，并另统计在两局任一局已实际发出过城市货粮的同势力同城。后续城池归属、部队、出征差异可能改变应付粮。全局差额属于整条路径的效果，个别运队支付必须有真实收货凭证。
- 官仓流水通过游戏实际写入逐项核对期初、期末。混入旧库存的新购粮只给可验证区间。单笔用途上限不能相加。按出发实付口粮和实际实收量呈现运队，不用理论归期代替人员归队。
- 本版沿用已采集的 OpenEmu《三国志2超级版》城市指令、米市报价与买卖结算、军队菜单画面作为操作流程对照。已有画面无法证明原商业版有同样的逐旬工资预留、季节运力和 AI 排序。经济参数和本次对照均来自本项目。[原版界面调查](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/300c8b2f4f0a709730ee09f008da61b6d30af026/art/original-ui-study/2026-10-24/README.md)

## 数据与复算

| 文件 | 内容 |
|---|---|
| decision-windows.csv、neighbours.csv | 逐旬报价、人员、金币、市价、现货、城仓、驻军、命令书、承诺、预警与可用余粮 |
| source-audit.json、inbound-receipts.csv | 期初在途队伍、邻城真实政策与往返路程、盟友实付城市、预计到货与实际入仓 |
| target-meals.csv、fixed-outcomes.csv | 三笔目标欠付及之后每次真实供餐、各固定方案费用与发薪 |
| warehouse.csv、lujiang-purchase.json | 实际官仓借贷与庐江购粮流向范围 |
| scheduler-trace.csv、payments-and-receipts.csv | 原调度器竞争选择、报价拒绝、真实付款、运输编号、卸货与归队 |
| campaigns.csv、paired-meals.csv、city-differences.csv | 独立种子和固定窗口经济、军需、行动、出粮城新增欠粮及归属变动 |
| independent-quotes.csv、verified-controls.json | 独立种子诊断报价，原始城餐与逐旬完整状态对照 |

在本版源码根目录，令 `archive` 指向本版归档的 `validation/v3096`，`parent` 指向上述旧版 `validation/v3095`。所有复算使用相同源码。原始数据直接可读，重算表格无需重跑整局。

```sh
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -B tools/economy-balance/v3096_results.py "$archive/raw/final" build/v3096/recomputed "$parent"
python3 -B tools/economy-balance/v3096_sources.py "$archive/raw/final" build/v3096/recomputed/source-audit.json
diff -rq "$archive/summary/data" build/v3096/recomputed
```

重建固定上游存档及其中一条路径：

```sh
python3 -B tools/economy-balance/v3096_inputs.py "$parent" build/v3096/final/fixed zangke-123
python3 -B tools/economy-balance/v3096_run.py build/v3096/final fixed zangke-123 normal
python3 -B tools/economy-balance/v3096_run.py build/v3096/final fixed zangke-123 cashflow --at 120 followup before --label after-aid
```

自然组以同一个 prepare 开局运行 plain（完全关闭观察）、shadow（只读报价）、review（月末现款采购）、neighbour（邻城最后及时机会）。每局 180 旬。浏览器复验使用三个正式原档和两个已付款的接续档。通过界面实际推进、下载、重新加载，核对完整游戏状态和随机数；后两条路径从已扣的粮或已发运的运队继续，公开版不需要执行诊断策略。
