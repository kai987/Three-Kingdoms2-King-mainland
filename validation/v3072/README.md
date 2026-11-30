# V3.0.7.2 内政预览与调兵回退分支补证

N3 第 68 条命令中，P 的巴郡货包被收货冷却清空，随后通过现有回退向武陵调兵。D 较早完成巴郡到葭萌的采购、发运和同旬记账，普通预览返回 `already_dispatched`，调用者未进入调兵回退。直接控制流和实际采购原因已闭合，更早的经济、随机数与政策影响仍为 `partial`。

- [内政分支及采购归因](summary/docs/n3-attribution.md)
- [方法、预算和继承结果](summary/docs/method.md)
- [阶段判定](summary/checks/stage-status.json) · [实际 CI](summary/docs/technical.md)
- [执行现场原始数据](raw/) · [推进账](advancement.jsonl) · [逐命令对照](summary/checks/ordered-equivalence.json)
- [冻结协议](protocol/contract.md) · [输入 Git 对象索引](protocol/inputs.json) · [执行提交和文件哈希](producers/2f4d1f010b6891ff7b2d555de35d4467471329f3/freeze.json)
- [文件清单](summary/checks/file-index.json) · [SHA-256](SHA256SUMS.txt)

[开发分支及离线复算命令](https://github.com/kai987/Three-Kingdoms2-King-mainland/tree/22cef809dc0383b495a95d2ecfee7a5e9277c2dc/docs/domestic-transfer-attribution-v3072) · [最终开发提交的完整验证](https://github.com/kai987/Three-Kingdoms2-King-mainland/actions/runs/46519554245)

生产规则以原 source/game 树为准，默认 306、3062、307 保持关闭。本轮只提交并推送开发及验收归档。发布、部署均为 `not_run`。

## 复核归档

在此目录运行 `python3 -B summary/sources/seal.py` 检查索引和所有归档文件的字节与 SHA-256。历史回放的独立复算见开发分支，直接使用本目录作为 `--raw-root`。完整 GitHub 解析所用的小型原始日志与实际产物回执归档在 `summary/checks/github-raw-records.tar.gz`，解压后可以用 `summary/sources/ci/verify_github.py` 复核。Web 构建产物由 GitHub CI 的 producer、浏览器分片和最终 gate 核对，归档保留这些步骤使用的产物身份和原始日志。
