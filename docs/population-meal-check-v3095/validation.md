# 人口开发与下一次城市供餐的验收方法

## 存档与对照

GitHub main 基线为 `33c37ad73a88bdc8fa2ec45fe35c0fce9a23b93c`。运行前在 `ca6bc2ab` 登记剧本、种子、方案与启用条件，`cb218c3e` 固定实验方法。苍梧两份第 92 旬原档来自 V3.0.9.4：一份已经在第 91 旬按两餐方案给第 346 队付款，另一份走正式游戏规则。输入和历史全状态流水均核对原归档的 SHA-256。固定组只允许对苍梧第 92 旬的实际人口决策作干预。同旬默认组与两个干预组在下令前的完整世界哈希与随机数相同。后续恢复按真实城仓、人员与命令书结算。

正式规则筛查覆盖赤壁、出师表各两个历史种子，另有黄巾、官渡新种子。每局 180 旬。四局历史游戏逐旬校对原归档的世界哈希和随机数；其余新开局与不加载任何观察器的对照逐旬核对。两局预登记的独立种子分别从同一开局跑无观察、照常、延后以及先买后开发四条路径。发现组、独立组及苍梧历史实验组分别统计。

## 预估与付款

保留原 AI 的城市排序、官员资格、太守加成、人口上限和治理指令。带金的人口开发直接使用游戏已有的最小／最大增量报价；基础整顿按实际人口上限计算本次最多可加的 100 人。每次报价在同一游戏事务中只读，并检查报价前后的随机数状态。区间之外的事后人口和实际随机结果不参与下令。

预算采用同一结算日、整数进位、町级平民费率、驻军和预备兵。已有军粮承诺与月界应付薪粮先扣，只有餐前可确认的实体补给能增加可用余额。未入仓的预计月产单列。仅当当前人口这一餐可足付、按开发上界则可能欠付时，才干预这笔订单。若原账已经缺粮，则开发与缺粮的直接因果另做事后核验。

先买后开发通过正式的城内市场、当旬买价和最小合法整批买粮；校验市场现货、仓容、现役办事人员、受保护的金、开发费用上界及两笔命令书。买粮后重新执行正式开发并核对真实库存、金和命令书扣款。未满足交易条件时记录阻因，按延期路径处理。延期释放本次名额供原 AI 重新选择其他合法内政，从下一旬起在可用开发机会中尝试重报。已优先处置其他事务、缺粮冻结、人员不足或已经用完命令书均会延长实际等待。

实验入口只存在于离线验收工具。它读取已提交的 AI 选择函数，在两处下单前插入观察和分支，任何匹配位置不唯一都会终止。原领域代码、执行结算和随机数实现由游戏提供。整局状态对照验证未干预时与正式选择一致。延期重报数据仅用于离线比较；人工规范化或重排外部普通 JSON 的兼容性不属于这项测试。

## 实际同类的判定

每个城、所属、旬分别记录付费开发与基础整顿，以及同一餐的实际入仓、应付、实付、人口和驻军。只有出现真实欠付，且在实际库存及驻军不变时，按开发前人口可以足付，这一餐才进入同类筛查。检查中途易主、人口连续性、单笔及同旬多笔联合影响。已经缺粮、开发后仍有充足库存、单纯报价预警与实际跨界分别统计。自然发现若存在，回到原旬首档，通过同一批先行 AI 动作重建决策前状态，再比较照常、定向延期，以及在可见信息支持时的实际买粮。保留无法复现的样本。

## 从原始资料复算

在本版代码根目录，令 `archive` 指向本版验收归档的 `validation/v3095`，`v3093` 和 `v3094` 指向对应旧归档。数据字典与关键输出包括：

- `screen.csv`：正式游戏人口开发提案、确实执行次数、结算餐次、实际欠粮、事前风险和事后可能同类数。
- `cangwu-decision.json`、`cangwu-meals.csv`、`cangwu-balances.csv`：决策前哈希与可见增量、报价、按旬真实供餐、官仓、市仓、资金和人口。
- `cangwu-retry.json`：延期后每轮内政阶段的实际机会、短粮状态、剩余命令书、实际开发与花费。
- `attribution.json`：正式观战筛出的同类及逐例复放结果。空列表表示该样本范围没有达到筛查条件的案例。
- `campaigns.csv`、`paired-deltas.csv`、`city-comparison.csv`：与各自同档照常组的城市欠付、人口增量、开发延迟、真实市场金粮、命令书、已兑付军需、饥损、出征和战斗。全图后续差额包含其他 AI 决策变化；直接采购成本另有字段。
- `quoted-risk-orders.csv`、`world-equivalence.json`：真实报价、后续实际执行或拒绝情况，以及对照组逐旬一致性验证。

```sh
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
export MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0
python3 -B tools/economy-balance/v3095_results.py "$archive/raw" build/v3095/recomputed
python3 -B tools/economy-balance/v3095_retry.py "$archive/raw" build/v3095/recomputed/cangwu-retry.json
mkdir -p build/v3095/recheck
cp -R "$archive/raw/screen" "$archive/raw/holdout" build/v3095/recheck/
python3 -B tools/economy-balance/v3095_attribution.py build/v3095/recheck build/v3095/recomputed/attribution.json
diff -rq "$archive/summary/data" build/v3095/recomputed
```

从原版归档重建输入或重新观战时，可使用以下命令。新增开局分别执行一次 prepare，再用同一文件运行各处理组。

```sh
python3 -B tools/economy-balance/v3095_inputs.py build/v3095 "$v3093" "$v3094"
python3 -B tools/economy-balance/v3095_run.py build/v3095 fixed 0 normal
python3 -B tools/economy-balance/v3095_run.py build/v3095 holdout 0 prepare
python3 -B tools/economy-balance/v3095_run.py build/v3095 holdout 0 normal
```

现有 OpenEmu《三国志2超级版》资料中，城市指令、内政菜单和米市操作画面支持对照游戏流程。截图没有给出原作 AI 在人口开发前计算下一餐、推迟开发或自动先买粮的规则。本版试验仅描述本项目的实际行为。[原版界面调查](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/33c37ad73a88bdc8fa2ec45fe35c0fce9a23b93c/art/original-ui-study/2026-10-24/README.md)
