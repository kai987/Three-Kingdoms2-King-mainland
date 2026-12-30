# 协饷与守备的复算方法

[返回结果](README.md) · [主试验](plan.json) · [跨代附加试验](family.json) · [脚本](../../../tools/payroll-defense) · [校验清单](SHA256SUMS)

## 对照和计量

原开发版本为 `23540c4808500eeab89953656213914a0e7d6527`。沿用[上次计划](../population-balance/plan.json)中全域观战、家族、产业、粮运、税制等开局设置，保持三项新政策以外的开局输入一致。复用旧㉒、㉓、㉔的[原始观战记录](../population-balance/raw/observe/)，对每个开局和种子从零跑三个新阶段。每局以实际旬结算推进至 180 旬，保留每一旬和末次紧凑存档的校验值。没有在观战中代玩家辞退文吏，没有覆盖旧存档。

- **准入**按旧㉒和新㉓比较。全图每旬的金、粮、人口与对照各相差不超过 5%，双方共有的各势力不超过 15%。分母使用对照绝对量，最低为 1。任一旬两边存续势力不一致即失败。冬季缺粮、欠俸和开局小势力灭亡率分别允许恶化最多 2 个百分点，按未舍入数据判断。即使多存活一个小势力也触发单边存续。新规则下相邻阶段另行比较，不能抵销旧对照的失败。
- **政策变化**看旧㉓和新㉓。对预先选定的六个开局种子组合，依次增加应急调俸、败退分流及小势力防守。最终一组复用完整新㉓。每组均从开局重新推进。由于战争路径会分化，递进差值包含后续战局的间接影响。
- **阶段变化**看新㉒到新㉓、新㉓到新㉔。三组共享电脑防务选人及调防规则，㉓才准许成年子女担任相应军职。五年内出生者尚未达到任职年龄。阶段一致性只说明在这些观测条件下的表现。
- **欠俸**由实际发薪回执统计。金或粮任一项未足额即计一次，同人同月只计一次。代金俸和折粮均计入已付。缺粮分母为 12、1、2 月非中立城旬。小势力以开局拥有 1～2 城为准，期末无城计作灭亡。按总分子除以总分母加权。单城人数取全期在册峰值。分流次数统计每场战败中实际退入多城的次数，包含第一座城满员后顺延的情形。
- **长期负担**另跑 720 个月，㉔叠加协饷，保留开局领土、收入和初始仓储结转上限。启用与关闭电脑主动婚配各一组。按月实际判定出生、入仕、死亡、补员和发薪。沿用原固定试验，不发生战争、改属或跨城运粮。第 360 月是同一次推演的截面，不能和 720 月相加。每对分别检查全程、后半程和末年的金俸占收入增幅不超过 10 个百分点、欠俸率增幅不超过 2 个百分点，主动组单城不足 90 人、成年待任为零。
- 原始记录按级别、种子、阶段、开局索引。级别 1、2 是分项试验，3 是完整试验。每 36 旬写入中间状态。报告保留不完整或提前终止的记录和无法配对的原因。脚本在调用原判定前只移除新增的政策计数。失败判定使用未舍入值，CSV 最多保留 6 位小数。

## 从归档重新生成报告

在仓库根目录运行。统计使用 Python 标准库，无需运行游戏。校验交互页需要已安装仓库浏览器测试依赖及 Chromium。

```sh
d=docs/verification/payroll-defense
t=tools/payroll-defense
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
shasum -a 256 -c "$d/SHA256SUMS" > /dev/null
mkdir -p build
r=$(mktemp -d build/payroll-recheck.XXXXXXXX)
python3 "$t/audit.py" "$d/raw" "$r/report"
python3 "$t/long.py" "$d/raw/panel" report "$r/report"
diff -r "$d/report" "$r/report"
python3 "$t/viewer.py" "$r/report" "$r/index.html"
cmp "$d/index.html" "$r/index.html"
node "$t/check-viewer.cjs" "$r/index.html"
```

## 从开局重新执行

使用项目的 Python 环境和原生行军核心。以下命令接续上面的变量。建议使用独立空目录。脚本会跳过目标目录中已完成的记录。

```sh
export PYTHONPATH=source:tests
python3 game/build_march_core.py --check
sh "$t/test.sh"
sh "$t/check-web.sh"
export MARCH_CORE_BACKEND=rust
python3 "$t/run.py" "$r/raw" pilot 2
python3 "$t/run.py" "$r/raw" full 7
python3 "$t/long.py" "$r/raw/panel" all 2
python3 "$t/trace_pay.py" "$r/raw" "$r/raw/detail" --all
python3 "$t/audit.py" "$r/raw" "$r/replay"
python3 "$t/long.py" "$r/raw/panel" report "$r/replay"
diff -r "$d/report" "$r/replay"
```

单局示例为 `python3 tools/payroll-defense/run.py "$r/raw/3" one 210-11 20810 23 3`。临时复盘选样见[追加诊断规则](extra-probes.json)。复盘脚本额外记录每月欠付城及人员类别，逐旬核对相同开局的原始数据和末次存档校验值。

全战役与分项对照在独立的规则快照上启动。其后加入离职命令、界面和只在离职后生效的分支，并调整关闭试行时的短路求值次序。固定归属试验和逐城复盘用交付代码执行。需要精确还原早期快照时，在独立副本中执行 `gzip -dc docs/verification/payroll-defense/observer.patch.gz | git apply -`，只运行上面的 pilot 和 full 两行。校验值清单针对未还原的交付版本。
