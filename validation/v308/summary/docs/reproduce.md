# 实验与复算

从归档目录 validation/v308 运行以下命令，使用 Python 标准库。
```sh
shasum -a 256 -c SHA256SUMS
python3 -B summary/sources/verify.py
shasum -a 256 -c SHA256SUMS
```

natural-0、natural-3043 和 natural-308 从同一份完整的 227 年 2 月开局存档开始，实际执行 observe_turn 十二次。受控的 scheduled 组以 30412 紧急需求处理和河埠 AI 选路的先后顺序执行，暂停其余酌情 AI 动作。ordered 组先通过游戏服务指定一队运送 810 粮，再执行相同的调度。该组用来检查一队已经出发时第二次决策能够看到什么。苍梧和魏的受控初始存档从同势力现有武将预置 5 人，调整及捐出城记录于 fixture.json；两臂的人员、总兵数、库存和随机数完全配对。真实观战未改动驻将。

第一旬后导出在途存档，同时继续原战役和恢复的副本。两个进程各执行正式的时间推进、逐日移动、装卸、月结和供餐。每旬校验恢复分支全部领域状态，十二旬统计采用相同观测窗口。压缩存档未排序的 JSON 可以因字典写入顺序产生不同字节，原件均保存，解包后以规范 JSON 的 SHA-256 核对全部状态、数值类型及随机数。河埠实际交粮取 delivery，普通运队交粮取旬初到达记录；源城含回程时以 terminal 为准，货粮与押运口粮分账。实际供餐总额来自目的城的 city_meal_settled。镇内库存有多种来源，不能把全部供餐归给本次到货。

易主用例在已发运后模拟目的城的战后归属及行政驻将调整，经过正式权限、保管和归队结算。持续封路的十二旬里没有合法的目的城实收，也没有归队凭证；同一存档恢复通行后实际返程。该受控用例未模拟产生易主的攻城战。

重放时从开发分支的固定提交运行，输出目录须为新目录。
```sh
export PYTHONHASHSEED=0
export MARCH_CORE_BACKEND=rust
for ver in 0 3043 308; do
  python3 -B tools/economy-balance/v308_pairs.py "$OUT/natural-$ver" "$ver"
done
for backend in python rust; do
  export MARCH_CORE_BACKEND="$backend"
  for origin in fuling cangwu wei; do
    python3 -B tools/economy-balance/v308_corridors.py "$OUT/$backend/paired" "$origin" 0 3043 308
  done
  python3 -B tools/economy-balance/v308_boundaries.py "$OUT/$backend/capture-and-return"
done
```

可从源代码目录另外运行仓满及封路边界，指定 ARCH 为归档的 validation/v308 绝对路径。

```sh
PYTHONPATH=tools/economy-balance MARCH_CORE_BACKEND=rust PYTHONHASHSEED=0 python3 -B "$ARCH/summary/sources/blocked_paths.py" "$ARCH/raw/rust/paired/fuling/opening.json.gz" "$OUT/blocked-rust.json"
```
