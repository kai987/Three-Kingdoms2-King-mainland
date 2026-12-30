# 复放与复算

开发从 GitHub main 的 `a241061c1260d4054af2e39b27e1344bf5f32ed0` 开始。原存档来自 V3.0.9.3 验收归档的 `918e530ea025bcd43530fd0b29984990436b6b71`。协议 `c985f17e` 先于实验运行提交，两餐报价 `05d5cf70` 在查看独立结果之前冻结。

## 三种处理

`normal` 是正式游戏。`one` 是 V3.0.9.3 的“提前一站预留并兑现原定去程配给”。`two` 保留同一支部队的原命令、目标、去程普通领粮和原有承诺，在提前装粮及下一站兑现配给时都重新核对两个供餐时点。付款直接扣城仓并加到同一实体粮袋。每个固定情况复用同一旬首文件，并在首次付款前验证实时游戏状态哈希。历史提前购粮和普通出师表是同种子的两条历史路径。

报价以当时的城仓、人口、实际留守兵、预备兵、已下达且将在餐前抵达的己方调兵命令，以及到月界的已知预备兵增量和应领薪粮逐次预测。每一次供餐之前都要有钱粮支持；第二餐前的粮不能提前用于第一餐。已支付的普通去程粮留在军队粮袋，其他部队、运输及仓储的有效承诺另留。市场报价、可能的将来开发和未入账的预计月产不当作已兑现库存。该处理保守，月产预测保存在报价记录。

普通运粮在同旬城餐之后卸货，最快能支持下一餐。只核计已发运、目标相符、有接收空间、公开路况可靠的净粮；有风险的路段、尚未出发的订单及已给其他部队的粮不计。对已付款且能在餐前交付的河埠任务，按现有接驳调度器报价，保留链号。逐笔核对实际卸货早于哪一餐，不用未来结果修改报价。军粮支付记录、已实际申请但未足额领取以及在场总预留均可区分。

## 验收资料

- `fixed-receipts.csv` 给出到建宁或会稽时、决定折返时及完成归队时的余额、人数和日期。
- `two-meal-budgets.csv` 列出两次供餐预测、可发上限、逐笔借记、被计入的运粮、该笔运粮在实际结算前到仓的数量，以及供餐实际应付与实付。一个城市一餐可能关联多个报价，按城和结算日去重后再统计。
- `cangwu-warehouse.json` 对第 91、92 旬苍梧每次库存变化从头对账。人口开发在被实际执行的旬记录，两份完整世界哈希均与主复放一致。
- `campaigns.csv` 和 `military-claims.csv` 列出出征、战斗、军队饥损和城餐等全局结果，以及实际要求兑付的军粮。固定组行军数据只跟原部队。
- `city-bill-differences.csv` 按城、结算日期和归属比较。原来足额而本次欠付记为新增，原来已有缺口而进一步扩大记为恶化。易主、开闭城或提前终局使配对失效时另列。新旧应付和实付的差异包含二次战局变化，不能全部归因为某一次装粮。
- `matched-return-timing.csv` 用原势力、原军令旬、起点、目标、初始人员与兵数匹配同一支军队，另要求实际接收城相同。仅凭两个战局中相同的队伍编号不能建立配对。
- `reserve-custody.csv`、`reserve-use.csv` 保留无折返部队的每笔领粮、实际流向与粮日。发生混用时按先消耗普通粮统一归因；窗口结束时仍在途单列。
- `original-replay-verification.json` 对照 V3.0.9.3 的原始完整状态、随机数、日粮、领粮、行军与归队流水。两组独立种子另各跑一条完全关闭观测的对照，逐旬比对世界与随机数。

## 重现

在本版源码根目录，令 `archive` 指向本版归档的 `validation/v3094`，`parent` 指向上述 V3.0.9.3 归档的 `validation/v3093`。汇总复算无需重新运行自然观战。

```sh
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -B tools/economy-balance/v3094_results.py "$archive/raw/final" "$parent" build/v3094/recomputed
python3 -B tools/economy-balance/v3094_cangwu.py "$archive/raw" build/v3094/recomputed/cangwu-warehouse.json
diff -rq "$archive/summary/data" build/v3094/recomputed
```

复放时将原归档 `raw/checkpoints` 放入 `build/v3094/checkpoints`；先为每个独立种子生成一次开局，再以同一开局复放各组。以下为单个固定组和单个独立组的命令。

```sh
python3 -B tools/economy-balance/v3094_replay.py build/v3094 fixed shi-346 two
python3 -B tools/economy-balance/v3094_replay.py build/v3094 holdouts 0 prepare
python3 -B tools/economy-balance/v3094_replay.py build/v3094 holdouts 0 two
```

浏览器复验包含普通与紧凑存档、三个现行规则窗口和两个已真实扣粮后的接续窗口。每旬通过界面载入、推进、保存、重新导入；下载的完整世界和随机数与原生复放独立核对。后两份存档的领粮已经入账，正式网页不需要执行实验代码。生产构建、引擎包哈希、匹配的模块、PR、CI、Pages 及逐份浏览器存档结果保存在发布凭证中。

本版原作对照沿用已采集的 OpenEmu《三国志2超级版》城市指令、军队菜单、出阵及占领画面。可据此核对界面流程；这些截图没有给出两餐预算、海路消耗或 AI 粮袋分配公式。这些经济结论只适用于本项目及已经实测的战局。[原作调查及适用范围](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/a241061c1260d4054af2e39b27e1344bf5f32ed0/art/original-ui-study/2026-10-24/README.md)
