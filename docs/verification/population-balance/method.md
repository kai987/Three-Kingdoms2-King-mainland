# 复算与试验记录

[原始计划](plan.json) · [追加的跨代检验](extended.json) · [剧本清单](../tax-long/scenarios.txt) · [脚本](../../../tools/population-balance) · [统计结果](report/summary.json)

以 `77c36f05` 的家族规则为起点。29 个常规剧本及 279 年 11 月补充剧本，每个开局分别使用 18402、20810 两个随机种子。比较同一开局、同一种子、相同历时的相邻阶段。两种子是检验重复性和敏感性的样本，不能据此推断所有随机战局的置信区间。未更改城池名额、婚后受孕和多胞胎概率、入仕年龄、工资表或准入阈值。

## 完整战役

- 全域观战，每局 180 旬即 5 年，沿用㉑的粮运、财政、税制和[长期试验](../tax-long/plan.json)的历时。四组均启用家族及主动婚配。㉑无军政试行参数，后三组分别传 22、23、24，逐级累加。
- 每局独立进程，正常推进电脑、战斗、外交、物资和财政，省略观战命令返回后即丢弃的界面投影。开局及每旬末保存各势力在城人数、城数、金、粮、平民人口、缺粮城数和全图家族计数。结束时导出压缩存档，读回再导出，要求内容相同并保留摘要。单局异常或自然结束时单列，不以其他种子补缺。
- 逐旬核对金、粮、平民人口的最大绝对相对偏差。分母取前一阶段的值，至少为 1，因此小额或库存见底时百分比可能很大。全图上限 5%，同存势力上限 15%，只在一侧存续的势力旬数要求为零。冬季为十二月、正月、二月，缺粮率按缺餐城旬数除以非空白城旬数。小势力指开局仅有一至两城的势力，失去全部城池按期末统计。冬季缺粮率、欠俸率、小势力灭亡率分别最多恶化 2 个百分点。每组独立判定，不用其他开局的改善抵消。
- 官俸按真正调用 `payroll.pay_city` 返回的逐人月账记录。金或粮未足额即算该人当月欠俸一次，同时缺两项也只算一次。欠俸率分母是实际应发人次，和按百城旬计数的旧指标不能直接比较。金俸负担用应发额，欠额用应发减实发。无薪君主、未入仕子女不算领俸者。
- ㉓会改变普通文吏的军职资格。战役只有五年，新生子女尚不满 15 岁，不能将政权更替及战果差异归给下一代。观战也不会代替玩家指定水军任务和改变委任权限。另用[受控场景](checks/probe.jsonl)和[回归测试](checks/technical.log)验证上述分支。

## 固定城池人口试验

- 用㉔实装代码，分别关闭和开启电脑主动提亲，其他家族规则不变。每月推进至下旬，按现有条件刷新命令书、任用文吏、判断婚配。月初推进寿命、家庭、文吏、财政及官俸。使用开局月收入，每月先将结转金粮截到开局库存再加收入，避免无限储蓄掩盖后期俸额。婚配决策仍由游戏读取当时城池状态。
- 固定归属，无战斗、失城、跨区调粮和新史实人物入场，无新的史实联姻事件或完整君主继承流程。跨过游戏年代后仍按相同口径迭代。年末检查家族和子女身份。此试验隔离婚配产生的名额和经常性支出，不能当作六十年完整战役。初期文吏补缺、后期原有人物自然离世都会影响总数。
- 在城人数为非空白城市的在册总数，包括普通文吏、已入仕配偶和子女，外出人员按原城花名册计。仅登记在家谱的家人不占城内席位。成年等待统计达到 15 岁且未入仕、未退出登记的子女及招亲配偶。代次按双亲中较深的一支加一。单城实装容量为 100，建档数据旧标尺 99 由游戏载入时转换。
- 分别检查全程、后半程与末 12 个月。每对的新增金俸占开局金收入比不得超过 10 个百分点，欠俸率最多上升 2 个百分点。主动组单城不得达到 90%，成年等待为零。60 年试验从头重跑，对照每个样本前 360 个月全部行，完全一致才计入。两组的前 30 年不重复加总。

## 诊断和复测

1. [早期记录](report/diagnostics.csv)中 pilot 的 9 局于第 72 旬中止。原安排在城务后审议，命令书已用完，未办成婚事。改到救灾外交后、各城决策前。first-observe 的 9 个前缀因后续工资预算调整在 108 或 144 旬中止。first-panel 共 27 局，13 对完整，另有 1 个未配对样本。保留当时原始状态和所有中断记录。
2. [首轮俸额对照](report/diagnostic-pairs.json)有 12 对超限。194 年六月两种子末年金俸负担分别增加 16.65、17.47 个百分点。计入已入仕家属、孕期和未来子女的预留后，降至 2.21、2.99 个百分点。修改只发生在电脑提出婚事之前。旧版可用 `gzip -dc diagnostics/wages.patch.gz | git apply -R` 在独立副本中还原。
3. [任职探针](../../../tools/population-balance/appointments.py)在 184 年前 24 旬记录到 6 次可填补的军备官空缺，分属 realm_kangju、shu 及 realm_fumi。修正后相同检查为零，空日志表示无命中。修改前已运行的 184、188 年㉓㉔共 8 局保留在 raw/office，已重新运行。旧任职逻辑见 diagnostics/office.patch。更新的水军及任职探针按登记孕期和满十五岁入仕设置，保留旧探针未能触发的两项记录。
4. 以原版战局重放 200 年正月和 207 年九月两个异常案例的㉒㉓两侧，在发薪入口按城、身份和少发金粮追溯，核对完整原始记录摘要。[身份归因](report/attribution.json)中 firstPeak 顺序为旬、势力、城、人数、城数、史实武将、招亲配偶、金、粮。姓名、ID 等详细信息不进入汇总。
5. 首版调防每次最多六人，200 年样本出现巴西满员并额外损失小势力，已弃用。第二次试验改为每旬最多十人。最终版还把在途队伍的俸额计入接收城，保留无合适邻城时不调动的约束。raw/fixed、raw/second 为两次试验原始记录。对应的两个零上下文补丁从终版出发，在副本中用 `git apply --unidiff-zero` 验证，首版入口另限月初。
6. [逐局复跑清单](report/replay.csv)保留调防前后口径。新检查在㉓㉔电脑建立回合队列前执行，最早在 60 人才有副作用。观战从上一采样点到此处仅有史实收尾，其中可能增加单城人数的是许攸转城一人。故所有全程曾达 59 人的㉓㉔从头重跑，原样本留在 raw/crowding。其余样本不进入调防决策，沿用原始记录。[变更效果](report/changes.csv)逐项比较，raw/observe 是最终对照集。[调防前的相邻阶段差异](report/before-transfer-pairs.csv)另列，避免将原有波动误归给调防。
7. 首次在隔离副本中运行单元测试时没有链接本机的行军库，强制要求 Rust 的 11 项报错，见 [首次记录](checks/variant.log)。链接同一构建后重跑 218 项全部通过。raw/reference 保存当时由 Python 参考实现推进的 6 局。重新用原生库跑完这 6 局，逐旬统计完全一致，压缩存档摘要有差异。这里只认定测量项一致，不承诺不同计算后端的存档逐字节相同。[两端核对表](report/backends.json)
8. 另对㉓欠俸率增加超过 2 个百分点的各个样本核对了实付账及收款人的身份，见 raw/final-traces。207 年九月的原始重放已与终版逐旬一致，复用原账。抽取潼关、212 年六月和 221 年七月，将欠俸干预线从 60% 下调至 30% 做[单独试验](low-trigger.json)，其余条件不变。潼关及 212 年样本的单城峰值反而分别增加 3 和 1 人，按预设条件不并入终版。[逐项比较](report/low-trigger.csv)

## 不运行游戏直接复核

在本次提交的仓库根目录执行。汇总只需要 Python 标准库，不导入战役引擎。用原始行重算而非读取既有 CSV。每个压缩文件包括剧本、种子、阶段、运行状态、时间序列以及在册容量。战役文件的 fields 给出 realms 数组的列序。固定试验用 total 存储同序的全图合计。bill 为该步实际发生的发薪账，非发薪旬为空。经济超限在 fail 栏保留，统计脚本成功退出只表示样本和记录可核对。

```sh
set -eu
d=docs/verification/population-balance
t=tools/population-balance
shasum -a 256 -c "$d/SHA256SUMS" > /dev/null
mkdir -p build/recompute/report
for script in report pilots changes
do
  python3 "$t/$script.py" "$d/raw" build/recompute/report
done
diff -r "$d/report" build/recompute/report
python3 "$t/viewer.py" "$d/raw" build/recompute/index.html
cmp "$d/index.html" build/recompute/index.html
```

## 从剧本重跑

实测 Python 3.13.16。使用仓库测试依赖并按 Web 检查脚本构建行军库，浏览器检查另需 tools/browser-tests 的 Playwright 与 Chromium。输出用全新的空目录，避免复用其他版本的结果。运行器只跳过同目录已完成且长度相同的样本。末尾的并发数可按机器资源调低。每组默认运行所有开局和两个种子，运行耗时较长。

```sh
set -eu
export PYTHONPATH=source:tests PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
t=tools/population-balance
python3 game/build_march_core.py --check
sh "$t/test.sh"
python3 tools/navy-offices/probe.py > build/recheck-probe.jsonl
cmp build/recheck-probe.jsonl docs/verification/population-balance/checks/probe.jsonl
sh "$t/check-web.sh"
export MARCH_CORE_BACKEND=rust
r=$(mktemp -d build/recheck.XXXXXXXX)
for group in observe panel extended
do
  python3 "$t/run.py" "$r/$group" "$group" 8
done
python3 "$t/report.py" "$r" "$r/report"
python3 "$t/viewer.py" "$r" "$r/index.html"
node "$t/check-viewer.cjs" "$r/index.html"
```

单局可执行 `python3 tools/population-balance/run.py build/one one 200-01 18402 23`。用 one 加 active 或 passive 复测三十年，用 one-extended 复测六十年。重放发薪账用 `python3 tools/population-balance/trace.py "$r" 212-06 18402 23 --final`。代码变体只在独立副本中试验，不覆写已归档记录。调防前版本跳过 strategic_ai.run 中的 ai_garrison.relieve 调用。

此处只验收新增及相邻规则。没有重新运行所有发布检查，未启用预设试行，未改写已有存档，也未部署。
