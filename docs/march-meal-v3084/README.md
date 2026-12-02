# V3.0.8.4 行军缺粮的同档复放

基线是 3083 已上线的 5d78730f。沿用五原等城的实际规则、AI 212、双发和 30412；3075 关闭，河埠为 3043。来粮和饥损使用每日实际扣账。核对三组种子 83033073 的 108 旬战局，研究对象为出师表的吴、夷陵的魏和官渡的袁绍。官渡是全图饥损下降的反向样本。

先对照 3083 关闭与开启，逐旬检查领域哈希、随机数，逐日比对原归档每支军队的应付、实付、缺口及损失，另核对完整期末存档。匹配部队用所属势力、出发旬、原出发城市、原目的地、任务及原始带队人员组合。序号只用于同一局内关联收据。相同签名遇到多支部队记为歧义；改期、改将、改目的地等属于不同出兵命令。返程、转入战斗、接收以及窗口末仍在途单独保留。

单笔干预从正式旬首存档恢复，核对实际抉择发生前的完整游戏状态，只令同一需求当旬按原策略立即选择报价，后续自然演进。补做的敏感性对照仅针对首次饥损差异之前的五笔：从相同抉择状态分别等待和立即报价，此后两侧均停用新的延期，保留已有复核及正式资源结算。改变后续战局不能自动证明有某一支军队被直接扣走口粮。

复算命令（ARCHIVE 为上一版归档的 validation/v3083，RAW 与 OUT 是新的工作目录）：

~~~sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust RUSTUP_TOOLCHAIN=1.93.0
python3 -B game/build_march_core.py --check
python3 -B tools/economy-balance/v3084_replay.py "$ARCHIVE" "$RAW" natural
python3 -B tools/economy-balance/v3084_replay.py "$ARCHIVE" "$RAW" single
python3 -B tools/economy-balance/v3084_replay.py "$ARCHIVE" "$RAW" isolated
python3 -B tools/economy-balance/v3084_focus.py "$ARCHIVE" "$RAW" "$OUT/focus"
python3 -B tools/economy-balance/v3084_compare.py "$RAW" "$ARCHIVE" "$OUT/data"
~~~

[查看复放结果](results.md) · [原始记录、干预存档和复算数据](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/codex/march-meal-v3084-validation-archives/validation/v3084/summary)
