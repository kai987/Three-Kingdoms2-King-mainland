# 复放方法和验证范围

开发从最新远端 main 的 519129e6f42b983303306184f4e5a4c619a23173 开始。原始输入是 V3.0.9.8 归档 a79dd3e775e5b6dc43e33b1cd8b0ca1efd04d921 的 control 与 local-front 两组。开局、逐旬哈希、随机数、干预订单和城餐与上版来源分别核对。随机数记录在引擎实际抽签后抓取，并逐旬校验观察前后世界一致。转属判定记录原势力、接受势力、真实兵数、当期库存及双向九旬粮情。复算材料均为游戏生成的观战存档。

第 39 旬在人员命令完成后保存只读完整状态，使用当旬开始的原档确定性重放到同一指令位置。这个中间状态属于指令内审计凭证。玩家可载入的是两个相邻的正常存档边界，第 39 旬下令前和第 40 旬开始。归档各自保留，浏览器经原生存读通道核验。固定对照跟至第 60 旬；独立种子每局 180 旬。所有单笔付款均在控制组找到相同的决策时点、世界哈希、报价、可用书和合资格人员。

计算居民和驻军每餐未付时只计实际应付减实付，俸粮在餐后支付。报价扣除已承诺资源，按真实入仓顺序计算九旬预计缺口。普通邻运和相邻战略粮仓均使用引擎的合法往返报价。选中现有合资格人员，保留军务人员和命令书。真实扣金、出仓、运输耗粮、收货、归队和占用人日分别入账。货粮混入官仓后逐笔给出可能用途的上下界，不能将不同支出的可能上界相加。

失兵审查跟踪每城当前最近一次成功带兵转属后的九旬，按原势力和原城市核对。只比较尚未执行且对应具体餐期的城市需求；不因新驻军数较少就撤销已付、已在途、前线防御、军需或仍欠俸粮的订单。对涉及的实际买粮与发运另外从正常开局完整复放，核对支付时调用入口和真实用途。未出现可延期的旧单时，以全部世界状态相同及零次拦单验收观察行为；单元测试中的拦单属于构造边界。其他开局、较远期限和手动玩家命令不在此次经济结论内。

| 文件 | 内容 |
|---|---|
| first-decision.json、political-decisions.csv | 最初状态、命令书、人员、库存、实际抽签调用与转属成败 |
| raw/anchor.json、raw/post-accession-state.json.gz | 第 39 旬已转属的真实边界及第 40 旬可载入存档的验证 |
| strength-changes.csv、forecasts.csv | 转属前后两城驻军、预测消失的餐期、当时报价及不可用来源 |
| wudu-meals.csv、warehouse.csv、lot-attribution.json | 城餐、供需双方仓库收支及新增购粮可证用途 |
| payments.csv、city-effects.csv | 实扣金粮和命令书、实收、押运实耗、人日与付款城差额 |
| loss-review.csv、loss-payments.csv | 选择阶段审查与成功支付的独立证据，按需求及餐期区分 |
| campaigns.csv、paired-meals.csv、military-pairs.csv、military-receipts.csv | 全图与同城同主配对，军粮、调兵和战场援军，含匹配与未匹配任务 |
| checks/manifest.json、checks/release.json | 版本源文件、SHA-256、CI、公开引擎版本及公开版旧档验证 |

在本版源码根目录执行。parent 指向上一版归档的 validation/v3098，archive 指向本版归档的 validation/v3099。

```sh
(cd "$archive" && shasum -a 256 -c SHA256SUMS)
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust
python3 -B tools/economy-balance/v3099_results.py "$archive/raw" "$parent" build/v3099-recomputed
diff -rq "$archive/summary/data" build/v3099-recomputed
```

从原始开局重跑的步骤如下，实验组分别进入独立进程。

```sh
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
work=build/v3099-replay
for arm in control local-front; do
  python3 -B tools/economy-balance/v3099_history.py "$parent" "$work" "$arm"
  python3 -B tools/economy-balance/v3099_divergence.py "$work" "$arm"
done
for m in control local adjacent; do
  python3 -B tools/economy-balance/v3099_run.py "$work" 227-02 938101 "$m"
  python3 -B tools/economy-balance/v3099_run.py "$work" 227-02 938101 "$m" --start 40
done
for m in control loss; do
  python3 -B tools/economy-balance/v3099_run.py "$work" 227-02 938101 "$m" --lane control
done
python3 -B tools/economy-balance/v3099_anchor.py "$work"
for pair in 227-02/939101 208-10/939102 200-01/939103; do
  for m in control local adjacent loss; do
    python3 -B tools/economy-balance/v3099_run.py "$work" "${pair%/*}" "${pair#*/}" "$m"
  done
  python3 -B tools/economy-balance/v3099_loss.py "$work" "${pair%/*}-${pair#*/}"
done
for group in fixed-control fixed-local-front; do
  python3 -B tools/economy-balance/v3099_loss.py "$work" "$group"
done
python3 -B tools/economy-balance/v3099_results.py "$work" "$parent" "$work/data"
```

公开版核验通过界面载入、逐旬推进、实际下载和重新读取普通与紧凑存档，对比完整领域状态、随机数、武都粮金和相关人员归属。现有原作素材只支持城市命令的界面对照，本版的随机序列、经济参数、九旬预测和观察结果均来自本项目。[原作界面资料](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/519129e6f42b983303306184f4e5a4c619a23173/art/original-ui-study/2026-10-24/README.md)
