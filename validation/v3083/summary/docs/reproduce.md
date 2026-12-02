# 复算与样本边界

使用 manifest.json 指定的开发提交，在源码根目录运行。A81 和 A82 分别指向先前验收分支的 validation/v3081、validation/v3082。OUT 为新的输出目录，ARCHIVE 指向本归档 validation/v3083。两个版本共享同一份开局，所有游戏中的决策都只使用当时可知的信息。

~~~sh
export PYTHONHASHSEED=0 MARCH_CORE_BACKEND=rust RUSTUP_TOOLCHAIN=1.93.0
python3 -B game/build_march_core.py --check
python3 -B tools/economy-balance/v3083_cases.py "$A81" "$A82" "$OUT/cases"
python3 -B tools/economy-balance/v3083_holdout.py "$OUT/holdout"
python3 -B tools/economy-balance/v3083_report.py "$ARCHIVE/raw" "$OUT/from-archive"
~~~

保护样本要求在另一批真实运粮尚在途时追加下单，后单有实际入库，且保持其余收支时，第一个因移除这笔实收而库存不足的扣款恰是该城当餐的真实供粮。城市易主、无真实实收、缺口先发生在其他支出或晚于末次供餐均不入选。分层按原归档、剧本和运输／本地采购取第一笔，以免重复观察少数城市。该判定是库存在其他已发生交易固定时的下界。分叉中另行允许 AI 正常调粮。

固定窗口从同一期初存档进入原报价被选中的同一决策状态，只对目标需求启用本候选。其余游戏行动自然执行。参照臂逐旬匹配原账哈希（原档覆盖的日期内）；跟到最后一餐、已知原运队可再用旬，且至少 15 旬，未归队的后续订单单独列示。全图对照则在开局选择开／关，所有城市应用同一规则。表内差值均为开启减关闭，窗口可能重叠，不能把固定复放的差值相加成全战役节省。各口径的命令书有重合，不能相加。军队与运队饥损按各自真实日结累计。deferrals.json 保存决定等待时的报价和资源，等待本身不发生付款。

保护样本还有第三臂：同一笔后单在当旬被强制等待，下一旬可按原规则自由下单。它专门检验哪一餐确实不能多等一旬，只在复放工具内启用。

~~~sh
python3 -B tools/economy-balance/v3083_protected.py "$OUT/cases" "$A81" "$A82" "$OUT/stress"
python3 -B "$ARCHIVE/summary/sources/summary_text.py" "$OUT/from-archive" "$OUT/results.md" "$ARCHIVE/raw/stress"
~~~

本机附加的 Node 测试最初在 23.7.0 下遇到既有士兵图像重建压缩哈希差异；切换至项目 CI 使用的 Node 24 后重新执行全部 tests/test_remake_*.cjs。发布过程保留了首次日文提示检查失败和随后更新语言包指纹的记录。
