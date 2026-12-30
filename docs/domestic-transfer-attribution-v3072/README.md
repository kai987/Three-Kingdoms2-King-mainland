# V3.0.7.2 验证资料

[事前合同](contract.md)、[机器协议](protocol.json)和[输入索引](inputs.json)固定了本轮观察范围。生产仍以相同的 `source/` 与 `game/` 树执行。开发分支收录本轮工具，独立验收归档收录两臂的短窗实际记录。

## 离线复算

在本开发分支的工作区中运行以下命令。先获取原 V3.0.7、V3.0.7.1、V3.0.6.2 及验收索引引用的历史归档 Git 对象。将第二条命令中的路径替换为 V3.0.7.2 验收分支独立检出的实际目录。两条命令只读取历史记录与 Git 对象。

```sh
python3 -B tools/economy-balance/v3071_analyze.py --output build/v3072-inherited
python3 -B tools/economy-balance/v3072_analyze.py \
  --raw-root /path/to/archive/validation/v3072 \
  --inherited build/v3072-inherited \
  --output build/v3072-recomputed
```

新分析读取本轮压缩 actual 文件、回执、观察器绑定、覆盖与推进账。它逐条验证同臂旧原件，再从实际父调用和行记录提取分支，并匹配旧账的命令书、仓库、人员和正式创建记录。该入口没有游戏推进调用。

## 测试

Web 验证工作流以严格登记运行证据测试。`test_v3072_attribution` 的受控案例使用独立合成目录与种子，覆盖正常提交、真实事务回滚、实际区域采购与物流服务注册，以及缺镜像、顺序错、状态或随机数错配、越过预算和重复重试等反例。原始历史记录由封存后的离线命令复算。

主分支的合成回归从当前引擎重新绑定函数和受检分支。历史复算和预检继续使用封存协议的源码校验值及行号。
