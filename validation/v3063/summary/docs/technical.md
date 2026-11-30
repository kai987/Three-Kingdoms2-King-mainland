# 最终技术门与构建

## 实际工作流

最终源码为 3d65e74e89ed88b65dcf4898ce45ba77cbc850b4。使用 Web campaign checks 的 workflow_dispatch，force_full=true。实际运行 46334404130，attempt 1，状态 success。远端计划 full=true、publish=false，手动入口的 base 为 null。另存了按固定基线与最终提交计算的本地计划，列出实际生产、测试和文档差分。[最终工作流](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46334404130) · [远端执行计划](../checks/github-test-plan.json) · [固定基线差分计划](../checks/local-final-test-plan.json)

| 门禁 | 实际结果 |
| --- | --- |
| 工作流 | 33 项成功，2 项按完整模式条件跳过。跳过工作为文档专用检查和范围选择测试。 |
| Python 规则 | 2042 通过，0 失败，1 条旧测试按后端条件跳过。V3063 新增 7 个 ID 均实际通过。 |
| Rust 规则 | 2043 通过，0 失败，0 跳过。相同的 7 个 V3063 ID 全部通过。 |
| 源码及运行时 | 66 个 Node 脚本，16 项原生测试，24,689 个 WASM 对照向量。Pyodide 314.0.7 回放通过。离线证据验收 20 项。 |
| 浏览器 | 6 个分片完成 116 次。浏览器登记的 58 个 ID 与两个视口实际执行的并集逐一相符。通过前的未通过尝试 0 次。 |
| 战役回放 | 8 份执行片段，6 组成对核验通过，两个种子各自执行完整的 144 旬中期 Python 和 Rust 回放。全部片段按实际后端合计 1,378 旬，两个种子的黄巾场景均按实际终局计入。 |

两个后端的登记模块、实际测试 ID、已通过和跳过记录，以及浏览器每个 ID、视口、分片和尝试均可复核。V3063 新用例在两个后端的失败、跳过和缺项均为 0。当前浏览器证据使用工作流的既有完整桌面和触控用例。独立新分支逻辑由实际正式 API、AI 和节点结算的定向测试验收。[规则日志与构建验收](../checks/github-acceptance.json) · [浏览器执行集合](../checks/github-browser-case-sets.json) · [战役回放核对](../checks/github-soak-merged.json)

## 实际受测构建

Artifact ID 为 15339880854，封包 SHA-256 为 c453ffcc734249bc9cce6d4ca69c85f1d0015655df57127d5c855c551c6918f7，内容 SHA-256 为 be3734aefe658a08435eaf83c6775a01f613146010bdb5af2b7150bb73ec190d。生产日志的上传 ID、提交和内容摘要，与各浏览器消费者的下载 ID、封包摘要和内容检查相符。最终 gate 对同一构建生成 verified-candidate。证据 ZIP 含实际所需小型回执、规则及浏览器日志和回放摘要，成员各带 SHA-256。[构建回执](../checks/verified-candidate.json) · [证据 ZIP](../checks/github-evidence.zip) · [证据成员校验](../checks/github-evidence-members.json)

## 失败与范围

本轮 CI 只有上述一次运行。原 V3.0.6.2 的四次 run、构建和尝试另见旧证勘误。本轮本地可定位到五组修正前的夹具或断言失败，保留其原记录和后续结果。旧证复算和本轮新专项历史及自然经济推进均为 0。[本地尝试清单](execution.md) · [分项状态](../checks/stage-status.json)
