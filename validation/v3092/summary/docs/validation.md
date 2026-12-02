# V3.0.9.2 输入、对照与复算

本轮从远端 `main` 的 `36cb7c714e8c8995674735e8d21bfea2737d5fb4` 起步。先冻结[输入与准入条件](protocol.json)。历史输入固定到 V3.0.9.1 归档 `e04c8ba38e1a6daa8523ded128839d63e74891d1` 的 `validation/v3091`。三个输入均由该归档的真实战役开局和相应策略还原。提前购粮组须重现上一版同一笔采购及支付。逐旬状态和 RNG 与原记录相同后，生成第 62／93 旬存档；三条试验路径在正式返程执行入口再次比对确切下令前状态。检查点是战役可安全读回的完整旬首存档。

### 报价与支付

从地图当月已开放的有向道路出发。允许一支驻外军队从它真实所在的节点离开。之后每段必须具有当时的通行权，只有同势力城市能向该军开仓。计入同天气下各路段完整的日耗，以及粮袋已有的分数结余。居民及驻军下一餐使用读取当时的人口、驻军、预备兵和日历重算。仍有效的行军预留、粮仓订单、军事及中转承诺只扣除一次。另列战略储备标记。运队早已装走的粮不再占用城仓。报价前后全领域哈希相同，实际改道才由正常行军入口结算风险。

每条报价显示截至第一补给点及以后各段的满员需求。第一段已经无法足额支付时，后续段只表示满员条件下的预算；实际伤亡、少吃的粮和抵达时的真实库存由逐日粮账另记。时间最短的可领粮城和满员耗粮最低的可领粮城分别查询。改道以原合法接收城为终点，在可通行的现有道路中检查从粮袋及各节点可支付的简单路线。采用原始粮袋余数，实际需要多少才从节点领多少，禁止在查询中把全城仓粮搬进粮袋。出现搜索上限时额外用乐观的余数做连通性反证；若仍不能排除可行路线，记录为未定。核对原路线、换路、提前实扣三种入场情况及实到日期，均允许留下不利结果。

对两支历史部队还分别核对了继承返程任务当时以及下次合法 AI 补给阶段的现有军粮调运报价、在途援粮、会合地点及期限。第一己方节点之后的路线在出发快照和实际经停时分别重报价；事后出现的粮不能倒算为起行时已经装进的粮。部队回到城池时取人员接收回执，城内随后自动分兵的数字另存。城市欠付以实际应付减实付逐笔核对。

### 独立运行

预登记的两枚新种子各 180 旬。普通控制与无观测控制的所有旬末及期末存档必须一致。单次干预组最多改变一次真正的返程决策，随后照常运行。提前领粮按原路线在合法城市真实扣款；改道只在原路报价不足、另一条路线可付时受理。另以同一个改道机会比较仅改路线与仅在原路提前领粮。运输名额、命令书、城属、天气和海路损耗按已有规则。每次干预前校验同组原始状态与 RNG。

返程任务以原单位和首次返程指令起算，反复改道不重复计一次归队。军队粮账包含真实的返程与返程中滞留用粮。仍在路上、由其他城接收、失去原军或没有城市接收回执的案例单列。按各组首报时限统计晚到，再对被干预的同一支队用对照组实际归队时间另算日期差。供粮城对照使用两组该队真正领过粮的城市并集，从下令后到两组较晚归队后首次供餐界限，比较相同范围内城市的实欠。

### 从归档复算

在本版代码目录执行。A 指向上面指定 V3.0.9.1 提交中的 `validation/v3091`；O 选择新的目录。源码使用项目自带的 Python、Rust 与 WASM 行军实现。

```sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
T=tools/economy-balance
O=build/recompute-v3092
for case in shu-221 shu-221-advance shi-346; do
  python3 -B "$T/v3092_inputs.py" "$A" "$O/checkpoints" "$case"
  for p in normal refill route; do
    python3 -B "$T/v3092_replay.py" fixed "$O/checkpoints" "$O/fixed" "$case" "$p"
  done
  python3 -B "$T/v3092_boundaries.py" "$O" "$O/boundaries" "$case"
done
for i in 0 1; do
  for p in prepare plain normal refill route route-only primary-load all-routes; do
    python3 -B "$T/v3092_replay.py" holdout "$O/holdouts" "$i" "$p"
  done
done
python3 -B "$T/v3092_replay.py" holdout "$O/holdouts" 1 route-only --order 118 373
python3 -B "$T/v3092_replay.py" holdout "$O/holdouts" 0 route-only --order 165 730
python3 -B "$T/v3092_replay.py" holdout "$O/holdouts" 0 route-only --order 168 733
python3 -B "$T/v3092_results.py" "$O" "$O/summary/data"
python3 -B "$T/v3092_verify_sources.py" "$A" "$O" "$O/summary/checks/source-meals.json"
```

归档里的 `raw` 也可直接作为 `v3092_results.py` 的输入，重新生成各张 CSV。要复用独立组的确切原始开局，可先复制归档中的两个 `opening.json.gz`，跳过 `prepare`。后续补充试验沿用相同的报价条件；其余三个独立可付机会及整局重复选路的范围已有单独记录。[补充试验范围](supplement.json)

```sh
npm ci --prefix tools/browser-tests
python3 -B "$T/v3092_browser.py" make "$O" "$O/browser"
node tools/browser-tests/transfer-city-rations.mjs "$URL" "$SHA" "$O/browser" "$O/received"
python3 -B "$T/v3092_browser.py" verify "$O/browser" "$O/received"
```

真实页面依次执行读档、推进一旬、下载、再读回。41 个旬末覆盖三个历史分支的返程切换、断粮、途经领粮与归队。每次对完整领域哈希、随机数、涉及的城池与人员进行核对。繁中桌面和日文触屏另从正式新战役界面验证默认配置。初次制备浏览器期望值时，直接把城内重新分兵后的数与入城前的接收人数相等作为断言，校验正确地失败；最终分别检查归队前在途兵数、引擎实际接收回执及随后落盘的城内状态。[可读验收归档](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/codex/return-first-leg-v3092-validation-archives/validation/v3092/summary)
