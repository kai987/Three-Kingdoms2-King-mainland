# V3.0.9.8 验收方法与复算

固定剧本为出师表，种子 937103。基线是 V3.0.9.7 的 main 提交 84a90342393b274c14ee3f24a3bf3ff3cd1faaf2。检查点取自验收归档 97d863e79e42892e29b092ae36b0b21471a56214 中的 validation/v3097。两条历史路径来自同一开局：normal 是正式 AI，neighbour 保留当轮八笔已真实执行的观察用发运。两批郁林增兵及四次欠付出现在后一条路径。

## 如何比较

- 对两条历史路径分别校验归档开局、逐旬摘要及实际扣粮流水。从开局推进到第 151 旬，再复现至第 180 旬结束，逐个比对完整世界哈希、随机数和所有真实城餐。额外干预从后一条路径的第 151 旬存档开始。每局最多增加一笔市场交易或运输，所有军务仍由原引擎执行。
- 对每笔改变另做一次相同决策前的只读复放。记录当时可动用金、命令书、人员、已批准军令和已出发队伍；核对报价与已执行组相同，并将照常结果核到动作所在旬结束。固定个案另在劝降抽签前后读取当天名册与实际兵力。判断预警和支付均只用当时可见资源；成功后的转属才替换驻军数。
- 项目现有九旬预测给出生产、供餐、俸粮与已在途的补给。观察器保护已占用的库存，将当期俸粮放在居民及驻军供餐之后，分开本期餐前可用的入仓和餐后的普通卸货。后续月份使用当时可见的生产和消耗估计。未发运的命令、未来劝降、未来援粮和实际天气随机结果均不能当作库存。
- 发生单次至少增加 5,000 兵的驻军变化后，诊断持续至其后第 27 个旬窗口结束。人员命令结算后与本势力紧急调度结束后，按最早预计缺口分别报价。普通邻运只用己方相邻来源。经原账确认合浦可按战略粮仓渠道发货后，又用同一存档单独评估相邻粮仓。按现有报价器保护来源库存、返程口粮与出征人员，最早一餐已来不及时才检查其余仍可赶上的实际预测缺口。额外运输走原有发运与卸货入口。
- 逐日粮仓报告、实际市场和官仓收支记录实际入账；同一人、同一来源、同样货量的后续正式发运可能被提前执行的订单替代。目标城已收到的同一批粮只计一次。原目标期限与第 175～178 旬的实际城餐分别报告。固定组再照常推进到第 184 旬，结清第 181 旬的原预测期限。
- 三个新种子都从正式配置开始，各跑 180 旬。先保留全部实际集兵样本，再用引擎当时的前线标志复核仅在前线触发的本地采购、邻城运输。普通邻运是独立的渠道对照。开放任务记录至窗口结束；按同一势力、来源、目标、发兵旬及人员组合匹配调兵和战场援军，分别计预计到达旬或战场日、实际到达、未收及无法配对的任务。比较全图变化时同时列出应付粮、实付粮、战斗、军粮和易主后不可配对的城旬。

## 复算

在本版开发提交的仓库根目录运行。parent 指向 V3.0.9.7 归档的 validation/v3097，archive 指向 V3.0.9.8 的 validation/v3098。

```sh
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -B tools/economy-balance/v3098_results.py "$archive/raw" "$parent" build/recomputed-3098
diff -rq "$archive/summary/data" build/recomputed-3098
```

从头模拟和重建独立只读凭证可用以下命令。单个案例和种子都可单独选择。

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
work=build/replay-3098
for lane in normal neighbour; do
  python3 -B tools/economy-balance/v3098_inputs.py "$parent" "$work/prefix" "$lane"
  python3 -B tools/economy-balance/v3098_run.py "$work" 227-02 937103 control --lane "$lane"
done
for mode in local ordinary adjacent; do
  python3 -B tools/economy-balance/v3098_run.py "$work" 227-02 937103 "$mode"
done
for mode in local adjacent; do
  python3 -B tools/economy-balance/v3098_run.py "$work" 227-02 937103 "$mode" --earliest 167
done
for pair in 227-02/938101 208-10/938102 200-01/938103; do
  for mode in control local ordinary adjacent; do
    python3 -B tools/economy-balance/v3098_run.py "$work" "${pair%/*}" "${pair#*/}" "$mode"
  done
  for mode in local adjacent; do
    python3 -B tools/economy-balance/v3098_run.py "$work" "${pair%/*}" "${pair#*/}" "$mode" --front-only
  done
done
python3 -B tools/economy-balance/v3098_audit.py "$work/fixed-neighbour/control" "$work/source-audit.json"
python3 -B tools/economy-balance/v3098_followup.py "$work"
mkdir -p "$work/proofs"
for run in "$work"/*/*/run.json; do
  arm=$(dirname "$run")
  group=$(basename "$(dirname "$arm")")
  python3 -B tools/economy-balance/v3098_orders.py "$work" "$arm" "$work/proofs/$group-$(basename "$arm").json"
done
python3 -B tools/economy-balance/v3098_results.py "$work" "$parent" "$work/data"
```

## 数据目录

| 文件 | 可核对的内容 |
|---|---|
| source-audit.json、accessions.csv | 劝降前后的真实身份、带兵、随机抽签次数、来源城政策和每笔实际运粮的渠道 |
| forecasts.csv、inbound.csv | 当时预测的各次供餐、市场、人员和命令书，可用库存与实际入仓的日期和净量 |
| actions.csv、warehouse.csv、intervention-warehouse.csv | 单笔扣款、货粮、口粮、命令书、人员占用及仓库逐笔变动 |
| yulin-meals.csv、deadline-meals.csv、affected-invoices.csv | 郁林逐旬欠付、订单原始期限的真实餐单、付款城及目的城对照 |
| campaigns.csv、paired-meals.csv、affected-cities.csv | 分剧本、同归属城旬和逐供粮城的实际结果 |
| military.csv、matched-missions.csv | 实际调兵及战场援军的派出、接收、到达时间及配对边界 |
| verified.json、raw/proofs | 两条历史路径的哈希验证、真实支付前可用人员和原有军令 |

本地与公开版浏览器复验覆盖正式旧档、两次转属、已付款的实验档、四笔欠粮、邻城账本与粮仓卸货。通过日文触控、繁中桌面的同一玩家入口实际载入、推进、下载、重读，再核对完整状态和随机数。旧档保留引擎导出字段顺序。[现有原作界面调查](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/84a90342393b274c14ee3f24a3bf3ff3cd1faaf2/art/original-ui-study/2026-10-24/README.md)记录了城池和米市的操作方式；本次预警时点、天气损耗、报价与 AI 对照结果由本项目引擎产生。
