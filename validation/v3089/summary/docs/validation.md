# 复放和复算

`protocol.json` 在实施前登记了输入、区间对照、种子和准入条件。原始案例来自 V3.0.8.8 归档 `a16ab43fbd1c73d9871443ef8d717587ec050436`。读取第 125 旬末存档和逐旬基准时先校验 SHA-256。期限和交付日采用游戏回合，存档文件名使用已完成旬数。

**固定组**中，original 为原规则，low 与 high 仅在第 260 队正常在途时替换其对规划提供的数量，candidate 采用正式实现的默认关闭规则。三个对照均从同一份游戏存档推进，实际买卖、发运及天气照常结算。试验副本开启候选时显式配置版本，不会改变玩家原存档。逐旬表中的空值表示已无这笔在途信用，实收另列。

**独立组**中，control 使用冻结基准的等树检出，release 为本版默认设置，candidate 为启用 3089 的本版设置。仅一项经济规则不同。使用 AI 212、30412 调度、同旬双发及关闭的 3075。命令书另由真实扣账、市场交易和运输收据复核；每局交付版和候选再复放一次，逐旬核对完整领域哈希、随机数与期末存档。确认重复须对应同一势力、城市及重叠的实际供餐期限，两笔粮及时到仓，并有完整结算证明后一次实收可移除。仅同城发生第二笔采购或运输，计为观察线索。押运成本来自实际口粮扣账及人日；原始表同时保留应付、实付、饥损、战斗次数和订单明细。

**重算。** 在本版代码根目录执行以下命令，A8 指向原归档 validation/v3088，R 指向本版发布的 validation/v3089/raw。B 为冻结的原源码工作树及其 Rust 构建。

```sh
export MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0
RUSTUP_TOOLCHAIN=1.93.0 python3 -B game/build_march_core.py --check
T=tools/economy-balance
O=build/recompute-v3089
mkdir -p "$O"
for arm in original low high candidate; do
  python3 -B "$T/v3089_fixed.py" "$A8" "$O/fixed/$arm.json" "$arm"
done
for i in 0 1; do
  TK2_OBSERVER_RUNTIME_ROOT="$B" python3 -B "$T/v3089_natural.py" "$O/paired/control" "$i"
  python3 -B "$T/v3089_natural.py" "$O/paired/release" "$i"
  python3 -B "$T/v3089_natural.py" "$O/paired/candidate" "$i" --candidate
done
for arm in release candidate; do
  for c in 227-02-890901 208-10-890902; do
    python3 -B "$T/v3089_books.py" "$O/paired/$arm/$c" "$O/books/$arm/$c"
  done
done
python3 -B "$T/v3089_results.py" "$O" "$O/recomputed"
python3 -B "$T/v3089_results.py" "$R" "$O/from-archive"
```

**浏览器。** 以第 260 队原观察者存档和显式开启候选的对照副本，分别检查在途区间及实到数。在独立魏方新战役（263-05，种子 289）通过正式命令允许辽东走海路，向东莱连续两次询价，校验仓储、命令书、随机数和完整存档哈希。另在已发布的关键原档中实际推进并下载存档。当前航程区间从公开路线计算；第二个海段、已结算风暴、纯陆路及旧档缺少候选字段的边界均有专项验证。
