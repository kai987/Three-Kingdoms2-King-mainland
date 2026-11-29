# 返程预览技术验收

## 数字及行为

在原赤壁战役第 42 次已提交边界，南阳选择武将 146、10,000 兵，陆路调往义阳。原顶层返程参考为 1515；新数字为 1717。按 10,100 折算单位和 5,000,000 整数分母，基础权重 750,000、普通军队适用权重 850,000，分别独立向上取整。季节字段按预计到达时点仍为 1728。[原公开存档](https://github.com/kai987/Three-Kingdoms2-King-mainland/blob/9b50bc8f4593481128293afdf250884710207d93/validation/v306/raw/190-on/boundary-42.save.json.gz) · [本轮合同](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/d26052140abf04104cfaa9f8a5c2230751fa3d90/docs/return-preview-causal-v3061)

全量查询的三路正向及季节字段去掉顶层 `return_grain` 后，基线与最终响应 SHA-256 均为 `85021b2a228fcf3a5e819fc42a50f4f8ec3ca9549b69b7ee2ca6adb01af770f4`。同一请求只查一次沿原所属方的反向路线，并只算一次其普通军队预算。战后实际扣粮沿既有调用链。在同一可提交前态，比较实际“预览后再调动”和“直接调动”，存档、journal、初装同时一致。开关关闭、无天气、敌城起点、无路、同 revision 库存和预留变化、运输货粮与预备兵及容量均有对应机制回归。 [本地 Python](../checks/final-python-fixtures.log) · [本地 Rust](../checks/final-rust-fixtures.log)

正式导入、查询和导出通过本地 Pages 构建与实际 Worker。在 1280×800 繁中桌面以及 390×844 日文触屏均核对显示 1717，季节区域正常，取消后输出存档前后摘要相同，页面及网络错误为零。先前两轮定向浏览器脚本分别误期望界面直接打印 API 的季节返程数值、误用了日文转换前的标签。最终脚本验证实际可见控件和文字，截图及两轮失败记录均保留。 [桌面截图](../checks/browser-ui/desktop-zh-Hant.png) · [触屏截图](../checks/browser-ui/touch-ja.png) · [页面收据](../checks/browser-ui/browser-proof.json) · [初次浏览器断言](../attempts/browser-initial.log) · [二次浏览器断言](../attempts/browser-touch-initial.log)

## 同请求性能

按源码先冻结的协议，两个独立 Rust 进程各预热 4 次、测 12 次。每次包含读取请求 JSON、实际正式查询及序列化结果。CPU 中位数 93.503 → 91.408 毫秒，wall 中位数 93.910 → 91.638 毫秒，进程峰值 RSS 差 +11.469 MiB，符合预先阈值。额外一次正式 API 查询实际计得反向寻路 1→1 次、普通返程预算 0→1 次。逐样本及口径保留。这组数据不用于衡量长时间经济回合或估计 P95。完整诊断开销仍沿用原记录的 P3。 [样本、路由和内存](../checks/return-preview-performance.json)

## 当前 GitHub 门禁

同一开发提交 `d26052140abf04104cfaa9f8a5c2230751fa3d90`，run 46293989035，attempt 1，`publish=false`。本地基线与最终 diff 的工具计划因新协议 JSON 路径未分类而选全量。远程手动触发因缺可信比较提交同样按策略选全量；两个计划均记录。运行 33 项通过，docs-check 与 scoped-tests 依工作流条件跳过，无失败。 [本地实际 diff 计划](../checks/local-test-plan.json) · [远端计划](../checks/github-test-plan.json) · [完整远程证据](../checks/github-acceptance.json)

| 范围 | 实际结果 |
| --- | --- |
| Python 与 Rust 军事规则 | 各发现 2,026 项，Python 2,025 项通过、1 项 native-only 按后端跳过，Rust 2,026 项通过。四个新增预览回归在两个后端全部实跑，无缺项 |
| 原生、Node、WASM、Pyodide | 原生 Rust 16 项通过，66 份 Node 脚本通过，24,689 条 Python 对 Rust/WASM 参考向量，实际 Pyodide 启动、预览、规则、存档及 RNG 对照通过 |
| 浏览器 | 桌面 58、触屏 58。6 个分片首次通过，消耗同一 GitHub 构建摘要 |
| 既有专项补给 UI | 桌面和触屏共 4 通过、2 个既有 opt-in 用例跳过，详情保留 |
| 战役回放 | 工作流全部 8 个回放分片及最终合并成功。种子 3、2026 的两个中期 144 旬均在 Python 和 Rust 跑满，存档和命令摘要相同 |
| V3.0.5.x 继承的只读观察与账目 | 20 项专项全部通过，V3.0.5.6 两个已关闭 P2 沿用既有结论 |

GitHub 构建 artifact ID 为 `15322174882`，包 SHA-256 为 `1d13a89fc9dc33d89f0b8d73ed6472565d34269446d14e7ea1b9ee0941e86880`，内容 SHA-256 为 `7d1f96934fd10f0939c560278f01834fb787f86cb2ab32848787149736d0300b`。浏览器消费者的六个真实日志及最终 gate 均核对该构建，本地定向页面使用相同内容摘要。 [最终 artifact 回执](../checks/verified-candidate.json) · [CI 原始资料 ZIP 清单](../checks/github-inputs.manifest.json) · [同回放合并回执](../checks/github-soak-merged.json) · [GitHub Actions](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46293989035)
