# 巴郡采购与调兵的人员竞争

第 68 条命令中，巴郡有 3 人，要求留守 2 人。采购押运选择 clerk-000095，调兵的条件人选为带 10,000 兵的 clerk-000260。购买本身保留名额；实际发运将余量从 1 变为 0。随后其他城市招兵使用 19 本书令，调兵到达检查时仍剩 7 本。

生产代码沿用 5378f051，3073 默认关闭。历史从已启用 3073 的 T67 正式存档继续。96d32a58 为执行前合同，afff0fe5 为 H68 的采集提交。后续读取与反例以封存的 H 原件为输入。最终开发提交与 CI、流水及失败原件另见独立归档分支的 validation/v3074。

## 离线复算

在本开发分支下载历史对象和独立验收分支，然后将其 validation/v3074 目录放在单独工作树。以下命令中的两个参数分别指向该目录下的 raw 和任意新输出目录。

```sh
git fetch origin refs/heads/codex/domestic-transfer-eligibility-v3073-validation-archives
python3 -B tools/economy-balance/v3074_report.py --archive /path/to/validation/v3074/raw --output /tmp/v3074-report
```

读取器核验固定旧档案、采集提交中的执行文件和封账哈希，逐条核对事件、军餐、调用、完整存档。派生表中的 null 表示该项没有执行或取得，真实零值单独保留。静态边界的合成 306 分段口粮输入只用于验证两种估算的区别。旧 D/P 和 D/B 的否决仍然有效。经济准入尚未评估。
