# 复算与复放

开发分支为 `codex/personnel-competition-v3075`。请使用 manifest.json 的固定源码和验收工具提交。归档目录下的 `raw/natural` 为正式基线自然观战，`raw/paired` 为相同存档的两臂复放，`raw/controlled` 为有意提供第二项急需报价的服务实验。每份存档均由本轮离线程序生成。

## 只读校验与表格复算

从归档的 `validation/v3075/` 执行以下命令。复算输出覆盖本地副本中的四份汇总 CSV，不改变原账。

```sh
shasum -a 256 -c SHA256SUMS
python3 -B summary/sources/recompute.py
shasum -a 256 -c SHA256SUMS
```

## 重新观战

先签出开发源码和归档，按仓库文档构建本机 Rust 核心。以下命令从开发源码根目录运行，ARCH 是验收归档的绝对路径，OUT 是新的本机输出目录。

```sh
export PYTHONHASHSEED=0
export MARCH_CORE_BACKEND=rust
export PYTHONPATH=tools/economy-balance
mkdir -p "$OUT"
python3 -B tools/economy-balance/v3075_screen.py 184-02 2026 "$OUT/184-02"
python3 -B tools/economy-balance/v3075_screen.py 208-10 3 "$OUT/208-10"
python3 -B tools/economy-balance/v3075_screen.py 227-02 2026 "$OUT/227-02"
for backend in rust python; do
  export MARCH_CORE_BACKEND="$backend"
  python3 -B tools/economy-balance/v3075_replay.py "$OUT/227-02" "$OUT/$backend-control"
  python3 -B tools/economy-balance/v3075_replay.py "$OUT/227-02" "$OUT/$backend-candidate" --candidate
  python3 -B tools/economy-balance/v3075_controlled.py "$OUT/controlled-$backend"
done
export MARCH_CORE_BACKEND=rust
for scenario in 184-02 208-10 227-02; do
  python3 -B "$ARCH/summary/sources/whole_window.py" "$OUT/$scenario" "$OUT/on-$scenario.json"
done
python3 -B "$ARCH/summary/sources/slot_trace.py" "$OUT/227-02" "$OUT/live-slot-trace.json"
```

完整重现事前筛查可将第一段三局观战固定在 `6ed68d40`，其游戏源码与基线 main 一致，再在 manifest 记录的最终修订运行后续步骤。复放的输入为旬初已提交的命令边界，加载后只给实验臂设置一个规则字段。双方均重走旬内的全部自然决策。屏幕提示、私人下载文件及开发者本机存档均未作为输入。

## 统计口径

- 旬编号从 1 起，决策时刻为 `(turn−1)×10`。城市在收粮时点之前先扣当餐。原需求过期的样本保留其原期限，另列动态期限和真实收据。
- `selected` 限已被调度器选中提交的城市区域采购。`conflicts` 还须有真实运队、能出城的调兵人选、路线以及发运后的留守余量为零。`urgent` 另要求前线受到威胁或算上在途仍至多两人。自然第二项调兵订单的创建和驻军实际到账独立判断。
- 逐旬对照剔除实验标签后，对整个游戏领域状态取 SHA-256，并另核随机数状态和抽取次数。采购到货取收据，供餐只取实际扣粮事件，调兵到达只取正式城市接收事件。九江或陈留的到达统计仅包含占用同一名额的备选武将。
- 受控用例只隔离两餐，未运行期间的其他 AI 决策。对照组和候选组的充足供餐均有正式扣账。一项观察窗口的到货不能累加到同一窗口的供餐上。
- 未执行多年经济矩阵、换基线比较、战斗胜率或长周期军事收益测量。自然筛查的未命中只描述登记窗口。

## 边界复验

`summary/sources/boundaries.py` 读取受控存档，逐次恢复后检查原期限已过、本地报价过晚或不足、工资保留金、库存已被预留、其他急件争用人员或粮食、仅余一本命令书、源城受威胁或粮食在保护线、另有离城余量、前线人员充足等情况。每次比较前后保存内容相同。另有一项人为改动报价，使真实市场在成交时拒绝。该次本地采购未扣粮、金或书令，原区域采购仍实际发运，消耗两本书令，没有创建调兵。

```sh
for backend in rust python; do
  MARCH_CORE_BACKEND="$backend" python3 -B "$ARCH/summary/sources/boundaries.py" "$ARCH/raw/controlled/controlled-$backend/input.save.json.gz" "$OUT/boundaries-$backend.json"
done
```
