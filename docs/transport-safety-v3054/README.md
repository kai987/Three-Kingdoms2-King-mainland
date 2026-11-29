# V3.0.5.4 战后返程证据

战后返程出生可以先于同一事务的结算观察事件。离线生成器先收集原序事件，再以运行、战斗、事务、tick 和人员继任记录补齐旅程身份。跨版本配对使用实际出发和前驱语义，歧义和缺证保留各自状态。

- `tools/economy-balance/v3054_field_trace.py` 从原归档重建实际餐次、旅程身份及五组配对。
- `tools/economy-balance/v3054_verify_journeys.py` 从原流水独立重建暴露和身份等价类，检查配对归属、粮损以及八份与身份补链无关的输出。
- 定向回归使用注明来源及 SHA-256 的真实历史切片。

```sh
python3 -B -m unittest discover -s tools/economy-balance -p test_v3054_journeys.py -v
```

游戏规则沿用 3053。已完成的运行继续使用各自历史版本、配置和归档身份。完整复算入口、赤壁 AI211 责任账和验收证明位于独立验收分支的 `validation/v3054/`。
