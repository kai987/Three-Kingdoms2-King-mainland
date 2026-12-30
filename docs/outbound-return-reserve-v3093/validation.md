# 复放、记账与验收

## 运行设计

代码基线为 `dc30539f25ae46382f3c492937199ac68caee469`，方案登记提交为 `a8161890708adba6356d8f215838c44323d535f5`。原档从 V3.0.9.1 归档重建，出处与 SHA-256 记录见 `protocol.json` 和归档清单。历史提前购粮组复现该轮唯一一次真实付款和后续世界状态。每次首次改变领粮时，都与同一单位、同一实际节点和同一天的照常组比较完整状态哈希。三个正常组还原了 471 次逐日口粮结算和三笔真实归队记录。

正式基线沿用 AI 212、同旬双发、30412 调度及现有行军版本。固定实验只干预原部队。独立实验从相同新战役存档开始，对全图符合条件的 AI 部队应用相同办法，观察 180 旬。每个独立种子另有无观测组，通过逐旬状态和随机数相等验证只读观察器。

| 数据表 | 单位及解释 |
|---|---|
| fixed-receipts | 每个原档每个方案一行。分开记录首次到达折返点时的余粮、正式折返时的余粮、实际归队时点与实收兵力。 |
| outward-quotes | 每次固定报价以及自然局真实付款的部队、时间、所属、原命令、合法后撤点、当前与公开季节报价、仓储、承诺、装粮上限和实付。未付款的自然报价保存在原始流水。 |
| donor-next-meals / city-meals | 每次出粮后的三次真实供餐与同城同日对照，以及观察期各城实际应付、实付与欠付。多次出粮可能指向同一笔供餐，累计用 city-meals。 |
| donor-commitments / military-claims | 发粮当时有效的逐笔预留与原始生命周期，以及确实申请领取的已预留粮。未到站或已取消的预留不算拒付。固定组仅跟踪原部队的日餐；自然组覆盖所有行军部队。 |
| campaigns / exercised-claim-deficits | 真实供餐、军粮、行军饥损、归队、出征、结算战斗及逐笔兑付不足。固定组行军字段属于受试部队，战斗与城市字段覆盖整局。 |
| reserve-custody / reserve-use | 每次初始筹粮及流向。原定去程配给的后续付款单列。按日计量“粮数 × 持有天数”；窗口末仍在途的粮保留未结项。 |
| original-verification.json | 三个正常组与原归档的全字段逐日口粮及归队凭证核对。 |

报价在真实普通补给付完、当日启程和耗粮随机结算之前读取。返回目标为已知的后方己城；比较允许通行的路段及只依赖己方中间城的退路。已知的季节变化可用于报价，未来真实天气、外交和归属只进入事后验收。早一站装粮时，用最近一期城市必需粮、真实承诺和粮袋剩余容量约束实付。额外粮与普通粮同袋；到下一站扣抵、补发，以及抵达或失效时的归属，均在原游戏账上结清。一个单位最多首次实领一次。保护去程配给只在相应下一节点实际付得起时恢复正常装粮。

自然组中获得实验款的主体可按原始订单核实。没有折返的部队、任务取消、返程中失去归队城、存档窗口结束时仍在途的单位各有独立字段。已合法入仓代表当次交付完成，后续库存混用保留归因边界。战斗的粮袋和随军返程分配另设合账回归用例；这两个种子的受款部队以实际记录为准。单个未参战样本不能证明其他规模或运输方式同样受益。

## 从原始数据复算

在本版源码根目录，令 `archive` 指向本版归档的 `validation/v3093`，`parent` 指向上版原始资料的 `validation/v3091`。归档已包含生成的观战存档和纯净事件流。以下命令可重算汇总表，无须重新观战。

```sh
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 python3 -B tools/economy-balance/v3093_results.py "$archive/raw/final" build/v3093/recomputed --archive "$parent"
diff -rq build/v3093/recomputed "$archive/summary/data"
python3 -B tools/economy-balance/test_v3093_reserve.py
```

重新观战时先重建原档，再按协议列出的四种模式分别运行。自然组的 `prepare` 各执行一次，再用同一份开局依次复放四种方案及 `plain`。所有观察入口复用游戏的真实观战指令。

```sh
export MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0
python3 -B tools/economy-balance/v3093_inputs.py "$parent" build/v3093/checkpoints shu-221
python3 -B tools/economy-balance/v3093_replay.py fixed build/v3093/checkpoints build/v3093/final/fixed shu-221 normal
python3 -B tools/economy-balance/v3093_replay.py holdout build/v3093/final/holdouts 0 prepare
python3 -B tools/economy-balance/v3093_replay.py holdout build/v3093/final/holdouts 0 normal
```

## 存读与发布凭证

浏览器样本含三个普通规则原档窗口，以及朱提、南海两笔实验付款已写入存档后的接续窗口。后两例从真实仓库和行军粮袋的既有余额继续，生产版本不会自动发起实验付款。覆盖常规及紧凑两种格式、繁中桌面和日文触控；每推进一旬都通过界面导出再读入，然后对完整状态和随机数做本地独立核对。五个窗口分别覆盖 14、11、14、23、22 旬，共 84 份逐旬存档。归档的 `summary/checks/release.json` 记录实际发布提交、CI、Pages 和公开版逐旬验证结果。

首次本地网页复验使用了对 JSON 键排序的验收导出器。第 221 队首旬出现内政报告顺序变化，第 346 队已付款窗口推进到第 103 旬时随机数也发生偏差。使用这份重排过的文件在本地可复现。验收输入现保留游戏实际导出的键顺序，复放前也从写入磁盘的同一文件重新导入。任意第三方重排普通 JSON 后的等价性仍在本版验证范围以外。
